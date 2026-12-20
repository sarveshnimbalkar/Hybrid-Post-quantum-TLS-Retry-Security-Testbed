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
