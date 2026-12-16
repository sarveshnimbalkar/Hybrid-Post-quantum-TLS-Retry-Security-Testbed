# Resumed Mac audit — 14 December 2026

Scope: resume the paused audit with a behavior-preserving decomposition of
`pqc_model/compare_v4.py`, followed by separate regression-led repairs of two
confirmed malformed-evidence acceptance gaps. Baseline Git HEAD was
`94325c115693c65944602ba57e65d8e584b57e44`; baseline source hashes and preexisting
untracked files are recorded in `baseline.json`. No historical evidence,
golden expectations, experiment predictions, or saved verdicts were edited.

The earlier evidence-v3 refactor passed the previously interrupted golden gate
during Mac setup. This continuation separates comparator contract/identity
validation, connection receipt checks, and operation aggregation into helpers.
The helper-only stage preserved public output and exception behavior. The historical candidate
was reviewed before use; its unrelated `zip(strict=False)` change was excluded.

## Helper-only stage: review and verification

The combined-code-audit workflow was used for bounded source/call-chain review,
two fresh-context read-only reviewers, reproductions, baseline capture, and
post-change review. One reviewer initially used system Python 3.9 and could not
import characterization tests; the other used `.venv-quality/bin/python` and
completed those tests. These are fresh conversation contexts sharing the same
filesystem, not independent environments. No full EGM review-loop convergence,
whole-project specification compliance, external security audit, or research
novelty review is claimed.

- Parent differential check: 16,000 deterministic mutated JSON-shaped inputs,
  both linkage modes; zero differences in full outputs/reasons or input mutation.
  Four normal ablation comparisons also matched. Reproduce with
  `.venv-quality/bin/python -B docs/audit-mac-2026-12-14/compare_differential.py docs/audit-mac-2026-12-14/compare_v4.before.py pqc_model/compare_v4.py`.
- Independent final reviewer: 40,000 comparisons with no differences or mutation;
  all 15 comparator/characterization tests passed, and no introduced issue found.
  This is a reviewer-reported result; parent output is retained separately.
- Two added characterization tests passed on the original implementation before
  extraction and after extraction. They protect positive-witness/incompleteness
  precedence and the existing malformed-later-object exception result.
- Ruff, formatting, and configured mypy checks passed (`quality-after-refactor.log`).
- Coverage: comparator 151/161 lines, evidence assessor 273/284 lines; each passes
  the unchanged 90% per-classifier gate. Measured by 45 focused offline tests;
  this is line coverage, not proof of complete branch/security coverage.
- Full golden reassessment passed: 66 Phase 3 rows, 1,980 Phase 4 rows, 27,466
  artifact hashes, extraction/ablation/mismatch objects and posthoc output hashes
  unchanged (`golden-after-refactor.log`).
- Radon cyclomatic complexity of `classify`: 104 to 9; highest extracted helper
  11. The module grows from helper extraction; this metric measures structure,
  not correctness.

## Subsequent semantic repairs

Both reviewers reproduced these preexisting issues on synthetic malformed evidence. They are
acceptance gaps, not demonstrated acquisition failures, library vulnerabilities,
or errors in the retained campaign results. Current emitters write sequential
event IDs and explicitly report capture installation.

1. **Contradictory witness ordering can still yield VIOLATION.** Swapping a
   handshake and plaintext-read event while retaining their old `seq` fields
   invalidates global ordering, but the positive witness trusts those numeric
   fields and overrides global invalidity. The reference assessor instead
   returns INCONCLUSIVE. A repair must validate ordering for that connection
   while preserving unrelated valid positive witnesses despite incomplete peers.
2. **Unstarted zero capture can yield PASS.** A finalized zero-read close with
   `capture_started=False` passes the comparator because closure ignores that
   field. The reference requires installed capture. A separate repair should
   require this evidence before proving zero receipt.

The new behavioral regressions failed before repair (11 failing subcases;
`semantic-regressions-red.log`, exit 1). The correction checks each connection's
event sequence against its actual ordinal in the full capture log before using
that connection as a witness, and requires `capture_started is True` for complete
closure. A separate test protects valid positive witnesses from invalid peer
sequences. All 18 comparator/characterization tests then passed.

Run `malformed_evidence_probe.py` with the repository path as its argument;
before/after results are saved in `malformed-evidence-results.txt` and
`malformed-evidence-after.txt`. The two malformed cases now produce INCONCLUSIVE;
the valid positive control remains VIOLATION. This deliberately revises the
working classifier on malformed evidence. Differential equivalence claims above
apply only to the earlier helper-only stage, not to these semantic repairs.
Frozen acquisition records, original outputs, tagged source, and golden
expectations remain unchanged. Final validation is retained separately in
`*-after-repair*` logs.

Final repair verification passed: 345 core, 22 legacy, and 19 analysis tests
(386 total, zero skips); Ruff, formatting, configured mypy; and the unchanged
full golden reassessment of 2,046 saved rows and 27,466 artifact hashes.
Measured line coverage is 153/163 comparator lines and 273/284 evidence-assessor
lines, passing both 90% gates. The independent final reviewer ran all 18 focused
tests and eight additional malformed-peer sequencing cases, including reversed
connection order, and found no introduced issue.

Next bounded module: inspect `evaluate_v2.compare_execution` and its historical
candidate against the current contracts and tests before applying any changes.
Do not copy remaining historical candidates wholesale.

Other audit modules and human claim/source/authorship gates remain unfinished.
No commit or push was made in this continuation.
