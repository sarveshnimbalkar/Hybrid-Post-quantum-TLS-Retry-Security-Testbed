"""Check saved hardened-collector results; no client or TLS request is executed."""

import hashlib
import json
import runpy
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-hardened-replay-03"


def load(path: Path) -> Any:
    return json.loads(path.read_text())


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_records() -> None:
    hashes = load(DATA / "record-hashes.json")
    files = {
        str(p.relative_to(DATA))
        for p in DATA.rglob("*")
        if p.is_file() and p.name != "record-hashes.json"
    }
    require(set(hashes) == files, "Batch hash coverage differs")
    for name, expected in hashes.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "Batch record changed: " + name,
        )
    plan = load(DATA / "plan.json")
    require(
        plan["maximum_cold_boots"] == 3 and plan["version_timeout_seconds"] == 30,
        "Declared scope differs",
    )
    require(plan["run_ids"] == ["03-1", "03-2", "03-3"], "Declared runs differ")
    require(plan["stop_on_first_startup_or_tls_failure"] is True, "Stop rule differs")
    require(
        plan["forced_failures"] is False and plan["group_narrowing"] is False,
        "Ordinary scope differs",
    )
    certificate = hashlib.sha256((DATA / "fixture-certificate.pem").read_bytes()).hexdigest()
    require(certificate == plan["fixture_sha256"]["cert.pem"], "Current fixture differs")
    guard = hashlib.sha256((ROOT / "timeout_capture.py").read_bytes()).hexdigest()
    require(
        hashlib.sha256((DATA / "sources/timeout_capture.py.txt").read_bytes()).hexdigest() == guard,
        "Tested guard differs",
    )


def check_run(run_id: str, helpers: dict[str, Any], private_root: Path | None) -> None:
    data = DATA / "runs" / run_id
    obs = data / "observations"
    env = load(obs / "environment.json")
    require(
        env["run_id"] == run_id and env["cpu_count"] == 2 and env["admin"] is True,
        "Run environment differs",
    )
    require(
        env["cold_boot_existing_guest"] is True and env["first_ever_launch"] is False,
        "Boot scope differs",
    )
    require(
        env["relevant_environment"] == {"GOMAXPROCS": None, "GODEBUG": None},
        "Runtime overrides differ",
    )
    for name, expected in env["source_hashes"].items():
        require(
            hashlib.sha256((DATA / "sources" / (name + ".txt")).read_bytes()).hexdigest()
            == expected,
            "Executed helper binding differs",
        )
    original = load(ROOT / "windows-amd64-first-login/bundle-manifest.json")
    require(load(obs / "bundle-before.json") == original, "Pinned model bundle differs")
    version, spawn = load(obs / "version.json"), load(obs / "spawn.json")
    require(
        version["timed_out"] is False and version["exit_status"] == 0,
        "Recorded startup result differs",
    )
    require(load(obs / "completion.json")["timeout_seconds"] == 30, "Version deadline differs")
    require(not (obs / "deadline-failure.json").exists(), "Unexpected deadline failure")
    stats = load(obs / "session-statistics.json")
    require(
        stats["events_lost"] == stats["buffers_lost"] == 0
        and stats["circular_wrap_possible"] is False,
        "Trace incomplete",
    )
    require(all(c["status"] == 0 for c in stats["calls"]), "Recorder API failed")
    require(load(obs / "decode.json") == {"exit_status": 0, "timed_out": False}, "Decoder failed")
    trace = load(data / "trace-summary.json")
    require(
        len(trace["processes"]) == 13 and all(p["exit_code"] == 0 for p in trace["processes"]),
        "Go lifecycle differs",
    )
    timings = dict(
        total_seconds=version["after"]["monotonic"] - version["before"]["monotonic"],
        creation_seconds=spawn["after"]["monotonic"] - spawn["before"]["monotonic"],
        after_creation_seconds=version["after"]["monotonic"] - spawn["after"]["monotonic"],
    )
    require(
        all(abs(value - trace["version_timing"][key]) < 0.000001 for key, value in timings.items()),
        "Timing derivation differs",
    )
    require(trace["version_timing"]["version_pid"] == spawn["pid"], "Version PID differs")
    helpers["check_tls"](data)
    if private_root is not None:
        helpers["check_private"](private_root / run_id, data)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise ValueError("Optional argument: private batch collected directory")
    private = Path(sys.argv[1]) if len(sys.argv) == 2 else None
    check_records()
    helpers = runpy.run_path(str(ROOT / "check_cold_replay.py"))
    batch = load(DATA / "batch-summary.json")
    require(
        batch["completed"] == 3 and batch["timeout_reproduced"] is False, "Batch outcome differs"
    )
    require(
        [row["run_id"] for row in batch["runs"]] == ["03-1", "03-2", "03-3"],
        "Batch run coverage differs",
    )
    for row in batch["runs"]:
        check_run(row["run_id"], helpers, private)
        require(row["strict_passed"] == 12 and row["endpoint_errors"] == 0, "TLS aggregate differs")
        version = load(DATA / "runs" / row["run_id"] / "observations/version.json")
        require(
            abs(
                row["version_seconds"]
                - (version["after"]["monotonic"] - version["before"]["monotonic"])
            )
            < 0.000001,
            "Batch timing differs",
        )
    args = sys.argv[:]
    try:
        sys.argv = [str(ROOT / "check_fresh_replay.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        sys.argv = args
    print("Hardened batch verified: 3/3 startups, 36/36 strict normal TLS; timeout not reproduced.")
