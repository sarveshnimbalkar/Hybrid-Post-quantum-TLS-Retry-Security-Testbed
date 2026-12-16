# Narrow lint exceptions

All exceptions below are line-specific. B905 calls explicitly use `strict=False` to retain truncation. Paths/lines reflect the original diagnostic location; comments and formatting can shift lines.

| File | Original line | Rule | Rationale |
|---|---:|---|---|
| `analysis/phase4/analyze_completed.py` | 46 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `analysis/phase4/eligible_unlinked.py` | 13 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `analysis/phase4/test_analyze_completed.py` | 22 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `analysis/phase4/test_eligible_unlinked.py` | 22 | B023 | Callback completes within this iteration before captured variables change. |
| `analysis/phase4/verify_completed.py` | 27 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 28 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 29 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 30 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 34 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 37 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 43 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 44 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 46 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 47 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `analysis/phase4/verify_completed.py` | 47 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `analysis/phase4/verify_completed.py` | 50 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 51 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `analysis/phase4/verify_completed.py` | 51 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `analysis/phase4/verify_completed.py` | 54 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 56 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `analysis/phase4/verify_completed.py` | 56 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `analysis/phase4/verify_completed.py` | 60 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase4/verify_completed.py` | 61 | S101 | The entry guard rejects optimized Python before these verification assertions. |
| `analysis/phase6/claim_records.py` | 50 | B023 | Callback completes within this iteration before captured variables change. |
| `analysis/phase6/figure_data.py` | 225 | B007 | Keep the descriptive table-name binding in this plotting-only iteration. |
| `analysis/phase6/figure_data.py` | 225 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `deployment/generate_sandbox.py` | 25 | S314 | Parse only the fixed source-controlled sibling Sandbox template. |
| `deployment/generate_sandbox.py` | 27 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `pqc_model/client.py` | 130 | S603 | Run the selected local TLS tool with explicit arguments and no shell. |
| `pqc_model/client.py` | 239 | S603 | Run the selected local TLS tool with explicit arguments and no shell. |
| `pqc_model/clients_v3.py` | 124 | S603 | Probe a locally resolved executable with fixed arguments and no shell. |
| `pqc_model/demo.py` | 97 | S603 | Run the selected local TLS tool with explicit arguments and no shell. |
| `pqc_model/demo.py` | 193 | S603 | Run the selected local TLS tool with explicit arguments and no shell. |
| `pqc_model/evaluate_v1.py` | 21 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evaluate_v3.py` | 78 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/evaluate_v3.py` | 78 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/evaluate_v3.py` | 81 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/evaluate_v3.py` | 420 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `pqc_model/evaluate_v3.py` | 421 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/evaluate_v3.py` | 423 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `pqc_model/evaluate_v3.py` | 423 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/evidence_v1.py` | 424 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `pqc_model/evidence_v1.py` | 428 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evidence_v1.py` | 464 | SIM102 | Keep nested evidence gates to preserve reviewable decision order. |
| `pqc_model/evidence_v1.py` | 524 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evidence_v1.py` | 730 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evidence_v2.py` | 60 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evidence_v2.py` | 174 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/evidence_v2.py` | 204 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `pqc_model/evidence_v3.py` | 374 | SIM103 | Keep explicit decision branches aligned with evidence checks. |
| `pqc_model/fault_proxy.py` | 24 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/fault_proxy.py` | 144 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/fixture_pin_v4.py` | 88 | S603 | Run the strictly resolved local OpenSSL path with fixed arguments and no shell. |
| `pqc_model/fixtures_v1.py` | 117 | S603 | Run the selected local TLS tool with explicit arguments and no shell. |
| `pqc_model/fixtures_v1.py` | 428 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/mutation_v4.py` | 72 | S603 | Run this interpreter on fixed test modules with arguments and no shell. |
| `pqc_model/observer_v4.py` | 44 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/observer_v4.py` | 112 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/prior_art_v4.py` | 36 | UP031 | Preserve the reference formatter and its exact byte representation. |
| `pqc_model/prior_art_v4.py` | 125 | S603 | Run local Git or the digest-reviewed parser with arguments and no shell. |
| `pqc_model/prior_art_v4.py` | 126 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/prior_art_v4.py` | 183 | S603 | Run local Git or the digest-reviewed parser with arguments and no shell. |
| `pqc_model/repeat_v4.py` | 468 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `pqc_model/repeat_v4.py` | 469 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/repeat_v4.py` | 474 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `pqc_model/repeat_v4.py` | 475 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/repeat_v4.py` | 477 | S603 | Run local Git for repository binding checks with arguments and no shell. |
| `pqc_model/repeat_v4.py` | 477 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/report_v1.py` | 132 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/report_v1.py` | 354 | C901 | Preserve historical/reference parser or classifier decision order; refactor separately with fixtures. |
| `pqc_model/runtime_v2.py` | 278 | SIM102 | Keep nested evidence gates to preserve reviewable decision order. |
| `pqc_model/test_awake_v4.py` | 12 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_awake_v4.py` | 21 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_evaluate_v1.py` | 101 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evaluate_v2.py` | 32 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evaluate_v2.py` | 67 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evaluate_v2.py` | 173 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_evaluate_v3.py` | 77 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_evaluate_v3.py` | 271 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluate_v3.py` | 272 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluate_v3.py` | 273 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluate_v3.py` | 278 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluate_v3.py` | 278 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluate_v3.py` | 278 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_evaluator_characterization.py` | 20 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evaluator_characterization.py` | 28 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evaluator_characterization.py` | 64 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evidence_v2.py` | 177 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evidence_v2.py` | 194 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evidence_v2.py` | 223 | S106 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_evidence_v3.py` | 20 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_execution_v3.py` | 27 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_execution_v3.py` | 40 | S105 | Scenario tokens describe synthetic faults, not credentials. |
| `pqc_model/test_failure_evidence.py` | 23 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_fixture_pin_v4.py` | 27 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_hrr_evidence.py` | 24 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_milestone1.py` | 97 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_model_v2.py` | 17 | B905 | Explicitly retain zip truncation on supported Python 3.11. |
| `pqc_model/test_plaintext_framing.py` | 29 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_plaintext_framing.py` | 37 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_plaintext_framing.py` | 37 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_plaintext_framing.py` | 39 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_plaintext_framing.py` | 41 | B023 | Callback completes within this iteration before captured variables change. |
| `pqc_model/test_provenance.py` | 94 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_provenance.py` | 128 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_repeat_v4.py` | 78 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_repeat_v4.py` | 183 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_repeat_v4.py` | 231 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_repeat_v4.py` | 280 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_runtime_v2_cleanup.py` | 37 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_runtime_v3.py` | 156 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_security_gates.py` | 113 | SIM117 | Keep explicit nested scopes for fixture and patch lifetimes. |
| `pqc_model/test_suite_gate.py` | 32 | S603 | Run this interpreter on the source-controlled suite gate without a shell. |
| `pqc_model/test_suite_gate.py` | 88 | S603 | Run this interpreter on the source-controlled suite gate without a shell. |
| `pqc_model/test_verifier_optimization.py` | 19 | S102 | Execute only source-controlled verifier code to test its optimization guard. |
| `pqc_model/test_wire_v2.py` | 110 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/tls_server.py` | 173 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/tls_server.py` | 303 | UP041 | On supported Python 3.11 socket.timeout aliases TimeoutError; preserve capture source. |
| `pqc_model/wire.py` | 172 | UP041 | On supported Python 3.11 socket.timeout aliases TimeoutError; preserve capture source. |
| `pqc_model/wire.py` | 224 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/wire.py` | 242 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `pqc_model/wire.py` | 259 | SIM105 | Keep explicit cleanup exception handling for capture lifecycle readability. |
| `scripts/build_phase3.py` | 79 | S603 | Run local hash-checked toolchains with argument lists and no shell. |
| `scripts/build_phase3.py` | 82 | S603 | Run local hash-checked toolchains with argument lists and no shell. |
| `scripts/build_phase3.py` | 85 | S603 | Run local hash-checked toolchains with argument lists and no shell. |
| `scripts/build_phase3.py` | 92 | S603 | Run local hash-checked toolchains with argument lists and no shell. |
| `scripts/build_phase3.py` | 104 | S603 | Run local hash-checked toolchains with argument lists and no shell. |
| `pqc_model/evaluate_v3.py` | 425 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/repeat_v4.py` | 471 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/repeat_v4.py` | 481 | S607 | Git is an intentional PATH dependency; arguments run without a shell. |
| `pqc_model/test_evaluator_characterization.py` | 22 | S106 | Scenario tokens describe synthetic faults, not credentials. |

## Remaining owned warnings

| File | Current line | Rule | Reason left open |
|---|---:|---|---|
| `pqc_model/client.py` | 26 | C901 | Active transfer/relay/server complexity needs a separately characterized refactor. |
| `pqc_model/fault_proxy.py` | 122 | C901 | Active transfer/relay/server complexity needs a separately characterized refactor. |
| `pqc_model/tls_server.py` | 212 | C901 | Active transfer/relay/server complexity needs a separately characterized refactor. |

## Independent review

Runtime extraction differential checks passed for 11 Go-client scenarios, including timeout, spawn errors, start failures, cleanup false/zero/None, cleanup exceptions and KeyboardInterrupt. Curl configuration construction remains a differential coverage gap. No introduced defect was identified.

Vulture framework findings are retained: TLS configuration attributes, HTTP handler overrides, server error callback, unittest discovery hooks and dynamically validated dataclass identity. `fixture_pin_v4.server_runtime` and `fixtures_v1.primary_server` lack repository callers/reads but may be compatibility surfaces; no deletion is justified in this behavior-preserving pass.

No file-wide rule exclusions were added.
