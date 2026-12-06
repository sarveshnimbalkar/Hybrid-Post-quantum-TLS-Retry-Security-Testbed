# Phase 3 measured results — 6 December 2026

Final local campaign: six selected cases × eleven named configurations, three TLS implementations.
The campaign is N=1 per row; earlier runs are retained separately, not pooled as N=30.

| Configuration | Stack | PASS | VIOLATION | INCONCLUSIVE | Prediction mismatches |
| --- | --- | --- | --- | --- | --- |
| curl-default-retries | curl | 6 | 0 | 0 | 0 |
| curl-retry | curl | 6 | 0 | 0 | 1 |
| curl-retry-all-errors | curl | 6 | 0 | 0 | 0 |
| go-default | go | 6 | 0 | 0 | 0 |
| go-retry | go | 6 | 0 | 0 | 0 |
| go-narrow | go | 1 | 5 | 0 | 0 |
| go-guarded | go | 6 | 0 | 0 | 0 |
| java-default | java | 6 | 0 | 0 | 0 |
| java-retry | java | 6 | 0 | 0 | 0 |
| java-narrow | java | 1 | 5 | 0 | 0 |
| java-guarded | java | 6 | 0 | 0 | 0 |

The ten violations are confined to deliberately narrowing Go/Java wrappers. They are
positive controls, not discovered unsafe library defaults. All other selected configurations
preserved the declared group policy under the measured conditions. Explicit group, TLS, trust
and loopback settings mean these results do not describe unconstrained stock TLS defaults.

## Prediction mismatch

`curl-retry` in the drop case timed out during the first TLS connection (curl code 28),
retried on a second connection and delivered over the hybrid group. The frozen hypothesis
predicted one failed connection. The original and final campaigns both observed this difference.
The safety verdict remains PASS, while availability and connection-count predictions were wrong.
See [raw final row](phase3-verification/campaign-final/023/evidence.json),
[client output](phase3-verification/campaign-final/023/client.raw.json) and
[complete matrix](phase3-verification/campaign-final/matrix.md).

## Acceptance and historical failures

Final summary: 66 rows; zero execution exceptions, zero scenario-validation failures,
zero inconclusive verdicts, **one prediction mismatch**. The strict gate returned rejected
(exit 1) because it requires zero mismatches. No predictions or thresholds were changed to
make it pass. This is an RQ4 finding, not a claim of a clean zero-mismatch release.

The interrupted 55-row repeat retained an inconclusive Java narrowing/drop row with a
server handshake timeout and Windows socket abort, followed by an atomic progress-write failure.
The final repeat completed, but that does not establish the earlier timeout cause or erase it.
The exact cause remains unknown; OS timing nondeterminism remains a limitation.

## Evidence

- [Final summary](phase3-verification/campaign-final/summary.json)
- [Original summary](phase3-verification/campaign-original/summary.json)
- [Interrupted traceback](phase3-verification/campaign-interrupted.log)
- [Offline verification](phase3-verification/offline-verification.json)
- [Audit and repairs](PHASE3_AUDIT.md)

Offline reassessment reproduced all 66 final verdicts and scenario checks; 886 referenced
artifact hashes and the frozen source/runtime fingerprint were verified. Public sample copies
exclude disposable private keys. Exact historical manifest path bindings refer to this local
workspace; another machine must regenerate its registry/probes/preregistration rather than
reuse those host-specific paths. Linux/container execution, independent observer comparison,
N=30 confidence intervals and generalization beyond these configurations remain unverified.
