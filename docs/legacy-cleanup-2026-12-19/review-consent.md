# Consent extraction review

Reviewed working `pqc_model/evidence_v1.py` against `6e0ad8c8`, plus the frozen controller oracle and differential test. No production edits made.

## Substantiated regressions

None found. The extracted helper copies the original consent block without changing expression or iteration order. Its call remains inside the same started-backup gate and at the same position relative to lifecycle and resend checks. Cardinality gates still prevent indexing incomplete consent records; the `and` chain still stops at the first failing condition; the nonce scan retains its original generator short circuit and global event scope. Reason text and append order are unchanged. Missing-key/type exceptions retain their type/message for ordinary dict/list inputs (the helper adds a traceback frame).

The frozen oracle's function AST matches the function at `6e0ad8c8` exactly, verified locally.

## Validation

Ran `.venv-quality/bin/python` with `scripts.check_audit.strict_suite(unittest.defaultTestLoader.discover("tests", pattern="test_legacy_controller_cleanup.py"))`: 1 test passed, no skips (0.020 seconds). This uses local fixtures only.

## Test limits and lint

The differential test compares exact return values, including reason ordering, and exception class name/message. It covers fixture attempts and individual monotonic timestamp substitutions; its count threshold does not establish consent branch coverage. It does not explicitly mutate consent cardinality, nonce/endpoint binding, decision values, expiry, sequence boundaries, duplicate consumption across attempts, or missing details. Those semantics are supported by direct source comparison rather than exhaustive characterization. Exception traceback equivalence and custom stateful Mapping behavior are outside this test's guarantees.

The oracle namespace inherits live helpers, so this isolates the changed controller function rather than freezing all transitive behavior. The fixed repository-controlled `exec` warrants the local S102 suppression; no input-dependent source is executed. Remaining C901 suppression on the legacy controller is reasonable for this deliberately narrow extraction, and SIM102 preserves the existing nested policy gate. Neither suppression is evidence of behavioral coverage.
