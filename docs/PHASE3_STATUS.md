# Phase 3: real client configurations

Phase 3 adapters, runtime, assessor and preregistration evaluator are implemented
locally. The 66-row matched campaign completed; its [measured results](PHASE3_RESULTS.md)
record one preserved prediction mismatch, so the strict gate rejects it.
No push is authorized. Local prediction commits are required before campaign runs.

## Implemented architecture

| Module | Responsibility |
| --- | --- |
| [clients_v3.py](../pqc_model/clients_v3.py) | Controlled curl argv and version-only inventory |
| [Go adapter](../clients/go/README.md) | `net/http` with independent Go `crypto/tls`, explicit wrapper profiles and socket/TLS records |
| [Java adapter](PHASE3_JAVA.md) | Direct SunJSSE `SSLSocket`, explicit wrapper profiles and bounded HTTP framing |
| [runtime_v3.py](../pqc_model/runtime_v3.py) | One invocation with all actual TCP sessions, sequence-aware relay/server and raw evidence |
| [evidence_v3.py](../pqc_model/evidence_v3.py) | Evidence-only operation assessment, connection correlation and capability admission |
| [evaluate_v3.py](../pqc_model/evaluate_v3.py) | Bound group probes, frozen hypotheses, local Git preregistration gate and campaign reports |
| [build_phase3.py](../scripts/build_phase3.py) | Verify cached pinned Windows toolchains, build/check adapters and write the local registry |

The registry requires eleven configurations: three curl retry settings, plus
`default`, `retry`, `narrow` and `guarded` for each of Go and Java. These represent
three TLS implementation families, not eleven independent stacks. Admission
requires successful H-only and C-only wire/receipt probes bound to the selected
executable/runtime and raw probe files. Version inventory alone never admits a
stack. H/C mean `X25519MLKEM768`/`X25519` (4588/29).

All campaign configurations start with H only and explicit TLS, trust and loopback
constraints. `curl-default-retries` leaves curl's retry setting untouched; it is
not unconstrained stock curl TLS. Go `default` has no wrapper retry; Java `default`
is one direct TLS socket, not the stock Java HTTP client's retry policy. The
`retry` wrappers preserve groups; `narrow` deliberately changes the second offer
to C and is a labelled positive control. `guarded` is a policy-preserving control,
not a claimed contribution. The [Go](PHASE3_GO.md) and [Java](PHASE3_JAVA.md)
records define adapter-specific contracts and historical checks.

The selected corpus has six cases: success, ClientHello reset, final
ServerHello-flight drop, HTTP 503, capability loss and capability gain. Crossed
with eleven configurations, it defines the measured 66-row matrix. This is selected
coverage, not bounded-exhaustive TLS verification or the full v2 population.
Script events attach to accepted connections; capability changes count server
accepts. Matched arms share request bytes, policy and scenario definitions;
they are separate executions, not the same TLS session.

The runner preserves per-session wire observations, pre-parser plaintext counts,
receipt/response journals and raw client output. Relay/server connection ordering
is checked rather than assumed. The assessor correlates server peer ports with
relay upstream ports, reports safety, completion and delivery separately, and
treats missing evidence as INCONCLUSIVE. A valid positive disallowed-plaintext
witness remains a violation despite unrelated incomplete evidence. Predictions
are not classifier inputs. Java's client-side negotiated group remains null;
wire key_share supplies the selected group.

The evaluator verifies bound probes before freezing hypotheses and fingerprints
source and runtime files, including the Java distribution. It requires exact
manifest bytes in local Git history before measurements, checks fingerprints
again afterwards, and writes incremental results, progress, summary and
`matrix.md`. Mismatches and execution failures remain visible. Independent
observer comparison is explicitly `not_performed_v3`.

## Reproduction and remaining limits

The bootstrap targets Windows x64 with cached pinned Go 1.27.4 and JDK
25.0.5.0.3 archives; it downloads or installs nothing. Linux v3 toolchain pins,
container integration and v3 CI acceptance remain open. The selected curl
backend and binary must come from actual capability/campaign provenance rather
than the earlier PATH inventory below.

Run `python scripts/build_phase3.py` for the registry. The evaluator exposes
`--capabilities`, `--freeze` and `--run` modes. Use fresh output paths; freeze
against the resulting `capabilities.json`, locally commit the prediction
manifest, then run that exact manifest. Inspect raw evidence and every mismatch
before publishing a headline table. These instructions are not a campaign record.

Completed locally: bound H/C admission for curl/OpenSSL, Go crypto/tls and Java
SunJSSE; local Git preregistration; all 66 selected rows; a per-configuration
violation table and a measured curl retry result outside the seeded controls.
The final campaign recorded 56 PASS, ten labelled narrowing-control VIOLATIONs,
zero INCONCLUSIVE, zero scenario failures and one hypothesis mismatch. Strict
zero-mismatch acceptance remains false; the original prediction is preserved.

Final repaired-source tests on 6 December 2026: **270 model tests + 22 legacy
tests passed, zero skips**. See [audit](PHASE3_AUDIT.md),
[results](PHASE3_RESULTS.md) and [verification records](phase3-verification/README.md).
No firewall/security changes or remote pushes were made. Local prediction
commits precede their experiments; local implementation/evidence checkpoints
do not authorize publication.

Phase 4 repetitions, confidence intervals, independent observers and mutation
kill-rate measurement remain separate work.

## Historical Component 1

`pqc_model/clients_v3.py` implements a version preflight and three proposed curl
configurations: default retry behavior, `--retry 2`, and `--retry 2` with
`--retry-all-errors`. All constrain TLS, groups, CA and loopback destination.
These are three configurations of one client family, not three independent
stacks. The default-retry profile is not an unconstrained stock TLS profile.

The command builder rejects relative tool/CA paths, control characters, invalid
operation IDs, invalid ports, NUL/oversized bodies and unsupported or duplicate
groups. Request bytes are base64 encoded for `--expand-data-raw`, preventing a
leading `@` from becoming an input file. It returns an argument list; it does
not launch a transfer. The subsequently implemented v3 runtime serializes the
controlled curl configuration through stdin and captures multiple connections.

Run the version-only preflight from the repository root:

```sh
python -B -m pqc_model.clients_v3
python -B -m unittest pqc_model.test_clients_v3 -v
```

Preflight runs fixed version queries with five-second timeouts, records PATH
resolution, distinguishes missing tools and failed probes, and limits retained
diagnostic text. It does not certify group capabilities or independently count
TLS stacks. `admitted_stacks` remains empty until real group probes exist.
Local raw output is stored under ignored `artifacts/phase3-inventory.json`.

## Historical Component 1 verification

Seven focused configuration/preflight tests passed. They include malformed
inputs, payload fidelity, retry-option separation, version failures/timeouts,
bounded retained output and absence of false admission. Initial red test failed
because the module did not yet exist. These are configuration tests, not
observations that curl retried or preserved groups. Integrated verification and
fresh-context review are recorded in the component checklist when complete.

These counts describe the early component snapshot, not the current suite size.
Earlier-phase results do not establish completion of Phase 3.

## Historical Component 1 integrated checks

On 3 December 2026, MSYS Python ran the strict suite: **214 tests passed in
76.309s, zero skips**. The legacy suite passed **22 tests in 2.807s, zero
skips**. Seven of the model tests exercise this new component. A fresh-context
EGM codebase-details reviewer read the scoped source/tests/docs and returned
LGTM with no material findings, with explicit static-only review limits.

The actual version preflight recorded Windows curl 8.22.0 with Schannel,
OpenSSL 3.6.4, Java 1.8.0_391 and Node v24.13.0; Go was missing from PATH.
This records the PATH-selected executables, not the distinct tool discovery
used by existing v1/v2 live fixtures. No capabilities were inferred from these
versions and no clients were admitted. Raw logs remain under local artifacts.
No Phase 3 commits or pushes were made at that historical checkpoint.
