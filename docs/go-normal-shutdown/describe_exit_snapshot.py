"""Describe process-exit metadata without inferring a reset cause."""

from typing import Any


def describe(trace: dict[str, Any], original: dict[str, Any]) -> dict[str, Any]:
    rows = trace.get("exit_goroutines", [])
    complete = trace.get("snapshot_complete") is True and bool(rows)
    seen: set[int] = set()
    cleanup: list[int] = []
    terminal: list[int] = []
    for row in rows:
        gid, frames = row.get("goroutine_id"), row.get("frames", [])
        if type(gid) is not int or gid <= 0 or gid in seen or row.get("error") or not frames:
            complete = False
            continue
        seen.add(gid)
        if any(f.get("unwind_error") or not f.get("function") for f in frames):
            complete = False
        names = [f.get("function") if isinstance(f.get("function"), str) else "" for f in frames]
        if any(
            "net/http.(*persistConn)." in n
            or n
            in ("crypto/tls.(*Conn).Close", "crypto/tls.(*Conn).closeNotify", "net.(*conn).Close")
            for n in names
        ):
            cleanup.append(gid)
        if names[0] == "runtime.goexit":
            terminal.append(gid)
    markers = [s for s in trace.get("stacks", []) if s.get("trace_function") == "os.Exit"]
    main = False
    receipt: int | None = None
    if len(markers) == 1:
        marker = markers[0]
        frames = marker.get("frames", [])
        main = len(frames) >= 2 and [f.get("function") for f in frames[:2]] == [
            "os.Exit",
            "main.main",
        ]
        main = (
            main
            and type(marker.get("goroutine_id")) is int
            and marker["goroutine_id"] in seen
            and not any(f.get("unwind_error") for f in frames)
        )
        stamp = marker.get("observed_utc_ns", "")
        if isinstance(stamp, str) and stamp.isascii() and stamp.isdigit():
            receipt = int(stamp)
    complete = complete and main and trace.get("exit_observed") is True
    exceptions = [
        e["utc_ns"]
        for e in original.get("events", [])
        if e.get("stage") == "ssl.unwrap.c_exception.shutdown" and type(e.get("utc_ns")) is int
    ]
    return dict(
        snapshot_usable=complete,
        enumerated_goroutines=len(seen),
        cleanup_goroutines=sorted(cleanup) if complete else None,
        terminal_goroutines=sorted(terminal) if complete else None,
        pending_cleanup_observed=bool(cleanup) if complete else None,
        main_exit_marker_observed=main,
        endpoint_shutdown_exception_count=len(exceptions),
        exception_before_exit_receipt=(
            max(exceptions) < receipt if exceptions and receipt is not None else None
        ),
        exception_to_receipt_ms=(
            round((receipt - max(exceptions)) / 1_000_000, 3)
            if exceptions and receipt is not None
            else None
        ),
        limit="Snapshot absence is not proof of prior write success. UTC receipts are not packet times; debugger pauses perturb scheduling.",
    )
