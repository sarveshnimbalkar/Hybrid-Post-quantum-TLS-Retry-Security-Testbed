# Paused audit checkpoint

Updated 2026-12-14 for device transfer. The user paused the improvement task on
2026-12-12; this transfer does not mark it complete or resume the research
improvement prompt. Latest committed pre-transfer audit baseline: `18f5a58`.

Branch repair on 2026-12-14: GitHub run `49296933445` failed exactly the two
pending regressions below (340 tests: one failure and one error). Both fixes
are now applied: `4452c5c` excludes generated runs from temporary mutation
copies; `b0e1a1d` rejects optimized verification before artifact access. All six
focused mutation/verifier tests, repository Ruff/format checks and configured
mypy checks pass locally. This does not mark the entire audit complete.

| Area | Observed state at pause |
| --- | --- |
| Initial golden baseline | All 66 Phase 3 and 1,980 Phase 4 saved outputs reproduced, including extraction, ablations, model mismatch objects and posthoc results; 27,466 artifact hashes verified. See `tests/golden/invariants.json`. |
| Native suite baseline | 331 tests passed, no skips, before the later unfinished changes. This was Windows/MSYS, not pinned Docker or Mac acceptance. |
| Applied evidence refactor | `pqc_model/evidence_v3.py` is changed. Focused checks passed; final full golden check was interrupted. Do not treat it as accepted. |
| Complexity | Scoped Radon measurements: `_connection` 105 to 11; `assess` 78 to 12; helpers at most 15. This measures structure, not correctness. |
| Mutation regression | Fixed in `4452c5c`; generated run directories and their fixture keys are excluded from temporary mutation-test copies. Regression passes. |
| Verifier regression | Fixed in `b0e1a1d`; `python -O`/`-OO` is rejected before any acquisition path is accessed. Normal verification/report behavior is retained. Regression passes. |
| Unapplied candidates | ZIP `paused-candidates/` holds the available evidence, compare, evaluator, runtime, execution and mutation refactor candidates. Presence is inventoried; a candidate is not implemented or accepted merely because it exists. |
| Tooling | Optional requirements are in `requirements-audit.txt`; Windows environment/install records are in the ZIP. Ruff standard checks and the configured four-module mypy scope passed before transfer. Extended lint findings remain. |
| Research drafts | `paper/`, `analysis/phase6/`, Phase 6 documentation and `design_draft.md` preserve prior local work. Human claim/source/authorship gates remain unresolved. |
| Active workflow | EGM combined, bounded audit/refactor. User authorized transfer/push on 2026-12-14, superseding earlier no-push instructions for this task. |

Exact next actions: inspect the transfer branch diff and the current GitHub
workflow; rerun the full golden gate for the applied evidence refactor; then
continue the original audit one module at a
time. Retain existing verdicts, schemas, frozen predictions and evidence bytes.
No complete audit, code-quality score, research novelty or publication readiness
is claimed by this migration checkpoint.
