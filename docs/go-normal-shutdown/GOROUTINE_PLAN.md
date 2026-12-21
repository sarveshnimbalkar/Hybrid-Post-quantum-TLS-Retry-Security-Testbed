# Goroutine-aware close observation

One fixed batch of three fresh normal operations uses the existing three valid
payloads and original go_shutdown.observe, assess and endpoint functions. A
separate launcher executes the unchanged optimized Go binary under Delve 1.28.0
(official Windows archive SHA256 d08e8555482175234a65e0f43a680045827037082cf3e5619e6e665d2120ed14).
This isolated diagnostic dependency is needed to cross the goroutine/native
stack boundary. It is not added to model dependencies or global PATH.

The launcher forwards the original argv and exact stdin/stdout/stderr bytes and
returns the target exit status observed through JSON-RPC. Debugger logs and
sanitized PC/function/file/line/goroutine metadata are separate. Function
arguments, locals, TLS keys and memory dumps are not requested. The RPC listener
is loopback-only with Delve's default same-user restriction.

A tracepoint at crypto/tls.(*Conn).Close briefly pauses execution to collect
up to thirty goroutine-aware frames. This can perturb scheduling; this is not
an unchanged-timing experiment and cannot retroactively explain old resets.
No target source/build flags, request settings, verification, socket options or
deadlines are changed. The original strict assessment remains authoritative;
debugger setup failures remain incomplete failures and are never retried.

No debugger memory writes, function calls, fault injection or group narrowing
are commanded beyond Delve's transient tracepoint machinery. All earlier
populations remain untouched. Paper stays held; stop at 20% remaining usage.
