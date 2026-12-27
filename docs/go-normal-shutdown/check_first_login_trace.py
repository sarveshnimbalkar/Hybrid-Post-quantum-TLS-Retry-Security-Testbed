"""Verify saved first-login runtime records; never execute a client or TLS request."""

import datetime
import hashlib
import json
import re
import runpy
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-first-login"


def load(name: str) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((DATA / name).read_text()))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def timestamp(value: str) -> datetime.datetime:
    value = value.replace("Z", "+00:00")
    value = re.sub(r"(\.\d{6})\d+(?=[+-]\d\d:\d\d$)", r"\1", value)
    return datetime.datetime.fromisoformat(value)


def check_hashes() -> None:
    records = load("record-hashes.json")
    actual = {
        str(path.relative_to(DATA))
        for path in DATA.rglob("*")
        if path.is_file() and path.name != "record-hashes.json"
    }
    require(set(records) == actual, "Record hash coverage differs")
    for name, expected in records.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "First-login record changed: " + name,
        )
    for name, expected in load("native-first-login-trace/source-hashes.json").items():
        source = DATA / "sources" / (name + ".txt")
        require(
            hashlib.sha256(source.read_bytes()).hexdigest() == expected, "Source binding differs"
        )


def check_environment() -> None:
    env = load("native-first-login-trace/environment.json")
    inventory = load("cold-start-cpu2-study/inventory.json")
    require(env["cpu_count"] == 2 and env["admin"] is True, "Runtime environment differs")
    require(env["first_login_capture"] is True, "Not a first-login record")
    require(env["recorder_subprocesses_before_go"] == 0, "Recorder warmup differs")
    require(
        env["relevant_environment"] == {"GOMAXPROCS": None, "GODEBUG": None}, "Overrides differ"
    )
    require(
        (inventory["native_machine"], inventory["process_machine"]) == (0x8664, 0),
        "Not native amd64",
    )
    require(
        inventory["source_and_binary_sha256"] == load("bundle-manifest.json"), "Payload differs"
    )
    require(len(inventory["source_and_binary_sha256"]) == 52, "Pinned file count differs")
    accepted = json.loads((ROOT / "windows-amd64-kernel/native/inventory.json").read_text())
    require(
        inventory["source_and_binary_sha256"] == accepted["source_and_binary_sha256"],
        "Accepted payload differs",
    )
    require(
        inventory["declared_plain_probes"] == 3 and inventory["timeout_seconds"] == 30,
        "Probe scope differs",
    )


def check_recorder() -> None:
    complete = load("native-first-login-trace/completion.json")
    require(
        all(
            complete[key] is True
            for key in ("probes_completed", "trace_completed", "report_completed")
        ),
        "Capture incomplete",
    )
    require(
        complete["tls_requests"] == 0 and complete["go_timeout_seconds"] == 30,
        "Capture scope differs",
    )
    stats = load("native-first-login-trace/session-statistics.json")
    require(stats["events_lost"] == 0 and stats["buffers_lost"] == 0, "Trace loss")
    require(stats["circular_wrap_possible"] is False, "Trace may have wrapped")
    require(all(call["status"] == 0 for call in stats["calls"]), "Recorder API failed")
    status = DATA / "native-first-login-trace/trace-report.status.txt"
    require(status.read_text().strip() == "0", "Windows trace decoding failed")


def check_probes() -> None:
    result = load("cold-start-cpu2-study/result.json")
    summary = load("trace-filtered-summary.json")
    probes = result["probes"]
    events = summary["go_process_events"]
    starts = [event for event in events if event["event_id"] == "1"]
    exits = {int(event["data"]["ProcessID"]): event for event in events if event["event_id"] == "2"}
    require(len(probes) == len(starts) == len(exits) == 3, "Declared launch count differs")
    require(
        result["source_unchanged"] is True and result["tls_requests"] == 0,
        "Scope or payload differs",
    )
    require(
        len({int(event["data"]["ParentProcessID"]) for event in starts}) == 1,
        "Parent identity differs",
    )
    for probe, start, timing in zip(probes, starts, summary["correlated_timings"], strict=True):
        require(probe["exit_status"] == 0 and probe["timed_out"] is False, "Go launch failed")
        require(
            probe["timeout_seconds"] == 30 and probe["initialization_trace"] is False,
            "Probe changed",
        )
        end = exits[int(start["data"]["ProcessID"])]
        require(int(end["data"]["ExitCode"]) == 0, "ETW exit disagrees")
        elapsed = probe["after"]["monotonic"] - probe["before"]["monotonic"]
        before = (timestamp(start["time"]) - timestamp(probe["before"]["utc"])).total_seconds()
        lifetime = (timestamp(end["time"]) - timestamp(start["time"])).total_seconds()
        require(
            abs(elapsed - timing["total_monotonic_seconds"]) < 0.000001,
            "Elapsed correlation differs",
        )
        require(
            abs(before - timing["before_process_event_seconds"]) < 0.000001,
            "Start correlation differs",
        )
        require(
            abs(lifetime - timing["process_event_lifetime_seconds"]) < 0.000001,
            "Exit correlation differs",
        )


def check_private_capture(root: Path) -> None:
    for name, record in load("private-capture-hashes.json").items():
        path = root / name
        require(path.stat().st_size == record["bytes"], "Private capture size differs: " + name)
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        require(digest.hexdigest() == record["sha256"], "Private capture hash differs: " + name)


def check_trace_derivation(root: Path) -> None:
    """Rebuild filtered Go events and provider counts from the private Windows XML."""
    counts: Counter[str] = Counter()
    matches: Counter[str] = Counter()
    processes: list[dict[str, Any]] = []
    files: list[dict[str, Any]] = []
    path = root / "native-first-login-trace/events.xml"
    # Caller first authenticates this locally generated Windows XML against its saved SHA-256.
    for _, event in ET.iterparse(path, events=("end",)):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        system, data = event.find("{*}System"), event.find("{*}EventData")
        if system is None:
            raise ValueError("Event system missing")
        provider, clock = system.find("{*}Provider"), system.find("{*}TimeCreated")
        if provider is None or clock is None:
            raise ValueError("Provider or timestamp missing")
        name = provider.get("Name", provider.get("Guid", ""))
        counts[name] += 1
        values = {field.get("Name"): field.text for field in data} if data is not None else {}
        event_id = system.findtext("{*}EventID")
        if any("go-amd64.exe" in str(value).lower() for value in values.values()):
            matches[str((name, event_id))] += 1
            row = dict(time=clock.get("SystemTime"), event_id=event_id, data=values)
            if name == "Microsoft-Windows-Kernel-Process" and event_id in ("1", "2", "5", "6"):
                processes.append(dict(row, provider=name))
            if name == "Microsoft-Windows-Kernel-File":
                execution = system.find("{*}Execution")
                files.append(
                    dict(row, execution=dict(execution.attrib) if execution is not None else {})
                )
        event.clear()
    summary = load("trace-filtered-summary.json")
    require(dict(counts) == summary["provider_counts"], "Provider counts differ from raw trace")
    require(dict(matches) == summary["go_event_counts"], "Go event counts differ from raw trace")
    require(processes == summary["go_process_events"], "Go process events differ from raw trace")
    expected_files = json.loads((DATA / "go-file-events.json").read_text())
    require(files == expected_files, "Go file events differ from raw trace")


if __name__ == "__main__":
    check_hashes()
    check_environment()
    check_recorder()
    check_probes()
    if len(sys.argv) == 2:
        check_private_capture(Path(sys.argv[1]))
        check_trace_derivation(Path(sys.argv[1]))
    elif len(sys.argv) != 1:
        raise ValueError("Optional argument: private collected-first-login directory")
    runpy.run_path(str(ROOT / "check_native_etw_validation.py"))
    print("Fresh first-login Go launches: 3/3; unchanged 30-second timeout; zero trace loss.")
