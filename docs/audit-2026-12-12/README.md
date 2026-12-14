# Retained local audit records

Selected baseline summaries, count reports, probe results and logs accompany
the transfer branch. Full tool output, dependency installation reports, coverage
databases, generated mutant copies and derived posthoc rows remain local and
are preserved in the transfer ZIP. A GitHub clone alone is not the complete
local evidence archive.

Records are checkpoints, not a combined passing result. In particular:

- `native-msys-suite.log` records the earlier 331-test native baseline.
- `test-counts-before.json` parsed 330 method lines; it explicitly retains the
  one-method attribution gap instead of inventing a per-module count.
- `coverage-before.txt` predates the evidence refactor. The later generated
  `coverage-before-stale.json` used old coverage data against edited source and
  is invalid for coverage claims; it is preserved only in the ZIP.
- `coverage-current.json` measures the edited source at its recorded time.
- `evidence-v3-golden-after.log` is interrupted progress, not a passing gate.
- `verifier-optimization-red.log` and the new tests retain an unresolved defect.

See [the audit resume checkpoint](../AUDIT_RESUME.md) for the transfer state.
