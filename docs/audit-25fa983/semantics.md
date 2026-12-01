# Semantics audit of 25fa983

Independent read-only source review, 2026-12-02. No production files changed. Audit documentation is the only output written into this checkout.

## Result

No new actionable runtime correctness defect established in the reviewed scope. This is bounded evidence, not a proof that no bugs exist. The accepted shared witness implementation, deliberate seeded arm, body-only legacy coverage and later research phases are not findings.

## Coverage

Read production logic in `pqc_model/evidence_v1.py`, `report_v1.py`, `policy.py`, `model_v1.py`, `generator_v1.py`, and `evaluate_v1.py`, including exact schema validation, canonical hashes, authorization/operation references, immutable runtime snapshots, lifecycle aggregation, HRR consistency, requested versus observed groups, receipt, completion, prediction enumeration, execution comparison, report escaping and CLI exit semantics.

Read relevant test logic in `test_contract_v1.py`, `test_audit_semantics.py`, `test_comparison_v1.py`, `test_generator_v1.py`, `test_evaluate_v1.py`, `test_hrr_evidence.py`, `test_security_gates.py`, `test_provenance.py`, and `test_failure_evidence.py`. Initial batched output was truncated; follow-up reads covered the central evidence lifecycle and focused test files. The full repository, every large generated fixture row, and producer modules outside the named scope were not independently audited here.

Checked current claim boundaries in `pqc_model/README.md`, `docs/evidence/README.md`, `docs/reporting/README.md`; searched related documentation for provenance, mismatch and lifecycle claims. Their distinction between predictions, synthetic fixtures and measured transfers is explicit. The README correctly says source/binary hashes are attribution and do not pin all dynamic libraries. No independent experimental reproduction is claimed by the observer comparison.

## Verification

Verified checkout HEAD: `25fa983`.

From the repository root:

```powershell
& C:/msys64/mingw64/bin/python.exe -m unittest pqc_model.test_hrr_evidence pqc_model.test_audit_semantics pqc_model.test_contract_v1 pqc_model.test_comparison_v1 pqc_model.test_generator_v1 pqc_model.test_evaluate_v1
```

Observed: **52 tests, 0.395 seconds, OK, no skips**. These are offline semantics tests; this reviewer did not rerun a live TLS campaign. An earlier subset ran 48 tests successfully in 0.673 seconds. Golden inputs are explicitly synthetic placeholders.

## Nonblocking observations and limitations

### Cross-source timestamps are not independently reconciled

Priority: informational; not promoted to a runtime bug. Preconditions: a caller supplies or edits normalized evidence directly. `_ordered` checks time order within each server/controller sequence, and controller checks compare controller sequence numbers; neither observer establishes a shared-clock envelope between server activity and controller start/finish.

Minimal scratch reproduction (no files modified):

```python
from pqc_model.test_contract_v1 import golden_case
from pqc_model.report_v1 import compare_observers
b = golden_case()['bundle']
for e in b['attempts'][0]['server']['events']:
    e['monotonic_ns'] += 10**18
r = compare_observers(b)
print(r['operation-v1']['safety'], r['per-connection-v1']['safety'])
```

Verified using the named interpreter: `PASS PASS`; server accept time was `1000000000000001000`, controller finish time `1002`. This establishes an offline consistency-check limit only. The hand-authored golden timing is not a measured real clock trace; this mutation does not demonstrate that the actual producer mixes sessions, that live policy release is bypassed, or that plaintext was sent insecurely. Shared-origin time reconciliation would need a documented timing contract and producer review before treating this as a required invariant.

### Coverage comparison is narrower than the full verdict

`compare_execution` validates structural schema and token/execution/fault details, while lifecycle/receipt consistency is evaluated separately by observers. `test_unexecuted_suffix_is_retained` deliberately supplies inconsistent started/block metadata and tests only the coverage result. A positive coverage result alone must not be read as a passing evidence verdict. The campaign records expected-label comparisons and observer comparisons separately, and its CLI rejects nonzero mismatch/disagreement/failure counters. No new whole-campaign false acceptance was established.

### Provenance is normalized attribution, not artifact authentication

`validate_bundle` verifies manifest/hash formats and bindings without reading the archived paths. It does not recompute raw files, regenerate normalized evidence, or attest producer identity. This matches its without-I/O contract. This audit did not authenticate the committed sample against all retained raw files, reproduce container image identity, or verify every dynamic library. No raw-artifact provenance claim beyond that boundary is supported by this review.
