# Paused audit checkpoint

Updated 2026-12-14 for device transfer. The user paused the improvement task on
2026-12-12; this transfer does not mark it complete or resume the research
improvement prompt. Latest committed pre-transfer audit baseline: `18f5a58`.

| Area | Observed state at pause |
| --- | --- |
| Initial golden baseline | All 66 Phase 3 and 1,980 Phase 4 saved outputs reproduced, including extraction, ablations, model mismatch objects and posthoc results; 27,466 artifact hashes verified. See `tests/golden/invariants.json`. |
| Native suite baseline | 331 tests passed, no skips, before the later unfinished changes. This was Windows/MSYS, not pinned Docker or Mac acceptance. |
| Applied evidence refactor | `pqc_model/evidence_v3.py` is changed. Focused checks passed; final full golden check was interrupted. Do not treat it as accepted. |
| Complexity | Scoped Radon measurements: `_connection` 105 to 11; `assess` 78 to 12; helpers at most 15. This measures structure, not correctness. |
| Mutation regression | `test_mutation_copies_source_without_generated_runs_or_test_keys` is RED until the staged `mutation_v4.py` exclusion is applied and verified. |
| Verifier regression | `test_optimized_execution_rejected_before_any_acquisition_path_access` is RED. The original verifier still relies on assertions removed by `python -O`. No verifier guard fix was applied before pause. |
| Unapplied candidates | ZIP `paused-candidates/` holds the available evidence, compare, evaluator, runtime, execution and mutation refactor candidates. Presence is inventoried; a candidate is not implemented or accepted merely because it exists. |
| Tooling | Optional requirements are in `requirements-audit.txt`; Windows environment/install records are in the ZIP. Ruff standard checks and the configured four-module mypy scope passed before transfer. Extended lint findings remain. |
| Research drafts | `paper/`, `analysis/phase6/`, Phase 6 documentation and `design_draft.md` preserve prior local work. Human claim/source/authorship gates remain unresolved. |
| Active workflow | EGM combined, bounded audit/refactor. User authorized transfer/push on 2026-12-14, superseding earlier no-push instructions for this task. |

Exact next actions: inspect the transfer branch diff; reproduce both RED tests
without touching acquisition outputs; rerun the full golden gate for the
applied evidence refactor; then continue the original audit one module at a
time. Retain existing verdicts, schemas, frozen predictions and evidence bytes.
No complete audit, code-quality score, research novelty or publication readiness
is claimed by this migration checkpoint.
