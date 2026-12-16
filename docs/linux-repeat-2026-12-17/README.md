# Linux ARM64 repeat validation — 17 December 2026

Full declared matrix: six cases, eleven configurations, thirty attempts per
cell, concurrency three; 1,980 tasks completed. The fresh manifest was committed
and bound to unsigned LOCAL tag `linux-arm64-repeat-2026-12-17` before execution.
No tag or commit was pushed. Original prediction objects match the retained
Windows manifest exactly. Only fresh execution-condition text was made Linux
specific; the maintained driver, verdict logic and evidence schemas were unchanged.

| Recorded quantity | Windows retained study | Fresh Linux study |
| --- | ---: | ---: |
| Attempted tasks | 1,980 | 1,980 |
| PASS | 1,579 | 1,680 |
| VIOLATION | 281 | 300 |
| INCONCLUSIVE | 120 | 0 |
| Invalid fault scenarios | 11 | 0 |
| Prediction-mismatch rows | 169 | 30 |
| Scenario-valid mismatch rows | 158 | 30 |
| Java inconclusive rows | 112 | 0 |
| java-default completed / 180 | 17 | 30 |

Linux retained zero execution errors, unknown executions or postprocessing
errors. All 300 violations were seeded controls: go-narrow 150, java-narrow 150.
This is not discovery of vulnerabilities in library defaults. All thirty
mismatches were drop/curl-retry: failed/zero/0 copies/1 TCP accept predicted,
completed/complete/1 copy/2 accepts observed. Predictions remain unchanged.

All 66 cells had a constant recorded joint tuple over thirty repeats. Observed
flake count was 0/30 per cell; the existing descriptive Wilson interval is
[0, 0.1135133932]. This does not prove a zero underlying flake rate or independent
trials. Windows scenario-valid results remain 1,579 PASS, 281 VIOLATION and 109
INCONCLUSIVE out of 1,969; Linux's scenario-valid population is all 1,980.

OS, processor, virtualization, timing and other environment differences are
confounded. The Linux findings do not identify the cause of Windows Java socket
errors or invalid triggers, and do not establish a pure OS effect. Java-default
still intentionally fails several fault/capability cases; 30 completed is not
180 completed. Compatibility false-block and causal guard-cost measurements are
still open. This is technical validation; paper work remains on hold.

| Verification | Actual result |
| --- | --- |
| Acquisition driver | Complete population; source/runtime/dependency/fixture post-checks passed |
| Offline Linux reassessment | 1,980 verdict/extraction/ablation/mismatch objects reproduced; 26,580 artifact hashes verified |
| Original golden gate | Existing 66 + 1,980 rows and 27,466 hashes still reproduce; expected values unchanged |
| New preparation tests | Four tests passed after recorded RED import failure |
| Comparison tests | Six synthetic controls passed, including duplicate/unknown/prediction/preregistration rejection |
| Offline audit | Final-gates passed, including both coverage gates and three killed mutation controls |
| Independent result review | No aggregate, input/output hash or descriptive-interval inconsistencies found |
| Git acquisition bytes | 34,597 tracked data inputs match original bytes; zero normalization mismatches |

Raw Linux acquisition commit: `67e3d94`; original Windows aggregate inputs were
added unchanged in `a9ba5385`. All acquisition files needed for offline comparison
are local commits; 3,972 disposable private-key files were excluded and remain
only in local working storage. No source report was relabeled or overwritten.
The preregistration tag deliberately predates acquisition commits.

Reproduce the aggregate comparison into a fresh directory:

```sh
.venv-quality/bin/python docs/linux-repeat-2026-12-17/compare_completed.py \
  --output artifacts/platform-comparison-new
```

The script reads results/summary/manifests, validates 1,980 unique tasks and 30
per cell, checks original Windows results against the frozen SHA, requires
unchanged predictions and the new preregistration binding, then emits JSON,
66-cell CSV and output hashes. The checked export is under `comparison/`.
Full Linux artifact reassessment is recorded in `linux-reassessment.json`.

An initial freeze attempt correctly failed on the read-only docs mount; the
successful retry granted only that preparation directory temporary write access.
The actual campaign retained read-only source/root and network isolation.
Baseline CLI resolved the venv interpreter symlink and missed installed tools;
the unchanged collector API was run with the venv executable preserved instead.
That existing tooling behavior is reported, not silently repaired.

The corrected supplemental trust probe in the prior-date review directory has
valid positive/negative controls. Its environment-directory and explicit-CAPATH
results describe that pinned fixture only, not universal adapter trust isolation.
