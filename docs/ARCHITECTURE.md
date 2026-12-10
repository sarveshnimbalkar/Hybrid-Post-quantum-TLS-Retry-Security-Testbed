# System architecture and workflow

For the architecture of **every roadmap phase (0–7)**, including clearly labelled
future work, read the [phase-by-phase architecture guide](PHASE_ARCHITECTURES.md).

```text
Bound + policy + synthetic request
               |
        Enumerate scenarios
               |
      Freeze/hash predictions
               |
       Operation controller
               |
   Typed curl adapter -> fault relay -> local TLS server
          |                  |                |
     Client results     Wire observations   Plaintext reads
          +------------------+----------------+
                             |
                  Strict evidence validation
                             |
                  Two evidence assessments
                             |
             Model/execution comparison + report
```

`operation.py` fixes request identity and bytes. `policy.py` binds original policy, endpoints and one-use live routes. `generator_v1.py` enumerates bounded scripts and `model_v1.py` predicts them before TLS execution. `evaluate_v1.py` freezes the manifest and executes matched scenarios across named control arms.

`fixtures_v1.py` owns listeners, relays, certificates, capture and cleanup. `client.py` enforces constraints on the sending connection. `fault_proxy.py` interrupts a specified handshake event. `tls_server.py` counts every application plaintext read before HTTP parsing; this is the declared receipt boundary.

`evidence_v1.py` assesses the whole operation. `report_v1.py` separately aggregates connection witnesses but shares schema/helpers and witness assumptions; it is not independent experimental reproduction. Reports keep observed evidence separate from expected labels, and completion separate from safety. `scripts/check_suite.py` rejects skipped tests and unacceptable summaries.

The Docker runner contains the entire loopback experiment in one network namespace. No public server or external target is required. See the [module guide](../pqc_model/README.md), [reproduction steps](REPRODUCIBILITY.md) and [isolation boundaries](FIREWALL.md).

## Current real-client and analysis path

The earlier controller diagram describes the v1 path. The current v3 runtime
invokes selected curl, Go and SunJSSE configurations, observes their actual TCP
sessions, and binds server plaintext-read events to wire evidence. The v4 path
retains bounded relay streams, applies independent Scapy parsing and finite
comparison baselines, and reports repeat variability and model disagreements.
The current [README diagram](../README.md#how-it-works) and
[phase architecture guide](PHASE_ARCHITECTURES.md) distinguish these paths.

Active relay code is `pqc_model/wire.py`. Legacy pilots/tests are archived under
`archive/topic-selection/`. Recovery consent is implemented under
`contrib/recovery/`, with original imports retained by a shim; runtime hashes
include the implementation. Quality gates cover active Python formatting/lint,
three explicitly typed boundary modules, and core/archived/posthoc strict tests.
See [Phase 5 status](PHASE5_STATUS.md). None of these boundaries establishes
independent network ground truth or production deployment readiness.
