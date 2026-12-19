# Vulture triage completed

| Result | Verified state |
| --- | --- |
| Findings reviewed | 63/63; zero unreviewed |
| Safe production deletions | 0 under the behavior/schema/API freeze |
| Retained findings | 59 live schema/reflection/runtime/test uses; 4 interface compatibility cases |
| Raw Vulture output | All 63 warnings and exit status 3 retained, byte-identical before/after |
| Production / tests / config | No changes from ca33f1dd |
| Fresh verification | 67 audit/property tests, 45 focused coverage tests and original golden gate pass; 60 production modules pass strict typing |
| Pinned runtime suite | Prior 405-test passing checkpoint retained; not rerun because runtime/test sources are unchanged |
| Paper / remote | Paper remains on hold; no push |

| Candidate category | Count | Disposition |
| --- | ---: | --- |
| schema-field | 34 | Retain typed record contracts, including inherited/output-only fields |
| documented-api | 1 | No internal Python caller found; retain documented exported utility |
| retained-state-alias | 1 | No internal read found; retain observable initialized attribute |
| reflected-dataclass-field | 1 | Retain validation, constructor and serialization contract |
| tls-setting | 12 | Retain SSLContext setter effects |
| test-discovery-hook | 5 | Retain dynamically discovered tests |
| framework-hook | 7 | Retain HTTP/socketserver behavior |
| required-signature-parameter | 2 | Body-unused; retain callback and keyword/introspection signature |

| Triage checker | Contract |
| --- | --- |
| Run | `.venv-quality/bin/python docs/vulture-triage-2026-12-19/check.py --self-test` |
| Passing means | Current raw findings exactly match independently reviewed, source-bound entries; it does not mean Vulture emitted zero warnings |
| Detects | New or missing findings, reused names at new locations, changed source/config/tool version, pending/unbound entries, missing review files and malformed tool output |
| Does not change | No global ignored names, confidence threshold increase, whitelist, production edit, signature rename or existing tool-gate behavior |
| Controls | Positive control plus seven negative controls; unbound-source regression failed before the checker fix and passes after |
| Boundaries | Ledger and review content are trusted human-reviewed records; this is not an authenticity/security boundary |

| Code-quality scorecard | Assessment |
| --- | --- |
| Correctness | Runtime, verdicts, schemas, predictions and golden hashes unchanged |
| Tests | Existing tests retained; no skipped/weakened tests; checker controls independently reviewed |
| Structure | Every candidate has a specific disposition, source location and linked review |
| Readability | Raw findings remain visible alongside a complete candidate ledger |
| Typing/lint | Existing 60-module strict scope passes; new docs-only checker separately passes strict mypy and Ruff/format |

| Records | Location |
| --- | --- |
| Every finding and source pin | triage.json; CANDIDATES.md |
| Independent source reviews | review-schema.md; review-runtime.md |
| Before/after raw findings | vulture-before.log; vulture-after.log |
| Acceptance results | result.json; check-result.json; final-audit/report.json |
| Outstanding project work | Previously held behavior-changing fixes and native Windows diagnosis remain separate; these 63 candidates no longer need initial triage |
