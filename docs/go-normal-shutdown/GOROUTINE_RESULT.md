# Observed Go close caller identified

[Windows run 50781458730](https://github.com/sarveshnimbalkar/Hybrid-Post-quantum-TLS-Retry-Security-Testbed/actions/runs/50781458730)
captured the same goroutine-aware chain in all three normal operations:

```text
net/http.(*persistConn).readLoop.func1  transport.go:2457
  → net/http.(*persistConn).close      transport.go:3170
  → net/http.(*persistConn).closeLocked transport.go:3185
  → crypto/tls.(*Conn).Close           conn.go:1422
```

The immediate caller is `persistConn.closeLocked`; the originating caller is
the HTTP read loop's deferred cleanup. Each stack also contains readLoop,
dialConn.gowrap2 and runtime.goexit. Goroutine IDs were 18, 18 and 34 in the
three separate processes. No caller is inferred from a nearest native symbol.

All three clients completed HTTP and exited zero. Original strict endpoint
shutdown passed 2/3; request-02 retained WinError 10054. Its captured close chain
is the same as the two error-free cases. The workflow correctly remains failed.
This identifies the caller in these observed operations, including a reset
case; it does not prove a universal explanation of earlier Windows errors.

Delve tracepoints temporarily pause execution and can perturb teardown timing.
The optimized target was not rebuilt by Delve. Client sources, original build
flags, request arguments/bytes, certificate checks, offers, deadlines and strict
assessment functions remain unchanged. The retained executable was unchanged
before/after tracing, SHA256
`19e62f7661488e265caaee2a27271f90ad8d2f0c97842c6a86ec956b65ac0b3a`.
No equality with older runner-built executables is claimed. Target stdout and
stderr were independently checked byte-for-byte against the launcher's output.
Arguments/locals, TLS keys and dumps were not requested.

The first setup run 50780927834 failed before launching any target because its
Delve stream-redirection syntax was wrong. All three setup failures and logs
are retained; they are not normal TLS failures or discarded successful trials.
The corrected run executed one three-operation population. No failed TLS
operation was retried. The launcher also received a missing-configuration guard;
its three offline Go tests and the three Python metadata controls pass.

Saved records are under goroutine-50781458730/; the failed setup summary is
under goroutine-50780927834/. Full archives, including the retained executable,
are in the laptop setup backup. Delve 1.28.0 was isolated in runner.temp using
the checksum in GOROUTINE_PLAN.md, not added to project dependencies or PATH.
The client/endpoint and all 157 original model inputs and golden bytes remain
unchanged. No behavioral repair was applied. The research paper stays held.

The remaining issue is why the normal close/shutdown interaction yields an
endpoint error intermittently. This caller observation alone does not justify
changing the close sequence, suppressing errors or changing published results.
