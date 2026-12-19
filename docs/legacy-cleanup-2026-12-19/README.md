# Legacy complexity cleanup checkpoint

| Module | Maximum Radon before → after | Tests / frozen behavior | Golden hashes |
| --- | --- | --- | --- |
| pqc_model/evidence_v1.py | 107 → 14 | Frozen full-output/error comparisons; 97.36% line coverage | Identical |
| pqc_model/report_v1.py | 116 → 13 | Frozen full-output/error comparisons; 96.72% line coverage | Identical |
| pqc_model/evidence_v2.py | 86 → 14 | Frozen full-output/error comparisons; 96.84% line coverage | Identical |
| analysis/phase4/eligible_unlinked.py | 109 → 14 | Frozen full-output/error comparisons; 99.30% line coverage | Identical |

| Final verification | Result |
| --- | --- |
| Pinned Linux ARM64 suite | 364 core + 22 legacy + 19 analysis = 405 passed; zero skips |
| Audit / properties | 67 passed; zero skips |
| Existing classifier gate | 45 focused tests; evidence_v3 and compare_v4 each exceed unchanged 90% threshold |
| Supplemental legacy gate | 53 overlapping tests; all four measured modules exceed 90% |
| Mutation controls | Existing three v3/comparator controls killed before and after; no legacy mutation kill-rate claim |
| Golden reassessment | Original 66 Phase 3 and 1,980 Phase 4 verdicts, extraction, ablations, posthoc and artifact hashes preserved |
| Typing / lint | All 60 production modules pass strict mypy; standard/expanded Ruff and format pass |
| Complexity | Every function in these four modules has Radon <=15; Ruff C901 passes with ignores disabled |
| Result tables | scripts.reproduce_results --check passes; report unchanged |
| Research paper / remote | Paper held; changes committed locally, no push |

| Review / characterization | Evidence |
| --- | --- |
| Saved cleanup | Trusted local fixed-oracle exec has narrow S102 justification; consent extraction independently reviewed |
| Frozen baselines | Full modules match 6e0ad8c8 byte for byte; frozen-hashes.json also pins original tests/golden/invariants.json |
| Malformed inputs | Nested scalar/container replacements include bool/int, None, empty values, huge integers, NaN/inf, Unicode and CRLF; outputs and exception class/message compared |
| Controller recursion | Original recursive call and _ordered call remain inline; 12 committed limit/caller-depth probes plus 5,096 independent near-limit comparisons |
| Backup consent | Explicit successful-consent and cross-attempt duplicate-nonce fixtures; 652 independent valid-backup near-limit comparisons |
| Posthoc eligibility | 3,000 independent multiple-field mutations plus original tests |
| Initial rejected split | controller-split-held.patch/log preserve the exception-message mismatch; safe nonrecursive alternative used instead |
| Coverage exclusions | Fixed historical oracle code only; every active line in all four measured production files remains in denominator |

| Code-quality scorecard | Assessment |
| --- | --- |
| Correctness | Characterized full outputs, exception messages and golden decisions preserved in exercised domains; no formal universal equivalence claim |
| Tests | Pinned runtime, bounded properties, per-classifier coverage and independent reviews pass; suite counts overlap |
| Structure | Long classifiers separated into named validation, lifecycle, receipt, consent and aggregation rules |
| Readability | Evaluation and reason order retained; intentional witness forks stay separate; no new third-party dependencies |
| Typing / lint | Strict production inventory remains 60/60; dynamic JSON Any and existing optional-library/platform boundaries retained |

| Remaining project limits | Status |
| --- | --- |
| T01 baseline CLI virtualenv resolution | Existing behavior-changing fix remains a proposal under exact-behavior instruction; tooling collected through its existing API preserving venv path |
| D03 / D04, R03 / R04 | Earlier verdict/lifecycle-changing proposals remain outside active code |
| Windows runtime / Java issue | Not resolved by Linux validation; native Windows remains a separate task |
| Vulture | Exit3, 63 candidates; includes schema/export false positives; no blanket dead-code deletion |
| Broader cryptographic assurance | Finite testbed checks and synthetic controls do not establish universal TLS security or independent experimental replication |

| Reproduce / inspect | Command or path |
| --- | --- |
| Reproduce summary, reject drift | `.venv-quality/bin/python docs/legacy-cleanup-2026-12-19/summarize.py` |
| Final accepted audit | final-audit-complete/report.json |
| Final quality-tool logs | final-tooling-complete/report.json |
| Supplemental legacy coverage | legacy-complete-coverage.json; legacy-complete-coverage-gate.json |
| Pinned suite / supplemental tests | verification/ |
| Source metrics / local commits | complexity.json; module-commits.txt |
| Historical earlier passes | Earlier per-module logs and reviews retained alongside final records |
