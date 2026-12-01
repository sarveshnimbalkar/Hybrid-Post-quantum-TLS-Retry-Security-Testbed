# Inputs and operation identity

This part creates synthetic request bytes and freezes the identities used throughout a local run. It is implemented by [operation.py](../../pqc_model/operation.py), [policy.py](../../pqc_model/policy.py) and the bounded scripts in [generator_v1.py](../../pqc_model/generator_v1.py).

`Operation.create()` returns a frozen dataclass with a UUID hex operation ID and a UTF-8 JSON payload containing that ID and a harmless message. `payload_sha256` hashes the actual bytes; `acknowledgement` contains exactly the operation ID and payload hash. The server requires those exact bytes, not just a matching URL.

`make_operation_record(operation, policy, registry, primary_id, backup_ids=())` binds payload length/hash to the original policy and registry hash. `OperationContextV1` freezes that record and `validate_payload()` rejects changed identity, length or digest before transport. V1 payloads are 1–4096 bytes and only `synthetic-v1` data is authorized.

Controller input is a dictionary with `tokens` and optional `arm`. Tokens are `HS`, `HR`, `HD`, `CS`, `CR`, `CD`: H/C select hybrid/classical groups; S/R/D select normal forwarding, ClientHello reset or final ServerHello drop. Bounds are 1–3 attempts; recovery uses exactly a two-attempt policy. Generated core scripts prune any non-final S. Handwritten controller scripts can include a suffix after S, but positive receipt stops execution and leaves it unexecuted.

From the repository root:

```powershell
& C:\msys64\mingw64\bin\python.exe -c "from pqc_model.operation import Operation; o=Operation.create(); print(o.operation_id, o.payload_sha256, o.acknowledgement)"
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_contract_v1 pqc_model.test_generator_v1 -v
```

These are synthetic local experiment inputs, not a user upload API or production message format. See [policy](../policy/README.md), [controller](../controller/README.md), and [model](../model/README.md).
