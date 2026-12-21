"""Describe captured close entries; absence never becomes a bypass verdict."""

from typing import Any

TLS_CLOSE = "crypto/tls.(*Conn).Close"
NOTIFY = "crypto/tls.(*Conn).closeNotify"
RAW_CLOSE = "net.(*conn).Close"
HTTP_CLEANUP = "net/http.(*persistConn).readLoop.func1"


def linked_entry(stack: dict[str, Any], function: str) -> bool:
    frames = stack.get("frames")
    gid = stack.get("goroutine_id")
    if type(gid) is not int or gid <= 0 or not isinstance(frames, list) or not frames:
        return False
    if any(not isinstance(frame, dict) or frame.get("unwind_error") for frame in frames):
        return False
    names = [frame.get("function") for frame in frames]
    return names[0] == function and TLS_CLOSE in names and HTTP_CLEANUP in names


def describe(trace: dict[str, Any]) -> dict[str, Any]:
    functions = trace.get("trace_functions")
    installed = trace.get("installed_tracepoints")
    if not isinstance(functions, list) or not isinstance(installed, dict):
        raise ValueError("Tracepoint installation receipt missing")
    if set(installed.values()) != set(functions) or len(installed) != len(functions):
        raise ValueError("Installed tracepoints disagree with requested functions")
    if len(set(functions)) != len(functions):
        raise ValueError("Requested function population is ambiguous")
    if NOTIFY not in functions:
        raise ValueError("Notification entry was not registered")
    stacks = trace.get("stacks")
    if not isinstance(stacks, list):
        raise ValueError("Captured stack population missing")
    notify = [s for s in stacks if s.get("trace_function") == NOTIFY]
    linked_notify = [s for s in notify if linked_entry(s, NOTIFY)]
    raw = [s for s in stacks if s.get("trace_function") == RAW_CLOSE and linked_entry(s, RAW_CLOSE)]
    ordered = False
    if len(linked_notify) == 1 and len(raw) == 1:
        first, second = linked_notify[0], raw[0]
        ordered = (
            first["goroutine_id"] == second["goroutine_id"]
            and first["stop_index"] < second["stop_index"]
        )
    return dict(
        target_exit_observed=trace.get("exit_observed") is True,
        target_exit_status=trace.get("exit_status"),
        notification_marker_hits=len(notify),
        underlying_close_entry_requested=RAW_CLOSE in functions,
        notification_entries_linked_to_http_cleanup=len(linked_notify),
        underlying_close_entries_linked_to_http_cleanup=len(raw),
        notification_before_raw_in_same_goroutine=ordered,
        notification_path_entry_observed=bool(linked_notify),
        bypass_demonstrated=False,
        limit="Entry is not write success or peer receipt; missing entry is inconclusive.",
    )
