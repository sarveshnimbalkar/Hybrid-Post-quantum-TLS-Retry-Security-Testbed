# Passive native close-call attribution plan

One fixed batch of twelve normal requests calls the original go_shutdown.run,
unchanged Go client and endpoint. No failed operation is retried. Initial offers,
profiles, HTTP bytes, verification, client build flags, socket options, deadlines
and strict error gates remain identical. No fault injection or narrowing is used.

A main-thread Python return-profile callback copies the exact compiled Go
executable after prepare returns, before the first request. It does not replace
functions, return values or argv. Source/copy digests and failures are retained;
an unavailable snapshot fails the diagnostic. The original worker profiling is
unchanged. Only passive recording overhead and pre-request byte-copy work are
added; recorded timings cannot be treated as an uninstrumented benchmark.

A custom WPR Memory profile requests stacks for TCPIP close/abort/reset events
1038, 1039, 1044 and 1479. It records process/loader metadata for ASLR and lifetime
binding. Two 64 KB x 128-buffer collectors bound the configured buffers to 16 MB;
trace-save metadata and output decoding can add file size. The job is limited
to ten minutes. Profile/provider failure prevents the request step from running.
No driver, debugger breakpoint, key logger, decryption or new package is added.
Automatic symbol-server paths are cleared; Go symbol reading is offline.

Only complete test socket pairs and the matching executable's actual load range
and lifetime may support attribution. Normalize captured PCs using actual load
base and the retained PE image's preferred base before Go symbol resolution.
An arbitrary nearest symbol or PID alone is insufficient. Preserve raw matched
stack metadata and explicitly report missing/truncated stacks. Stack absence
cannot exclude a call: Go's stack switching may limit native unwinding.

Strict errors remain errors and golden/model sources must remain byte-identical.
Paper stays on hold; stop at 20 percent remaining five-hour usage. A passing run
does not establish a fix, and a call observed in one batch does not retroactively
explain older records that lacked stacks.

## Separately declared earlier-disconnect observation

The first batch (50769330309) completed HTTP 12/12 and strict shutdown 10/12;
both failures remain retained. In both, matched reset stacks execute in the
endpoint Python process, not the Go process. Go-context stacks in other cases
stop at the syscall/g0 transition. The first filter did not include the earlier
graceful-disconnect request/completion events, so it cannot establish whether
a Go close preceded the server-context reset.

One additional batch of twelve fresh normal operations uses a separate profile
adding event/stack IDs 1042 and 1043. All original client/endpoint settings and
the binary-copy procedure remain identical. This tests that missing earlier
phase, not whether more requests can obtain PASS. The first population is never
replaced, and a later passing case is not a repair. Module bounds, stack match
identifiers, process/thread context and lifetimes remain mandatory; missing
goroutine frames cannot be reconstructed by guessing.

References: [WPR event stacks](https://learn.microsoft.com/en-us/windows-hardware/test/wpt/eventprovider),
[event-specific stack filters](https://learn.microsoft.com/en-us/windows-hardware/test/wpt/stackfilters),
[Microsoft's process/loader requirement](https://devblogs.microsoft.com/performance-diagnostics/authoring-custom-profile-part3/).
