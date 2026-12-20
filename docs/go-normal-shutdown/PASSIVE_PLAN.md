# Passive follow-up plan

One Windows runner, the same twelve predefined normal Go requests, unchanged
Go client and phase observer. Capture only IPv4 loopback TCP headers using the
Windows Pktmon facility; no traffic generation/manipulation by the capture tool,
no decryption/key logging, no injected faults, and no changed TLS/socket options.
Capture is bounded to 32 MB and 96 bytes per packet. No claim of complete
loopback visibility is made until SYN/data/FIN/RST coverage is checked against
the accepted socket pairs in the observation records. Absence of captured RST
is not evidence of absence if loopback visibility is incomplete.

Record the single run whether shutdown succeeds or fails. Keep original failed
strict cases failed; do not rerun until a desired outcome appears. The capture
step runs only after pinned runtimes are prepared and stops after the request
step, including failures. Pktmon filters are local to the disposable runner.
Only synthetic loopback traffic is intended; any unrelated loopback packet
must be excluded from the derived connection summaries by observed socket pair.

Interpret packet headers only for TCP close direction/ordering. This is ordinary
transport interoperability diagnosis, not cryptographic security analysis.
Model behavior, existing diagnostic source, all golden values and the research
paper remain unchanged/on hold.

References: [Pktmon filters](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/pktmon-filter-add)
and [bounded capture](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/pktmon-start).
