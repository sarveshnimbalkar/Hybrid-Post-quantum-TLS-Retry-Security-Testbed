# Hybrid Post-Quantum TLS Retry Security Testbed

Current acceptance: consolidated audit (not included in this source-only checkout).
See system architecture and workflow (not included in this source-only checkout),
firewall/isolation (not included in this source-only checkout), security assessment (not included in this source-only checkout)
and research readiness (not included in this source-only checkout).
Isolated deployment acceptance is pending a supported runner; this fixture is
not a public production service.

The local working model implements operation/policy binding, a constrained TLS
client, pre-parser server plaintext capture, event-gated reset/drop faults,
receipt-gated retries, approved backup recovery, bounded scenario generation,
independent evidence classification and JSON/HTML reports. All payloads are
synthetic. Seeded unsafe classical delivery is a labelled positive control.

## Run from the repository root

The recorded Windows toolchain is `C:/msys64/mingw64/bin/python.exe`,
`C:/msys64/usr/bin/curl.exe` (OpenSSL backend), and
`C:/msys64/mingw64/bin/openssl.exe`. No pip dependencies are needed.
The system Windows curl is not substituted. Local socket/MSYS initialization
must be permitted by the execution environment.

The typed adapter requires curl 8.13.0 or newer and non-NUL synthetic bodies.
Request bytes are owned in the stdin configuration; `request.json` is an audit
copy rather than the sending source. See the audit findings (not included in this source-only checkout)
for the defects found and the scope of the verification.

The subsequent repair record (not included in this source-only checkout)
covers HRR consistency, recovery block journals, HTTP framing and raw relay
diagnostic retention, with fresh test and campaign artifacts.

The M1 provenance correction (not included in this source-only checkout)
defines and tests agreement between imported file contents and embedded JSON,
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

Equivalent direct entry points are `-m unittest discover -s pqc_model -t . -v`,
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
| Specific backup consent and expiry | [Recovery](docs/recovery/README.md) | recovery.py |
| Evidence schemas and verdict rules | [Evidence](../docs/evidence/README.md) | evidence_v1.py |
| Finite sequence generation and predictions | [Model](../docs/model/README.md) | model_v1.py, generator_v1.py |
| Execution comparison and readable reports | [Reporting](../docs/reporting/README.md) | evaluate_v1.py, report_v1.py |
| Checks, controls and limitations | [Validation](../docs/validation/README.md) | test_*.py |

Implementation map (not included in this source-only checkout) describes actual interfaces and the
design contract (not included in this source-only checkout) records their
original requirements. P1/P2/P3/P4 local source modules are implemented; historical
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
The final repeated campaign and its exact coverage are recorded separately in
completion report (not included in this source-only checkout).

Installed EGM Stage9 and Security Best Practices reviews identified defects;
repairs and focused rereviews are recorded in the
review report (not included in this source-only checkout).
This is not proof of zero defects or universal safety.

## Scope limits

One local OpenSSL-backed curl integration, serial operations, fresh TLS1.3,
no resumption/0-RTT/pooling/redirects/terminating proxies, maximum 3 core attempts
or 2 recovery attempts. RSA server authentication is conventional, while key
establishment is hybrid. This is not complete post-quantum authentication.
Docker/Compose, independent TLS-stack evaluation, live prior-art replication,
full-paper evaluation and novelty/acceptance claims remain deferred. Docker
was not available on this installation. No deployed-client vulnerability is claimed.
