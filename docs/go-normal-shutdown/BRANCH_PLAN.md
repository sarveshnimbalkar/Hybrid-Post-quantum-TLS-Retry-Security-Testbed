# Bounded normal notification-branch observation

Following NEXT_CLOSE_BRANCH.md, one fixed batch of three fresh normal operations
records entries to tls.Conn.Close, tls.Conn.closeNotify and net.conn.Close.
All three tracepoints must resolve before the target is continued. The target
is the original optimized client built by the existing prepare function; only
the external diagnostic launcher receives the branch-mode setting.

Preserve the original request profiles, fixed offers, inputs, certificate and
hostname checks, deadlines, endpoint and strict assessment. No prior operation
is retried or replaced. All failures and incomplete captures remain visible.
No change to client, verdict, schema, frozen prediction or golden data is allowed.

Record source locations, thread/goroutine identities, registered tracepoint
identity, debugger-stop sequence and controller observation timestamps. These
timestamps describe when a stopped state was received, not unperturbed target
execution times. They are strings to preserve nanosecond values in JSON readers.
Arguments, locals, TLS buffers, keys and payload memory are not requested.

Analyze each process separately, with its one original connection. A raw-close
stack must descend from the observed TLS Close in the same goroutine before
linking those markers. closeNotify entry alone does not prove a successful write
or peer receipt. Missing notification alone does not prove an active-write
bypass: retain it as missing evidence unless a complete sequence supports more.
Additional debugger pauses can change scheduling; do not claim causality from
pass/fail frequency or use a later clean run as a repair.

The launcher defaults to the previous single-marker mode. Its frame projection
still excludes values; unwind failures are now explicitly retained. New tests
check mode separation and error retention. The model and old observations are
untouched. Paper remains on hold; stop and save before 20% remaining usage.
