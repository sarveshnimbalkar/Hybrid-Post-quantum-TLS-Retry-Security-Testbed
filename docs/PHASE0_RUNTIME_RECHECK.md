# Phase 0 runtime baseline recheck

Review date: 2026-12-01. Scope: baseline findings 1, 2, 3, 4 and 7. This report records a read-only implementation audit plus focused executions; only this report was authored by this reviewer. Other agents were changing the shared tree during the audit. Findings describe the observed pre-fix state and must be reconciled against subsequent coordinator changes.

## Finding 1: tool selection

The old default curl/OpenSSL paths are fixed in the current model: `toolchain.py` discovers PATH entries and accepts `PQC_CURL`/`PQC_OPENSSL`; fixtures import these defaults and `demo.main` uses them. Campaign and controller users can therefore select tools through environment variables even without CLI options. Seven discovery tests passed on this Windows host, including simulated POSIX selection; this is not Linux execution.

Residual portability restrictions are explicit legacy boundaries: `pqc_model/run.ps1` still defaults to `C:/msys64/mingw64/bin/python.exe` (overridable by `-Python`), the two old pilot modules retain absolute MSYS paths, and the Windows Sandbox configuration retains user-specific host mounts. These are not evidence of failure in the portable Makefile/Docker entry points. Tool discovery deliberately does not certify TLS capability.

## Finding 2: archived CA paths

Resolved for the audited examples. Offline policy validation now uses `PureWindowsPath`/`PurePosixPath`, rejects relative paths and parent traversal, and does not resolve/stat/read archived paths. Live validation keeps native resolved-path and trust-byte checks. All four portable-path tests passed here, including foreign absolute paths with filesystem methods patched to fail. No POSIX run was independently performed by this reviewer.

## Finding 3: live-test selection

The existence-only decorators remain in the seven named test modules. This is a capability boundary, not an observed false-pass defect: unsuitable present binaries reach execution and assertions, where failures are visible. Missing tools can yield successful ordinary unittest exit with skips; `scripts/check_suite.py` now rejects any skips, failures, errors or zero-test discovery. Its seven gate tests passed. Model adapter execution additionally checks curl >=8.13.0 and an OpenSSL backend; actual group evidence still must be captured. The M1 legacy `transfer` path relies on demonstration checks rather than the model adapter's version gate.

## Finding 4: discovery scope

Both `run.ps1 -Mode Test` and the new strict suite gate discover only `pqc_model`. The two `topic-selection` tests remain outside that discovery. This is a real coverage limitation if a reported total is described as all repository tests, and is acceptable only when the model-suite scope is stated. This reviewer observed 147 model test cases by discovery during concurrent edits; no whole-suite success is claimed. Legacy modules are also runtime dependencies (`pqc_wire.py` is imported by fixtures/demo), so their separate tests remain relevant.

## Finding 7: campaign exit status

Confirmed actual defect at audit time: `evaluate_v1.main` returned nonzero only for `execution_failures`, ignoring nonzero `model_mismatches` and `observer_disagreements`. This affects direct module invocation and PowerShell Evaluate mode. The Makefile's subsequent `scripts/check_suite.py --campaign ...` gate already rejects such summaries.

Fresh isolated reproduction (synthetic return value, no TLS campaign): patch `evaluate_v1.evaluate` to return `{'summary': dict(status='completed', rows=1, execution_failures=0, model_mismatches=1, observer_disagreements=1)}`, patch `sys.argv` to `['evaluate_v1']`, then call `main()`. Observed CLI return: **0**; `campaign_ok(summary)`: **False**. This demonstrates CLI acceptance behavior, not an observed model discrepancy in a real campaign.

The coordinator added two CLI regression methods during this audit. Focused command `python -m unittest pqc_model.test_toolchain pqc_model.test_portable_paths pqc_model.test_suite_gate pqc_model.test_evaluate_v1 -v` ran **25 tests**, with **two failing subtests** in `test_cli_rejects_mismatches_and_observer_disagreements` (one for each ignored field), zero skips. Remaining focused tests passed. A later implementation fix may supersede this result.

## Postrepair independent recheck

The coordinator subsequently repaired `evaluate_v1.main` and `run.ps1`. This reviewer read their actual diff against commit `1157a98` and reran the same focused command: **25 tests passed, zero failures/errors/skips**. All eight combinations of the three binary failure counters were additionally exercised through the CLI boundary with synthetic campaign returns; each returned failure exactly when at least one counter was nonzero. Expected seeded VIOLATION verdicts remain accepted when all counters are zero. This supersedes the initial finding 7 defect and its red test result above; no unresolved defect in this repair was established.

`run.ps1` now accepts `PQC_PYTHON`, otherwise discovers python3/python paths while excluding WindowsApps paths, and Test delegates to the strict gate. An independent temporary interpreter probe observed arguments `-B|scripts/check_suite.py` and verified that interpreter exit 7 propagated as runner exit 7. This is an invocation/exit propagation probe, not a TLS-capability test. The strict gate's skip rejection was independently covered by the passing focused gate tests. The previous hardcoded Python default is therefore removed; the historical Sandbox and old pilot path limitations and model-only discovery scope remain. Explicit interpreter selection is still necessary when discovery cannot identify the intended TLS-capable interpreter. No extra source changes were made by this reviewer.

## Initial fixture cleanup repair recheck

The actual diff against `1157a98` confirms an additional original defect: `_initialize_operation` discarded the boolean returns of initial relay close and server pause. The repair aggregates both outcomes, preserves exceptions in `errors`, and refuses initialization before policy/listener reuse when cleanup is unsuccessful. This reviewer read the changed function and regression test independently. `python -m unittest pqc_model.test_audit_runtime.RuntimeAuditTests -v` passed **6 tests**, zero skips/errors/failures. Independent synthetic probes covered relay False, server False, relay exception, server exception, and both exceptions. All five refused initialization, attempted both cleanup actions, avoided policy creation, and preserved the expected number of exception diagnostics. The constructor's existing exception path calls `close()` and rethrows; the repair does not turn failed cleanup into successful allocation. No unresolved defect in these False/exception semantics was established. These are controlled unit probes, not a reproduced organic resource failure or live TLS execution.

## Original file coverage and limits

Full bodies read: `pqc_model/toolchain.py`, `fixtures_v1.py` (recovered the latter portion after a truncated aggregate read), `demo.py`, `client.py`, `policy.py`, `evaluate_v1.py`, `run.ps1`, `scripts/check_suite.py`; tests `test_toolchain.py`, `test_suite_gate.py`, `test_portable_paths.py`, `test_evaluate_v1.py` (including concurrent CLI additions), `test_controller_v1.py`, `test_milestone1.py`, `test_plaintext_v1.py`, `test_audit_runtime.py`, `test_recovery_policy_block.py`, `test_security_gates.py`, `test_plaintext_framing.py`, and both legacy test files. Supporting complete reads: Makefile, Dockerfile, compose.yaml, Windows Sandbox XML, baseline review. Legacy pilot paths were located by search; their full bodies were not audited. Controller internals, TLS server internals and observer internals were outside this assigned recheck and are not represented as fully reviewed here. The static deployment reads do not establish a successful container build.

One auxiliary discovery attempt reused a unittest loader after model discovery and raised `ImportError` for the legacy directory because its retained top-level directory differed; it was not a product runtime failure. No live TLS tests, actual campaigns, Linux executions, external-source verification or complete repository test run were performed by this reviewer. Seeded unsafe arms and shared observer assumptions remain research limitations; they are not deployed vulnerability findings.
