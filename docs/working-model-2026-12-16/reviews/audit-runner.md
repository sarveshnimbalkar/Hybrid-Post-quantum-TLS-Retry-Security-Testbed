# Independent audit runner review

Reviewed scripts/check_audit.py, tests/test_check_audit.py, source_hashes/run_tool in scripts/audit_baseline.py and current Makefile/CI integration diff. No production source edits.

The runner rejects empty suites, skipped tests, expected failures, unexpected successes and ordinary failures. Five runner unit tests pass. Additional read-only mock controls verified strict_suite directly rejects empty/skipped suites and collect fails when before/after source hashes differ.

Nonzero subprocess results and timeout/launch failures (exit_code None) stop the stage chain. Stdout/stderr and incremental report JSON are persisted before stopping. run_tool retains partial timeout output and an error label. Existing output directories are rejected before stage execution. Unexpected exceptions outside run_tool handling may terminate without a finalized report, although previously completed stage diagnostics remain.

The stages use the selected interpreter, invoke no installer, and run offline audit/coverage/mutation checks. Golden verification is opt-in and invokes check_golden without --record; acquisition data is read, not written. CI separately installs pinned requirements-audit.txt during environment provisioning; therefore the runner is offline, while CI provisioning itself requires package availability/network. The production classifier coverage gate remains 90 percent for each measured module.

Scope limitation: source_hashes uses git ls-files rather than recursively reading evidence. Its selected tracked paths are pqc_model, scripts, analysis, contrib, deployment, pyproject.toml and requirements-quality.txt, filtered to .py/.toml/.txt. Tracked tests/, requirements-audit.txt, Makefile and CI YAML are omitted. Their drift therefore cannot invalidate source_unchanged under the reviewed implementation. Untracked files are also outside this integrity check. The source drift control is correct for enumerated inputs, not a whole checkout integrity guarantee.

Test limitation: the checked-in empty/skipped runner unit test exercises check_suite.run_suite rather than check_audit.strict_suite; direct review mock controls above cover the latter. An artificially empty stages() list would vacuously pass collect, but production stages() always defines five stages and is not configurable through CLI.
