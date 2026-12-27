"""Verify saved first-login replay records, without executing a client or TLS request."""

import hashlib
import json
import runpy
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-fresh-replay-02"


def load(name: str) -> Any:
    return json.loads((DATA / name).read_text())


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_records() -> None:
    hashes = load("record-hashes.json")
    require(
        set(hashes)
        == {
            str(p.relative_to(DATA))
            for p in DATA.rglob("*")
            if p.is_file() and p.name != "record-hashes.json"
        },
        "Fresh record coverage differs",
    )
    for name, expected in hashes.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "Fresh record changed: " + name,
        )
    environment = load("observations/environment.json")
    for name, expected in environment["source_hashes"].items():
        require(
            hashlib.sha256((DATA / "sources" / (name + ".txt")).read_bytes()).hexdigest()
            == expected,
            "Executed source binding differs",
        )
    require(
        environment["cpu_count"] == 2 and environment["admin"] is True, "Guest environment differs"
    )
    require(
        environment["first_ever_launch"] is True
        and environment["first_login_fresh_install"] is True,
        "First-login declaration differs",
    )
    require(environment["cold_boot_existing_guest"] is False, "Existing-guest replay substituted")
    require(
        environment["relevant_environment"] == {"GOMAXPROCS": None, "GODEBUG": None},
        "Runtime override differs",
    )
    original = json.loads((ROOT / "windows-amd64-first-login/bundle-manifest.json").read_text())
    require(load("observations/bundle-before.json") == original, "Pinned bundle differs")
    fixture = load("fixture-bindings.json")
    previous = json.loads(
        (ROOT / "windows-amd64-phase-study/observations/inventory.json").read_text()
    )["added_file_sha256"]
    require(
        all(previous["fixture-current/" + name] == value for name, value in fixture.items()),
        "Reused fixture differs",
    )
    require(
        hashlib.sha256((DATA / "fixture-certificate.pem").read_bytes()).hexdigest()
        == fixture["cert.pem"],
        "Certificate binding differs",
    )


def check_outcome() -> None:
    complete = load("observations/completion.json")
    require(
        complete["version_completed"] is True and complete["version_timed_out"] is False,
        "Recorded startup outcome differs",
    )
    require(
        complete["timeout_seconds"] == 30 and complete["tls_result_present"] is True,
        "Timeout or scope differs",
    )
    require(
        load("observations/decode.json") == {"exit_status": 0, "timed_out": False},
        "Trace decode failed",
    )
    stats = load("observations/session-statistics.json")
    require(
        stats["events_lost"] == stats["buffers_lost"] == 0
        and stats["circular_wrap_possible"] is False,
        "Trace incomplete",
    )
    require(all(c["status"] == 0 for c in stats["calls"]), "Recorder API failed")
    require(
        load("observations/live-storage.json")["free"] > 128 * 1024 * 1024,
        "Insufficient trace storage",
    )
    version, spawn, trace = (
        load("observations/version.json"),
        load("observations/spawn.json"),
        load("trace-summary.json"),
    )
    require(version["exit_status"] == 0 and version["timed_out"] is False, "Version result differs")
    values = dict(
        total_seconds=version["after"]["monotonic"] - version["before"]["monotonic"],
        creation_seconds=spawn["after"]["monotonic"] - spawn["before"]["monotonic"],
        after_creation_seconds=version["after"]["monotonic"] - spawn["after"]["monotonic"],
    )
    require(
        all(abs(value - trace["version_timing"][key]) < 0.000001 for key, value in values.items()),
        "Timing summary differs",
    )
    require(trace["version_timing"]["version_pid"] == spawn["pid"], "Version PID differs")
    require(
        len(trace["processes"]) == 13 and all(p["exit_code"] == 0 for p in trace["processes"]),
        "Go process outcome differs",
    )
    require(trace["failure_dump_branch_exercised"] is False, "Dump exercise claim differs")
    require(not (DATA / "observations/deadline-failure.json").exists(), "Unexpected timeout record")


if __name__ == "__main__":
    check_records()
    check_outcome()
    helpers = runpy.run_path(str(ROOT / "check_cold_replay.py"))
    helpers["check_tls"](DATA)
    if len(sys.argv) == 2:
        helpers["check_private"](Path(sys.argv[1]), DATA)
    elif len(sys.argv) != 1:
        raise ValueError("Optional argument: private fresh-replay collected directory")
    original_args = sys.argv[:]
    try:
        sys.argv = [str(ROOT / "check_cold_replay.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        sys.argv = original_args
    print("Fresh first-login replay: timeout not reproduced; normal TLS 12/12; zero trace loss.")
