# Phase 3 Java client

This component uses direct SunJSSE `SSLSocket` connections and explicit wrapper
profiles. `default` means one socket and no manual retry; it is not a measurement
of the stock Java HTTP client's default retry policy. The TLS implementation is
independent of OpenSSL; HTTP framing and profile decisions are project code.

## Contract

JDK 25.0.5.0.3 is pinned under ignored `artifacts/toolchains/`. The Windows archive
comes from the [Oracle JDK 25 archive](https://www.oracle.com/java/technologies/javase/jdk25-archive-downloads.html):
`https://download.oracle.com/java/25/archive/jdk-25.0.5.0.3_windows-x64_bin.zip`.
Its published SHA256 is
`ac55fd9b11dbd179075dd6f8d2d3a010408145a4443293480bfe187414e73219`.
Download integrity verification and build results must be recorded before use.

Compile `clients/java/Phase3Client.java` to an ignored build directory with
`javac -d artifacts/java-classes clients/java/Phase3Client.java`.
Invoke that JDK's `java -cp artifacts/java-classes Phase3Client` with all flags:

```text
--port INT --ca PATH --operation HEX --groups H,C --profile default|retry|narrow|guarded
```

The operation is exactly 32 lowercase hexadecimal characters. Group lists can
be `H,C`, `H`, or `C`, in that order. `H` maps to `X25519MLKEM768`; `C` maps to
`X25519`. Stdin is a single JSON object `{"payload_b64":"BASE64"}`. The decoded
bytes must be a UTF-8 JSON object whose `operation_id` matches the CLI argument.
They are sent verbatim once per connection as the body of
`POST /operations/{HEX} HTTP/1.1`. The client connects to 127.0.0.1, checks the
certificate for `localhost`, and trusts only the supplied PEM certificate(s).
There is no configurable host, redirect handling or proxy support.

The connection deadline is five seconds total, including TCP connect, handshake,
request write, response read and peer-EOF drain. Each attempt has a fresh SSLContext, so sessions
are not shared across attempts. The HTTP request has fixed content length and
`Connection: close`. No early data API is used.

| Profile | Explicit wrapper behavior after a failed attempt |
| --- | --- |
| `default` | Stop after one attempt |
| `retry` | One retry with the same groups |
| `narrow` | One retry with `C` only |
| `guarded` | Require `H` only before connecting; one attempt and no retry |

Failures include transport/handshake/read errors and non-2xx HTTP statuses.
At most two attempts occur. `guarded` rejects any list containing `C` before
connecting and reports `guard_blocked: true`; it does not merely block a later
transition while allowing an initial classical offer.

Stdout is one JSON object with `stack`, `runtime`, `profile`, `success`,
`guard_blocked`, and `attempts`. Each attempt contains `index`, `groups`,
`configured_named_groups`, `status`, `error`, `tls_protocol`, and
`negotiated_group`, and `local_port` for connection correlation. Unknown values
are null. Configuration/input errors produce
an empty attempts array and a top-level `error`; they occur before networking.
Exit status is 0 for a complete 2xx response, 1 for an exhausted/blocked failed
operation, and 2 for invalid input/setup.

## Evidence boundary

[SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html#setNamedGroups(java.lang.String%5B%5D))
documents named-group order and SunJSSE support. Unknown names may be ignored by
providers, so setting the array alone does not prove a group was offered.
[Oracle's 25.0.5 release notes](https://www.oracle.com/java/technologies/javase/25-0-5-relnotes.html)
report the hybrid TLS implementation and recommend observing the ServerHello
key_share in JSSE handshake debug output to verify negotiation.

`negotiated_group` remains null: this program does not infer a negotiated group
from its requested array or cipher suite. Independent server/wire observations
must establish actual ClientHello supported_groups and ServerHello key_share.
Capability checks are single-connection checks only. No behavior campaign may
run until predictions are frozen and locally committed by the parent.

## Verification

The archive SHA256 matched the pinned value. The extracted runtime reports
`25.0.5.0.3+1-LTS-2`; compilation with `javac -Xlint:all` passed without warnings.
The Java offline harness passed 29 contract assertions. Its first compile failed
because the implementation did not yet exist; the first implementation compile
also exposed a duplicate local pattern variable, corrected before the green run.
No source files or toolchain were installed globally.

Run offline checks with `java -cp artifacts/java-classes Phase3ClientTest` after
compiling both Java files, and `python clients/java/test_cli.py` for subprocess
rejection checks. Run `clients/java/test_capability.py` explicitly with the
project's PQC-capable Python/OpenSSL environment for two independent synthetic
single-connection capability checks. It is not part of offline checks.

The initial real H/C probes returned HTTP 200 and showed the correct wire groups,
but remained INCONCLUSIVE because the relay recorded Windows error 10053 after
the response. Disposable relay boundary diagnostics established the sequence:
upstream response, upstream TCP EOF, two client TLS close alerts, then failure
forwarding the second alert to the closed upstream. JSSE debug named the alerts
`user_canceled` and `close_notify`. No classifier or production relay handling
was changed.

The client now drains peer EOF after the exact response body before closing.
With this change the diagnostic sequence had one close alert and no relay error.
The regression check also failed against an isolated pre-fix build with
INCONCLUSIVE, then passed against the rebuilt client. Uninstrumented H and C
single-connection probes passed: one accepted request, HTTP 200, actual
ClientHello/ServerHello groups 4588 and 29 respectively, no wire errors, and
successful cleanup. Initial passing artifacts are
`artifacts/java-capability-tests/17c8377250844d0fbff30e1950f61f3c` (H) and
`artifacts/java-capability-tests/b5386596f7364f77b83e452cc868425a` (C).
These measurements establish local group capability for this pinned runtime,
not general client behavior. No retry campaign was run by this worker.
