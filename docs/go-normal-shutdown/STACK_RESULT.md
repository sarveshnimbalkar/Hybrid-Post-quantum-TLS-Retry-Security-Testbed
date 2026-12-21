# Native close stacks: exact higher Go caller remains unobserved

The new traces distinguish a socket's endpoint from the process executing a
reset operation. They do **not** establish one exact Go close function behind
the failing shutdowns. The client and endpoint remain unchanged.

| Fixed normal batch | HTTP complete | Strict shutdown | Retained failures |
| --- | --- | --- | --- |
| [50769330309](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50769330309), close/abort/reset stacks | 12/12 | 10/12 | request-02: 10053; request-08: 10054 |
| [50772776635](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50772776635), added earlier-disconnect stacks | 12/12 | 10/12 | request-11 and request-12: 10053 |

These are two distinct predeclared populations, each using fresh operation IDs,
not replacements or retries of failed operations. All 24 completed normal HTTP
requests and all four strict failures are retained. Both runners passed the six
offline executable-retention contracts. Recording and symbol-reading steps
succeeded; each job remains failed because its original strict check failed.

Both batches executed the byte-identical Go executable with SHA256
`9ba0108e36191a82900373094a12802a0d87306690bda834e9381382b57b4a79`.
It was copied after the unchanged compiler returned and before the first
request. Original source, build flags, HTTP bytes, offers, verification,
timeouts and socket settings were preserved. WPR adds scheduling overhead;
these observations are not estimates of an uninstrumented failure rate.

## What the matched stacks show

Each source event is bound to the complete client/server loopback address-port
pair in both original Go stdout and the endpoint accept record. Split user
stacks are joined by a nonzero MatchId **and** executing process/thread IDs.
Combined stacks with MatchId zero are not joined to another event. Module PCs
are checked against actual load/unload lifetimes and ranges. Go addresses are
normalized for ASLR using the retained PE's preferred image base, then resolved
with Go 1.27.4's offline addr2line. No nearest-symbol inference is used.

The first batch retained 52 matched client-endpoint close events; the second
retained 52 including three disconnect-completion events. In both batches, the
only resolved Go PCs are:

| Captured function | Pinned SDK source |
| --- | --- |
| internal/runtime/syscall/windows.asmstdcall | asm_windows_amd64.s:71 |
| runtime.asmcgocall_landingpad | asm_amd64.s:907 |
| runtime.asmcgocall | asm_amd64.s:973 |

These are syscall/stack-transition frames, not a captured TLS or HTTP close
caller. Native Go stacks end at this boundary in these captures. Go's pinned
[Windows handler source](https://github.com/golang/go/blob/go1.27.4/src/runtime/signal_windows.go#L260)
and [assembly](https://github.com/golang/go/blob/go1.27.4/src/runtime/asm_amd64.s#L897)
describe Windows unwinding limitations around goroutine/system-stack switching.
That is consistent with the observed boundary; absence of higher frames does
not exclude execution of a particular Go close function.

For all four **new** failing cases, client-endpoint abort/reset events execute
in the endpoint Python process, not the Go process. That process is independently
bound by twelve server accept events and its python.exe lifetime. Correlated
frames map to Winsock, libcrypto-3.dll, libssl-3.dll, _ssl.pyd and python314.dll.
These are module memberships, not resolved individual OpenSSL/Python functions.
They show server-side native TLS/I/O activity while Windows processes the client
endpoint's reset. Endpoint direction alone cannot identify a Go call site.

In the second batch's request-11, a Go-context TcpDisconnectTcbComplete event
precedes the Python-context abort/reset sequence on the same socket pair. Its
Go frames still end at the transition above. Request-12's disconnect completion
already executes in Python context. No matching TcpDisconnectTcbRequest event
was recorded despite its inclusion in the profile; absence does not prove that
no earlier Go close occurred.

This narrows the observed teardown ordering but does not identify the earlier
higher-level Go close call or prove why SSL shutdown fails in only some cases.
The earlier non-stack WPR batch also retained failures whose reset events ran
in Go context. Thus Python-context reset execution is not established as a
universal explanation of these errors. No Go defect, process-exit cause or
behavioral repair is claimed.

## Preservation and replay

Both traces report zero EventsLost and BuffersLost. This is a reported counter,
not proof that every relevant event type was enabled or every stack was complete.
The first profile omitted graceful-disconnect events; the second explicitly
added them. Both populations and their respective profiles remain preserved.

Run `python docs/go-normal-shutdown/check_close_stacks.py` for committed hash,
socket-pair, stack-identity, module-lifetime, PC-normalization and count checks.
It sends no requests. Saved records are in close-stacks-50769330309/ and
close-stacks-50772776635/. Full raw ETLs, XML decodes and exact executables are
in the laptop's setup backup; GitHub artifacts have seven-day retention.
Their manifests and artifact-expiry receipts are committed. Unrelated runner
trace payloads and executable bytes are not committed to the repository.

For full offline reanalysis after restoring a raw capture, use:

```sh
python docs/go-normal-shutdown/analyze_close_stacks.py --input /path/to/normal-go-close-stacks --output /new/analysis.json --go /path/to/pinned/go
```

The Go executable is read as data, never executed by this command. A separate
static Windows cross-build checked PE symbol reading locally; it was never
executed and is not treated as Windows runtime evidence. Seven new reader
controls cover stack context, address bounds, reused module lifetimes and
conservative load/unload extent matching. A module-reload regression failed
before its new reader correction and passed afterward. Six retention tests
cover exact copying, missing/duplicate snapshots and original-result/profile
preservation. No original client, model or prior reader was edited.

The remaining requirement is a goroutine-aware caller observation for the
earlier Go close. Repeating these native-stack captures cannot reconstruct
frames that are absent. All original model/golden hashes remain unchanged;
the paper stays on hold and all four new strict failures remain failures.
