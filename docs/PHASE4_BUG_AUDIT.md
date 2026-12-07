# Phase 4 bug audit — 2026-12-07

This bounded audit reviewed current Phase 4 code and its immediate runtime and
evidence call chains. Baseline: local HEAD
`cbc9fedf840e92b1c48aef1cd1ce756cc42bc6eb`, including the existing uncommitted
analysis/documentation work. The unrelated `design_draft.md` was excluded.
Source hashes and initial Git status are retained under
`artifacts/audit-phase4-20261207/baseline.json`.

EGM Combined supplied the fresh-context review protocol; the combined code audit
supplied review-first reproduction and evidence requirements. Systematic
debugging and test-driven development guided the three repair groups below.
This is not a claim that every installed skill or all EGM workflows ran.

## Confirmed and repaired findings

| Issue | Reproduction and impact | Correction |
| --- | --- | --- |
| Cookie-only HRR rejected | Literal TLS framing produced unknown status solely because HRR lacked a requested group | Permit no requested group when HRR contains a well-formed nonempty cookie; final ServerHello still needs its group |
| Malformed evidence receives a decisive label | Unknown capture event or float-valued wire port produced PASS or VIOLATION in synthetic records | Both comparison validators reject unknown event kinds and require exact integer port identities |
| Malformed optional fields crash reporting | List/dictionary safety labels and cell identifiers caused TypeError; an enormous latency integer caused OverflowError | Exclude invalid safety labels from comparisons, explicitly reject malformed cell identifiers, and count unrepresentable latency as missing |

The affected implementations are `pqc_model/observer_v4.py`,
`pqc_model/compare_v4.py`, `analysis/phase4/eligible_unlinked.py` and
`analysis/phase4/analyze_completed.py`. Comments explain the non-obvious cookie,
identity and numeric boundaries. The HRR interpretation is grounded in
[RFC 8446 sections 4.1.4 and 4.2.2](https://www.rfc-editor.org/rfc/rfc8446.html#section-4.1.4).
Synthetic dummy key shares exercise framing; they are not new cryptographic
handshake experiments or discovered vulnerabilities in client defaults.

All fixes followed failing regressions. Initial model regressions recorded nine
failures; posthoc regressions recorded four failures and five errors. A further
cookie-boundary test recorded two failures before requiring a nonempty cookie.
The final focused observer/comparison suite passed 19 tests; the posthoc suite
passed 19 tests. No test assertion was weakened or removed.

## Independent review and regression evidence

Three fresh-context reviewers inspected driver/runtime provenance, wire/evidence
semantics, and posthoc/statistical/reporting paths. The driver review found no
confirmed material defect in scope and ran 20 focused tests. The wire review
ran 51 existing tests and reproduced the HRR limitation. The analysis reviewer
ran 21 focused offline tests and reproduced the malformed-input defects.

Follow-up repair reviews found no further material issue in their bounded scopes:
19 observer/comparison tests passed independently; analysis review ran 17 focused
tests and 78 synthetic differential comparisons, with unchanged outcomes on
well-formed allowed/disallowed/unknown-group lifecycle combinations. These are
actual scoped reviews, not exhaustive source coverage or proof of correctness.

The initial pre-repair model suite passed 324 tests. Final verification:

| Check | Actual result |
| --- | --- |
| Full strict model suite | 327 passed, 185.763 seconds, zero skips, exit 0 |
| Strict legacy suite | 22 passed, 21.341 seconds, zero skips, exit 0 |
| Posthoc suite | 19 passed, 0.082 seconds, zero skips |
| Focused observer/comparison regressions | 19 passed, 2.070 seconds |
| Offline full-campaign reassessment | 1,980 rows; zero extraction or ablation changes |
| Hardened posthoc reassessment | All original rows, safety decisions and summary counts unchanged |
| Git whitespace check | `git diff --check` passed |

Commands and complete logs remain in `artifacts/audit-phase4-20261207/`.

## Effect on the recorded campaign

No acquisition was repeated. Offline reassessment of all 1,980 saved executions
found **zero extraction changes and zero ablation-result changes** with the
repaired observer/comparator. Hardened posthoc scoring preserved every original
row, every safety decision and the complete statistical summary. The separately
labelled output is `artifacts/audit-phase4-20261207/posthoc-hardened/`.

Original `results.json` and `summary.json` hashes still match the saved integrity
report. Original code copies, predictions, preregistration tag and experiment
records were not rewritten. The hardened posthoc classifier has revision
`eligible-unlinked-posthoc-2026-12-07-hardened` and distinct source hashes.

Current repaired source intentionally differs from the preregistered tag.
Source-pin verification of that original experiment requires its recorded source
snapshot; the current tree must not be presented as the acquisition source.
Offline reassessment is not a new live measurement or source attestation.

## Limits and exclusions

- Driver persistence uses atomic replacement but does not demonstrate
  machine/power-loss durability with fsync; process-interruption recovery is the
  tested boundary. No destructive crash test was performed.
- The idle-sleep context is used by a dedicated CLI. Preservation of a caller's
  preexisting thread execution-state requests was not established; this was not
  an observed campaign failure or a persistent OS power-setting change.
- Underlying Java abort causes, compatibility false blocks, Phase 4 container
  verification and the unavailable IEEE comparison remain open. See
  [status](PHASE4_STATUS.md) and [diagnostics](PHASE4_DIAGNOSTICS.md).
- This audit does not prove all repository code bug-free, independent ground
  truth, universal safety, novelty or production readiness. No public targets,
  firewall changes, dependency installations or GitHub pushes were used.
