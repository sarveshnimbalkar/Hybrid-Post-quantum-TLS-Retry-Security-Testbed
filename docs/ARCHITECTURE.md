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
