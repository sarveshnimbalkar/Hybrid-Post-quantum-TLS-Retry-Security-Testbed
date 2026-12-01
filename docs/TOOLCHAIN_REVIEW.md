# Portable TLS tool discovery

`pqc_model.toolchain` selects absolute `Path` values without running binaries at import. `PQC_CURL` and `PQC_OPENSSL` overrides are authoritative, including missing paths; unset overrides discover executable files on PATH. POSIX discovery follows PATH order and executable permission. Windows curl prefers an advertised `usr/bin/curl.exe`, including an optional sibling derived from a recognized MSYS `mingw64/bin`, `mingw32/bin`, `ucrt64/bin`, `clang64/bin`, or `clangarm64/bin` PATH entry. There is no fixed drive or installation root. This preference is a discovery heuristic, not proof of OpenSSL capability. Existing runtime backend and negotiated-group checks remain authoritative.

Missing tools return a nonexistent absolute diagnostic path containing the override variable name, preserving existing `Path.is_file()` test skips and producing actionable startup errors. Existing CLI flags still override CLI defaults. Constants used as Python default arguments are selected when the module is imported; environment changes after import require a fresh process or explicit arguments.

TDD: six tests initially failed with `portable discovery is missing`, then passed. A seventh test reproduced Windows PATH exposing only MSYS mingw64/bin and the system curl; it failed before adding sibling discovery and then passed. Synthetic file fixtures test selection only, not tool execution or TLS support.

Windows focused verification: `python -m unittest pqc_model.test_toolchain -v`, 7 passing tests. An intermediate full suite used Store Python and system curl before the sibling fix: 137 tests, 5 failures and 16 errors, including concurrent portable-path work. A corrected full suite with MSYS Python ran 139 tests with one import error in pqc_model.test_suite_gate: scripts.check_suite was not available during concurrent development. All loaded tests passed; this is not a fully green suite. Raw output: %TEMP%/pqc-toolchain-windows-tests.log. Linux execution must be verified in the real VM; no Linux success is claimed here.

Final consolidated verification supersedes the intermediate results above: the strict suite passed **145 tests with zero skips** on both Windows (37.232 seconds) and the actual Kali VM (35.524 seconds). Retained logs: [Windows](baseline/windows-portable.log), [Linux](baseline/linux/pqc-linux-portable.log). Docker and GitHub Actions execution remain unverified.

Remaining fixed launch default: `pqc_model/run.ps1` uses the recorded MSYS Python path; supply its explicit `-Python` argument on other installations. This limitation remains outside the tool-discovery change. `test_failure_evidence.py` contains synthetic temporary executable names only, so it needed no host-path replacement.

