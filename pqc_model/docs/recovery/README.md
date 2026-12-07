# Local recovery consent

`pqc_model.recovery` exposes the [peripheral consent implementation](../../../contrib/recovery/README.md)
through a compatibility shim. It implements process-local consent; it never opens a socket or
sends payload bytes. The controller owns the prerequisite: a fully accounted,
closed primary attempt with verified zero application receipt. Primary success,
partial receipt, unknown receipt, or failed cleanup must stop without prompting.

`RecoveryManager(policy, registry, operation_record, clock=time.monotonic_ns)`
validates and snapshots the original bindings. Live CA file checking is enabled
by default; `check_files=False` is explicitly offline schema checking and does
not establish trust-file availability or endpoint authentication. Eligible
backups are restricted to the operation's backup IDs and original policy/data
class, sorted by priority then ID. Recovery/v1 permits exactly one backup.

Call `select_backup()`, then `challenge(endpoint)`. A challenge has the
approval/v1 fields with temporary `decision="pending"`; this value is internal
prompt state, never an `approval_decided` event. Pass the exact response to
`approve(challenge, response)`. Only `approve <nonce>` approves; `reject`, EOF,
missing input, malformed text and expiry stop recovery. `last_decision` supplies
the contract event enum. Successful approval returns `decision="approved"`.

Immediately before transport, call `consume(approval, endpoint)`. It checks the
original complete approval dictionary, selected endpoint and current CA bytes
under a lock, and burns the nonce atomically. Failure cancels consent too. The
transport still must validate the payload bytes against operation/v1, copy and
rehash the CA into its attempt directory, and validate its allocator mapping.
Consent expires at issued monotonic time plus exactly 60 seconds; equality is
expired. Observed clock rollback invalidates it. A new manager/process cannot
consume another manager's approval. No second challenge or reuse is allowed.

`CLIApprovalProvider(endpoint=selected_endpoint).request(challenge, deadline)`
prints the exact backup URL plus operation/payload/policy identities and accepts
one line. Its queue wait is bounded by the deadline and 60 seconds. The input
reader is a daemon and is never joined: a blocked console read cannot hold the
controller or process shutdown open. It may remain blocked until console input
arrives. Injectable input/output/clock functions support deterministic controls.

`config/authorized_backups.v1.json` is an explicitly labeled role template, not a
registry/v1 snapshot or live authorization. Run fixtures must supply bound ports,
resolved CA paths, trust hashes and the exact policy ID before operation freeze.

Validation command (repository root):

```powershell
python -m unittest pqc_model.test_recovery_v1 -v
```

The unit controls cover expiry boundaries, rollback, tampering, foreign manager
reuse, racing consumers, CA mutation, input snapshot isolation, unauthorized
registry rejection, EOF and bounded stalled input. They do not establish live
TLS identity checks or backup completion; those require controller integration
controls and retained runtime evidence.
