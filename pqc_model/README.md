# Hybrid Post-Quantum TLS Retry Security Testbed

> Current engineering layout and test counts: [Phase 5 status](../docs/PHASE5_STATUS.md).
> Older milestone verification numbers below describe their original snapshots.

Phase 2: [status and verification](../docs/PHASE2_STATUS.md) and
[v2 model guide](../docs/model/README_V2.md).

Current verification and limits: [portable runner status](../docs/PHASE1_STATUS.md).
Isolated deployment acceptance is pending a supported runner; this fixture is
not a public production service.

The local working model implements operation/policy binding, a constrained TLS
client, pre-parser server plaintext capture, event-gated reset/drop faults,
receipt-gated retries, approved backup recovery, bounded scenario generation,
two evidence assessments sharing schema/helpers and JSON/HTML reports. All payloads are
synthetic. Seeded unsafe classical delivery is a labelled positive control.

## Run from the repository root

Use a TLS-capable Python, OpenSSL and an OpenSSL-backed curl. Tools are discovered
from PATH; `PQC_CURL` and `PQC_OPENSSL` select explicit executables. The Windows
launcher accepts `-Python` or `PQC_PYTHON`, then searches PATH. No pip dependencies
are needed. System curl may use an unsuitable TLS backend; runtime checks reject it.

The typed adapter requires curl 8.13.0 or newer and non-NUL synthetic bodies.
Request bytes are owned in the stdin configuration; `request.json` is an audit
copy rather than the sending source.

Tests cover HRR consistency, recovery block journals, HTTP framing and raw relay
diagnostic retention.

The M1 provenance tests check agreement between imported file contents and embedded JSON,
while preserving the original byte hash and body-only coverage.

```powershell
# Complete tests
& './pqc_model/run.ps1' -Mode Test
# Small real campaign, writes a fresh report directory
& './pqc_model/run.ps1' -Mode Evaluate -Bound 1 -Repeats 1
# Larger campaign: 30 scripts x 2 arms x 3 repetitions
& './pqc_model/run.ps1' -Mode Evaluate -Bound 2 -Repeats 3
# Interactive approval of one authorized local backup after verified zero receipt
& './pqc_model/run.ps1' -Mode Recovery
# Original Milestone 1 demonstration
& './pqc_model/run.ps1' -Mode M1
```

The strict model test command is `python -B scripts/check_suite.py`; any skipped
test fails this gate. Legacy tests run separately with
`python -B -m unittest discover -s archive/topic-selection -v`.
Other direct entry points are
`-m pqc_model.evaluate_v1`, `-m pqc_model.controller --recovery`, and
`-m pqc_model.demo`, invoked with the recorded Python executable.
`evaluate_v1 --help` documents bound, arms, repeats, compatibility and output.
Each campaign freezes predictions before network execution. HTML links point
to retained local evidence; open the printed report.html path in a browser.
An existing output directory is rejected to preserve earlier results.

## Parts and READMEs

| Part | Guide | Main modules |
|---|---|---|
| Operation/payload identity | [Inputs](../docs/inputs/README.md) | operation.py |
| Security configuration and route authorization | [Policy](../docs/policy/README.md) | policy.py |
| Actual sending connection and local TLS server | [Transport](../docs/transport/README.md) | client.py, tls_server.py |
| Source capture and local resource ownership | [Fixtures](../docs/fixtures/README.md) | fixtures_v1.py |
| Fault placement and occurrence evidence | [Faults](../docs/faults/README.md) | fault_proxy.py |
| Bounded retries and resend gates | [Controller](../docs/controller/README.md) | controller.py |
| Specific backup consent and expiry | [Recovery](../contrib/recovery/README.md) | contrib/recovery/consent.py; recovery.py compatibility shim |
| Evidence schemas and verdict rules | [Evidence](../docs/evidence/README.md) | evidence_v1.py |
| Finite sequence generation and predictions | [Model](../docs/model/README.md) | model_v1.py, generator_v1.py |
| Execution comparison and readable reports | [Reporting](../docs/reporting/README.md) | evaluate_v1.py, report_v1.py |
| Checks, controls and limitations | [Validation](../docs/validation/README.md) | test_*.py |

P1/P2/P3/P4 local source modules are implemented; historical
checkpoint documents retain their original narrower statuses.

## Security and evidence rules

- Original policy is frozen before attempts; compatibility cannot appear after
  a strict failure. Curl enforces group/certificate/hostname constraints on the
  sending connection. The wire observer audits afterwards; it is not a release gate.
- Any possible or unknown plaintext receipt stops resending. A complete closed
  capture at the SSL application-read boundary is required to establish zero.
  This is not a claim about every ciphertext byte or client buffer.
- Backup selection comes from the operation-bound local registry. Consent binds
  operation, payload, destination, policy and registry; it expires after 60 seconds,
  is consumed once, and is checked again at process release. It never overrides TLS checks.
- Safety PASS/VIOLATION/INCONCLUSIVE is separate from request completion. Missing
  evidence never becomes PASS. Expected labels are excluded from classifier input.
- Both observers receive byte-identical frozen evidence values. Equal results
  are valid; per-connection checking is not deliberately weakened.

## Artifacts and reproducibility

Unique ignored `runs/` directories hold public test certificates, disposable
private keys, curl config and logs, effective-config.json, evidence, verdicts,
prediction manifest, per-ordinal comparisons, results and report files as each
producing stage completes. Early failures may have only diagnostics. Available
sources are retained independently; unavailable evidence remains explicit.
Do not reuse test keys or install test trust in the OS store.

The evidence manifest hashes stable raw artifacts, excluding itself and mutable
normalized/report outputs. Effective configuration digests can be reconstructed
from the saved input. Source/binary versions and hashes identify recorded files;
they do not pin all dynamically loaded libraries. Different runs use fresh test
certificates and ephemeral ports, while paired arms use identical request bytes,
policy, scripts and endpoint behavior. They are not the same physical TLS session.

## Validation status

Phase 0 reran 127 tests with zero skips on 2026-12-01; see [baseline](../docs/BASELINE.md) and committed output.
It includes real hybrid/compatibility connections, reset/drop retry sequences,
three-attempt execution, approved/rejected backup controls, partial plaintext,
malformed evidence, approval expiry/replay and artifact-hash regressions.
Current results and independent scoped reviews are linked from
[portable runner status](../docs/PHASE1_STATUS.md).
This is not proof of zero defects or universal safety.

## Scope limits

One local OpenSSL-backed curl integration, serial operations, fresh TLS1.3,
no resumption/0-RTT/pooling/redirects/terminating proxies, maximum 3 core attempts
or 2 recovery attempts. RSA server authentication is conventional, while key
establishment is hybrid. This is not complete post-quantum authentication.
Docker/Compose and CI execution results are recorded in the
[phase status](../docs/PHASE1_STATUS.md), with source and environment limits.
Independent TLS-stack evaluation, live prior-art replication, full-paper
evaluation and novelty/acceptance claims remain deferred. No deployed-client
vulnerability is claimed.

## Phase 4 observer and repeat analysis

The optional `capture_v4`, `observer_v4`, `compare_v4`, `statistics_v4`,
`mutation_v4`, `fixture_pin_v4`, `awake_v4`, `prior_art_v4` and `repeat_v4` modules
add bounded relay streams, independent Scapy decoding, finite comparisons,
descriptive intervals, source mutations and a tagged resumable repeat driver.
Read the [actual Phase 4 results](../docs/PHASE4_RESULTS.md),
[diagnostics](../docs/PHASE4_DIAGNOSTICS.md) and separately labelled
[posthoc analysis](../analysis/phase4/README.md) before interpreting their output.
The full local campaign has 1,980 recorded attempts, including invalid scenarios
and inconclusives. It does not establish globally minimal evidence, universal
client safety or production readiness. Raw evidence and local preregistration tags are excluded from source publication.
