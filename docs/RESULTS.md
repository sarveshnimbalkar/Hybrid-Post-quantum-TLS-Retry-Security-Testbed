# Results and open questions

[Documentation](README.md) / Results

The project asks whether retrying a request preserves its original TLS
key-exchange policy, and what evidence supports that judgment.

## Recorded measurements

These counts are generated offline with `python -m scripts.reproduce_results --write`.
Use `--check` to verify the document without changing it. Input hashes are pinned
in [results-inputs.json](results-inputs.json).

| Study | Population | PASS | VIOLATION | INCONCLUSIVE | Invalid scenarios | Prediction mismatches |
| --- | --- | --- | --- | --- | --- | --- |
| [Client comparison](PHASE3_RESULTS.md) | 6 cases × 11 configurations × 1 repeat: 66 rows | 56 | 10 | 0 | 0 | 1 |
| [Repeated experiment](PHASE4_RESULTS.md) | 6 cases × 11 configurations × 30 repeats: 1,980 rows | 1,579 | 281 | 120 | 11 | 169 |
| [Linux ARM64 repeat](linux-repeat-2026-12-17/README.md) | 6 cases × 11 configurations × 30 repeats: 1,980 rows | 1,680 | 300 | 0 | 0 | 30 |

All 281 reference violations in the repeat study came from deliberately
narrowing Go/Java wrappers. The measurements do not establish unsafe defaults
in curl, Go, or Java.

The repeat study retained 169 rows that disagreed with at least one original
prediction; 158 remain in the scenario-valid subset. A completed experiment
does not mean every prediction matched or every fault ran correctly.
[Diagnostics](PHASE4_DIAGNOSTICS.md) explain the recorded categories.

## What these results support

- The fixture can expose selected intentionally induced policy violations.
- Receipt, negotiated groups, capture completeness, and connection correlation
  affect what the finite assessors can conclude.
- Safety and completion differ: a policy-preserving request can fail.
- Retry behavior and timing can differ from predictions.

These observations apply to the tested configurations and controlled local
conditions. No observed violation in a configuration is not a universal safety
guarantee.

## What remains unresolved

| Question | Status |
| --- | --- |
| Are all operations undecidable without request-to-connection linkage? | No universal necessity claim is supported; many recorded operations are decidable without it |
| What is the globally minimal evidence needed? | Not established by these field-removal experiments |
| How often do guards unnecessarily block approved fallback? | Not measured |
| What is the causal performance cost of the guard? | Not isolated by recorded invocation timings |
| Does the complete repeat study run in Linux/container environments? | Full N=30-per-cell matrix completed on Linux ARM64; outcomes differ from Windows. The linked comparison is descriptive, not a pure OS causal result. |
| Has this reproduced an inaccessible IEEE verifier's experiments? | No |
| Are these classifiers accurate against independent ground truth? | Not established by shared records or parser agreement |

## Engineering checks and provenance

The separate [approved-fallback validation](compatibility-2026-12-17/README.md)
tests operations that explicitly permit either hybrid or classical exchange.
Its compatibility decisions and paired wrapper timings use a separately declared
policy and population.

The [Phase 5 status](PHASE5_STATUS.md) records source-specific test, lint,
formatting, and typing checks. Those are engineering evidence, not additional
live client measurements.

The [bug audit](PHASE4_BUG_AUDIT.md) records repairs and offline reassessment.
Offline reassessment does not constitute a fresh acquisition with repaired code.
Full raw repeat evidence and local preregistration tags were not published.

For reuse, retain the source version, toolchain, manifest, complete evidence
directory, and failed or inconclusive rows.
Read [method limits](PHASE4_METHOD_LIMITS.md) and the
[project limitations](../limitations.md) before comparing systems.
