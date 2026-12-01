# Validation and limits of results

Run commands from the repository root with a capable Python/TLS interpreter (`python3` may be your command). Live controls need the [discovered or explicitly selected tools](../fixtures/README.md). Set `PQC_CURL` and `PQC_OPENSSL` before starting Python when needed. Direct unittest discovery can skip unavailable live controls; the strict suite gate below rejects failures, errors, skips and an empty suite. A skipped test does not establish that its TLS control executed.

```powershell
python scripts/check_suite.py
python -m unittest pqc_model.test_controller_v1 pqc_model.test_recovery_v1 -v
python -m pqc_model.fixtures_v1
python -m pqc_model.evaluate_v1 --bound 1 --output artifacts/demo
python scripts/check_suite.py --campaign artifacts/demo/summary.json
```

| Tests | What they check |
|---|---|
| [test_contract_v1.py](../../pqc_model/test_contract_v1.py) | Exact policy/evidence schemas, immutable bindings, mutation refusal, golden labels and separation of expected labels |
| [test_hrr_evidence.py](../../pqc_model/test_hrr_evidence.py) | Conflicting HRR/final groups rejected by both observers and execution comparison; cookie-only/matching HRR and failed-handshake controls |
| [test_m1_provenance.py](../../pqc_model/test_m1_provenance.py) | File/record binding, exact source-byte hashes, JSON type distinctions and malformed-source rejection for legacy imports |
| [test_recovery_policy_block.py](../../pqc_model/test_recovery_policy_block.py) | Approved but policy-disallowed backup retains one plan and no-send policy-block verdict |
| [test_plaintext_framing.py](../../pqc_model/test_plaintext_framing.py) | Both handlers reject inconsistent Content-Length while preserving receipt accounting |
| [test_raw_capture_v1.py](../../pqc_model/test_raw_capture_v1.py) | Full raw relay fields/reset outcomes are saved, manifested and retained across attempts |
| [test_plaintext_v1.py](../../pqc_model/test_plaintext_v1.py) | Live partial headers/body, malformed input, incomplete timeout capture, handshake zero lifecycle, group guard and mapping reuse |
| [test_fault_v1.py](../../pqc_model/test_fault_v1.py) | Fragment buffering, HRR distinction, size bounds, live reset/drop placement and transparent forwarding |
| [test_controller_v1.py](../../pqc_model/test_controller_v1.py) | Live retry stop gates, seeded unsafe control and approved/rejected backup flow |
| [test_recovery_v1.py](../../pqc_model/test_recovery_v1.py) | Nonce binding, expiry, replay, input/CA mutations, clock rollback, racing consumption and bounded CLI input |
| [test_generator_v1.py](../../pqc_model/test_generator_v1.py) | Enumeration, pruning, model transitions and frozen prediction inputs |
| [test_comparison_v1.py](../../pqc_model/test_comparison_v1.py) | Observer inputs/labels, shared evidence hashes, expected-label separation and report escaping |
| [test_milestone1.py](../../pqc_model/test_milestone1.py), [test_failure_evidence.py](../../pqc_model/test_failure_evidence.py) | Legacy positive/negative TLS controls and preservation of diagnostics through failures |

The [campaign runner](../../pqc_model/evaluate_v1.py) freezes model predictions before TLS execution and saves manifest, results, progress, summary and reports. Compare observed labels and execution/fault coverage separately: scheduled faults may never execute after an earlier stop, and an untriggered fault is not covered. The current evaluator CLI fails on execution failures, model mismatches or observer disagreements. Expected seeded VIOLATION labels are valid controls. The separate campaign gate additionally requires completed status and a positive row count. Both summary-based checks trust producer fields; inspect per-row evidence for the actual receipt and fault witnesses.

Retained [Phase 0 baseline evidence](../BASELINE.md) and [Phase 1 native status](../PHASE1_STATUS.md) identify their recorded sources and environments. They are not fresh measurements of later source edits. The suite gate discovers `pqc_model`, not the separate legacy `topic-selection` tests. Unit tests, recorded runs and implementation presence are distinct evidence.

The finite bounds are local synthetic coverage, not exhaustive TLS verification. RSA certificate authentication, one curl/backend combination, serial loopback execution and one fixed request format limit generality. Model agreement is not independent experimental reproduction, proof of novelty or a guaranteed security result. Docker/Compose and CI configuration exist, but their execution remains unverified in the retained status. Cross-stack replication and paper preparation remain deferred.
