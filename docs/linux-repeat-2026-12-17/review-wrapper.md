# Linux preparation wrapper review

Conditional GO for a fresh freeze in the controlled repository, with actual image/network conditions verified externally. Read-only inspection of `scripts/freeze_linux_repeat.py` and its four unit tests; no measurement, production edit, or independent test execution in this review.

| Check | Finding |
|---|---|
| Maintained driver | Imports and calls unchanged `repeat_v4.freeze`; no driver changes required by wrapper. |
| Fresh manifest | Freeze target is a new file in a wrapper-owned temporary directory; existing campaign manifests are never read as template inputs. |
| One-field change | Decodes fresh freeze output, assigns only `execution_conditions`, then serializes. Predictions, schema, population, hashes, thresholds and operation bindings are preserved by inspection. |
| Fixed policy | Explicit `repeats=30, concurrency=3`; maintained freeze supplies fixed 66 cells, yielding 1,980 tasks. |
| Existing destination | Checks existing paths/symlinks and final `open("x")` prevents concurrent same-path creation from overwriting existing files. |
| Root guard | Resolves destination containment before creation; ordinary existing parent symlinks pointing outside repository are rejected. Concurrent parent symlink replacement is a containment race: require controlled, stable repository parents during preparation. |
| Runtime guard | Requires Linux, ARM64 and `/.dockerenv`. It does not establish a pinned image digest, runtime versions, or container-loopback-only networking. Verify those externally before accepting the execution description as accurate. |
| Partial-write risk | Final creation is exclusive but not atomic or fsynced. Serialization/write/disk failure can leave a new partial file. Stop, retain/inspect it, and choose a fresh destination; do not tag or run an incomplete manifest. This does not overwrite frozen data. |
| Unit coverage | Four tests cover mocked one-field preservation plus fixed arguments, existing destination retention, outside-root rejection, and non-Linux rejection. First test compares existing original keys, so does not independently detect added keys; implementation itself adds none. ARM64/Docker rejection branches and write failures are not tested. |
| Binding and next step | Parse and verify final manifest policy and its returned canonical hash, then inspect diff before any local unsigned annotated preregistration binding. Current source/runtime hashes must remain unchanged afterward. No signing, pushing, or measurement is authorized by this review. |

No blocking source defect found for the stated controlled single-writer preparation workflow. Races and failure handling above remain practical limits rather than claims of atomic publication or attested runtime identity.
