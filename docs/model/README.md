# Finite v1 core model

Implemented in `pqc_model/generator_v1.py` and `pqc_model/model_v1.py`, following
`topic-selection/implementation-contract-v1.md` section 4. This model describes
synthetic local experiments. Its expectations are not executed measurements.

`enumerate_cases(k)` accepts integer bounds 1, 2 or 3, returns dictionaries with
`case_id` and `tokens`, and orders by length followed by the alphabet
`HS, HR, HD, CS, CR, CD`. H/C selects hybrid/classical; S forwards, R schedules
the first ClientHello reset, and D schedules the final ServerHello drop. Only a
non-final S is pruned. Prefixes ending in R/D remain stop experiments. Counts
are `(raw, kept, pruned)`: `(6,6,0)`, `(42,30,12)`, `(258,126,132)`.

`predict(case, policy, arm)` validates the original policy and returns a detached
JSON prediction, including per-ordinal execution, whether the scheduled fault
executes, safety/completion/delivery and final depth/phase/prior-delivery. It
accepts guarded-v1, seeded-unguarded-v1 and fail-stop-v1. A strict guarded C
blocks before invocation and absorbs the remaining suffix; a fail-stop fault
also absorbs the suffix. A seeded strict CS predicts a synthetic violation of
the original policy. Compatibility is frozen before execution.

Predictions assume both groups are available, identity is valid and scheduled
faults trigger. Missed triggers, incomplete capture or dependency failure must
be assessed from actual evidence and reported as model discrepancies. Runtime
results cannot be passed to the predictor or overwrite its expectations.

`pqc_model/testdata/v1/cases.json` freezes the 126 bound-3 scripts and their
canonical hash. Separate `expected.json` freezes 756 model rows: strict and
compatibility policies, three arms, 126 scripts each. That count includes a
fail-stop comparator and compatibility controls; it is not 756 core live runs.
The two main strict prevention arms have 252 planned executions. Neither file
is an input to the evidence classifier.

Run from the repository root:

```powershell
& 'C:/msys64/mingw64/bin/python.exe' -m unittest pqc_model.test_generator_v1 -v
```

The tests check exact counts, deterministic IDs/order, pruning, invalid bounds,
absorbing gates, control outcomes and the frozen manifest/prediction hashes.
These are offline assertions and do not establish runtime fault coverage.
