# Code audit, 2026-12-12

## Vulture triage completion

| Item | Verified result |
| --- | --- |
| Review | All 63 candidates independently triaged; zero unreviewed |
| Outcome | 59 live schema/framework/runtime/test uses and 4 retained compatibility interfaces; no safe production deletion |
| Integrity | Raw warnings remain unsuppressed; production behavior and golden hashes unchanged |
| Future checks | Source-bound triage checker rejects new, missing, stale or unreviewed findings |
| Record | [Complete Vulture triage](vulture-triage-2026-12-19/README.md) and [per-candidate ledger](vulture-triage-2026-12-19/CANDIDATES.md) |

## Current legacy cleanup checkpoint — 19 December 2026

| Item | Verified result |
| --- | --- |
| Legacy complexity | All functions in evidence_v1, report_v1, evidence_v2 and eligible_unlinked now have Radon <=15; no C901 suppressions needed |
| Verification | 405 pinned tests, 67 audit tests, 60 strict production modules; golden hashes unchanged |
| Coverage | All four legacy modules exceed 90% line coverage; independent reviews passed |
| Full record | [Legacy cleanup checkpoint](legacy-cleanup-2026-12-19/README.md) and drift-checking summary reproducer |
| Rejected trial | Broader controller split changed RecursionError text and was reverted; retained for audit; accepted alternative preserves original recursive frame |

## Current typing checkpoint — 18 December 2026

| Item | Verified result |
| --- | --- |
| Strict typing | All 60 inventoried production Python modules pass; 1,658 initial diagnostics reduced to zero |
| Tests / frozen evidence | 405 pinned tests, 60 offline audit tests and 45 focused coverage tests pass, zero skips; golden hashes identical |
| Full record | [Typing and audit checkpoint](hardening-2026-12-17/README.md), including retained complexity and platform limits |

| ID | File:range | Severity | Reproduction | Fix commit | Test / record | Verdict impact |
| --- | --- | --- | --- | --- | --- | --- |
| T01 proposal, not applied | scripts/audit_baseline.py:161 | Low, quality tooling | Resolving virtualenv Python loses installed tools | None, exact behavior retained | hardening-2026-12-17/proposals/baseline-cli.md; independently reproduced | None |

## Current working-model checkpoint — 16 December 2026

The historical triage below is retained. Expanded Ruff and eight-module strict
typing now pass; 405 pinned-container tests and 26 offline audit tests pass with
zero skips. Full golden hashes remain identical. See the
[current record](working-model-2026-12-16/README.md) for scope and module commits.

| ID / status | File:range | Severity | Reproduction | Fix commit | Test / record | Verdict impact |
| --- | --- | --- | --- | --- | --- | --- |
| D03 proposal, not applied | compare_v4.py:98-123,272-296 | Medium, malformed-input attribution | Reorder handshake/read while retaining old sequence values | None, exact behavior requested | audit-mac-2026-12-14/malformed_evidence_probe.py | Would change synthetic VIOLATION to INCONCLUSIVE; saved rows unchanged in prior probe |
| D04 proposal, not applied | compare_v4.py:148-157 | Medium, zero-receipt evidence | Zero reads with capture_started=False can still PASS | None, exact behavior requested | Same retained probe; no active changed-verdict expectation | Would change synthetic PASS to INCONCLUSIVE |
| R03 retained lifecycle risk | runtime_v3.py:209-217 | Low, local interruption | KeyboardInterrupt during relay.close prevents next close | None | working-model-2026-12-16/reviews/lifecycle-final.md | None measured; repair would change exception/cleanup behavior |
| R04 retained diagnostic risk | controller.py:137-148,300-304 | Low, local I/O | Diagnostic/close failure can mask initiating exception | None | Controller differential and lifecycle review | None demonstrated |
| Q01 structure completed | compare/execution/evaluator/runtime/controller/client/proxy/server | Maintainability | Targeted helper decomposition after characterization | See module-commits.json | Exact-output differentials and unchanged golden gate | None |
| Q02 audit controls completed | scripts/check_audit.py | Verification integrity | Skip/empty/expected-failure, timeout, drift, reuse and interrupted-report controls | See current commit index | tests/test_check_audit.py | None; tooling only |

## Retained original triage

Static-tool findings are candidates, not confirmed vulnerabilities. Baseline details and exact tool output are in `audit-2026-12-12/tooling-before/`. No production fix is applied by this triage. Ruff standard lint and formatting pass; strict mypy covers only three configured modules. Extended Ruff reported 137 findings and Vulture reported 25 candidates before cleanup of two warnings in the new audit runner.

| ID / status | File:range | Severity | Reproduction / evidence | Fix commit | Test name | Verdict impact |
| --- | --- | --- | --- | --- | --- | --- |
| D01 fixed 2026-12-14 | `analysis/phase4/verify_completed.py:21-25` | Medium: verification integrity | Original optimized-mode probe reproduced false acceptance; execution now rejects `-O`/`-OO` before input access. Normal reports and saved results remain untouched. | `b0e1a1d` | `test_optimized_execution_rejected_before_any_acquisition_path_access` | none to classifier; unsafe optimized CLI mode now rejected |
| D02 fixed 2026-12-14 | `pqc_model/mutation_v4.py:111-117` | Low: unnecessary private-key copying and temporary-disk usage | Synthetic fixture proved generated `runs/` and its disposable key were copied into mutation workspaces. Excluding that directory preserves source/test inputs and classifier outcomes. | `4452c5c` | `test_mutation_copies_source_without_generated_runs_or_test_keys` | none |
| R01 documented risk | `analysis/phase4/verify_completed.py:74` | Low: evidence preservation | Successful invocation overwrites the original integrity report. Do not use for a read-only audit; fresh-output golden tooling is preferred. | None | Source inspection | none |
| R02 documented risk | `pqc_model/compare_v4.py:14-179`; `evidence_v3.py:70-401`; `execution_v3.py:9-202`; `controller.py:67-269` | Maintainability | Complexity exceeds 15; metrics differ between Radon and Ruff. Extract helpers only after characterization and full golden equality. No defect follows from complexity alone. | None | Characterization/golden gate required | none currently |
| T01 broad catch justified | `pqc_model/controller.py:246-262`; `runtime_v3.py:243-253` | Not a defect demonstrated | Controller retains diagnostics and re-raises; runtime setup failure persists a failure and re-raises. Cleanup catch marks `cleanup=False`; it loses exception detail but does not declare success. A narrow comment may document arbitrary-resource exception containment. | None | Existing cleanup tests; no new defect reproduction | none demonstrated |
| T02 broad catch justified | `pqc_model/repeat_v4.py:209-229,387-389`; `evaluate_v3.py:457-458` | Not a defect demonstrated | Failed tasks retain error/unknown status; postprocessing failure removes ablations and retains error. Narrowing catch types could make a failed experiment disappear; do not alter without failure-path tests. | None | Existing repeat/evaluator tests | none demonstrated |
| T03 broad catch justified | `pqc_model/fixtures_v1.py:491-494,615-624,683-688`; `tls_server.py:313-315`; `wire.py:153-154` | Not a defect demonstrated | Resource cleanup marks capture/cleanup incomplete; unexpected server errors re-raise; callback errors are retained in observation errors. No swallowed failure-to-PASS reproduced. | None | Existing cleanup/capture tests | none demonstrated |
| T04 static false-positive candidates | `compare_v4.py:185-196`; `analysis/phase4/analyze_completed.py:40-46`; `evidence_v1.py:420-424`; `deployment/generate_sandbox.py:25-27` | None established | Compared lists have equal-length checks/construction; `_ordered` intentionally pairs adjacent elements of unequal lengths. XML input is a fixed local repository template, not a caller-selected document. Do not replace with `strict=True` or add a dependency solely to silence these findings. | None | Source inspection | none demonstrated |
| T05 deferred static triage | Extended Ruff/Vulture logs | Unassessed | Secret warnings include synthetic fault `token` strings; TLS attributes and HTTP callbacks can be reached by libraries despite Vulture warnings. Late-bound test closures require call-timing inspection. No blanket ignores, deletions, or deduplication applied. | None | Further targeted reproduction required | unknown until reproduced |

Correctness, structure, readability, and overall quality remain unscored. Passing tooling or selected tests does not establish absence of defects. Frozen reports, schemas, thresholds, predictions and original verdict outputs remain untouched.
