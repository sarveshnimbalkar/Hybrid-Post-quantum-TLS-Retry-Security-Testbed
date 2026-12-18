# Held proposal: virtual-environment interpreter selection

| Field | Evidence |
| --- | --- |
| ID | T01 |
| Location | scripts/audit_baseline.py:161 |
| Defect | args.python.resolve() follows the virtualenv interpreter symlink to the base installation, losing virtualenv site-packages. |
| Reproduction | .venv-quality/bin/python -m mypy --version succeeds; invoking its resolved executable with the same arguments fails with No module named mypy. |
| Actual CLI result | All seven tools fail, retained in final-tooling-attempt-1/. Direct collect with Path(sys.executable) runs installed tools, retained in final-tooling/. |
| Proposed correction | Preserve the selected executable path using args.python.absolute(), rather than resolving its symlink. Add a subprocess regression using a temporary virtualenv with a local marker module; require marker success through the CLI. |
| Applied | No. This changes observable CLI behavior, so it remains outside active code under the user's exact-behavior rule. |
| Verdict impact | None; quality-tool invocation only. |
| Independent review | ../review-typing-campaign.md |
