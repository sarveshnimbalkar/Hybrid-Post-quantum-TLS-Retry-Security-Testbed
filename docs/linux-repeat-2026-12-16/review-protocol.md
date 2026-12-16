# Linux repeat protocol review

Read-only source review; no measurement executed, production source or existing artifacts changed. Test coverage inspected, not executed.

| Area | Finding / required boundary |
|---|---|
| Wrapper viability | Conditional go: unchanged `freeze` may write a private temporary manifest; replace only its fresh `execution_conditions` string, then exclusively create final destination. Compare decoded objects after removing that one key; retain all other values. Never accept an existing campaign manifest as input. |
| Population | Keep defaults explicitly fixed: N=30, concurrency=3, 6 cases × 11 configurations = 66 cells / 1,980 tasks. `run` permits other repeats/concurrency, so wrapper must enforce this policy itself. |
| Predictions and thresholds | `run` recomputes original predictions and checks exact equality; cases and task population are checked. Wrapper must not alter predictions, cases, schema, hypotheses, comparisons, or thresholds. |
| Existing data | `freeze` uses exclusive `open("x")`; final writer must retain this protection, including rejecting an existing destination. Temporary cleanup must only remove wrapper-owned temporary files. Existing manifests/output trees stay untouched. |
| Binding | Final manifest must live inside repository; `run` checks its exact bytes against tagged commit plus current source/runtime/dependency/fixture hashes. Freeze on target Linux installation after wrapper source is finalized; do not transplant a Windows freeze. |
| Tag policy | Annotated local tag required (`git cat-file` type `tag`); unsigned annotated tag is accepted. No signing or pushing needed; use explicit unsigned annotation configuration if local Git defaults sign tags. |
| Linux power | `awake_v4.keep_awake` is a no-op outside Windows. Describe that truthfully; do not claim Linux sleep inhibition. Any external inhibitor must be explicit and actually used, without modifying driver. |
| Resume | Same canonical manifest required. Saved observed rows require bound evidence; duplicate identities/artifacts/runtime IDs rejected. Durable starts without rows become unknown and are never rerun. Preserve entire output directory. |
| Interrupt | Pending futures are cancelled; executor context waits for running workers, whose durable measurements may finish. Interrupt is not an immediate hard stop; retain partial output and resume using unchanged bindings. |
| Clock / host | Total/client elapsed use monotonic clocks (`repeat_v4.py:193`, `runtime_v3.py:205`), avoiding wall-clock jumps. Host sleep/scheduling still affect interpretation; record Linux host/runtime/capability conditions, and do not pool cross-host timings as equivalent. |
| Tests / blockers | Existing repeat tests cover population, interruption, recovery, evidence integrity, offline reprocessing and locking; awake tests cover non-Windows no-op. New wrapper needs narrow checks for one-field-only difference and exclusive final write. Linux registry, capability evidence, available runtimes, and finalized source fingerprints remain prerequisites; no campaign authorized by this review. |
