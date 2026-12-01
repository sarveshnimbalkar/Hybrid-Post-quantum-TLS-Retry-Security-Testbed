# Independent repair refutation review

Compared the working diff with `25fa983`. Scope: metadata snapshot helper and fixture/demo wiring, diagnostic artifact availability, legacy frozen launcher and focused regression tests. Read-only source review; only this report was written.

## Metadata snapshot check

No substantiated defect remains in the inspected snapshot change. Configured JSON is read once, validated, hashed from those exact bytes, and written with exclusive creation into the run directory. Fixture manifest enumeration includes the snapshot. Replacing the shared inspect file later cannot replace the saved bytes. The default native path does not invent a snapshot: with no PQC_CONTAINER_METADATA, no metadata is read or written. Host metadata remains explicitly unverified attribution. Demo wiring passes its unique output directory to the same helper.

Executed with C:/msys64/mingw64/bin/python.exe: `-m unittest pqc_model.test_provenance pqc_model.test_audit_runtime -v`: 17 tests passed, no skips (before the additional partial-write regression was added). This includes sequential configured metadata replacement, native attribution limits, schema compatibility and a live demo run. The demo test does not itself configure container metadata; configured demo snapshot persistence is supported by shared-helper and wiring inspection, not a separately executed configured demo experiment.

## Diagnostic availability check

Absent metadata/stderr files now have null normalized paths and explicit unavailable artifacts. The current attempt uses in-memory diagnostics; prior attempts reload their client-N.json, retaining producer errors as manifests accumulate. A later refinement also marks existing files with persistence errors partial and keeps their actual-byte hash, addressing truncated writes. That refinement was inspected after the focused test invocation above; its new test result is not claimed here.

The schema file is unchanged. Its existing manifest contract accepts present, unavailable and partial; unavailable requires a null hash, while present and partial require hashes. No new normalized fields were added. A simulated log persistence failure can coexist with a real successful TLS request, so PASS/completed is not itself a contradiction when other mandatory witnesses remain available.

## Frozen dependency check

Executed `-m unittest discover -s topic-selection -p test_frozen_runner.py -v`: 1 test passed. The isolated child resolves toolchain.py from the copied snapshot after the mutable source dependency is poisoned. The copied package initializer and tool discovery module use standard-library dependencies. The pilot's runtime sibling imports, pqc_wire and pqc_evidence, are both copied; their inspected imports add no other local project dependency.

The isolated test checks imports without invoking the pilot main experiment. It is not evidence that the full frozen TLS experiment completed. Direct script execution supplies the sibling module directory, and pilot's explicit parent insertion supplies the frozen package directory. Snapshot hashes identify copied source bytes; this change does not freeze binaries, operating-system libraries, PATH, environment or interpreter.

## Limits

No additional blocking defect was substantiated in this scoped review. This is not an assertion that all code is bug-free. Filesystem races, arbitrary corruption of producer JSON, hostile concurrent mutation and exhaustive fault schedules were not tested. Full-suite and final partial-write test outcomes belong to the coordinating review.

## Final blocked-run integration check

Reviewed the final controller diff against 25fa983. The bundle-none path now includes the existing per-run container metadata snapshot as a present artifact with its measured hash. With no snapshot it retains an empty manifest. This does not add network witnesses or alter blocked attempt records; it makes already-collected runtime attribution discoverable in blocked-run evidence. No additional defect substantiated in this hunk under the existing owned-output assumption.

Executed with C:/msys64/mingw64/bin/python.exe: the named policy-block metadata regression and partial metadata-log persistence-across-retry regression both passed (2 tests, 2.638s, no skips). Thus the earlier unexecuted-partial-refinement limitation is superseded for that specific regression. Full-suite validation remains the coordinating review's responsibility.
