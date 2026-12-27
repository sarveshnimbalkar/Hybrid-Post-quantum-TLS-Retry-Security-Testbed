"""Recheck phase timings and saved normal TLS observations without network requests."""

import hashlib
import json
import runpy
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-phase-study"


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
        "Record coverage differs",
    )
    for name, expected in hashes.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "Record changed: " + name,
        )
    inventory = load("observations/inventory.json")
    accepted = json.loads((ROOT / "windows-amd64-first-login/bundle-manifest.json").read_text())
    require(inventory["source_and_binary_sha256"] == accepted, "Pinned bundle differs")
    for source, file in [
        ("run_phase_study.py", "controller-source.txt"),
        ("fixture-current/cert.pem", "certificate.pem"),
    ]:
        require(
            hashlib.sha256((DATA / file).read_bytes()).hexdigest()
            == inventory["added_file_sha256"][source],
            "Diagnostic source/fixture differs",
        )


def check_versions() -> None:
    inventory = load("observations/inventory.json")
    require(
        inventory["cpu_count"] == 2 and inventory["machine"] == "AMD64", "Declared platform differs"
    )
    require(
        inventory["first_ever_launch"] is False and inventory["first_launch_after_reboot"] is True,
        "Startup scope differs",
    )
    require(
        inventory["environment"] == {"GODEBUG": None, "GOMAXPROCS": None},
        "Runtime overrides differ",
    )
    probes = load("observations/versions.json")["probes"]
    require(len(probes) == inventory["declared_version_probes"] == 3, "Probe count differs")
    for index, row in enumerate(probes, 1):
        require(
            row["index"] == index and row["timeout_seconds"] == 30, "Probe deadline/order differs"
        )
        require(row["timed_out"] is False and row["exit_status"] == 0, "Startup probe failed")
        phases = dict(
            creation_seconds=("before", "created"),
            communicate_seconds=("created", "after"),
            total_seconds=("before", "after"),
        )
        for key, (start, end) in phases.items():
            elapsed = row[end]["monotonic"] - row[start]["monotonic"]
            require(abs(elapsed - row[key]) < 0.000001, "Phase timing differs")


def check_normal_tls() -> None:
    sys.path.insert(0, str(ROOT.parents[1]))
    from tools.platform_checks import existing_clients, go_shutdown

    cases = cast(list[dict[str, Any]], load("observations/cases.json"))
    require(len(cases) == 12, "TLS case count differs")
    for index, expected in enumerate(cases, 1):
        folder = DATA / "observations" / f"request-{index:02d}"
        record = json.loads((folder / "observation.json").read_text())
        argv = record["argv"]
        require(argv[argv.index("--groups") + 1] == "H,C", "Normal group set differs")
        require(argv[argv.index("--profile") + 1] == "default", "Normal profile differs")
        operation = argv[argv.index("--operation") + 1]
        body = existing_clients.request_body(operation, (index - 1) % 3)
        response = json.dumps(dict(operation_id=operation, ok=True)).encode("ascii") + b"\n"
        process = subprocess.CompletedProcess(
            argv,
            record["events"][-1]["returncode"],
            stdout=(folder / "stdout.bin").read_bytes(),
            stderr=(folder / "stderr.bin").read_bytes(),
        )
        require(record["events"][-1]["stage"] == "client.process_return", "Process exit absent")
        actual = go_shutdown.assess(process, record["captures"], operation, body, response)
        require(actual == expected == record["assessment"], "Original assessment differs")
        require(
            actual["strict_pass"] is True and actual["connection_count"] == 1,
            "Strict normal case failed",
        )
    summary = go_shutdown.summarize(cases, True)
    require(summary == load("observations/result.json"), "Original summary differs")
    require(summary["all_clean"] is True and summary["endpoint_errors"] == 0, "TLS cohort failed")


def check_historical_logs() -> None:
    prefix = "historical-events/"
    inventory = load(prefix + "wide-inventory.json")
    require(inventory["go_launches"] == inventory["tls_requests"] == 0, "Log query scope differs")
    require(inventory["read_only"] is True, "Query scope differs")
    statuses = load(prefix + "wide-status.json")
    summary = load(prefix + "event-summary.json")
    require(set(statuses) == set(summary), "Historical channel coverage differs")
    for channel, row in statuses.items():
        require(row["exit_status"] == 0 and row["timed_out"] is False, "Historical query failed")
        require(
            row["bound_false_status"] == row["bound_true_status"] == 0, "Retention query failed"
        )
        require(summary[channel]["possibly_capped"] is False, "Historical query may be truncated")
        require(
            summary[channel]["event_count"] < inventory["maximum_per_channel"],
            "Historical cap reached",
        )
    require(
        load(prefix + "clock-shutdown-scan-events.json")["go_specific"] == [],
        "Historical findings differ",
    )


if __name__ == "__main__":
    check_records()
    check_versions()
    check_normal_tls()
    check_historical_logs()
    runpy.run_path(str(ROOT / "check_first_login_trace.py"), run_name="__main__")
    print("Two-vCPU reboot: startup 3/3; original normal TLS assessment 12/12; endpoint errors 0.")
