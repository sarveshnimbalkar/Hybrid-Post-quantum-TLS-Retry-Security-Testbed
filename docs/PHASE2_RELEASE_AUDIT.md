# Phase 2 release audit

Audit date: 3 December 2026. Baseline: `aa2372f555f0dba722a00d0993c51ab7344bf2ee`.
This records a fresh review of the local, uncommitted Phase 2 implementation.
It supersedes the earlier review's bounded no-new-defect conclusion for the two
paths below. It does not attest to a published release or CI execution.

## Evidence, model and evaluator review

Read `generator_v2.py`, `model_v2.py`, `evidence_v2.py`, `evaluate_v2.py`, their
tests, the v1 witness and structural validation used by v2, `runtime_v2.py`,
the suite gate, frozen v2 fixtures and model documentation. Confirmed HEAD
against the baseline above. The review was performed from actual source files,
without treating the previous review notes as implementation evidence.

The frozen population is explicitly a model corpus plus a prediction digest,
not live experiment results: 2,168 cases and 17,344 predictions at bound 3,
N=1. The focused tests recomputed those digests successfully. A Git comparison
against the baseline showed no changes to `generator_v1.py`, `model_v1.py`,
`evidence_v1.py` or `pqc_model/testdata/v1`.

No prediction-to-observation dependency was found in the inspected runtime
call chain. The evaluator writes selected predictions and request bindings
before invoking the runtime. The v2 safety assessor intentionally reuses v1
witness code, which is disclosed; this is not independent experimental
reproduction. Report evidence paths are relative to the campaign directory,
and the reused report renderer resolves and checks files before linking them.
No separate material gate or report-path defect was reproduced in this scope.

## Finding 1: cumulative receipt prevented a permitted reference retry

**Confirmed, then repaired by the runtime reviewer.** A native Windows run of
`stable-both`, `direct`, tokens `H5 HR HS`, strict policy and
`http503-reference-v2` produced safety PASS, completion `http_error`, one
accepted copy and depth 2. The model predicted PASS, `completed`, two accepted
copies and depth 3. The comparator correctly rejected that run with seven
differences, including the missing third attempt. This was an existing local
implementation defect, not a seeded vulnerability.

Root cause: the controller tested cumulative operation delivery after the
second attempt. Earlier positive 503 receipt persisted correctly, but made the
controller require another complete 503 to continue after the second attempt's
verified-zero reset. Retry eligibility belongs to the latest finalized attempt;
cumulative receipt remains necessary for reporting copies and duplicates.

The repair retains the cumulative safety/cleanup gate and consults the latest
attempt's delivery for continuation. It keeps the explicitly named 503
exception separate from the zero-receipt path. Regression coverage exercises
both R and D between the initial 503 and later success, and confirms that the
guarded arm still stops after the initial 503. The evidence reviewer read the
repair independently and ran the original failing path plus a capability-loss
variant; see fresh verification below.

## Finding 2: applied-fault comparison accepted contradictory or unbound journals

**Confirmed, then repaired in the evaluator.** Starting from an actual native
single-`HR` run, changing only the fault journal's token from R to D left
`assess()` at safety PASS with no reasons and `compare_execution()` at
`matches=True`. Independently replacing its connection ID with null had the
same result. The original runtime-produced journals were correct; these were
deliberate in-memory evidence mutations used to test rejection behavior.

Root cause: the comparator checked action, direction, trigger index and byte
counts but omitted the expected fault token and required connection binding.
The v1 safety witness permits a nullable fault connection ID, so it did not
establish that the declared campaign fault occurred on its actual TCP accept.
Safety PASS for verified zero plaintext can still be justified; campaign
scenario acceptance needs the stronger applied-fault evidence.

The comparator now also requires the expected R/D token, the raw attempt ID,
one actual TCP-accept event for that attempt, and a nonempty fault connection
ID equal to that accept's ID. The safety assessor remains unchanged.

TDD evidence: the expanded comparator regression failed before the repair in
six intended subcases: wrong fault token, null connection ID, foreign
connection ID, foreign attempt ID, zero accepts and duplicate accepts. The
wrong-direction mutation was already rejected. After the repair, 34 focused
model/evidence/evaluator/gate tests passed with no skips using
`C:/msys64/mingw64/bin/python.exe`:

```powershell
& C:/msys64/mingw64/bin/python.exe -B -m unittest `
  pqc_model.test_evaluate_v2 pqc_model.test_model_v2 `
  pqc_model.test_evidence_v2 pqc_model.test_suite_gate -v
```

Local red and green transcripts are retained under the ignored
`artifacts/phase2-release-evidence-review/` directory as `comparator-red.log`
and `comparator-green.log`. An independent runtime reviewer read the patch,
confirmed the six pre-fix failures, ran four evaluator tests and live
reference/HRR examples, and reported no material finding. Removing a fault
attempt's accept was rejected on both live examples.

## Fresh verification and limits

The local reproduction script is
`artifacts/phase2-release-evidence-review/reproduce.py`. It preserves original
runtime evidence in a new uniquely named verification directory. It checks
reference retries after 503 followed by R/D, a capability-loss refusal between
503 and success, the guarded stop, and valid single-R/D campaigns. Fault-token
and null-binding mutations are assessed and compared separately from the
original observations. Its results are local audit artifacts, not new frozen
fixtures or independent TLS implementations.

Fresh native execution completed with **6 original cases matching** their
model predictions and **4 contradictory fault mutations rejected**. On the
mutated token/null-binding records the safety assessor still reported PASS,
while the campaign comparator correctly reported a mismatch. Output is in
`verification-b77bb105d17443d4bdfaf20ea84aec07/results.json`; the command
transcript is `live-green.log` in the local audit-artifact directory.

The parent release audit adds the final integrated suite and campaign results
after the source changes stabilize. The 34-test result above is only the
focused evidence/evaluator verification. This reviewer did not execute the
full 17,344-row live population, Docker, GitHub CI, or a different TLS backend.
No claim of exhaustive TLS verification, zero remaining defects, or deployed
vulnerability follows from this review. Requirements compliance and security
coverage remain bounded to the inspected paths; a full native spec-compliance
workflow was not run.

## Integrated release checks

Final Windows source: `scripts/check_suite.py` passed 207 tests in 155.344s,
zero skips; `--legacy` passed 22 in 4.636s. The nine-row live v2 smoke
passed its strict summary gate with zero execution failures, model mismatches
or inconclusive rows. Logs and summary are retained in
[release Windows tests](phase2-verification/release-windows-tests.log),
[legacy tests](phase2-verification/release-windows-legacy.log) and
[smoke summary](phase2-verification/release-windows-summary.json).

The first final Kali run had one OpenSSL RSA certificate-generation timeout
(15 seconds) in the payload round-trip test. Its
[failed transcript](phase2-verification/pqc-phase2-release-tests.log) is retained.
The cause was not established; the timeout and test were not weakened.
A fresh full run was requested after concurrent campaigns finished.

The [release source fingerprint](phase2-verification/release-source-sha256.json)
supersedes the earlier fingerprint for changed runtime/evaluator sources.
Historical logs and fingerprints remain unchanged. The architecture guide now
covers [all original phases 0–7](PHASE_ARCHITECTURES.md), with future phases
explicitly proposed. Mermaid blocks and local links were checked, but visual
rendering was not available.

Final Kali rerun: **207 model tests passed in 88.533s, 22 legacy tests
passed in 2.814s, zero skips**. The nine-row live smoke passed its strict
gate with all three error counts zero. The same 72 release source files
were rehashed inside Kali with zero mismatches. See
[Kali final suite](phase2-verification/pqc-phase2-release-final-tests.log)
and [Kali smoke](phase2-verification/pqc-phase2-release-final-demo.log).
Windows smoke offline reassessment matched all nine recorded verdicts and
predictions, and verified 192 referenced artifact hashes.

These checks support the scoped Phase 2 release. They do not prove absence
of every bug. Pinned-container/GitHub CI acceptance is pending execution
on the published commit; later phases and independent stacks remain open.
