# Portable normal-check setup acceptance

| Validation | Recorded result |
| --- | --- |
| Native Mac setup from unrelated cwd | Passed with paths containing spaces |
| Saved JDK discovery | Passed without a repeated --java-home |
| Second setup | Passed; pyvenv.cfg and receipt bytes unchanged |
| Native Mac managed-environment TLS | 6/6 exchanges passed; original helper sources unchanged |
| Native Mac managed-environment sockets | 6/6 exchanges passed; original helper sources unchanged |
| Setup unit contracts | 13 passed locally; 21 with the unchanged ordinary helper tests |
| Ruff / formatting | Passed for entrypoint, manager and setup tests |
| Strict mypy | Passed for entrypoint and manager with explicit package bases |
| Initial Windows/macOS runner setup | Both passed, 18 tests each; first source revision |
| Final Windows AMD64 runner | Setup/discovery/repeated setup passed; 21 tests, TLS 6/6 and sockets 6/6 |
| Final macOS ARM64 runner | Same checks passed; Unicode/spaces in checkout path |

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

The initial workflow run 50604565143 passed both native runners, including
checkout paths with spaces and an accented character. The final entrypoint also
supports this laptop's system Python 3.9 by locating a compatible installed
runtime, without changing the system interpreter or weakening the 3.11+/TLS 1.3
requirement. local-bootstrap.json records successful setup, doctor, TLS and
socket commands through that older bootstrap from an unrelated directory. The
initial source manifest, quality record and 18-test log remain retained under
initial-* filenames; current source-manifest.json and quality.json bind the
final bootstrap revision and its 21 passing local tests.

[Final workflow run 50605101889](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50605101889)
passed on source commit `9305d0718002bd3037d013048cc3aa6dce667acc`. Downloaded reports
and the two 21-test logs are retained in ci-50605101889/. Both runners' first
and repeated setup inventories are identical; doctor selected the managed
Python, and all twelve normal exchanges per platform passed with unchanged
helper-source hashes. Every path in source-manifest.json matches both this
checkout and the tested commit. Only acceptance documentation/reports were
added after the run. The original model and golden invariants remain unchanged.
