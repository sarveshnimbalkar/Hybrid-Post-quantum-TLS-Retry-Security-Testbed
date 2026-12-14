# Transfer branch CI repair

Observed failing run: [49296933445](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/49296933445), commit `1fbffa5`.

| Check | Observed result |
| --- | --- |
| Quality job | Passed lint, formatting, configured typing and offline posthoc tests |
| Pinned Linux image | Build passed |
| Full model suite | 340 tests; one failure and one error, both unfinished regression cases preserved at pause |
| Local reproduction | Three selected tests reproduced one failure and one error before fixes |
| Local after fixes | Six mutation/verifier tests passed with no skips |
| Source changes | Exclude generated mutation run copies; reject optimized assertion-based verification |
| Unchanged | Classifier logic, frozen predictions, thresholds, evidence schemas and acquisition records |

Fix commits: `4452c5c`, `b0e1a1d`. Ruff, formatting and the four-module mypy
scope pass locally. The full golden check runs separately against the retained
local study. The new GitHub workflow remains the source of Linux acceptance;
local focused tests alone are not a passing full workflow claim.

The original 946 MB transfer ZIP is a preserved earlier snapshot. From its
`project/` directory, run `git pull --ff-only origin transfer/mac-2026-12-14`
to obtain this repair without re-downloading the artifact archive.
