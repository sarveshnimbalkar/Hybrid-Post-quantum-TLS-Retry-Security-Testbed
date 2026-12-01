# Sending connection and local TLS server

[client.py](../../pqc_model/client.py) invokes OpenSSL-backed curl without a shell. `transfer_attempt(config, operation, endpoint, attempt_id, output)` validates typed configuration, payload, original policy, endpoint, trust bytes and a one-use live fixture mapping before sending. The output must equal the configured new directory. `transfer_seeded_attempt` is a deliberately unsafe group-selection control; it preserves the original strict policy for later judgment. It is not a discovered curl vulnerability.

Curl reads generated configuration from stdin through `[curl, -q, --config, -]`. Fixed options require TLS 1.3, explicit groups, per-attempt CA, HTTPS, IPv4, HTTP/1.1, no application retries, no proxy, no session ID reuse and no redirects. `--connect-to` keeps the authorized URL hostname/port while routing the sending connection through the dedicated loopback relay. Curl enforces group and identity checks on that connection; Python audits the resulting evidence afterward rather than probing and reconnecting.

The adapter writes request/response files, `client.config`, stderr trace and metadata logs. It retains partial subprocess diagnostics on timeout; a failed invocation does not prove zero delivery. Connect/max timeouts are 3/5 seconds and subprocess deadline is 8 seconds. It hashes policy, groups, endpoint, route, trust bytes, binary and fixed flag identity into the effective configuration hash.

[tls_server.py](../../pqc_model/tls_server.py) provides `LocalTLSServer`. Its opt-in `capture_plaintext=True` handler counts every nonempty `SSLSocket.recv` result before parsing headers/body, then records closure and capture completeness. The fixed request uses `POST /operations/<id>`, numeric Content-Length, no transfer encoding, at most 8192 header bytes and 4096 body bytes. Malformed or partial requests may still have positive receipt. Only the exact payload produces acceptance and acknowledgement. Handshake/read timeout is two seconds; worker joins are bounded at three seconds.

The legacy `transfer(curl, port, ca_cert, operation, output, hostname="localhost")` remains hybrid-only and the default server handler preserves M1 body-level observations. Those observations do not establish all-plaintext capture. RSA certificates provide authentication here; hybrid key agreement is not PQ certificate authentication.

```powershell
& C:\msys64\mingw64\bin\python.exe -m pqc_model.fixtures_v1
& C:\msys64\mingw64\bin\python.exe -m unittest pqc_model.test_plaintext_v1 pqc_model.test_failure_evidence -v
```

The fixture command needs the local [toolchain](../fixtures/README.md). See [faults](../faults/README.md) for the non-terminating relay and [evidence](../evidence/README.md) for what the observations establish.

Both request handlers require the received body length to equal Content-Length
before accepting the fixed payload. An inconsistent declaration or premature
body EOF cannot receive a success acknowledgement. Rejected data already read
remains part of the corresponding plaintext or legacy body receipt accounting.

Audit hardening (2026-12-01): the typed adapter requires OpenSSL-backed curl >= 8.13.0. Payload bytes travel as base64 in the owned stdin configuration and expand through 64dec with data-raw; request.json is only an audit copy, so changing that file cannot change the sent body. Leading @ and newline bytes are supported. NUL-containing synthetic bodies are rejected before any client subprocess. This is an explicit adapter limitation.
