# Local TLS fault relay

`pqc_model.fault_proxy.FaultRelay(upstream_port, attempt_id=None,
fault_spec=None)` is a non-terminating localhost byte relay compatible with
WireRelay's lifecycle and raw observations. `fault_spec` is `R`, `D`, or `None`.
It does not decrypt TLS or inspect application messages.

R buffers every TLS record containing any fragment of the first complete
ClientHello handshake message, then requests abortive close on both connected
sockets. Winsock SO_LINGER uses two unsigned shorts; POSIX uses two ints.
`reset_outcomes` records setsockopt/close return values or OS errors separately
from the normalized journal. These calls alone do not prove peer-observed TCP
reset in every environment. A live loopback test on the installed Windows
interpreter observed ConnectionResetError on both peers and no forwarded trigger
bytes. Failed linger setup/close marks R unsupported/failed explicitly.

After attempt cleanup, `collect_bundle` saves `relay-<ordinal>.raw.json` with
run/attempt IDs, full raw relay observations and `reset_outcomes`. The artifact
manifest hashes each capture; a later attempt uses a separate file. These raw
diagnostics supplement the strict normalized evidence schema and do not by
themselves prove a peer observed a reset.

D uses the existing ServerHelloObserver, forwards HRR records when complete,
and holds all records containing the final non-HRR ServerHello. It forwards no
traffic in either direction after triggering, waits up to three seconds (or
cleanup cancellation), then closes. Upstream handshake failure is a natural
consequence, recorded by the TLS server rather than fabricated by the relay.

Record and handshake fragments are buffered before forwarding; the selected
message has no forwarded record prefix. Record lengths are bounded at 18432,
handshake lengths at 65536, and retained containing spans at 131072 bytes.
Malformed selection input fails closed and records an error. No-fault mode uses
the historical transparent WireRelay directly.

`fault_journal` is null in no-fault mode. Otherwise its normalized fields are validated by `evidence_v1.py`; the earlier implementation contract is not bundled here. Trigger connection IDs are raw relay IDs;
the fixture namespaces and correlates them using the dedicated upstream local
port and accepted server peer port. A scheduled fault without a complete trigger
has trigger_seen=false/action_applied=false and is not executed fault coverage.

Validation command:

```
python -m unittest pqc_model.test_fault_v1 -v
```

The tests cover bytewise and cross-record fragmentation, HRR then final
ServerHello selection, length limits, actual loopback reset on both sides,
transparent forwarding, withheld final ServerHello bytes and socket cleanup.
Loopback tests require network permission outside the restricted sandbox.
