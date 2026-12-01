# Phase 0 documentation recheck

Reviewed checkout HEAD `1157a989db4fed94ec951691c2ba14e39cb079ab` on 2026-12-01. This is an independent bounded static review. No tests, live transfers, VM commands, containers or CI were executed by this reviewer. Initially only this report was written; the coordinator subsequently requested the documentation repairs recorded below.

## Finding 5: observer independence

Still accurate. `report_v1.py` imports `validate_bundle`, `GROUP_IDS`, `_ordered` and `_uuid` from `evidence_v1.py`. `compare_observers` hashes one detached snapshot and gives each assessor its own defensive copy. Expected labels enter only subsequent comparison. The connection assessor executes a static fork of connection witness rules and its own aggregation, but omits the operation assessor's controller lifecycle ordering, resend and consent checks for started connections. Shared schema, policy validation, constants, witness design and input collection prevent an implementation-diversity or independent transport reproduction claim. Agreement is useful consistency evidence within that boundary. No repair to this explicitly documented research limit is required for Phase 0; preserve it in later claims.

## Finding 6: seeded control

Still accurate. Controller and client deliberately validate policy-allowed groups in the seeded branch while the actual requested experimental groups are retained in the effective config and curl transport. Both controller and client reject seeded recovery. The guarded path retains the requested-group check. The seeded classical positive outcome is a programmed guard bypass/control, not a discovered curl vulnerability. The current controller, client, report and simple README already state this boundary. No implementation repair is substantiated by this check.

## Finding 8: retained evidence and documentation drift

Historical evidence must remain historical. `BASELINE.md` accurately links a recorded f8d9fa8 Windows 127-test run and a later d72f746 failing Linux run; these are not current-HEAD results. `verification.json` explicitly names f8d9fa8. Current retained portable log endings report 145 tests, OK, Windows 37.232s and Linux 35.524s; this reviewer inspected their endings, not every log line or independent reruns. The Linux demo log ending records 12 rows, six cases, one repeat, 11 PASS, one expected seeded VIOLATION, and zero mismatches, execution failures and observer disagreements, accepted by the summary gate. These are coordinator-produced retained records, not reviewer-produced measurements.

Concrete documentation drift found (repaired in this recheck):

- Mark BASELINE.md and BASELINE_REVIEW.md explicitly as preserved pre-portability snapshots and link PHASE1_STATUS.md for current state. The former's 'Missing ... Linux CI' and next-step tool-discovery/image/CI statements otherwise read as current omissions even though implementation files now exist. Preserve Docker/CI execution as pending; implementation presence does not close those runtime gates.
- BASELINE_REVIEW.md's 40-Python-file inventory, no-CI/Docker/manifest inventory and unreproduced-Linux remaining-work text apply to its original snapshot. Scope them to a named commit/date rather than silently changing historical observations.
- README_PUBLICATION.md broadly excludes audit reports/logs although tracked docs/baseline logs and review reports are now bundled. Distinguish these retained baseline records from excluded generated campaign artifacts/private material.
- README_SIMPLE.md still foregrounds omitted historical 127-test/60-execution records and MSYS-only expectations. Link current retained Phase 1 status, identify those older totals as historical, and distinguish native Windows/Linux verification from pending isolation/container verification. No evidence here independently verifies the historical 60-execution claim.

The evidence/report/controller guides accurately describe their scoped semantics. At the initial read, `evaluate_v1.main()` returned failure only for execution failures. The coordinator subsequently repaired it to fail also on model mismatches and observer disagreements; its updated CLI tail was inspected. `scripts/check_suite.py --campaign` is the stricter summary gate, and Makefile demo/campaign invoke it. Clarify finding 7 with this distinction if presenting it as current guidance. Summary acceptance trusts producer fields and does not recompute evidence.

## Remaining source-read requirement

This subtask closes complete reads of `pqc_model/evidence_v1.py` (421 lines), `report_v1.py` (264), `controller.py` (187), `client.py` (201), `evaluate_v1.py` (initial content; updated main tail reread later), `scripts/check_suite.py` and Makefile. An initially aggregate source response was truncated; controller and report sections were reread in bounded overlapping ranges to cover the missing material. Full docs read: BASELINE.md, BASELINE_REVIEW.md, PHASE1_STATUS.md, PHASE1_CODE_REVIEW.md, README.md, README_SIMPLE.md, README_PUBLICATION.md and docs/{evidence,reporting,controller}/README.md. Full baseline verification.json read; current suite/demo logs inspected only at their endings. `git ls-files` inventory inspected. No other production modules, tests, guides, fixture rows, deployment files or full logs received a complete read in this subtask. Combining this report with other reviewers requires their explicit file coverage; this report alone does not close the whole-baseline read requirement. Current-file reads do not retroactively establish complete coverage of an older commit.

## Accepted research limits

Synthetic loopback only; server application plaintext-read receipt boundary; one curl/OpenSSL stack; RSA authentication; bounded token model; shared observer assumptions; hand-authored fixtures distinct from live evidence. No independent clients/analyzers, HTTP503/capability-change study, N=30 study, container/CI execution, production readiness or novelty is established by this review. These are accepted/deferred research limits rather than discovered source defects. Native Linux success cannot establish container success. No source behavior defect was independently substantiated in this documentation/semantics scope.


## Documentation repairs and additional coverage

At the coordinator's request, historical labels/current-status links were added to BASELINE.md and BASELINE_REVIEW.md; publication scope now names bundled baseline logs/reviews; README_SIMPLE.md now cites retained current evidence and removes omitted-document navigation and the unbacked historical 60-execution claim. Module command examples now use `python` rather than fixed MSYS interpreter paths. Fixtures/validation describe tool environment overrides, strict suite/campaign gates and pending container execution. Missing implementation-contract references were labeled unavailable rather than presented as accessible specifications.

All remaining `docs/*/README.md` guides (faults, fixtures, inputs, model, policy, transport, validation) and `pqc_model/docs/recovery/README.md` were fully read. Together with initial reads, all ten module guides and the recovery guide received complete content inspection. Documentation changes were inspected via text/diff checks; no test run was warranted for prose. Source and test body exclusions from the initial coverage statement remain. The evaluator changed concurrently under coordinator ownership; its new main exit logic was reread, without claiming a new complete read of its changed body. No source files were edited by this reviewer.
