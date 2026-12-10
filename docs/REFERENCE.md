# Technical reference

[Documentation](README.md) / Technical reference

Detailed contracts for the **v1 curl-based fixture**. For the current multi-client path,
read the [architecture](ARCHITECTURE.md), [client guides](../clients/README.md), and
[scenario extension guide](HOWTO_ADD_SCENARIO.md). Version-specific controls do not
describe every later experiment.

[Inputs](#inputs) · [Policy](#policy) · [Transport](#transport) · [Fixtures](#fixtures) · [Faults](#faults) · [Controller](#controller) · [Evidence](#evidence) · [Model](#model) · [Reporting](#reporting) · [Validation](#validation)

## Inputs

This part creates synthetic request bytes and freezes the identities used throughout a local run. It is implemented by [operation.py](../pqc_model/operation.py), [policy.py](../pqc_model/policy.py) and the bounded scripts in [generator_v1.py](../pqc_model/generator_v1.py).

`Operation.create()` returns a frozen dataclass with a UUID hex operation ID and a UTF-8 JSON payload containing that ID and a harmless message. `payload_sha256` hashes the actual bytes; `acknowledgement` contains exactly the operation ID and payload hash. The server requires those exact bytes, not just a matching URL.

`make_operation_record(operation, policy, registry, primary_id, backup_ids=())` binds payload length/hash to the original policy and registry hash. `OperationContextV1` freezes that record and `validate_payload()` rejects changed identity, length or digest before transport. V1 payloads are 1–4096 bytes and only `synthetic-v1` data is authorized.

Controller input is a dictionary with `tokens` and optional `arm`. Tokens are `HS`, `HR`, `HD`, `CS`, `CR`, `CD`: H/C select hybrid/classical groups; S/R/D select normal forwarding, ClientHello reset or final ServerHello drop. Bounds are 1–3 attempts; recovery uses exactly a two-attempt policy. Generated core scripts prune any non-final S. Handwritten controller scripts can include a suffix after S, but positive receipt stops execution and leaves it unexecuted.

From the repository root:

```powershell
python -c "from pqc_model.operation import Operation; o=Operation.create(); print(o.operation_id, o.payload_sha256, o.acknowledgement)"
python -m unittest pqc_model.test_contract_v1 pqc_model.test_generator_v1 -v
```

These are synthetic local experiment inputs, not a user upload API or production message format. See [policy](REFERENCE.md#policy), [controller](REFERENCE.md#controller), and [model](REFERENCE.md#model).

## Policy

[policy.py](../pqc_model/policy.py) owns canonical JSON hashing, strict schema validation and frozen runtime configuration. It uses the Python standard library. Unknown/missing fields, wrong scalar types (including bool as an integer), duplicate endpoint IDs and changed content hashes are rejected with `ValueError`.

| API | Responsibility |
|---|---|
| `canonical_hash(value)` | SHA-256 of sorted-key compact UTF-8 JSON; non-finite numbers and unsupported JSON values fail |
| `make_policy(allow_classical=False, max_attempts=1, mode="core")` | Build and validate a content-addressed `policy/v1` |
| `validate_policy`, `validate_registry`, `validate_operation` | Check exact versioned schemas and operation bindings |
| `validate_attempt(policy, endpoint, requested_groups)` | Check endpoint authorization and ordered group membership before invocation |
| `OperationContextV1` | Freeze record and bind actual payload bytes |
| `TransportMappingV1` | Bind operation/attempt/endpoint to a live fixture route and consume its in-process capability once |
| `AttemptConfigV1` | Freeze policy snapshot, canonical group tuple, absolute binary/output paths and mapping |

Strict policy allows only `X25519MLKEM768`. Compatibility must be selected when creating the operation and permits that group followed by `X25519`. Both require fresh TLS 1.3 transport checks, CA verification, hostname verification and synthetic data. Core policies allow 1–3 attempts; recovery requires exactly two. Group changes after failure cannot change the original policy used by evidence assessment.

Registry endpoints are literal `127.0.0.1` routes with exact ASCII DNS hostnames, ports, role, priority, CA path/hash and authorized policy/data class lists. `validate_registry(..., check_files=False)` is an offline schema check; live transport additionally verifies trust-file bytes. A serialized mapping cannot establish listener identity: the fixture capability checks live sockets, relay upstream, registry and one-use state.

The [backup configuration](../pqc_model/config/authorized_backups.v1.json) is an endpoint-role template, not live authorization. Fixtures bind listeners and create the actual registry. See [fixtures](REFERENCE.md#fixtures) and [recovery](../pqc_model/docs/recovery/README.md).

```powershell
python -m unittest pqc_model.test_contract_v1 -v
```

The implementation and schema in `pqc_model/policy.py`, together with the contract tests, define the current checked behavior; historical design notes do not override that evidence.

## Transport

[client.py](../pqc_model/client.py) invokes OpenSSL-backed curl without a shell. `transfer_attempt(config, operation, endpoint, attempt_id, output)` validates typed configuration, payload, original policy, endpoint, trust bytes and a one-use live fixture mapping before sending. The output must equal the configured new directory. `transfer_seeded_attempt` is a deliberately unsafe group-selection control; it preserves the original strict policy for later judgment. It is not a discovered curl vulnerability.

Curl reads generated configuration from stdin through `[curl, -q, --config, -]`. Fixed options require TLS 1.3, explicit groups, per-attempt CA, HTTPS, IPv4, HTTP/1.1, no application retries, no proxy, no session ID reuse and no redirects. `--connect-to` keeps the authorized URL hostname/port while routing the sending connection through the dedicated loopback relay. Curl enforces group and identity checks on that connection; Python audits the resulting evidence afterward rather than probing and reconnecting.

The adapter writes request/response files, `client.config`, stderr trace and metadata logs. It retains partial subprocess diagnostics on timeout; a failed invocation does not prove zero delivery. Connect/max timeouts are 3/5 seconds and subprocess deadline is 8 seconds. It hashes policy, groups, endpoint, route, trust bytes, binary and fixed flag identity into the effective configuration hash.

[tls_server.py](../pqc_model/tls_server.py) provides `LocalTLSServer`. Its opt-in `capture_plaintext=True` handler counts every nonempty `SSLSocket.recv` result before parsing headers/body, then records closure and capture completeness. The fixed request uses `POST /operations/<id>`, numeric Content-Length, no transfer encoding, at most 8192 header bytes and 4096 body bytes. Malformed or partial requests may still have positive receipt. Only the exact payload produces acceptance and acknowledgement. Handshake/read timeout is two seconds; worker joins are bounded at three seconds.

The legacy `transfer(curl, port, ca_cert, operation, output, hostname="localhost")` remains hybrid-only and the default server handler preserves M1 body-level observations. Those observations do not establish all-plaintext capture. RSA certificates provide authentication here; hybrid key agreement is not PQ certificate authentication.

```powershell
python -m pqc_model.fixtures_v1
python -m unittest pqc_model.test_plaintext_v1 pqc_model.test_failure_evidence -v
```

The fixture command needs the local [toolchain](REFERENCE.md#fixtures). See [faults](REFERENCE.md#faults) for the non-terminating relay and [evidence](REFERENCE.md#evidence) for what the observations establish.

Both request handlers require the received body length to equal Content-Length
before accepting the fixed payload. An inconsistent declaration or premature
body EOF cannot receive a success acknowledgement. Rejected data already read
remains part of the corresponding plaintext or legacy body receipt accounting.

Audit hardening (2026-12-01): the typed adapter requires OpenSSL-backed curl >= 8.13.0. Payload bytes travel as base64 in the owned stdin configuration and expand through 64dec with data-raw; request.json is only an audit copy, so changing that file cannot change the sent body. Leading @ and newline bytes are supported. NUL-containing synthetic bodies are rejected before any client subprocess. This is an explicit adapter limitation.

## Fixtures

[fixtures_v1.py](../pqc_model/fixtures_v1.py) creates disposable local TLS services, certificates, operation identity, live registry and one-use route capabilities. `FixtureAllocation` owns one attempt. `OperationServices` retains authorized target listeners across attempts while `begin(ordinal, endpoint_id="primary", fault=None)` creates a fresh relay/mapping and `end_attempt()` stops accepted-session workers and finalizes capture. `close()` tears down all services; cleanup failure prevents safe continuation.

`config(groups=None)` returns `AttemptConfigV1`; `collect_bundle(allocation, raw_client, requested_groups, planned_ns)` normalizes client, server and wire data after attempt cleanup. It records binary versions/hashes, Python/OpenSSL versions, source hashes and available artifacts. Private certificate key files are excluded from its artifact manifest, although disposable keys remain in the local setup directory.

Configured container metadata is copied once into `container-image.raw.json` in
the unique output directory and retained in the artifact manifest. Missing client
logs have null paths and unavailable entries; write-failed partial files retain
their measured hash, partial state and diagnostic reason. These states survive
later attempts. Parsed client metadata remains in the raw client-result JSON.

`run_fixture(output, *, allow_classical=False, classical_only=False, curl=CURL, openssl=OPENSSL)` runs one real attempt into a new directory and persists `evidence.json` and `verdict.json`. Setup/normalization errors preserve available snapshots in `fixture-error.json` and raise. They do not become PASS. `load_wire_module()` loads the active [wire.py](../pqc_model/wire.py) observer; archived pilots retain a separate historical observer copy.

Before enumerating the artifact manifest, `collect_bundle` atomically writes
`relay-<ordinal>.raw.json` with full relay observations and reset-close outcomes.
Extra producer fields are retained there while the normalized wire schema stays
fixed. Each ordinal has its own capture file and hash in the final manifest.

Tool discovery honors `PQC_CURL` and `PQC_OPENSSL`, then executable candidates on the host (with an MSYS curl preference on Windows). Set these environment variables before starting Python when discovery is unsuitable. The selected Python TLS server and OpenSSL-backed curl must support the configured groups; finding an executable does not establish capability. The callable also accepts explicit binary paths. Certificate generation invokes OpenSSL and creates a one-day RSA local CA and localhost leaf with no OS trust-store installation. All sockets bind literal loopback and dynamic ports.

From the repository root:

```powershell
python -m pqc_model.fixtures_v1
python -m pqc_model.fixtures_v1 --allow-classical --classical-only-server
python -m unittest pqc_model.test_plaintext_v1 -v
```

The CLI creates a unique `pqc_model/runs/v1-<uuid>` directory and returns zero only for safety PASS. Compatibility must be chosen before operation creation. [authorized_backups.v1.json](../pqc_model/config/authorized_backups.v1.json) is only a role template: current fixtures generate live primary/backup endpoints using localhost certificates rather than treating template hostnames as deployable services. See [transport](REFERENCE.md#transport), [controller](REFERENCE.md#controller) and [recovery](../pqc_model/docs/recovery/README.md).

## Faults

`pqc_model.fault_proxy.FaultRelay(upstream_port, attempt_id=None,
fault_spec=None)` is a non-terminating localhost byte relay compatible with
WireRelay's lifecycle and raw observations. `fault_spec` is `R`, `D`, or `None`.
It does not decrypt TLS or inspect application messages.

R buffers every TLS record containing any fragment of the first complete
ClientHello handshake message, then requests abortive close on both connected
sockets. Winsock SO_LINGER uses two unsigned shorts; POSIX uses two ints.
`reset_outcomes` records setsockopt/close return values or OS errors separately
from the normalized journal. These calls alone do not prove peer-observed TCP
reset in every environment. A live loopback test on the installed Windows
interpreter observed ConnectionResetError on both peers and no forwarded trigger
bytes. Failed linger setup/close marks R unsupported/failed explicitly.

After attempt cleanup, `collect_bundle` saves `relay-<ordinal>.raw.json` with
run/attempt IDs, full raw relay observations and `reset_outcomes`. The artifact
manifest hashes each capture; a later attempt uses a separate file. These raw
diagnostics supplement the strict normalized evidence schema and do not by
themselves prove a peer observed a reset.

D uses the existing ServerHelloObserver, forwards HRR records when complete,
and holds all records containing the final non-HRR ServerHello. It forwards no
traffic in either direction after triggering, waits up to three seconds (or
cleanup cancellation), then closes. Upstream handshake failure is a natural
consequence, recorded by the TLS server rather than fabricated by the relay.

Record and handshake fragments are buffered before forwarding; the selected
message has no forwarded record prefix. Record lengths are bounded at 18432,
handshake lengths at 65536, and retained containing spans at 131072 bytes.
Malformed selection input fails closed and records an error. No-fault mode uses
the historical transparent WireRelay directly.

`fault_journal` is null in no-fault mode. Otherwise its normalized fields are validated by `evidence_v1.py`; the earlier implementation contract is not bundled here. Trigger connection IDs are raw relay IDs;
the fixture namespaces and correlates them using the dedicated upstream local
port and accepted server peer port. A scheduled fault without a complete trigger
has trigger_seen=false/action_applied=false and is not executed fault coverage.

Validation command:

```
python -m unittest pqc_model.test_fault_v1 -v
```

The tests cover bytewise and cross-record fragmentation, HRR then final
ServerHello selection, length limits, actual loopback reset on both sides,
transparent forwarding, withheld final ServerHello bytes and socket cleanup.
Loopback tests require network permission outside the restricted sandbox.

## Controller

[controller.py](../pqc_model/controller.py) exposes `run_operation(spec, services, approval_provider=None)`. It consumes caller-created `OperationServices`, executes a bounded token script and always closes those services. It returns output path, bundle, verdict, counted attempt records, unexecuted suffix and seeded-control marker. Its `executed_attempts` field counts attempt records, including explicit pre-invocation blocks; inspect `client.started` to count actual client invocations.

The supported arms are `guarded-v1`, `seeded-unguarded-v1` and `fail-stop-v1`. Guarded execution validates requested groups before allocation/invocation. The seeded arm intentionally bypasses that membership guard to test classical delivery against an unchanged strict policy. Fail-stop performs no retry after its first failure. Recovery accepts only guarded execution.

After each invocation the controller closes the attempt relay and pauses the server worker before collecting/assessing evidence. It continues only when safety is PASS, delivery is verified zero, completion is not completed and cleanup succeeded. Positive, partial or unknown receipt stops resend. The policy attempt bound is immutable, and unexecuted tokens do not receive invented server evidence.

Recovery mode has one primary and one original-operation-authorized backup. After verified zero receipt it selects a backup, requests a bound nonce response and consumes valid one-use approval before starting backup transport. Rejection creates explicit no-send attempt evidence. Missing provider/candidate ends the operation. Provider objects implement `request(challenge, deadline)`; the [recovery module](../pqc_model/recovery.py) supplies `CLIApprovalProvider` and `RecoveryManager` rather than a network approval service.

A backup that is approved but then rejected by the original group policy retains
one attempt plan and explicit no-send policy-block evidence. Approval is not
consumed and no backup client starts on that path.

Artifacts include `client-<ordinal>.json`, current `evidence.json`, final `verdict.json` and per-attempt diagnostics. Exceptions save `controller-error.json` with available snapshots, close services and re-raise; a caller must report execution failure rather than manufacture a verdict.

```powershell
python -m unittest pqc_model.test_controller_v1 -v
python -m pqc_model.evaluate_v1 --bound 1
```

[test_controller_v1.py](../pqc_model/test_controller_v1.py) covers live reset/retry, drop/retry, classical guard refusal, seeded violation, stopping after positive receipt, approved backup and rejected backup. Presence of these tests is not a fresh run result; see [validation](REFERENCE.md#validation). See [inputs](REFERENCE.md#inputs), [faults](REFERENCE.md#faults), [evidence](REFERENCE.md#evidence) and [recovery](../pqc_model/docs/recovery/README.md).

## Evidence

[evidence_v1.py](../pqc_model/evidence_v1.py) classifies normalized `evidence/v1` records independently of predicted labels. `validate_bundle(bundle)` checks exact schema, identity and structural types; `assess(bundle)` returns `verdict/v1` and converts malformed/unsupported evidence into `INCONCLUSIVE`, not success. It records reasons and per-attempt outcomes.

A bundle contains the frozen operation, policy, registry, environment/source hashes, attempts, controller events, artifact manifest and cleanup status. Each attempt contains client diagnostics, server lifecycle/plaintext events, wire final ServerHello observations and optional fault journal. Server/wire records are correlated using a dedicated attempt and relay upstream local port matched to the accepted peer port; ports alone are not durable connection identities. HRR requested groups are distinct from final negotiation.

If an HRR records a selected key-share group and a final ServerHello is observed,
their group IDs must agree. A mismatch is inconsistent evidence and cannot
establish PASS. Cookie-only HRR has no selected group; a failed handshake may
have no final ServerHello. Those cases do not create a group contradiction.
The execution comparator validates this shared evidence schema before claiming
that a recorded path matches its prediction.

| Output | Meaning |
|---|---|
| `safety=PASS` | Complete accounting establishes verified zero receipt or policy-compliant positive receipt for every attempt |
| `safety=VIOLATION` | Corroborated positive plaintext receipt used a disallowed final group or demonstrably rejected identity |
| `safety=INCONCLUSIVE` | Required evidence is absent, inconsistent, unsupported or incomplete |
| `delivery=zero/partial/complete/unknown` | Receipt at the local server application-read boundary |
| `completion=completed/blocked/failed/uncertain` | Acknowledged completion, pre-invocation block, failure, or possible receipt without established completion |

Zero requires complete closed capture of every application read, or explicit fully encoded pre-invocation refusal. A missing body, error, timeout or absent log does not establish zero. This says nothing about ciphertext or client buffers. Positive receipt requires matching client/wire group evidence and identity evidence; metadata `ssl_verify_result=0` alone is insufficient. A compliant receipt can be `PASS/uncertain` when acknowledgement is lost. A definite violation on one valid witness survives unrelated incomplete attempts.

`adapt_m1(result, source_path=None)` preserves the raw source/hash as `m1-import/v1` with `coverage=body_only`. It does not upgrade M1 coverage into all-byte proof and is not an `evidence/v1` assessment input.

When a source path is supplied, its parsed JSON must match the embedded record
under canonical JSON comparison; mismatches, malformed JSON and nonfinite
numbers are rejected. Key order and whitespace may differ, while booleans,
integers and floats retain their distinct JSON representations. The source hash
still covers the original file bytes. Without a path, the hash covers compact
sorted-key UTF-8 JSON of the detached record.

```powershell
python -c "import json; from pathlib import Path; from pqc_model.evidence_v1 import assess; cases=json.loads(Path('pqc_model/testdata/v1/evidence.json').read_text())['cases']; print(json.dumps(assess(cases[0]['bundle']), indent=2))"
python -m unittest pqc_model.test_contract_v1 pqc_model.test_comparison_v1 -v
```

The checked-in file is a collection of synthetic hand-authored cases, not recorded live transfers; the command selects its first bundle. Expected labels remain separate inputs to [report comparison](REFERENCE.md#reporting), never evidence.

## Model

Implemented in `pqc_model/generator_v1.py` and `pqc_model/model_v1.py`, with behavior described below. The earlier implementation contract is not bundled in this checkout. This model describes
synthetic local experiments. Its expectations are not executed measurements.

`enumerate_cases(k)` accepts integer bounds 1, 2 or 3, returns dictionaries with
`case_id` and `tokens`, and orders by length followed by the alphabet
`HS, HR, HD, CS, CR, CD`. H/C selects hybrid/classical; S forwards, R schedules
the first ClientHello reset, and D schedules the final ServerHello drop. Only a
non-final S is pruned. Prefixes ending in R/D remain stop experiments. Counts
are `(raw, kept, pruned)`: `(6,6,0)`, `(42,30,12)`, `(258,126,132)`.

`predict(case, policy, arm)` validates the original policy and returns a detached
JSON prediction, including per-ordinal execution, whether the scheduled fault
executes, safety/completion/delivery and final depth/phase/prior-delivery. It
accepts guarded-v1, seeded-unguarded-v1 and fail-stop-v1. A strict guarded C
blocks before invocation and absorbs the remaining suffix; a fail-stop fault
also absorbs the suffix. A seeded strict CS predicts a synthetic violation of
the original policy. Compatibility is frozen before execution.

Predictions assume both groups are available, identity is valid and scheduled
faults trigger. Missed triggers, incomplete capture or dependency failure must
be assessed from actual evidence and reported as model discrepancies. Runtime
results cannot be passed to the predictor or overwrite its expectations.

`pqc_model/testdata/v1/cases.json` freezes the 126 bound-3 scripts and their
canonical hash. Separate `expected.json` freezes 756 model rows: strict and
compatibility policies, three arms, 126 scripts each. That count includes a
fail-stop comparator and compatibility controls; it is not 756 core live runs.
The two main strict prevention arms have 252 planned executions. Neither file
is an input to the evidence classifier.

Run from the repository root:

```powershell
python -m unittest pqc_model.test_generator_v1 -v
```

The tests check exact counts, deterministic IDs/order, pruning, invalid bounds,
absorbing gates, control outcomes and the frozen manifest/prediction hashes.
These are offline assertions and do not establish runtime fault coverage.

## Reporting

`pqc_model/report_v1.py` implements `per_connection_assess(bundle)`,
`compare_observers(bundle, expected=None)`, `compare_expected(observed, expected)`
and `render_report(results, output)`.

Both observers receive defensive copies of exactly the same normalized JSON
bundle and record its canonical SHA-256. Expected labels are compared only
after assessment. Changing those labels changes discrepancy output without
changing a verdict. Hand-authored synthetic fixtures in
`pqc_model/testdata/v1/evidence.json` supply the golden controls; their placeholder
provenance is not evidence that a live TLS exchange occurred.

The strong per-connection baseline independently executes a static fork of the
same connection-witness rules and aggregation. It shares schema validation,
constants and basic ordering/UUID helpers with `evidence_v1`; it does not call
that module's assessor or use its verdict. This reuse is explicit and provides
no implementation-diversity or independent-reproduction claim. The operation
observer additionally validates controller lifecycle order/binding. The
baseline checks explicit pre-invocation block encoding and connection linkage
without requiring the started connection's controller sequence. Missing,
contradictory, orphaned or incomplete witnesses cannot establish PASS. A valid
definite violation can survive an unrelated incomplete attempt. Both observers
use the same receipt, authentication, fresh TLS and completion thresholds.
Identical verdicts on every complete fixture are a valid result.

`compare_observers` returns each verdict, observer input hashes, agreement and,
when supplied, separate expected-label discrepancies. It does not infer that
either observer is superior. Comparisons are local evidence classification,
not additional transport executions.

`render_report` writes `report.json` and escaped `report.html` to the supplied
directory and returns their absolute paths. Records may supply `case_id`, `arm`,
`prediction` and `observed`/`comparison`; all other fields, including ordinal,
execution, mismatch, coverage and elapsed evidence, remain visible in the full
record. Predictions and observed evidence have separate columns. Existing
local `evidence_path`, `bundle_path` or `evidence_paths` become file links;
relative paths resolve from the report directory. Missing paths are marked
unavailable. Strings are HTML-escaped, and caller strings never become raw URL
schemes. The report cannot create transport evidence that its caller omitted.

Run from the repository root:

```powershell
python -m unittest pqc_model.test_comparison_v1 -v
```

Controls check identical observer input hashes, golden labels, missing evidence,
the controller-lifecycle distinction, assessor independence from the other
observer's callable, expectation separation, HTML escaping and actual links.
Live matrix execution and repeat stability remain the evaluator's responsibility.

## Validation

Run commands from the repository root with a capable Python/TLS interpreter (`python3` may be your command). Live controls need the [discovered or explicitly selected tools](REFERENCE.md#fixtures). Set `PQC_CURL` and `PQC_OPENSSL` before starting Python when needed. Direct unittest discovery can skip unavailable live controls; the strict suite gate below rejects failures, errors, skips and an empty suite. A skipped test does not establish that its TLS control executed.

```powershell
python scripts/check_suite.py
python -m unittest pqc_model.test_controller_v1 pqc_model.test_recovery_v1 -v
python -m pqc_model.fixtures_v1
python -m pqc_model.evaluate_v1 --bound 1 --output artifacts/demo
python scripts/check_suite.py --campaign artifacts/demo/summary.json
```

| Tests | What they check |
|---|---|
| [test_contract_v1.py](../pqc_model/test_contract_v1.py) | Exact policy/evidence schemas, immutable bindings, mutation refusal, golden labels and separation of expected labels |
| [test_hrr_evidence.py](../pqc_model/test_hrr_evidence.py) | Conflicting HRR/final groups rejected by both observers and execution comparison; cookie-only/matching HRR and failed-handshake controls |
| [test_m1_provenance.py](../pqc_model/test_m1_provenance.py) | File/record binding, exact source-byte hashes, JSON type distinctions and malformed-source rejection for legacy imports |
| [test_recovery_policy_block.py](../pqc_model/test_recovery_policy_block.py) | Approved but policy-disallowed backup retains one plan and no-send policy-block verdict |
| [test_plaintext_framing.py](../pqc_model/test_plaintext_framing.py) | Both handlers reject inconsistent Content-Length while preserving receipt accounting |
| [test_raw_capture_v1.py](../pqc_model/test_raw_capture_v1.py) | Full raw relay fields/reset outcomes are saved, manifested and retained across attempts |
| [test_plaintext_v1.py](../pqc_model/test_plaintext_v1.py) | Live partial headers/body, malformed input, incomplete timeout capture, handshake zero lifecycle, group guard and mapping reuse |
| [test_fault_v1.py](../pqc_model/test_fault_v1.py) | Fragment buffering, HRR distinction, size bounds, live reset/drop placement and transparent forwarding |
| [test_controller_v1.py](../pqc_model/test_controller_v1.py) | Live retry stop gates, seeded unsafe control and approved/rejected backup flow |
| [test_recovery_v1.py](../pqc_model/test_recovery_v1.py) | Nonce binding, expiry, replay, input/CA mutations, clock rollback, racing consumption and bounded CLI input |
| [test_generator_v1.py](../pqc_model/test_generator_v1.py) | Enumeration, pruning, model transitions and frozen prediction inputs |
| [test_comparison_v1.py](../pqc_model/test_comparison_v1.py) | Observer inputs/labels, shared evidence hashes, expected-label separation and report escaping |
| [test_milestone1.py](../pqc_model/test_milestone1.py), [test_failure_evidence.py](../pqc_model/test_failure_evidence.py) | Legacy positive/negative TLS controls and preservation of diagnostics through failures |

The [campaign runner](../pqc_model/evaluate_v1.py) freezes model predictions before TLS execution and saves manifest, results, progress, summary and reports. Compare observed labels and execution/fault coverage separately: scheduled faults may never execute after an earlier stop, and an untriggered fault is not covered. The current evaluator CLI fails on execution failures, model mismatches or observer disagreements. Expected seeded VIOLATION labels are valid controls. The separate campaign gate additionally requires completed status and a positive row count. Both summary-based checks trust producer fields; inspect per-row evidence for the actual receipt and fault witnesses.

Retained [Phase 0 baseline evidence](BASELINE.md) and [Phase 1 native status](PHASE1_STATUS.md) identify their recorded sources and environments. They are not fresh measurements of later source edits. The default suite gate discovers `pqc_model`; `--legacy` and `--analysis` run the separate archived and posthoc suites. Unit tests, recorded runs and implementation presence are distinct evidence.

The finite bounds are local synthetic coverage, not exhaustive TLS verification. RSA certificate authentication, one curl/backend combination, serial loopback execution and one fixed request format limit generality. Model agreement is not independent experimental reproduction, proof of novelty or a guaranteed security result. This section describes the v1 fixture. For subsequent cross-stack measurements, container verification boundaries, and paper-readiness questions, consult the [results](RESULTS.md) and source-specific phase records.
