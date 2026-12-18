# Independent tooling review

Scope: current guard_control, diagnose_java, compatibility_study, compatibility_report and reproduce_results, plus source_fingerprints and _invoke_client boundaries. No network, raw evidence inspection, or source changes. Held D03/D04/R03/R04 unchanged.

Validation: `.venv-quality/bin/python -m unittest tests.test_guard_control tests.test_diagnose_java tests.test_compatibility_study tests.test_compatibility_report tests.test_reproduce_results -q` passed 30 tests.

## Findings and limits

- Confirmed resource-bound limitation: `_invoke_client` uses `subprocess.run(capture_output=True, timeout=30)`. Both output streams accumulate without a byte limit; timeout limits duration, not memory. Java tracing increases potential stderr volume. This is a source-confirmed resource risk, not an observed laptop failure. Changing capture semantics requires a behavioral proposal and compatibility decision, not a typing-only fix.
- Static drift candidate: compatibility_study.fingerprints hashes only immediate `classes.glob("*.class")` entries. Nested package classes and other classpath resources would escape this additional coverage. Current Phase3Client/CompatibilityGuardClient use the default package; no demonstrated current artifact omission was established. Do not report this as a reproduced current campaign defect.
- Tag verification reads git archive output and blobs into memory; subprocess calls have 30-second deadlines but no size limit. Trusted local repository/tag scope limits exposure; no demonstrated current failure.
- Guard control closes its listener on startup failure and exit, bounds joins, and marks forced cleanup/incomplete snapshots. No reproducible cleanup defect found in inspected paths or targeted tests. Continuous incoming connections can postpone quiet shutdown, but forced cleanup prevents a complete control claim.
- Report input SHA256 verification binds exact manifest/results bytes and requires source_unchanged exactly true; it is consistency checking, not independent authentication. Malformed JSON/key/type failures generally fail closed via exceptions. No schema/prediction/verdict change justified from this review.
- Reproduction input resolves paths and rejects repository escapes before reading/hash checking; output replacement uses a same-directory temporary with cleanup. Stable operator-owned parent directories remain an assumption, not a demonstrated defect.

Typing follow-up may annotate these interfaces without changing JSON structures, exception handling, ordering, deadlines, or evidence semantics. No behavioral patch is recommended as part of typing-only hardening based on this review.
