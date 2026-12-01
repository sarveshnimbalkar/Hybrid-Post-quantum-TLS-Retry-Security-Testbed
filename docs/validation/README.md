# Validation and limits of results

Run commands from the repository root. Tests use `unittest`; live controls need the [recorded MSYS binaries](../fixtures/README.md). Some live classes skip when those files are absent, so a successful exit with skips is not proof the TLS controls executed.

```powershell
& C:\msys64\mingw64\bin\python.exe -m unittest discover -s pqc_model -t . -p "test_*.py" -v
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_controller_v1 pqc_model.test_recovery_v1 -v
& C:\msys64\mingw64\bin\python.exe -m pqc_model.fixtures_v1
& C:\msys64\mingw64\bin\python.exe -m pqc_model.evaluate_v1 --bound 1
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

The [campaign runner](../../pqc_model/evaluate_v1.py) freezes model predictions before TLS execution and saves manifest, results, progress, summary and reports. Compare observed labels and execution/fault coverage separately: scheduled faults may never execute after an earlier stop, and an untriggered fault is not covered. CLI exit status alone is insufficient to establish model agreement; inspect summary mismatch/failure fields and per-row evidence.

No suite totals or campaign results are asserted here without a corresponding current run artifact. Source implementation exists for P1–P4; integration validation and review are tracked in IMPLEMENTATION.md (not included in this source-only checkout) and the main [README](../../pqc_model/README.md). Historical verification.json (not included in this source-only checkout) and earlier run directories apply to their recorded source hashes, not automatically to current source.

The finite bounds are local synthetic coverage, not exhaustive TLS verification. RSA certificate authentication, one curl/backend combination, serial loopback execution and one fixed request format limit generality. Model agreement is not independent experimental reproduction, proof of novelty or a guaranteed security result. Docker/Compose, cross-stack replication and paper preparation remain deferred.
