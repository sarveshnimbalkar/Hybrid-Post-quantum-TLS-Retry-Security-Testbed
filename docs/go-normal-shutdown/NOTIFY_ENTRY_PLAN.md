# Notification-entry-only follow-up

The three-marker run 50810570679 completed all three normal HTTP operations and
strict shutdowns. Each process recorded TLS Close, closeNotify and underlying
Close in one goroutine and that order. These are successful cases only; they
cannot establish whether a failing case bypasses the notification path.

Its underlying-close tracepoint pauses after notification entry. That observer
may affect the critical shutdown interval. One further fixed population of three
fresh normal operations will therefore register only closeNotify entry, with
the full caller stack. This adds no requested tracepoint after notification
entry; it does not remove all debugger scheduling effects.

The target remains the original optimized client, with unchanged build flags,
arguments, request samples, fixed offers, certificate checks, socket settings,
deadlines and endpoint. Only the external launcher's tracing selection changes.
No failed operation is retried. All populations and outcomes remain retained.
No variables, arguments, buffers, keys or payload memory are requested.

A captured closeNotify entry whose parent frames include TLS Close and the
known HTTP cleanup chain demonstrates that the notification path was entered
for that observed invocation. It does not prove write success or peer receipt.
Missing entry is inconclusive, never evidence of bypass by default. Failures
remain failures; a later passing batch does not repair an earlier failure.

No further identical batches are planned merely to obtain a particular outcome.
Model/golden values stay unchanged. Paper remains held; stop before the 20%
remaining usage reserve and save a verified checkpoint and backup.
