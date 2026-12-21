# Normal Windows Go shutdown: notification entry

| Fixed population | HTTP complete | Strict shutdown | Observation |
|---|---:|---:|---|
| [50810570679](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50810570679) | 3/3 | 3/3 | TLS Close → closeNotify → underlying connection Close, in the same goroutine in each request. |
| [50812039468](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50812039468) | 3/3 | 2/3 | Request 01 retained WinError 10054. All three entered closeNotify through HTTP readLoop deferred cleanup. |

Each population was declared as three ordinary requests before execution. No faults, group narrowing, retries to obtain a pass, target edits, altered build flags or request options were used. The second workflow failed because its original strict shutdown check failed; this result remains intact.

The optimized target SHA256 was `19e62f7661488e265caaee2a27271f90ad8d2f0c97842c6a86ec956b65ac0b3a` in both populations. Actual target exit was observed as zero in all six operations. Forwarded arguments and output streams match the original observer. The standalone debugger records only stack/location and execution identity metadata; it reads no arguments, locals, keys or payload memory and injects no function calls.

For the observed failing invocation, TLS Close entered its notification function through `persistConn.closeLocked`, reached from HTTP readLoop deferred cleanup. Bypassing that notification function is therefore not necessary for this occurrence. Entry does **not** establish successful notification transmission, write completion, or peer receipt. The remaining cause is unresolved; no behavior-changing repair is applied.

Debugger tracepoints pause execution and alter scheduling. The first population also pauses at underlying Close; the second requests only notification entry. Their small pass counts cannot establish a treatment effect or a universal cause. Missing entries in any future incomplete trace must remain inconclusive.

`check_close_branch.py` verifies saved raw-record hashes, target identity receipts, derived observations, original assessments, and forwarded streams offline. `test_close_branch.py` exercises missing receipts, incomplete unwinding, missing notification entries, and cross-goroutine ordering. The executable is retained outside Git with the complete raw artifacts. Earlier populations remain separate and unchanged. Original model inputs and golden invariants remain unchanged. The research paper is on hold.

Remaining work: distinguish local notification-write completion, process/socket shutdown ordering, and peer processing using ordinary interoperability observations. Any further tracing needs a separately declared bounded population and explicit observer-effect limits; these observations alone do not justify changing the client or its verdicts.
