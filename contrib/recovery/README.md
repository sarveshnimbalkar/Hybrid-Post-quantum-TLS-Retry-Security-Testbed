# Peripheral recovery consent experiment

`consent.py` retains process-local, one-use backup consent and expiry behavior.
It opens no socket. The existing controller, policy, evidence and transport
checks continue to enforce the integrated recovery operation.

`pqc_model.recovery` is a compatibility import shim exporting the same
`RecoveryManager`, `CLIApprovalProvider` and `TTL_NS` objects. Existing callers,
the `--recovery` command and integrated recovery tests remain supported.
This location marks the consent experiment as peripheral to the current client
retry study; it does not remove its tested behavior.

Runtime source provenance includes the contrib implementation and package
initializers as well as the shim. Historical evidence hashes remain unchanged.

```text
python -B -m unittest pqc_model.test_recovery_v1 pqc_model.test_recovery_policy_block pqc_model.test_security_gates -v
```
