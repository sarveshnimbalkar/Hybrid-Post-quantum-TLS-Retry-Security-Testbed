# Passive WPR close observation plan

One fixed batch of twelve normal requests uses the existing unchanged
go_shutdown observer, client and endpoint. This is a different collection
method from the three Pktmon modes whose connection visibility was inadequate.
No failed request is retried, and no passing batch establishes a repair.

The Windows runner records the built-in WPR Network profile and its details,
starts it in default bounded memory mode (no unbounded filemode), executes the
batch and stops/saves the trace. A ten-minute job limit bounds the job. No
additional driver, package, key logger, TLS decryption or injected traffic is
used. Original groups, timeouts, socket options and response bytes are unchanged.
Passive recording overhead can affect scheduling; this is not a timing benchmark.

First check the recorded profile and decoded provider/event inventory. Only
events attributable to the observed IPv4 loopback address/port pairs, or socket
identities explicitly linked to those pairs, may support connection conclusions.
Check event-loss metadata and timestamp compatibility before interpreting order.
No recorded packets/events must never be interpreted as proof of a clean close.
Process identifiers alone do not establish socket identity.

Full raw traces stay in the local setup backup and short-lived workflow artifact;
only normal test records and relevant summaries belong in the repository.
Model/golden hashes must remain identical. Strict shutdown errors remain errors.
The paper remains on hold; stop at 20 percent remaining five-hour usage.

References: [WPR options](https://learn.microsoft.com/en-us/windows-hardware/test/wpt/wpr-command-line-options),
[Microsoft's Network-profile example](https://devblogs.microsoft.com/performance-diagnostics/wpr-start-and-stop-commands/).
