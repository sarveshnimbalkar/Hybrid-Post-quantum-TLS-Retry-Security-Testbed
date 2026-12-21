"""Recompute saved normal WPR findings without TLS execution or raw system traces."""

import calendar
import datetime
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent / "wpr-50760084741"
REPO = ROOT.parents[2]


def timestamp_ns(text: str) -> int:
    if not text.endswith("+00:00"):
        raise ValueError("Expected canonical UTC ETW timestamp")
    stem, fraction = text[:-6].split(".")
    if len(fraction) != 9:
        raise ValueError("Expected nine-digit ETW fractional timestamp")
    seconds = calendar.timegm(datetime.datetime.fromisoformat(stem).timetuple())
    return seconds * 10**9 + int(fraction)


def check_lifetime(name: str, case: dict[str, Any], life: dict[str, Any]) -> None:
    original = json.loads((ROOT / "observations" / name / "observation.json").read_text())
    events = original["events"]
    begin = next(e["utc_ns"] for e in events if e["stage"] == "client.process_start")
    finish = next(e["utc_ns"] for e in events if e["stage"] == "client.process_return")
    start, end = life["start"], life["end"]
    for row, opcode in ((start, "Start"), (end, "End")):
        if row["header"]["Opcode"] != opcode or row["data"]["ImageFileName"] != "existing-go.exe":
            raise ValueError("Unexpected executable or lifecycle event")
        if int(row["data"]["ProcessId"], 0) != life["pid"]:
            raise ValueError("Process lifetime and socket PID disagree")
    if start["data"]["UniqueProcessKey"] != end["data"]["UniqueProcessKey"]:
        raise ValueError("Process lifetime keys disagree")
    if end["data"]["ExitStatus"] != "0":
        raise ValueError("Observed Go process did not exit zero")
    (rst,) = [
        e
        for e in case["tcp_events"]
        if e["side"] == "client" and e["header"]["Task"] == "TcpRstSend"
    ]
    if int(rst["header"]["Execution"]["ProcessID"]) != life["pid"]:
        raise ValueError("Reset execution context differs from socket-bound PID")
    times = [
        timestamp_ns(e["header"]["TimeCreated"]["SystemTime"])
        for e in (start, rst, life["terminate"], end)
    ]
    if not (begin <= times[0] <= times[1] < times[2] <= times[3] <= finish):
        raise ValueError("Observed lifecycle order differs from recorded finding")


def check_case(name: str, case: dict[str, Any]) -> dict[str, Any]:
    folder = ROOT / "observations" / name
    original = json.loads((folder / "observation.json").read_text())
    if case["assessment"] != original["assessment"]:
        raise ValueError("Assessment differs from original observation")
    (accepted,) = [e for e in original["events"] if e["stage"] == "tcp.accept"]
    server = f"127.0.0.1:{accepted['local'][1]}"
    client = f"127.0.0.1:{accepted['peer'][1]}"
    (attempt,) = json.loads((folder / "stdout.bin").read_bytes())["attempts"]
    (connection,) = attempt["connections"]
    if connection["local_address"] != client or connection["remote_address"] != server:
        raise ValueError("Original client and accepted socket disagree")
    counts = {"client_rst_send": 0, "server_rst_receive": 0, "client_abort_request": 0}
    tasks = {
        ("client", "TcpRstSend"): "client_rst_send",
        ("server", "TcpConnectionTerminatedRcvdRst"): "server_rst_receive",
        ("client", "TcpAbortTcbRequest"): "client_abort_request",
    }
    for event in case["tcp_events"]:
        data, header = event["data"], event["header"]
        if header["Provider"]["Name"] != "Microsoft-Windows-TCPIP":
            raise ValueError("Unexpected event provider")
        expected = (client, server) if event["side"] == "client" else (server, client)
        actual = (
            data.get("LocalAddress", data.get("LocalSockAddr")),
            data.get("RemoteAddress", data.get("RemoteSockAddr")),
        )
        if actual != expected:
            raise ValueError("TCP event does not match original full socket pair")
        key = tasks.get((event["side"], header["Task"]))
        if key is not None:
            counts[key] += 1
    return dict(case=name, **original["assessment"], **counts)


def main() -> None:
    for name, expected in json.loads((ROOT / "record-hashes.json").read_text()).items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved WPR record changed: " + name)
    for name, expected in json.loads((ROOT / "source-manifest.json").read_text()).items():
        if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Diagnostic source changed: " + name)
    paired = json.loads((ROOT / "paired-tcp-events.json").read_text())["cases"]
    if set(paired) != {f"request-{i:02}" for i in range(1, 13)}:
        raise ValueError("Incomplete WPR request population")
    rows = [check_case(name, case) for name, case in paired.items()]
    lifetimes = json.loads((ROOT / "client-process-lifetimes.json").read_text())["cases"]
    if set(lifetimes) != set(paired):
        raise ValueError("Incomplete client process lifetimes")
    for name, case in paired.items():
        check_lifetime(name, case, lifetimes[name])
    summary = json.loads((ROOT / "observations/summary.json").read_text())
    application = sum(row["application_complete"] is True for row in rows)
    strict = sum(row["strict_pass"] is True for row in rows)
    if (application, strict) != (summary["application_completed"], summary["strict_passed"]):
        raise ValueError("Summary does not match individual requests")
    print(f"Normal HTTP: {application}/12; strict shutdown: {strict}/12")
    for key in ("client_rst_send", "server_rst_receive", "client_abort_request"):
        print(f"{key}: {sum(row[key] > 0 for row in rows)}/12 requests")
    print("All 12 existing-go.exe lifetimes matched; reset precedes recorded Terminate/End events.")
    print(
        "Reset presence also occurs in clean cases; cause of differing SSL outcomes remains open."
    )


if __name__ == "__main__":
    main()
