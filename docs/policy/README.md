# Frozen policy and endpoint authorization

[policy.py](../../pqc_model/policy.py) owns canonical JSON hashing, strict schema validation and frozen runtime configuration. It uses the Python standard library. Unknown/missing fields, wrong scalar types (including bool as an integer), duplicate endpoint IDs and changed content hashes are rejected with `ValueError`.

| API | Responsibility |
|---|---|
| `canonical_hash(value)` | SHA-256 of sorted-key compact UTF-8 JSON; non-finite numbers and unsupported JSON values fail |
| `make_policy(allow_classical=False, max_attempts=1, mode="core")` | Build and validate a content-addressed `policy/v1` |
| `validate_policy`, `validate_registry`, `validate_operation` | Check exact versioned schemas and operation bindings |
| `validate_attempt(policy, endpoint, requested_groups)` | Check endpoint authorization and ordered group membership before invocation |
| `OperationContextV1` | Freeze record and bind actual payload bytes |
| `TransportMappingV1` | Bind operation/attempt/endpoint to a live fixture route and consume its in-process capability once |
| `AttemptConfigV1` | Freeze policy snapshot, canonical group tuple, absolute binary/output paths and mapping |

Strict policy allows only `X25519MLKEM768`. Compatibility must be selected when creating the operation and permits that group followed by `X25519`. Both require fresh TLS 1.3 transport checks, CA verification, hostname verification and synthetic data. Core policies allow 1–3 attempts; recovery requires exactly two. Group changes after failure cannot change the original policy used by evidence assessment.

Registry endpoints are literal `127.0.0.1` routes with exact ASCII DNS hostnames, ports, role, priority, CA path/hash and authorized policy/data class lists. `validate_registry(..., check_files=False)` is an offline schema check; live transport additionally verifies trust-file bytes. A serialized mapping cannot establish listener identity: the fixture capability checks live sockets, relay upstream, registry and one-use state.

The [backup configuration](../../pqc_model/config/authorized_backups.v1.json) is an endpoint-role template, not live authorization. Fixtures bind listeners and create the actual registry. See [fixtures](../fixtures/README.md) and [recovery](../../pqc_model/docs/recovery/README.md).

```powershell
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_contract_v1 -v
```

The contract (not included in this source-only checkout) records the design; current code and test evidence determine implemented behavior.
