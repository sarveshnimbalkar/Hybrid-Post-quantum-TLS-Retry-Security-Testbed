# Core package

[Project home](../README.md) / Core package

This directory contains the experiment runtime and its regression tests.
Run commands from the repository root; use the
[setup guide](../docs/REPRODUCIBILITY.md) rather than invoking files directly.

## Code map

| Responsibility | Main files |
| --- | --- |
| Request identity and original policy | [operation.py](operation.py), [policy.py](policy.py) |
| Bounded predictions and scenario generation | `model_v1.py`, `model_v2.py`, `generator_v1.py`, `generator_v2.py` |
| curl transport and local TLS services | [client.py](client.py), [tls_server.py](tls_server.py), [fixtures_v1.py](fixtures_v1.py) |
| Relay and selected handshake faults | [wire.py](wire.py), [fault_proxy.py](fault_proxy.py) |
| Operation-level retry control | [controller.py](controller.py) |
| Multi-client invocation and runtime | [clients_v3.py](clients_v3.py), [runtime_v3.py](runtime_v3.py) |
| Evidence validation and classification | `evidence_v1.py`, `evidence_v2.py`, `evidence_v3.py` |
| Offline parser and repeat statistics | [observer_v4.py](observer_v4.py), [statistics_v4.py](statistics_v4.py) |
| Campaigns and reports | `evaluate_v1.py`, `evaluate_v2.py`, `evaluate_v3.py`, `report_v1.py` |
| Optional recovery compatibility import | [recovery.py](recovery.py) → [contrib implementation](../contrib/recovery/README.md) |

Read the [architecture](../docs/ARCHITECTURE.md) for data flow and the
[technical reference](../docs/REFERENCE.md) for v1 APIs, evidence rules, and
focused test commands. [Add a scenario](../docs/HOWTO_ADD_SCENARIO.md) explains
the fixed v2/v3 corpora and versioning constraints.

Historical pilots live in `archive/topic-selection/`; they are separate from
the active wire observer. Generated runs, disposable keys, and local binaries
are not source. Test counts belong in source-specific
[verification records](../docs/PHASE5_STATUS.md), not in this package index.
