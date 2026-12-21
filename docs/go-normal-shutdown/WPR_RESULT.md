# Windows normal Go shutdown: passive reset direction established

[Normal-request run 50760084741](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50760084741)
used source `6fc6410e`, the unchanged Go 1.27.4 client and original endpoint.
One fixed batch of twelve valid normal requests completed HTTP 200 with the
expected response and one client connection each. No fault, retry of a failed
request, narrowed offer or modified socket/TLS setting was introduced.

| Original strict outcome | Requests | Client abort request | Client reset send | Server reset receipt |
| --- | ---: | ---: | ---: | ---: |
| Error-free endpoint shutdown | 10 | 10 | 10 | 10 |
| Shutdown error 10054 | 2 | 2 | 2 | 2 |

The failed cases are request-03 and request-10. Exact loopback address-and-port
pairs independently match the endpoint accept records and original Go stdout.
The Windows TCPIP provider reports this sequence on those pairs:

1. Client `TcpAbortTcbRequest` (1039).
2. Client `TcpShutdownTcb` (1044), status `0xC0000241`.
3. Client `TcpRstSend` (1479), retained raw reason value `10`.
4. Server `TcpConnectionTerminatedRcvdRst` (1184).
5. Server `TcpShutdownTcb` (1044), status `0xC000020D`.

This establishes reset direction in this recorded batch: Windows attributes
reset transmission to the Go-client endpoint and receipt to the Python server.
It does not identify the precise user-space call responsible. The two status
codes denote local connection abort and connection reset respectively in
[Microsoft's NTSTATUS reference](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-erref/596a1078-e883-4972-9bbc-49e60bebca55).
The raw reason value is not assigned an undocumented symbolic meaning.

The same reset sequence occurs in the ten cases where the unchanged Python SSL
shutdown returned successfully. Thus reset presence alone does not explain the
different SSL outcomes. A successful strict check means the existing library
checks returned without error; it is not proof of reset-free TCP teardown.
All two observed errors remain failures. No classification or gate changed.

WPR reports zero EventsLost and BuffersLost in its decoded trace header. This is
a reported loss counter, not proof that every relevant event type was enabled.
There are 7,711 TCPIP records in the trace. Attribution here uses complete socket
pairs, not PID-only guesses or unbounded reuse of Tcb pointer values. Decoded
event timestamps must be used for temporal interpretation; file order alone
does not establish cross-processor ordering. Fine-grained Python/ETW timestamp
differences are not used to claim the cause of the two SSL outcomes.

The [source ordering hypothesis](HTTP_CLOSE_ORDER.md) remains a possibility:
HTTP body completion does not prove all deferred transport close work finished
before process exit. All twelve client PIDs were matched to existing-go.exe
Start/End records inside the original process-observation windows, with matching
lifetime keys and exit status zero. Earlier compiler processes reused some of
these PIDs; those lifetimes were excluded. Seventy-two candidate records were
therefore not treated as seventy-two test-process lifecycle events.

For all twelve actual Go lifetimes, the reset-send event precedes the recorded
Process.Terminate and Process.End events. These kernel events do not identify
entry to os.Exit or a user-space close call. They cannot distinguish an earlier
transport close from process-shutdown activity that began before its lifecycle
event was emitted. Precise call-site attribution and the cause of the differing
SSL outcomes remain open. No process-exit cause or client defect is claimed.

## Preservation and reproduction

The original large artifact is approximately 93 MB compressed, containing a
212 MB ETL and a 1.89 GB XML decode. Its laptop transfer timed out. Subsequent
offline jobs processed that same artifact on GitHub and returned compact
records; they sent no TLS traffic. A local full raw-trace backup is not claimed.
The workflow artifact has seven-day retention; its exact availability and
digests are saved in the acceptance receipt. Compact normal observations,
paired TCP metadata and hashes are preserved in wpr-50760084741/.
Unrelated system-event payloads and address samples are excluded from the repo.

`python docs/go-normal-shutdown/check_wpr.py` rejects saved record/source drift,
checks exact socket pairs against both peers and recomputes the table above.
It does not independently redecode the full raw trace. The offline inspection
workflow can repeat extraction while the original artifact remains available.

Three synthetic regression tests cover reader metadata, including preservation
of system provider IDs and classic extended event GUIDs. The provider-overwrite
tests failed before the diagnostic-reader repair and passed afterward; the
extended-GUID test likewise failed before its reader update. This only repairs
new offline readers, not a TLS client, model, verdict or original observation.

[Final offline extraction 50766814882](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50766814882)
used reader source `5cff724a`; it succeeded in processing the saved failing run,
not in rerunning or converting its two strict failures to PASS. All 456 matched
TCP events and the selected process lifetimes are retained. The original normal
run remains failed. Original and intermediate inspection run IDs are recorded
for provenance; only one new twelve-request batch was executed.

All 157 original model-input hashes and golden-invariants bytes remain unchanged.
Research paper remains on hold. No client repair or error suppression is applied.
