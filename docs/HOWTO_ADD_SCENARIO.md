# How to add a scenario

First state the synthetic loopback intervention, original operation policy,
expected observable events and conditions that would make execution invalid.
Read the [v2 model contract](model/README_V2.md),
[Phase 3 status](PHASE3_STATUS.md) and [limitations](../limitations.md).
There is no generic scenario plugin or arbitrary-scenario CLI: the current
campaigns intentionally validate fixed corpora and configuration sets.

## v2 finite scenarios

[`generator_v2.enumerate_cases`](../pqc_model/generator_v2.py) accepts a bound
of 1–3 and positive `after_connections` (default 1). A case contains `case_id`,
`tokens`, `cap_profile`, `offer_profile` and `after_connections`. Existing values
are tokens `HS HR HD CS CR CD H5 C5`, capabilities `stable-both`, `hybrid-off`,
`hybrid-on`, and offers `direct`, `hrr-probe`. H/C map to X25519MLKEM768/X25519.
S is success, R reset at ClientHello, D drop of the final server flight, and 5
a complete HTTP 503 when TLS succeeds. Capability transitions count accepted TCP
connections, including failed handshakes, rather than successful requests.

The pure [`model_v2.predict`](../pqc_model/model_v2.py) accepts `strict` or
`compat` and the arms `guarded-v2`, `seeded-unguarded-v2`, `fail-stop-v2`,
`http503-reference-v2`. Check predictions without running a live experiment:

```python
from pqc_model.model_v2 import predict

case = dict(case_id="example-reset-success", tokens=["HR", "HS"],
            cap_profile="stable-both", offer_profile="direct",
            after_connections=1)
prediction = predict(case, policy="strict", arm="guarded-v2")
```

This is a prediction, not evidence that either fault or delivery occurred.
For a new alphabet/profile/arm, update generator, predictor, runtime and evidence
validation together, including pruning and boundary tests. Inspect
[`evaluate_v2.select_rows`](../pqc_model/evaluate_v2.py): its smoke scope is a
fixed selected set; all scope combines enumerated cases with both policies and
four arms. Do not silently alter the frozen v2 testdata digest to accept a new
corpus; preserve the original and create a separately named model/corpus record.

## v3 real-client scenarios

[`evaluate_v3.CASES`](../pqc_model/evaluate_v3.py) defines `case_id`, `script`,
`cap_profile`, `after_connections`. Scripts contain 1–3 entries from `S R D 5`.
Unlike v2, the group is selected by the client configuration, not a token prefix.
[`runtime_v3.event_for`](../pqc_model/runtime_v3.py) assigns entries to actual
accepted connections; accepts beyond the script use S. An unconsumed script
suffix is allowed when a client stops early.

The registry fixes eleven named profiles: curl `curl-default-retries`,
`curl-retry`, `curl-retry-all-errors`; Go and Java each `default`, `retry`,
`narrow`, `guarded`. Registry entries contain `name`, `stack`, `profile` and an
absolute executable `command` list. Group admission must be verified using
capability evidence; an inventory or version command is insufficient.
The `narrow` wrappers are labeled positive controls.

For a new case, add a separately scoped campaign implementation or explicitly
version the corpus and validators. The existing `campaign/v3` validator binds
rows to the fixed six-case matrix, and the repeat driver binds tasks to that
same population. Merely adding a JSON row is rejected. Update hypothesis,
execution-validation and summary-gate tests to reflect the new declared scope,
without relaxing checks on the historical campaign.

## Validate before revising expected labels

1. Write independent predicted behavior and tests before reading new outcomes.
   Keep predictors separate from acquisition and classifiers.
2. Exercise the runtime intervention on synthetic loopback data and inspect its
   trigger/action journal, connection ordinals, capability events, capture
   completeness, receipt and cleanup. In v3 use
   [`execution_v3.validate_execution(envelope, case)`](../pqc_model/execution_v3.py).
   A safety label does not prove that the intended fault actually ran.
3. Classify the recorded evidence, then compare predictions. Retain invalid
   execution, mismatches, errors and inconclusives. Diagnose whether the cause is
   a wrong hypothesis, failed intervention, missing evidence or classifier defect.
   Do not change an expected label simply to make a check pass.
4. Run focused generator/model/runtime/evidence tests and the relevant strict
   suites described in [CONTRIBUTING.md](../CONTRIBUTING.md). Record which checks
   ran and which need a compatible live toolchain.

Freeze new capability records, source/runtime hashes, hypotheses, population,
operation bindings and configuration in a new manifest before a new campaign.
Use a fresh output directory. Existing CLI stages are `evaluate_v3 --capabilities`,
`--freeze`, `--run`; inspect its argument parser for required paths. The v4
[`repeat_v4`](../pqc_model/repeat_v4.py) driver additionally binds repeats,
concurrency, observer dependencies, fixture hashes and tagged source state.
These fixed drivers are not a shortcut for running an unvalidated new corpus.

Never overwrite frozen manifests, raw evidence, original expectations or tags.
Retain a failed attempt instead of rerunning until success. A changed hypothesis
or acquisition implementation needs a separate campaign and new manifest; an
offline posthoc analysis needs separately labeled code, input hashes and output
while preserving original decisions.
