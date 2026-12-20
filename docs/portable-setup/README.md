# Portable normal-check setup acceptance

| Validation | Recorded result |
| --- | --- |
| Native Mac setup from unrelated cwd | Passed with paths containing spaces |
| Saved JDK discovery | Passed without a repeated --java-home |
| Second setup | Passed; pyvenv.cfg and receipt bytes unchanged |
| Native Mac managed-environment TLS | 6/6 exchanges passed; original helper sources unchanged |
| Native Mac managed-environment sockets | 6/6 exchanges passed; original helper sources unchanged |
| Setup unit contracts | 10 passed locally |
| Ruff / formatting | Passed for entrypoint, manager and setup tests |
| Strict mypy | Passed for entrypoint and manager with explicit package bases |
| Windows/macOS runner setup | Pending manual workflow |

The unit contracts cover platform-specific venv paths, stale/moved environments,
JDK selection priority, refusal to clear unrelated directories, compiler/runtime
version mismatch, checkout-relative outputs, execution from another directory,
missing-JDK failure and cleanup of this invocation's failed environment creation.

Local runtime inventories/results are retained alongside this record. The
manual-only platform-setup.yml workflow uses a checkout path containing spaces
and an accented character, calls the entrypoint from outside that checkout,
repeats setup, and runs TLS/socket checks through the managed Python. It invokes
only standalone checks and their unit tests. It neither installs audit packages
nor runs model experiments. No system dependency or global environment setting
is changed. The new virtual environment has no pip or external packages.

The existing normal TLS/socket helpers, model code, verdict logic, original
results and golden invariants are unchanged. The original model regression
suite was not rerun for this addition. Paper remains on hold.

[User guide](../PORTABLE_NORMAL_SETUP.md). Reports describe the tested runtime
configurations; they do not certify every Windows/macOS release or the complete
experimental model. Earlier dated reports remain historical checkpoints.
