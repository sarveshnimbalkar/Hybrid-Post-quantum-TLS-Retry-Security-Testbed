# Passive capture coverage finding

Run 50631815327 completed all twelve unchanged normal operations. HTTP completed
12/12, strict shutdown passed 7/12 and five endpoint errors were retained. The
passive capture infrastructure completed successfully; the request step was red
because strict failures remain failures.

Pktmon packet mode captured zero packets: its pcapng contained a section header,
one Ethernet interface description and interface statistics, but no enhanced
packet blocks. Its SHA256 is
`9fcff82422227afbd0a70eca9e3987d8a691c710abf9bf788242da0b13b51cfe`.
Thus this capture has **no demonstrated loopback packet visibility** and cannot
identify a TCP reset sender. Zero recorded packets is not a clean-close result.
No absence-of-RST inference or client repair is made.

Follow-up: one further fixed twelve-request run using passive Windows TCPIP
provider lifecycle events, not packet injection. TLS, socket, client and endpoint
settings stay unchanged. Provider metadata is bounded to 32 MB, collected after
runtime setup and stopped after the normal operations. Only events matched to
the observed loopback socket pairs may support a connection-level conclusion;
unrelated runner events must not be treated as test traffic. No TLS decryption
or secret-key logging is enabled. Provider visibility will also be checked,
rather than assumed. Existing source, golden values and the paper stay unchanged.

TCPIP provider run 50663894794 completed 12/12 normal requests and strict
shutdowns. Its decoded events contained only trace metadata and TCPIP timer
events 1319/1320. No connection/socket pair could be correlated. This does not
prove packet-level clean closure or explain the previous errors.

One additional fixed twelve-request run will observe the Winsock-AFD and
Kernel-Network providers, without modifying client/endpoint settings or adding
traffic. Provider schemas will be retained. Results will again be interpreted
only after correlation/visibility checks; no reset-free run will be treated as
a fix, and no failed operation will be retried to obtain PASS.

## Final passive observation

[Socket-provider run 50664495521](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50664495521)
completed all twelve HTTP exchanges and strict shutdowns. Decoding produced
four Winsock-AFD send/receive events (1003/1004), with no observed loopback
address/port fields, and no Kernel-Network connection events. No test-connection
coverage was demonstrated. These events cannot identify a reset initiator.
The two later clean runs do not resolve the retained intermittent failures.

| Passive mode | HTTP complete | Strict clean | Connection coverage |
| --- | --- | --- | --- |
| Packet, 50631815327 | 12/12 | 7/12 | Zero packet blocks |
| TCPIP, 50663894794 | 12/12 | 12/12 | Timer events only |
| AFD/Kernel-Network, 50664495521 | 12/12 | 12/12 | No correlated test connections |

Normal observation records, summaries and per-artifact hash manifests are saved
under passive-coverage/. Raw system-provider traces remain in the local setup
backup and the corresponding workflow artifacts; unrelated system trace records
are not copied into the repository. Their retention on GitHub is finite.
Run `python docs/go-normal-shutdown/check_passive.py` to verify committed record
hashes, recompute HTTP/strict counts from all individual observations, and check
before/after observer source bindings. This does not claim to independently
redecode raw traces or establish packet visibility from the saved summaries.

The diagnosis is bounded here: post-response shutdown errors are reproduced,
but their TCP cause remains unresolved. More identical passing requests would
not establish a repair. A stronger diagnosis needs an environment that exposes
connection-specific loopback TCP lifecycle events during a failing normal
request. No client or endpoint repair is justified by the present evidence.
