# Final independent compatibility review

Source-only review of final study, report, protocol, wrapper and relevant existing validator. No raw evidence or network access; no formal acquisition. Validation: `.venv-quality/bin/python -m unittest tests.test_compatibility_study tests.test_compatibility_report` passed all 12 tests.

## Remaining findings

1. **Medium — expected refusal suppresses unrelated scenario failures.** `measurement_issues()` bypasses the entire invalid-scenario check when the forbidden guarded run reports refusal and zero accepts/copies. `validate_execution()` also checks complete server/wire capture and cleanup. Consequently an expected refusal can conceal failed cleanup or incomplete observation. Exempt only the expected no-connection reason and require cleanup/capture completeness independently. Zero observed connections is stronger evidence when capture completeness is required.
2. **Medium — completion gate does not enforce declared cell outcomes.** A valid script execution is not an assertion of expected completion, safety, selected group or explicit forbidden refusal. `validate_execution()` validates execution observations, not these outcomes. Add separate retained findings for mismatches against the protocol table, or explicitly distinguish valid acquisition from expected-outcome success. For example, a hybrid-success row reporting classical connections currently passes `measurement_issues()` when its scenario validation is true. Report tests even use group 29 for every positive fixture without flagging a mismatch. Unexpected outcomes should remain visible regardless of the decision whether to exclude them from timing.

## Resolved prior concerns

Read-only preflight now precedes acquisition creation. Loaded task population, matched operation and treatment schedule are checked. Tagged repository source/class blobs are checked against declared hashes. Process/JSON failures are retained and fail completion. These address the corresponding initial findings.

## Reporting and numerical method

The report keeps all declared trials in mode counts and exposes missing rows/pairs; invalid or absent pairs are excluded from latency with an explicit missing/invalid count. Guard refusal Wilson intervals use the observed explicit-boolean denominator, shown separately from declared trials; do not describe those intervals as covering all declared trials when observations are missing. Operational failures without explicit refusal are not counted as false blocks.

Pair differences are guarded minus baseline, with deterministic 10,000-resample percentile bootstrap matching the documented endpoint rule. The success-matched subset is separate. The negative control is excluded from timing. Bootstrap/Wilson values are descriptive only: shared-host serial dependence means these are not calibrated independent-sample confidence guarantees. The protocol appropriately states startup/class loading inclusion and limits generalization.

`load_inputs()` checks aggregate hashes and source integrity but does not independently rerun manifest population validation. This is acceptable for trusted driver-generated artifacts; standalone report imports should document that trust boundary or validate the full study manifest as well. Missing or corrupt results aggregate/integrity cannot currently be summarized automatically after interruption; durable per-row/started records remain available for explicit incomplete-acquisition accounting.

No new wrapper bypass was found within the supported fixed-offer profiles. Existing direct-child timeout handling and finally-based server/relay closure remain appropriate, subject to the refusal cleanup finding above.
