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
formatting and strict mypy pass for the new observer. Hosted results are pending.

Strict failures remain failures. This diagnostic does not weaken the existing
normal checker, modify model verdict logic or change expected golden values.
Research paper remains on hold.
