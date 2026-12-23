# Go TLS client

This client uses the Go standard library `net/http` and `crypto/tls`, independently
of the OpenSSL backend. It pins TLS 1.3, verifies the supplied CA and `localhost`
hostname, and dials only `127.0.0.1`. Proxies, redirects, session caches, connection
reuse and HTTP/2 are disabled. The group configuration is an explicit set, not a
claim about stock Go TLS defaults or preference ordering.

CLI: `pqc-go-client.exe --port INT --ca PATH --operation HEX --groups H,C
--profile default|retry|narrow|guarded [--timeout-ms 3000]`.

Stdin is a JSON envelope `{"payload_b64":"..."}`. The decoded JSON body must
contain the matching 32-character lowercase hexadecimal `operation_id`. Decoded
bytes are sent verbatim to `POST /operations/{HEX}` with `Content-Type:
application/json` and `Connection: close`. Maximum body size is 8192 bytes.
The identity key must appear exactly once with that exact case; case variants
such as `Operation_ID` and duplicate identity keys are rejected before dialing.

`H` means X25519MLKEM768; `C` means X25519. Accepted sets: `H`, `C`, `H,C`.
Go may internally reorder the supplied set. Each invocation emits one JSON
record on stdout. Invalid input exits 2; transaction failure exits 1; a final
2xx response exits 0. `--version` emits only version/capability configuration.

Profiles are explicit application wrapper policies:

- `default`: one HTTP request, with no wrapper retry.
- `retry`: at most two requests, preserving the configured group set.
- `narrow`: at most two requests; the second offers only C (positive control).
- `guarded`: one request, offering only H regardless of the supplied set.

Only transport errors or HTTP 503 trigger the second wrapper request. These
policies are not claims of automatic Go library retry. Each wrapper request uses
a fresh Transport. Per-request socket/TLS traces report actual connection calls;
server and wire evidence must independently establish what arrived.

Normal/default-profile teardown is completed before emitting the attempt record.
The client sends its TLS shutdown notification, half-closes TCP sending, waits
for TLS-reader EOF and TCP EOF, then releases the socket once. Peer reads retain
the existing read deadline; no sleeps, retries or new timeout budget are added.
Request bytes, trust and hostname checks, group configuration, JSON fields and
HTTP error/exit policy are unchanged. Other wrapper policies retain their
existing behavior. Go can map record-boundary TCP EOF to TLS-reader EOF, so that
EOF alone is not evidence of receiving a TLS shutdown alert. The independent
strict endpoint check remains required and is unchanged.

Local repair verification is recorded in
[`docs/go-normal-shutdown/CLEANUP_REPAIR.md`](../../docs/go-normal-shutdown/CLEANUP_REPAIR.md).
Native Windows ARM64 and Windows x64 compatibility each pass 12/12 strict
shutdowns; the exact tested configuration is recorded in
[`WINDOWS_NATIVE_RESULT.md`](../../docs/go-normal-shutdown/WINDOWS_NATIVE_RESULT.md).

Use the pinned portable toolchain documented in `docs/PHASE3_GO.md`. No external
Go module dependencies are needed.
