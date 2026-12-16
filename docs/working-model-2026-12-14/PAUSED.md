# Paused working-model checkpoint

User requested pause and save on 14 December 2026. Stop implementation until
the user resumes. Paper writing remains on hold. No commit, push, publication,
campaign acquisition, or external communication was performed in this session.

| Area | Saved state |
| --- | --- |
| Authority | User explicitly selected exact behavior preservation. Behavioral defects are proposals only. |
| Comparator | Previous two malformed-input verdict changes removed from active source; proposed source/tests and prior diff retained under `proposals/`. Helper decomposition and new annotations remain. 16,000 differential checks match the original. |
| Execution validator | Helper extraction and six characterization tests applied. 4,782 differential cases match; 16 focused tests pass; maximum Radon complexity 14. |
| Evaluator | Helper extraction applied with 80-case characterization; independent differential checked 7,160 cases including 731 matching exceptions. Maximum complexity 15. |
| Runtime | Helper extraction and mock lifecycle differential applied. Exception and cleanup ordering preserved; maximum complexity 15. |
| Controller | Helper extraction plus 13 deterministic scenarios applied; exact JSON, decisions, service/provider call order preserved; maximum complexity 14. |
| Typing | Comparator and `scripts/check_suite.py` pass standalone strict mypy; adding them to configured mypy files is pending. |
| Lint | Narrow documented suppressions and explicit shortest-zip behavior applied across flagged files. Expanded lint is not yet enabled in pyproject. Three active complexity warnings remain: client._transfer, fault_proxy._forward, tls_server.handle. |
| Baseline | Per-module counts attribute all 386 pre-change tests. Separate audit/property suite passed 16 tests. Mutation baseline killed all three controls. |
| Golden | Baseline and `golden-after-comparator.log` pass with unchanged 66/1,980 row outputs and 27,466 artifact hashes. Final integrated current-tree verification remains pending. |
| Git | Changes remain uncommitted on transfer/mac-2026-12-14, HEAD 94325c115693c65944602ba57e65d8e584b57e44. Historical untracked transfer records preserved. |

Resume sequence:

1. Read this checkpoint and inspect saved status/hash manifest. Confirm no work
   changed since pause before editing. Do not reapply the behavioral proposals.
2. Finish characterized extraction of the three remaining active Ruff complexity
   offenders. A client refactor was assigned immediately before pause but was
   stopped; inspect the saved client diff before proceeding. No client
   decomposition was visible when this checkpoint was recorded.
3. Independently review the controller and execution diffs; runtime/evaluator
   already received scoped independent review. Improve runtime curl-path
   characterization; current lifecycle differential primarily exercises Go.
4. Enable reviewed expanded Ruff rules/max complexity 15, extend configured
   mypy with comparator and check_suite, and preserve narrow rationale records.
5. Run fresh full strict Docker suites, separate audit/Hypothesis tests, per-file
   coverage gates, mutation after-check, and full golden gate on the final tree.
   Do not claim the latest integrated tree is fully accepted yet.
6. Update BUG_AUDIT and the module status table, then create one verified commit
   per module if still within the resumed authorization. Never push or publish.

Existing resource/diagnostic risks were reported rather than behaviorally changed:
BaseException cleanup interruption, diagnostic-write exceptions masking an
initiating failure, and historical permissive validation edge cases. No removal
of active requirements, skips, weakened golden expectations, or schema changes
is authorized. Research measurements and paper gates are not completed by this
engineering checkpoint.
