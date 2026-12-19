# Independent evidence v1 extraction review

Reviewed working `pqc_model/evidence_v1.py` against HEAD `6e0ad8c8`, `tests/test_legacy_evidence_cleanup.py`, and frozen baseline oracles. No production source edits. No network or raw runtime evidence accessed.

**Result: no findings in the active extraction.**

- The receipt loop preserves initialization, branch order, cumulative-count mutation before validation, phase transitions even on invalid events, and one reason append per invalid event followed by the unclosed reason. Closed-receipt validation retains the exact expressions and short-circuit order.
- Blocked assessment preserves ordered null checks, subsequent predicates, shared reason-list mutation, result update and the distinction between validity and absence of earlier reasons.
- Positive assessment preserves delivery assignment before group inspection, group indexing and early returns, requested-group reason before identity checks, violation precedence, and handshake inspection. Completion retains the original conjunction order and lazy `next` evaluation.
- The active controller retains its original recursive assessment structure; the previously rejected broader controller split is absent. Consent validation is its sole extraction. Recursive assessment calls and their location in the controller are unchanged. Additional helper frames can affect stack traces; exact traceback identity is outside the characterization contract.
- Differential tests compare complete return values (including reason ordering) or exception class and message, both via public assessment and direct controller/attempt assessment, across frozen cases and single-field malformed mutations. Frozen code executes in a copied module namespace, so its own original assessment/controller functions remain mutually bound. The generated mutation corpus is substantial but does not exhaust arbitrary custom mappings or recursive object graphs.

Validation: `.venv-quality/bin/python` with `scripts.check_audit.strict_suite`, loading `tests.test_legacy_evidence_cleanup`, `tests.test_legacy_controller_cleanup`, `pqc_model.test_characterization_audit`, and `pqc_model.test_audit_semantics`: **13 tests passed in 7.040s**, exit 0; no skips or expected failures. Full runner log: `/tmp/legacy-v1-review-tests.log`.
