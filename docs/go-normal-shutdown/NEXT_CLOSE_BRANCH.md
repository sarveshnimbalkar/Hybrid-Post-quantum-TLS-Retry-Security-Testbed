# Next normal-only close-branch observation

The pinned Go 1.27.4 source has an additional branch worth distinguishing:
Conn.Close interlocks with active writes. If a write is active, it closes the
underlying connection without taking the ordinary closeNotify path. Otherwise,
after a completed handshake, it attempts closeNotify before the underlying close
(crypto/tls/conn.go:1422-1463). This is a source possibility, not a diagnosis of
any saved failure. The earlier caller trace establishes entry to Close but does
not establish which branch ran or that its close notification was sent.

The next bounded normal diagnostic should register all three entry tracepoints
before continuing the original optimized executable:

| Entry point | Observation |
| --- | --- |
| crypto/tls.(*Conn).Close | Original caller and goroutine |
| crypto/tls.(*Conn).closeNotify | Notification path entered |
| net.(*conn).Close | Underlying close caller and goroutine |

All three symbols exist in the retained executable from run 50781458730.
Keep the existing three normal payloads and all source/build/request/TLS/socket
settings and deadlines unchanged. Preserve target exit status and output bytes,
strict failures, missing stacks and optimized-variable limitations. Do not read
arguments, locals, buffers, keys or payloads; function/file/line/goroutine-only
stacks suffice for this first branch check. No target function is injected.

Require the underlying-close stack to contain the same observed TLS Close
chain before attributing it to that branch. A missing closeNotify event alone
does not prove a bypass: process exit, missing capture or an already-closed
connection could explain absence. A closeNotify entry proves only that the
function ran, not that its write succeeded or that the peer received it.
Debugger pauses can change scheduling; keep causal claims limited accordingly.

An offline review of the two earlier stack populations also found five extra
server-context reset events with raw reason 0 on error-free requests. The four
failing requests in those two populations had server-context reset events with
raw reason 10. Those numeric reasons remain uninterpreted. Server execution
context alone is therefore insufficient to explain failure. Earlier batches
also contain failures in Go execution context; this is not a new verdict rule
or a universal outcome predictor.

No new TLS requests were run during this four-minute review. No behavior change
or error suppression is proposed here. Existing model/golden values and reports
remain unchanged; the research paper stays on hold.
