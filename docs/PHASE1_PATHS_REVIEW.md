# Phase 1 legacy paths review

## Scope and behavior

The legacy retry and hardened pilots now use the existing portable `pqc_model.toolchain.discover_tool` implementation: `PQC_CURL` / `PQC_OPENSSL` overrides, then advertised PATH installations, with no fixed host installation. Direct script launch bootstraps the repository import location relative to the script and restores `sys.path` afterward. Discovery does not launch binaries. The retry pilot's pre-existing execution and artifact creation on import remain; the hardened pilot remains importable without starting an experiment.

The optional `deployment/research-offline.wsb` is now explicitly a mapping-free example template. Generate the actual configuration with:

```powershell
python deployment/generate_sandbox.py --source . --tools D:/TLS --output artifacts/research-offline.wsb
```

Both host directories are required and validated before writing output. XML encoding handles spaces and ampersands. The generated mappings are read-only, with fixed guest locations `C:/ResearchSource` and `C:/ResearchTools`; the guest locations are intentional Windows Sandbox paths, not host assumptions. Network and redirection restrictions are retained. Select the actual tool executables using the PQC environment overrides inside Sandbox. Offline dependencies and a suitable interpreter still need provisioning.

## Red / green checks

Read and applied the installed systematic-debugging and test-driven-development skills. Root cause was directly verified: both pilot certificate subprocesses selected the literal fixed OpenSSL installation instead of a supplied override.

Added `topic-selection/test_portable_paths.py` before implementation. The corrected baseline probe failed for both pilots because captured certificate commands used the fixed executable instead of the explicit override; the first hardened probe initially failed for an incomplete copied fixture and was corrected before implementation. Generator XML round-trip initially failed because the generator did not exist. During implementation the test caught an invalid XML comment containing double hyphens; the comment was corrected. The invalid-host guard test initially passed merely because the generator did not exist, so its baseline result is not evidence of red/green discrimination for that guard.

A separate import-side-effect regression failed after the initial bootstrap implementation mutated `sys.path`; restoring the original search path made it pass. It also checks no artifacts are created by hardened import.

Final focused command:

```powershell
C:/msys64/mingw64/bin/python.exe -B -m unittest discover -s topic-selection -p 'test*.py'
```

Result: **21 tests passed, zero skips, 3.498 seconds**. This includes the existing evidence and wire tests, plus four new portability tests. The subprocess-boundary probes intercept certificate execution, so they demonstrate selection behavior, not complete new TLS experiments. Existing native/PATH discovery behavior is covered by the existing toolchain suite, not independently reimplemented here.

## Full-suite attempt and limits

An initial `python -B scripts/check_suite.py` used the default Store Python rather than the intended MSYS interpreter and ran while sibling agents were editing shared files: **154 tests, 18 failures, one error, 34.983 seconds**. This is a failed mixed-state check, not a clean baseline or a passing validation claim. Live output included TLS handshake failures; evidence-schema errors and report-link assertions also occurred during concurrent changes. No attribution of these failures to this scope is established. The parent agent will run the consolidated full suite with the intended interpreter after integration.

Failures by test name:

- `pqc_model.test_audit_runtime.OwnedPayloadLiveTests.test_literal_at_and_newline_payload_round_trip`
- `pqc_model.test_comparison_v1.ComparisonTests.test_report_escapes_and_links_only_existing_evidence`
- `pqc_model.test_comparison_v1.ComparisonTests.test_report_links_survive_directory_move_and_escape_url_characters`
- `pqc_model.test_controller_v1.ControllerTests.test_actual_handshake_reset_then_strict_retry`
- `pqc_model.test_controller_v1.ControllerTests.test_approved_backup_after_zero_receipt`
- `pqc_model.test_controller_v1.ControllerTests.test_guard_blocks_classical_after_fault`
- `pqc_model.test_controller_v1.ControllerTests.test_rejected_backup_sends_nothing`
- `pqc_model.test_controller_v1.ControllerTests.test_seeded_classical_after_fault_is_violation`
- `pqc_model.test_controller_v1.ControllerTests.test_serverhello_drop_then_retry`
- `pqc_model.test_controller_v1.ControllerTests.test_three_attempt_bound_uses_fresh_connections`
- `pqc_model.test_milestone1.LiveTLSControls.test_positive_hybrid_receipt`
- `pqc_model.test_milestone1.LiveTLSControls.test_untrusted_ca_rejected`
- `pqc_model.test_milestone1.LiveTLSControls.test_wrong_hostname_rejected`
- `pqc_model.test_plaintext_v1.PlaintextBoundaryTests.test_disallowed_group_blocks_before_invocation_and_mapping_is_one_use`
- `pqc_model.test_plaintext_v1.PlaintextBoundaryTests.test_real_hybrid_and_approved_compatibility_cases` (both hybrid and compat subtests)
- `pqc_model.test_recovery_policy_block.RecoveryPolicyBlockTests.test_approved_classical_backup_is_reported_as_a_zero_receipt_policy_block`
- `pqc_model.test_security_gates.LiveTransportGateTests.test_transport_cannot_allocate_retry_after_positive_receipt`

Error: `pqc_model.test_provenance.ProvenanceTests.test_environment_extension_validated_and_legacy_fixture_preserved` (`ValueError: missing or unknown fields`).

No Sandbox VM was launched, and no new Linux execution was performed for this scope. Existing historical results in PHASE1_STATUS.md remain historical evidence. No tests were removed, and no commit or push was performed.
