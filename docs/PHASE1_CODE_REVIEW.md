# Phase 1 portability code review

Independent review against Git HEAD `eb351509c833cc43cc50ac1e3c60827b5cceaf58` in `.publish-code`. Review performed 2026-12-01. Scope: current portability changes, not a review of all prior implementation. Applicable instructions: parent AGENTS.md and combined-code-audit review-first guidance. This is one independent read-only code review with a report artifact, not a completed EGM convergence loop or full specification/security audit. No production files were edited by this reviewer.

## Coverage

Read the complete tracked diff in policy.py, demo.py, fixtures_v1.py and test_milestone1.py; new toolchain.py, test_portable_paths.py, test_toolchain.py, scripts/check_suite.py and test_suite_gate.py; Dockerfile, compose.yaml, Makefile, .dockerignore and Linux workflow. Followed live trust handling into client._attempt and RecoveryManager initialization/backup selection. Read current Linux/Windows suite log endings and TOOLCHAIN_REVIEW.md. Parent was updating container/configuration files concurrently; this report does not freeze their hashes or attest a later final artifact.

## Findings

No material implementation defect substantiated in the reviewed portability changes.

Documentation drift: TOOLCHAIN_REVIEW.md records intermediate Windows failures and says Linux execution remains unverified. Those statements describe its earlier subtask state but are stale if read as final repository status: current retained `docs/baseline/linux/pqc-linux-portable.log` and `docs/baseline/windows-portable.log` each end with 145 tests and OK. Preserve the intermediate history, but label it historical and link the current evidence. This is a documentation issue, not a failing current suite.

## Requirement checks

Offline endpoint validation now uses foreign-host path syntax without filesystem resolution; it preserves original path strings and canonical hashes. Relative, drive-relative and parent-traversal examples are rejected. It deliberately no longer claims foreign files exist or match recorded bytes. Live validation retains native absolute/resolved-path checks, regular-file reads and SHA256 comparison. Client._attempt still reads native trust bytes, verifies their frozen hash, writes an owned copy and rechecks the copy before invoking curl. RecoveryManager defaults to check_files=True. Existing loopback/synthetic-only constraints remain unchanged by this diff.

Tool selection respects explicit PQC_CURL/PQC_OPENSSL overrides, then filesystem-discovered executable candidates; Windows curl has a documented MSYS preference. The chosen binary is not evidence of TLS capability: existing live backend/version/group checks remain authoritative. Import-time constants require a new process or explicit arguments after environment changes. Synthetic discovery tests demonstrate path selection, not execution of those fixtures. run.ps1 retains a fixed MSYS interpreter default outside this scoped Python portability change.

Suite gate rejects failures, errors, skips and an empty suite. Campaign gate requires completed status, positive integer row count, and zero integer execution-failure/model-mismatch/observer-disagreement counts. Expected seeded VIOLATION verdicts do not fail that gate. It trusts producer summary fields; it is not independent recomputation of campaign evidence. Makefile demo runs a small bound-1 campaign plus the gate; campaign uses configurable bound/repeats. Compose disables runtime external networking and drops capabilities. Container source/base/action pins and checksum verification improve repeatability; apt packages and ubuntu-latest remain moving inputs. This is a reproducible workflow proposal with bounded evidence, not bit-for-bit reproducibility or a security guarantee.

## Verification evidence

Reviewer executed on Windows with the intended MSYS interpreter:

`C:/msys64/mingw64/bin/python.exe -m unittest pqc_model.test_portable_paths pqc_model.test_toolchain pqc_model.test_suite_gate -v`

Observed exit 0; 18 tests passed, no skips, 0.178 seconds. This independently exercises portable path/live CA tamper tests, discovery behavior and real unittest gate outcomes.

The two retained full-suite logs each report 145 passing tests without skips (Linux 35.524 seconds; Windows 37.232 seconds). These are inspected parent-produced evidence, not independent reviewer reruns or proof of container execution. Earlier red baselines remain historical evidence and were not rewritten.

## Limits and deferred checks

This reviewer did not build/run Docker, execute GitHub Actions, independently verify release checksums against remote primary sources, run the entire campaign, or rerun the complete suite. No Docker/CI success is claimed here. Parent must record actual build/CI results or explicitly report their absence. Finite unit tests and successful retained runs do not establish zero defects, exhaustive platform support or guaranteed reproduction. No native full spec-to-code workflow, threat-model workflow or broader security audit was executed.
