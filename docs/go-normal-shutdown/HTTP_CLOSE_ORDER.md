# Source-level HTTP close ordering hypothesis

The unchanged client reads the bounded fixed-length response, closes its body,
returns the attempt record and defers Transport.CloseIdleConnections. Its main
function calls os.Exit after run returns (clients/go/main.go:104-138, 208).
This is not evidence that all transport goroutines finished before process exit.

In the locally installed pinned Go 1.27.4 source:

| Source | Relevant ordering |
| --- | --- |
| net/http/transport.go:2454-2483 | readLoop defers pc.close and uses an EOF channel to coordinate body reading. |
| net/http/transport.go:2536-2544 | Request.Close or response.Close makes the connection ineligible for reuse. Both are set in this normal exchange. |
| net/http/transport.go:2617-2648 | The EOF path releases the body reader before the loop exits and its deferred connection close executes. |
| net/http/transport.go:945-970 | CloseIdleConnections closes idle pooled connections; it does not wait for all active connection goroutines. |
| net/http/transport.go:3173-3186 | The HTTP/1 close path calls the underlying connection's Close. |
| crypto/tls/conn.go:1422-1463 | TLS Close attempts close notification then closes the underlying connection, without awaiting a peer notification in that path. |

Consequently, HTTP body completion and request-function completion are not a
barrier proving completion of deferred TLS/TCP teardown. Process exit while
that work is pending is a candidate explanation worth checking against native
connection/process events. This is a source-level possibility, not an observed
goroutine schedule or a confirmed cause of either Windows error. A normal
connection close while the server is completing unwrap is another possibility;
the present source inspection cannot choose between them.

No sleep, join, explicit connection close, timeout change, TLS setting change or
error suppression has been added. Such changes would violate the current
behavior-preservation requirement. No failure is reclassified.

Pinned upstream source: [HTTP transport](https://github.com/golang/go/blob/go1.27.4/src/net/http/transport.go),
[TLS connection](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/conn.go).
Local source digests are recorded alongside the WPR acceptance evidence.
