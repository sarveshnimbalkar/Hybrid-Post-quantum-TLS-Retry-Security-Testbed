# Phase 0 baseline

Historical pre-portability snapshot, preserved for provenance. Inventory, gaps and pending work below describe the original review/run state, not current HEAD. The recorded Windows execution names f8d9fa8 and the failing Linux baseline names d72f746; this review did not freeze a separate complete source-read commit. See [current native runner status and pending container/CI gates](PHASE1_STATUS.md) and [documentation recheck](PHASE0_DOCS_RECHECK.md).

Published source baseline: f8d9fa8. Synthetic loopback only.

## Verified execution

127 tests passed, zero skips, exit 0, 45.028 seconds on Windows/MSYS. [Actual output](baseline/test-output.txt) and [per-module counts/environment](baseline/verification.json). The README 97-method statement was stale.

| Module | Tests |
| --- | --- |
| test_audit_runtime | 7 |
| test_audit_semantics | 6 |
| test_comparison_v1 | 6 |
| test_contract_v1 | 24 |
| test_controller_v1 | 9 |
| test_evaluate_v1 | 5 |
| test_failure_evidence | 9 |
| test_fault_v1 | 6 |
| test_generator_v1 | 4 |
| test_hrr_evidence | 4 |
| test_m1_provenance | 4 |
| test_milestone1 | 9 |
| test_plaintext_framing | 3 |
| test_plaintext_v1 | 7 |
| test_raw_capture_v1 | 2 |
| test_recovery_policy_block | 1 |
| test_recovery_v1 | 11 |
| test_security_gates | 10 |

## What cannot be claimed

The original Windows run passed. A subsequent actual KALI VM run of baseline d72f746 ran 127 tests in 7.660 seconds: 45 failing assertions/subtests, six errors, and 28 skips. [Linux log](baseline/linux/pqc-linux-baseline.log) and [versions/binary hashes](baseline/linux/pqc-linux-environment.json) preserve this failing run. The six errors and classifier failures stem from native-host validation rejecting archived Windows CA paths; live checks skip because their Windows executable constants do not exist on Linux. No tests were removed or weakened. Docker is absent in the guest. Complete line-by-line read coverage remains explicitly limited in BASELINE_REVIEW.md.

## Research and engineering gaps

Only one OpenSSL-backed curl stack; seeded unsafe behavior is a positive control. Observers share schema/helpers and witness logic. Missing independent clients/analyzers, HTTP503 and capability-change experiments, Linux CI and N=30 repeated study. Six-token model, bounds1-3; raw/kept/pruned counts 6/6/0,42/30/12,258/126/132. Missing source-only references and personal paths remain.

## Subjective planning scorecard

Engineering 6/10; rigor 4/10; reproducibility 2/10; research value 3/10. These estimates reflect the functioning local tests versus the portability, independent-measurement and documentation gaps, not an independent rating. Paper, innovation and impact remain conditional/unrated until experimental and human full-text gates close.

## Next

Phase1 requires portable discovery, pinned Linux image, fail-on-skip CI and a committed sample run. Phase0 Windows and Linux baseline executions are recorded. Complete-read coverage remains limited. The user subsequently authorized VM access and portability repairs; those belong to a separate Phase1 change, not the baseline run.
