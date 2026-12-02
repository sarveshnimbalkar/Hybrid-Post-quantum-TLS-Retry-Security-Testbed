# Phase 2 runtime independent review

Reviewed 2026-12-02, read-only except this report. Scope: `pqc_model/runtime_v2.py` and changes from `aa2372f` in `client.py`, `fixtures_v1.py`, and `tls_server.py`. The v2 runtime is new/untracked at review time. No full suite, source fixes, commits, or publication performed.

## Finding: constructor failure leaves the newly bound listener unclosed (P2)

`Phase2TLSServer.__init__` first calls `LocalTLSServer.__init__`, which binds its HTTPServer socket. It subsequently constructs and configures a second SSLContext. If that later work raises, there is no constructor cleanup. `FixtureAllocation` assigns `self.server = server_factory(...)` only after the constructor returns, so its exception handler cannot reach the partial server. Explicit cleanup currently depends on eventual garbage collection rather than the fixture's deterministic ownership contract.

Reproduced with a scratch-only injected failure in the second `SSLContext.load_cert_chain` call. A retained diagnostic reference to the partial instance showed its listener still open after the exception. This is a seeded failure-path test, not evidence that normal certificate loading failed in a real run. The probe closed the socket afterward.

Actual output:

```text
Injected constructor error: ('review injected second-context certificate failure',)
Listener remains open after constructor exception: True ('127.0.0.1', 58666)
```

Suggested fix: finish construction of both TLS contexts before binding the listener, or enclose post-super initialization in exception cleanup that closes the bound server before reraising. Add a constructor-failure regression proving the partial socket is closed. No fix applied by this reviewer.

Exact scratch probe (`%TEMP%/phase2-hrr-probe/constructor_review.py`), executed from repository root with `C:/msys64/mingw64/bin/python.exe`:

```python
import sys;sys.path.insert(0,str(__import__("pathlib").Path.cwd()))
import pathlib,os,ssl
from unittest.mock import patch
from pqc_model.runtime_v2 import Phase2TLSServer
from pqc_model.tls_server import LocalTLSServer
from pqc_model.operation import Operation
setup=pathlib.Path(os.environ['TEMP'])/'phase2-hrr-probe'/'setup'
seen=[];original=LocalTLSServer.__init__
def capture(self,*a,**k):
 original(self,*a,**k);seen.append(self)
load=ssl.SSLContext.load_cert_chain;calls=0
def fail_second(self,*a,**k):
 global calls
 calls+=1
 if calls==2:raise ssl.SSLError('review injected second-context certificate failure')
 return load(self,*a,**k)
try:
 with patch.object(LocalTLSServer,'__init__',capture),patch.object(ssl.SSLContext,'load_cert_chain',fail_second):
  Phase2TLSServer(setup/'server.pem',setup/'server-key.pem',Operation.create(),cap_profile='stable-both',after_connections=1)
except ssl.SSLError as e:
 print('Injected constructor error:',e)
 print('Listener remains open after constructor exception:',seen[0].socket.fileno()!=-1,seen[0].socket.getsockname())
finally:
 for server in seen:server.close()


```

## HTTP 503 capture and reference continuation

Verified by source inspection and the focused live test: the plaintext handler records every returned SSL application-read chunk before request framing, checks the synthetic body, records `request_accepted`, then sends HTTP 503 and records `response_written(status=503)`. The response is issued after positive receipt; status does not erase the header/body capture. Existing `_assess_attempt` checks plaintext event ordering, totals, accepted operation identity, response status, verified curl/TLS outcome, and acknowledgement.

The named `http503-reference-v2` arm uses a separate `_http503_resume` permission. `permit_http503_reference` requires validated evidence, transport completion, PASS safety, complete delivery, and HTTP 503. It does not assign `_verified_zero`; `end_attempt` first resets that flag and only sets it from complete zero-byte captures. `begin` consumes the reference permission after starting the new attempt. Guarded/fail-stop arms do not receive this permission. The focused test observed one accepted copy for guarded H5/HS and two accepted copies for the named reference, with positive plaintext-read events on both reference attempts. No fabricated zero-receipt path was found in the normal runtime flow. This is not a claim that arbitrary in-process callers cannot tamper with mutable fixture internals.

## Capability threshold and listener identity

The lifetime counter is incremented in `get_request`'s `finally` only when the base TCP-accept counter increased, including failed TLS handshakes. Per-attempt resets do not reset `total_accepts`; contexts change while the bound server listener remains the same. A separate live strict-policy hybrid-on HS/HS check produced these actual capability records:

```json
[
  {"attempt_id":"6702495cbf5849ef93b44d38db5ed978:1","accept_index":1,"server_mode":"classical","monotonic_ns":78721675980600,"listener_port":58679},
  {"attempt_id":"6702495cbf5849ef93b44d38db5ed978:2","accept_index":2,"server_mode":"both","monotonic_ns":78722080237800,"listener_port":58679}
]
```

Verdict was PASS/completed. Focused runtime assertions also established first curl failure 35 then success 0. Thus a failed first handshake counts and the successful retry uses the same observed port. Repeated socket timeout polls without accepts do not increment the lifetime counter.

## Ordered groups and immutable policy

`AttemptConfigV2` retains the canonical `requested_groups` checks from v1 and separately requires `offered_groups` to be a tuple with the same length and exact set. The client repeats that invariant before allocation consumption, then validates canonical requested groups against the original policy. The reordered offer is persisted in effective configuration and passed to curl. This preserves group authorization while permitting a different initial-share order. The explicitly seeded arm retains its named unsafe-policy bypass and is forbidden in recovery mode. The strict hybrid-only runtime blocks the two-group HRR offer before any TCP accept; compatibility policy permits the authorized two-group probe. No group-set widening through ordinary v2 reordering was found.

## Verification performed

```text
C:/msys64/mingw64/bin/python.exe -m unittest pqc_model.test_runtime_v2
Ran 5 tests in 5.664s â€” OK
```

These five live tests covered 503 reference duplicate delivery, failed-accept capability restoration, capability loss after reset, real HRR hybrid selection under compatibility policy, and strict-policy preconnection blocking. Additional constructor-failure and same-port probes are described above. Tests being added by other agents were not counted as passed here. A concurrent whole-tree `git diff --check` reported trailing whitespace in `pqc_model/test_suite_gate.py:79`, outside this review's source-edit scope; no file was changed to address it.

## Authorized constructor cleanup repair and red/green verification

After this review, the parent authorized the narrow repair. `Phase2TLSServer.__init__` now catches any exception during post-base second-context setup, closes the bound server socket with `server_close()`, and reraises. No worker has been started at this constructor boundary; ownership has not yet transferred to the fixture. No other runtime methods were changed for this repair.

Added `pqc_model/test_runtime_v2_cleanup.py`, using disposable generated certificates and a seeded second `load_cert_chain` failure. The test retains the partial instance only for diagnostics, verifies the worker was never started and requires listener fileno -1; its finally block cleans up even when red.

Red, before implementation:

```text
C:/msys64/mingw64/bin/python.exe -m unittest pqc_model.test_runtime_v2_cleanup
Ran 1 test in 0.596s
FAIL: AssertionError: 480 != -1 : constructor must close its bound listener before reraising
```

Green, after implementation:

```text
C:/msys64/mingw64/bin/python.exe -m unittest pqc_model.test_runtime_v2_cleanup pqc_model.test_runtime_v2
Ran 6 tests in 9.158s
OK
```

This resolves the reproduced constructor listener leak. The injected failure remains a regression fixture and is not reported as an independently occurring operational failure. No full suite, commit, push, or GitHub change was performed by this repair agent.
