# Independent Java diagnostic review

Static review of the new script/tests and relevant unchanged runner/source-binding code. No network, model edits, evidence execution, or Windows execution.

- **P2: Invalid scenarios can produce a successful summary** (`scripts/diagnose_java.py:115-131`). `measure()` records `scenario_validation`, but `run()` never checks its `valid` field. Incomplete wire capture, failed cleanup, or a fault schedule mismatch can have object JSON stdout and `status="observed"`, then exit successfully. Count invalid validations separately and include them in the incomplete-run gate, preserving the model verdict.
- **P2: Process errors with JSON stdout bypass the incomplete-run gate** (`scripts/diagnose_java.py:115-131`). The invocation retains `process_error`, but the summary only rejects Python exceptions and missing/non-object JSON. A JVM that emits JSON then times out passes because `run_case()` returns timeout records normally. Count non-null process errors as diagnostic failures. Expected nonzero exits in negative cases should remain distinct.

Tests cover exception retention and existing-output refusal, but neither summary gate case. Ordinary raw output retention and source fingerprints reuse existing model facilities. No additional actionable Windows-specific defect was established; Windows execution was not performed.
