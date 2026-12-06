# Phase 4 statistics and code mutation checks

Implemented locally against baseline `360a301700c9981cff306a7a9e7ce6beee28057c`.
This bounded EGM Lite execution follows the user's Phase 4 coding authorization.
No commit, push, firewall modification, or repeated live TLS campaign was performed
by this component.

`pqc_model.statistics_v4.summarize_repeats` accepts actual verdict dictionaries.
It reports observed integer category counts, actual sample size, and binomial
Wilson 95% intervals (z = 1.959963984540054) using actual successes and trials.
Empty samples report null proportions and intervals, rather than a confidence
claim. Boolean and fractional trial counts are rejected.

The joint repeat tuple is `(safety, completion, delivery, tcp_accepts,
accepted_copies)`. TCP accepts count observed accepted transport connections;
accepted copies count application acceptances from the verdict. A flake is a
repeat differing from the modal joint tuple. Ties select the lexicographically
smallest tuple and set `modal_tied`. This is descriptive variability, not a
security error rate. The binomial intervals do not establish independence of
repeated trials. No N=30 claim is made by this implementation or its unit tests.

Run the offline mutation checks from the repository root:

```powershell
python -m pqc_model.mutation_v4 --output artifacts/phase4mutation
```

The runner copies `pqc_model` and `scripts` into a disposable temporary directory,
removes inherited PYTHONPATH, starts isolated Python, and runs only the offline
`pqc_model.test_evidence_v3` module. Each subprocess has a default 20-second
limit (at most 30 seconds). The unchanged copied classifier must first pass.
There are no live TLS or network tests in this selected module. No repository
classifier or fixtures are modified. Mutated classifier sources and complete
subprocess logs are preserved under the requested output directory.

Each operator changes exactly one known classifier AST gate; missing or changed
anchors are invalid rather than silently producing a no-op mutant:

- `flip_membership`: disallowed-group membership becomes allowed membership.
- `ignore_plaintext`: removes the positive-plaintext condition from VIOLATION.
- `weaken_pass`: replaces the operation-wide complete-evidence PASS gate with
  nonempty connections whose selected groups are known.

An assertion failure without unittest errors is `killed`. Successful nonempty
unskipped tests are `survived`; errors, malformed results and mutation construction
failures are `invalid`; subprocess deadline expiry is `timeout`. Invalids and
timeouts are never counted as kills.

Observed final local run: unchanged baseline **24 tests passed**; **3 mutants
killed, 0 survived, 0 invalid, 0 timeout**. This is sensitivity to three seeded
code faults, not a general mutation score or proof of classifier correctness.
Raw evidence: `artifacts/phase4mutation/report.json` and the three saved mutant
sources. The initial weaker PASS mutant caused an error as well as assertion
failures and was correctly classified invalid (2 killed, 1 invalid overall).
That exploratory record remains in `report-initial-invalid.json`; the final
known-group gate mutant completed without test errors and was killed.

Focused verification: `python -m unittest pqc_model.test_statistics_v4
pqc_model.test_mutation_v4 pqc_model.test_evidence_v3` ran **30 tests, all passed**.
The parent integration task owns the full strict suite after all Phase 4
components are assembled; this component does not claim that integration result.
