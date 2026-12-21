"""Interpret location-only write markers; missing observations stay inconclusive."""

from typing import Any

NOTIFY = "crypto/tls.(*Conn).closeNotify"
WRITE = "crypto/tls.(*Conn).writeRecordLocked"
ALERT = "crypto/tls.(*Conn).sendAlertLocked"
UNDERLYING = "crypto/tls.(*Conn).write"
CLEANUP = "net/http.(*persistConn).readLoop.func1"


def matches(stack: dict[str, Any], line: int, function: str) -> bool:
    frames = stack.get("frames")
    gid = stack.get("goroutine_id")
    if type(gid) is not int or gid <= 0 or not isinstance(frames, list) or not frames:
        return False
    if any(not isinstance(f, dict) or f.get("unwind_error") for f in frames):
        return False
    first = frames[0]
    names = [f.get("function") for f in frames]
    return (
        stack.get("trace_function") == f"crypto/tls/conn.go:{line}"
        and first.get("function") == function
        and first.get("line") == line
        and str(first.get("file", "")).replace("\\", "/").endswith("/crypto/tls/conn.go")
        and NOTIFY in names
        and CLEANUP in names
        and (function not in (WRITE, UNDERLYING) or ALERT in names)
    )


def describe(trace: dict[str, Any], original: dict[str, Any]) -> dict[str, Any]:
    stacks = trace.get("stacks", [])
    successes = [s for s in stacks if matches(s, 1037, WRITE)]
    errors = [s for s in stacks if matches(s, 1035, WRITE)]
    returns = [s for s in stacks if matches(s, 1478, NOTIFY)]
    underlying = [s for s in stacks if matches(s, 954, UNDERLYING)]
    pairs = [
        s
        for s in successes
        if any(
            s["goroutine_id"] == u["goroutine_id"]
            and type(u.get("stop_index")) is int
            and type(s.get("stop_index")) is int
            and 0 <= u["stop_index"] < s["stop_index"]
            for u in underlying
        )
    ]
    reset_observations = [
        e["utc_ns"]
        for e in original.get("events", [])
        if e.get("stage") == "ssl.unwrap.c_exception.shutdown" and type(e.get("utc_ns")) is int
    ]
    before = [
        s
        for s in successes
        if str(s.get("observed_utc_ns", "")).isdigit()
        and reset_observations
        and int(s["observed_utc_ns"]) < min(reset_observations)
    ]
    return dict(
        successful_local_notification_write_markers=len(successes),
        failed_local_notification_write_markers=len(errors),
        notification_send_return_markers=len(returns),
        underlying_notification_write_return_markers=len(underlying),
        underlying_return_then_nil_error_same_goroutine=len(pairs),
        endpoint_shutdown_exception_observations=len(reset_observations),
        success_receipt_before_endpoint_exception=len(before),
        missing_marker_is_inconclusive=not successes and not errors,
        limit="TLS-helper success may buffer; paired underlying return excludes that path. Neither proves peer receipt; UTC receipts are not packet timestamps.",
    )
