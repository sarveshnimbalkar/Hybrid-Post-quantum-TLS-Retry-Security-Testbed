# Local normal Go cleanup repair

**The cleanup implementation is repaired and tested on native macOS and Windows ARM64.** Windows native ARM64 and Windows x64 compatibility each pass strict shutdown 12/12; see [Windows acceptance and architecture scope](WINDOWS_NATIVE_RESULT.md).

| Item | Result |
|---|---|
| Local code commit | `5214d4bf`; ordinary/default-profile cleanup only |
| Before | Forwarding-only physical close fails the regression: socket release precedes TLS-reader EOF. This characterizes the close-order gap; it is not a macOS reproduction of WinError 10054 |
| After | Nine cleanup controls pass with Go's race detector; `go vet` passes |
| Final-source native macOS requests | HTTP 12/12; strict endpoint shutdown 12/12; one attempt and one connection per operation, unchanged H,C list |
| Development populations | Two earlier 12-request macOS populations also passed; preserved separately instead of replacing observations |
| Windows builds | amd64 and arm64 compile; native ARM64 and Windows x64 compatibility each pass strict shutdown 12/12 |
| macOS builds | arm64 runs natively; amd64 cross-compiles |
| Contract checks | 11 unchanged checks cover JSON structs, CLI/policy code, group/TLS configuration, request and response processing |
| Frozen model | All 157 original input hashes and golden invariant hash unchanged; no classifier/verdict/prediction/schema/threshold change |
| Publication / dependencies | Local commits and verified backups only; no push, workflow dispatch or new third-party dependencies; paper remains on hold |

| Bug id | File | Severity | Regression | Fix | Verdict impact |
|---|---|---|---|---|---|
| NORMAL-GO-CLOSE-01 | clients/go/main.go:63 | Medium: incomplete connection teardown before socket/process release | TestNormalCleanupWaitsForTLSEOFBeforePhysicalClose fails with forwarding-only close, passes after repair | 5214d4bf | Frozen verdicts: none. Future live close observations may change intentionally |

The normal path now sends the local TLS shutdown notification, shuts down TCP sending, waits for TLS-reader EOF and then TCP EOF, and closes the underlying socket once. Concurrent net/http and caller close operations wait for the same completion. The request function completes that cleanup before emitting its unchanged attempt record. Canceled/failed handshakes do not wait for peer shutdown. The existing socket read deadline bounds both reads; no sleep, retry, discarded-data loop or additional read timeout budget was introduced. Go's own CloseWrite write-deadline behavior remains supplied by the pinned library.

This follows the distinction between initiating socket shutdown and completing it described in [Microsoft's shutdown guidance](https://learn.microsoft.com/en-us/windows/win32/winsock/graceful-shutdown-linger-options-and-socket-closure-2). TLS and TCP EOF are separate observations. Go's public TLS reader may also map record-boundary TCP EOF to io.EOF, so this code does not claim that EOF alone authenticates receipt of a peer close-notify. No raw encrypted data is silently drained/discarded: unexpected TLS application data or TCP tail bytes return a cleanup error. The original HTTP error/exit policy is unchanged; helper close errors propagate through Close, and the independent strict endpoint still decides shutdown acceptance.

The ordinary request body, URL/method/headers, response limit, trust store and hostname checks, configured groups and existing output fields are unchanged. Other wrapper policies retain their prior cleanup. No fault injection, group narrowing, debugger pause or cryptographic experiment was used for repair acceptance. Unit error controls use local stubs; the live requests are ordinary exchanges.

The final records are in `cleanup-local-repair/tcp-eof/`; `initial/` and `tls-eof/` retain development populations. Original Windows failures (including four resets in the exit-snapshot run) remain untouched and are not relabeled. The close-order gap is demonstrated locally and the repaired client now passes the stated Windows cohorts. This is not retrospective causal proof for every historical failure. No published result is recomputed or replaced, and this is not a universal cross-platform completion certificate.

Offline verification: `.venv-quality/bin/python docs/go-normal-shutdown/check_cleanup_repair.py`.
Normal cleanup controls: run the pinned Go toolchain with `go test -race clients/go/main.go clients/go/normal_cleanup_test.go -run '^TestNormalCleanup'` from the project root.
On a native Windows installation with the pinned toolchains, the unchanged normal acceptance command is `python -m tools.platform_checks.go_shutdown --output NEW_DIRECTORY --go PATH_TO_PINNED_GO`. The native ARM64 and x64-compatibility forms of that acceptance are now recorded in WINDOWS_NATIVE_RESULT.md.
