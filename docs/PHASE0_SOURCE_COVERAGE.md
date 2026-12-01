# Phase 0 source coverage: assigned tests, fixtures, and legacy sources

This report records an independent source read of the working tree on 2026-12-01. It records source coverage plus the focused regression execution described below. Each path below was read through EOF using bounded per-file tool output. An initial aggregate output was truncated; affected runtime material was subsequently reread. Files outside the explicit list are not claimed as covered by this reviewer. Concurrent work changed run.ps1 during the read; the final 33-line version was read in full.

## Fully read paths

Runtime and model sources:

- `pqc_model/fixtures_v1.py`
- `pqc_model/fault_proxy.py`
- `pqc_model/generator_v1.py`
- `pqc_model/model_v1.py`
- `pqc_model/operation.py`
- `pqc_model/recovery.py`
- `pqc_model/demo.py`

All tracked Python test sources:

- `pqc_model/test_audit_runtime.py`
- `pqc_model/test_audit_semantics.py`
- `pqc_model/test_comparison_v1.py`
- `pqc_model/test_contract_v1.py`
- `pqc_model/test_controller_v1.py`
- `pqc_model/test_evaluate_v1.py`
- `pqc_model/test_failure_evidence.py`
- `pqc_model/test_fault_v1.py`
- `pqc_model/test_generator_v1.py`
- `pqc_model/test_hrr_evidence.py`
- `pqc_model/test_m1_provenance.py`
- `pqc_model/test_milestone1.py`
- `pqc_model/test_plaintext_framing.py`
- `pqc_model/test_plaintext_v1.py`
- `pqc_model/test_portable_paths.py`
- `pqc_model/test_raw_capture_v1.py`
- `pqc_model/test_recovery_policy_block.py`
- `pqc_model/test_recovery_v1.py`
- `pqc_model/test_security_gates.py`
- `pqc_model/test_suite_gate.py`
- `pqc_model/test_toolchain.py`
- `topic-selection/test_pqc_evidence.py`
- `topic-selection/test_pqc_wire.py`

Legacy experiment sources:

- `topic-selection/pqc_evidence.py`
- `topic-selection/pqc_hardened_pilot.py`
- `topic-selection/pqc_loop_runner.py`
- `topic-selection/pqc_retry_pilot.py`
- `topic-selection/pqc_wire.py`

Tracked executable scripts outside those Python modules:

- `pqc_model/run.ps1`
- `scripts/check_suite.py`

## Review findings and unresolved questions

1. Confirmed and corrected: `OperationServices._initialize_operation` discarded the Boolean results of its initial relay close and server pause. A focused offline regression reproduced both False-return cases proceeding without the required rejection. The fix runs both actions, preserves failure in `cleanup_ok`, records exceptions, and raises before constructing operation services or allowing an attempt. This is an initialization robustness correction demonstrated with controlled cleanup failures, not a discovered TLS attack.
2. `scripts/check_suite.py` discovers only `pqc_model`. Consequently the two tracked legacy test modules are absent from that strict gate. This is an observable coverage boundary, not proof that they are never run elsewhere. If the acceptance claim includes all repository tests, a separate legacy invocation or combined discovery is needed.
3. The requested `fault_v1.py` does not exist among tracked sources; the actual fault implementation is `pqc_model/fault_proxy.py`, read in full.

## Accepted scope limits rather than discovered vulnerabilities

- Legacy retry/hardened pilots use fixed Windows MSYS binary paths. The current model tests expect portable tool discovery elsewhere; this reader did not inspect that implementation. Historical pilot portability is not evidence of a current security defect.
- `pqc_retry_pilot.py` performs setup and experiments at import time. It is an executable historical experiment, not a safely importable library; no import was performed in this review.
- The legacy observer deliberately sees plaintext ServerHello only. It does not prove authentication, application delivery, or lack of resumption by itself; its module docstring states those limits.
- The legacy evidence oracle consults `expected.transition` to impose additional transition checks, while expected groups/statuses are diagnostic only. Thus a blanket statement that every legacy expected field is verdict-independent would be too broad. This is separate from the current v1 external-label design.
- The generator/model explicitly describe finite predictions under assumptions; test assertions and frozen prediction hashes are not independent live TLS reproductions. Seeded unsafe arms and injected transport failures remain controls, not discovered deployed attacks.
- Live controls were read but not executed by this reviewer. They have tool availability skip conditions; source presence does not establish successful execution or PQ-capable backend availability.

## Coverage boundary

No coverage claim is made here for `client.py`, `controller.py`, `policy.py`, `evidence_v1.py`, `evaluate_v1.py`, `report_v1.py`, `tls_server.py`, `toolchain.py`, `__init__.py`, JSON fixtures, documentation, or non-source artifacts. Other reviewers must supply those portions of the whole-repository read.

## Focused cleanup regression: observed red and green

The new `RuntimeAuditTests.test_initial_cleanup_failure_stops_initialization_and_attempt_allocation` injects a False result independently at the initial relay close and server pause. It asserts that both cleanup actions run, setup does not advance, cleanup remains failed, and later allocation is rejected.

- Red command: `python -B -m unittest pqc_model.test_audit_runtime.RuntimeAuditTests.test_initial_cleanup_failure_stops_initialization_and_attempt_allocation -v`. Observed exit 1, `Ran 1 test in 0.016s`, `FAILED (failures=2)`; both resource subtests failed with `ValueError not raised` before the implementation change.
- Green command: `python -B -m unittest pqc_model.test_audit_runtime.RuntimeAuditTests -v`. Observed exit 0, `Ran 6 tests in 0.089s`, `OK` after the minimal initialization change.
- An earlier draft of the red test produced two mismatched-message failures from incomplete downstream test doubles and one expected injected OSError. Those drafts were corrected before the meaningful red run above; they are not evidence of the bug by themselves.
- Full-suite and live TLS verification are pending parent coordination; no full-suite success is claimed here.
