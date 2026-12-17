# Results and open questions

[Documentation](README.md) / Results

The project asks whether retrying a request preserves its original TLS
key-exchange policy, and what evidence supports that judgment.

## Recorded measurements

| Study | Population | Main observation |
| --- | --- | --- |
| [Client comparison](PHASE3_RESULTS.md) | Six cases × eleven configurations: 66 rows | Ten violations in intentionally narrowing wrappers; one prediction mismatch retained |
| [Repeated experiment](PHASE4_RESULTS.md) | 30 repeats of the 66-cell matrix: 1,980 attempts | 1,579 PASS, 281 VIOLATION, 120 INCONCLUSIVE; 11 invalid fault scenarios retained |
| [Linux ARM64 repeat](linux-repeat-2026-12-17/README.md) | Fresh 30 repeats of the same 66 cells: 1,980 attempts | 1,680 PASS, 300 seeded-control VIOLATION, zero INCONCLUSIVE/invalid scenarios; 30 original-prediction mismatches retained |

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
