# Runtime audit at 25fa983

Baseline verified: `25fa9834bee7e8eb8cee19b69aebef3b761c8b54`. Read-only production audit; only this report and its scratch reproduction were added.

## Finding R1 — P2: normalized evidence silently drops client diagnostic-persistence failure

Locations: `pqc_model/client.py:99-125`; `pqc_model/fixtures_v1.py:195-244` (especially unconditional log paths at line 211).

`_transfer` explicitly records an OSError writing either diagnostic log in `diagnostic_errors`, and sets `error = "Client diagnostic persistence incomplete"`. `collect_bundle` ignores both fields. When only `client.metadata.log` cannot be written, the real transfer can still complete with verified TLS, and the bundle contains a non-null `stdout_path` pointing to the absent file. The manifest simply omits it. The final verdict remains `PASS`, `completed`, `complete`, with empty reasons.

Reproduced with the actual local guarded hybrid TLS transfer and a narrowly scoped mock that raises OSError only for `Path.write_text` on `client.metadata.log`. Run from repository root:

```powershell
$env:PYTHONPATH = (Get-Location).Path
& C:/msys64/mingw64/bin/python.exe docs/audit-25fa983/repro_runtime_metadata.py
```

Observed: `raw_error` is `Client diagnostic persistence incomplete`; `diagnostic_errors` records the seeded OSError; `stdout_path_exists` and `stdout_in_manifest` are false; verdict safety PASS/completion completed/delivery complete.

Impact is diagnostic/evidence consistency: normalized consumers receive a dangling artifact reference and no indication that the producer declared persistence incomplete. The raw `client-1.json` retains parsed metadata and the diagnostic failure, so this is **not** evidence of plaintext leakage, retry-policy bypass, or lost parsed curl metadata. A suitable fix is to preserve/report diagnostic availability explicitly (or fail closed if the contract requires both raw logs), rather than silently discard the producer error. Missing logs should be represented explicitly in artifact provenance.

## Runtime and recovery checks

Read complete source: `client.py`, `fixtures_v1.py`, `controller.py`, `recovery.py`, `tls_server.py`, `fault_proxy.py`, `topic-selection/pqc_wire.py`. Read associated tests including audit runtime, controller, recovery, recovery policy block, fault, and failure evidence. Examined evidence validation references for client paths and manifest structure.

Executed using **only** `C:/msys64/mingw64/bin/python.exe`:

```text
-m unittest pqc_model.test_audit_runtime pqc_model.test_controller_v1 pqc_model.test_recovery_v1 pqc_model.test_recovery_policy_block pqc_model.test_fault_v1 pqc_model.test_plaintext_framing -q
Ran 38 tests in 26.267s — OK
```

These cover independent teardown after seeded failures, owned payload bytes, NUL rejection, real reset/drop and retry, guarded classical block, positive receipt stopping retry, one-use consent/expiry/mutation/races, real approved/rejected backup, strict framing, and transparent/no-fault relay behavior.

The explicit seeded unguarded arm and fault injection tokens are experiment controls, not discovered vulnerabilities. No new transport-policy bypass or real resource leak was substantiated in this scoped pass. This is not an exhaustive audit of all thread schedules, operating systems, TLS stacks, process-tree behavior, or filesystem failures. Log-write failure was simulated; the TLS request itself was real.

Additional executed checks:

```text
-m unittest pqc_model.test_failure_evidence pqc_model.test_plaintext_v1 pqc_model.test_security_gates -q
Ran 26 tests in 9.226s — OK
```

Total selected existing tests: 64 passed, with no reported skips. The persisted reproduction script was then executed successfully with the documented command and again produced the R1 result. Additional checks cover timeout/spawn diagnostics, independent diagnostic retention, plaintext receipt accounting, and transport security gates. Test source for these additional modules was not fully reread in this scoped pass (failure evidence was read fully).

## Authorized repair and red/green verification

Repaired `collect_bundle` to set absent client log paths to null and add explicit `unavailable` manifest entries with producer diagnostic-error reasons. Prior attempt diagnostic availability is retained when accumulating later attempt manifests. The actual TLS safety/completion verdict can remain PASS/completed when the raw client record and other safety witnesses remain complete.

Added a real local guarded transfer regression in `test_audit_runtime.OwnedPayloadLiveTests.test_missing_metadata_log_has_explicit_availability_without_dangling_path`. Only the metadata-log write is faulted. RED: the new test failed at the expected assertion because stdout_path was a dangling string (1 test, 0.858s). GREEN: all 9 runtime tests passed in 3.170s. Additional focused verification: controller and failure-evidence modules, 18 tests passed in 16.109s. No full suite, commits, or pushes performed by this agent, per task scope.

Partial-write follow-up: added a real HR→HS regression whose first metadata-log write persists a prefix then raises OSError. RED: expected `partial` but observed `present` (1 test, 1.034s). Updated the same manifest normalization to classify an existing log with producer diagnostic errors as `partial`, retaining its measured hash and exact diagnostic reason; later attempts retain that classification. GREEN: all 10 runtime tests passed in 3.885s. The partial file remains a valid artifact path, and the successful guarded retry remains PASS/completed.
