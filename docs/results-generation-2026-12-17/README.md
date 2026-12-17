# Reproducible results index

Run `python -m scripts.reproduce_results --check` from the repository root.
Use `--write` to regenerate `docs/RESULTS.md` atomically after all input checks.
Neither mode runs experiments, installs packages or reads per-run evidence.

| Check | Result |
| --- | --- |
| Inputs | Three committed aggregate results files; exact SHA256 pins |
| Original studies | Input pins also match unchanged golden results hashes |
| Population | Exact Cartesian identities; duplicate/missing/out-of-range repeats rejected |
| Counts | All attempts retained, including invalid scenarios and mismatches |
| Output | All measured numbers in RESULTS.md derive from those inputs |
| Regression tests | Six pass; hash drift, malformed identities, retained invalid rows and check/write boundary |
| Independent review | No actionable findings; independent counts matched |
| Complexity | Largest new helper: Radon CC9 |
| Golden status | Full original reassessment remains identical |

The unchanged prose lives in `docs/RESULTS.template.md`; measured quantities are
placeholders. The original index is retained as `RESULTS.before.md`. Historical
Phase 3/4 reports, predictions, verdicts, schemas and original golden files remain
untouched. This tool covers the results index, not every number elsewhere in
the repository. A pinned aggregate is not independent ground truth. Updating a
hash deliberately requires review; the command never rebaselines input pins.

The aggregate inputs are committed, so this check also works from a source-only
Git archive. It requires supported Python >=3.11 and no optional packages.
Paper writing and publication remain on hold.
