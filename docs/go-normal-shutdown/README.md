# Normal Windows Go shutdown investigation

The earlier Windows observation retained process success, one Go connection,
HTTP 200 and expected response bytes, while the endpoint reported WinError 10054.
The original capture did not retain a precise phase trace. It therefore cannot
establish which shutdown step caused the reset or prove a particular TCP cause.

The current client disables keep-alives, uses a fresh transport per normal
operation, reads the fixed-length HTTP body and closes it. Its per-connection
finished_at is assigned at handshake completion, not TCP closure; that field
must not be treated as a socket-close timestamp. No record/schema was changed.

Go 1.27.4 Conn.Close sends its close notification and then closes the underlying
connection, without reading a peer shutdown in that path. Python unwrap invokes
its SSL shutdown handshake. Those different completion boundaries provide a
plausible ordinary teardown interaction; they do not prove the cause of the
Windows reset. No client repair, lower-level packet manipulation or changed
endpoint/TLS setting is proposed/applied here.

Sources: [Go 1.27.4 close implementation](https://github.com/golang/go/blob/go1.27.4/src/crypto/tls/conn.go#L1422-L1486),
[Python 3.14 unwrap](https://docs.python.org/3.14/library/ssl.html#ssl.SSLSocket.unwrap),
and clients/go/main.go:53-138. Local Go SDK source matches the pinned version;
no latest-version behavior is substituted for that source.

The [fixed observation plan](PROTOCOL.md) declares twelve normal requests per
platform. The new observer does not edit/patch the client or original endpoint;
it calls the same serve_one function with the same successful response and
records function entry/exit events. Five unit contracts confirm error retention,
complete population, source binding and separate HTTP/strict outcomes. Ruff,
formatting and strict mypy pass for the new observer. Hosted observations are complete; the Windows strict check failed and all failures were retained.

Strict failures remain failures. This diagnostic does not weaken the existing
normal checker, modify model verdict logic or change expected golden values.
Research paper remains on hold.

## Observed result

[Diagnostic run 50612566425](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50612566425)
used source commit `bd69ee2717b8f16c998f796470d76e338bcecf18`. It completed the fixed twelve
requests on each platform once. No failed request was retried or omitted.

| Platform/run | HTTP completion | Clean strict shutdown | Endpoint errors |
| --- | --- | --- | --- |
| Hosted Windows AMD64 | 12/12 | 6/12 | 5 resets (10054), 1 abort (10053) |
| Hosted macOS ARM64 | 12/12 | 12/12 | 0 |
| Local macOS instrumentation smoke | 12/12 | 12/12 | 0 |

All twelve Windows clients exited zero, returned one successful HTTP 200
attempt, received the exact expected response, and used one observed TLS 1.3
connection with the exact expected request body. Accepted peer ports matched
the original Go connection records. For each of the six failed strict cases,
the trace showed successful handshake return, successful response send return,
then an exception from the C SSL shutdown call inside Python unwrap. The
recorded endpoint errors were retained; the Windows job correctly exited failed.

The shutdown calls lasted 0.0405–0.2865 ms on Windows. Whole client-process
observations lasted 19.8147–660.6468 ms, below the unchanged 3-second Go deadline
and 5-second endpoint timeout. These errors were not expirations of those
configured timeouts. Normal cancellation/closure on completion is a different
possibility and is not ruled out by that timing. Timing figures are descriptive
instrumentation outputs, not a benchmark or estimate of underlying error rates.

**Confirmed:** this normal-request reproduction has a post-response shutdown
interoperability failure; it is not a failed TLS handshake or incorrect/missing
HTTP response. Exact request bytes and TLS 1.3 were confirmed before teardown.
The earlier reset's broad post-response symptom is reproduced without injected
faults or narrower offers. These new traces do not retroactively prove the exact
phase of the older capture, which lacked phase events.

**Not confirmed:** the exact TCP mechanism/initiator behind the reset or abort.
The source-supported hypothesis is differing close completion boundaries: the
Go transport may complete HTTP and close its TLS/TCP connection while the
Python/OpenSSL endpoint is still completing shutdown. This remains a hypothesis;
there is no packet-level FIN/RST trace or causal isolation here. It is not a
claim of a cryptographic weakness, a Go defect, or an explanation of historical
Windows Java/fault-study results. The macOS comparison does not prove an OS-only
effect because the platform builds and scheduling differ.

No repair was applied. Ignoring the error, adding sleeps, changing socket/TLS
options or altering the client's close sequence would change behavior or checks,
so none was used. The preserved strict check still fails on every reset/abort.
Source binding and all original model/golden hashes remain unchanged. The next
evidence needed for a stronger causal claim would be passive TCP close events
from a normal reproduction; no such capture is represented by these results.
Research paper remains on hold.

Reproduce the saved counts and reject record/source drift without any network
or TLS execution: `python docs/go-normal-shutdown/summarize.py`. The checker
reads only committed normal-observation records and their hashes.
