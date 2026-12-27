"""Verify the saved cold-boot replay; never execute Go or issue a TLS request."""

import hashlib
import json
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-cold-replay"


def load(name: str) -> Any:
    return json.loads((DATA / name).read_text())


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_records() -> None:
    hashes = load("record-hashes.json")
    actual = {
        str(p.relative_to(DATA))
        for p in DATA.rglob("*")
        if p.is_file() and p.name != "record-hashes.json"
    }
    require(set(hashes) == actual, "Record coverage differs")
    for name, expected in hashes.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "Record changed: " + name,
        )
    for prefix, source_prefix in [("observations/", ""), ("setup-failure-01/", "setup-")]:
        env = load(prefix + "environment.json")
        for name, expected in env["source_hashes"].items():
            require(
                hashlib.sha256(
                    (DATA / "sources" / (source_prefix + name + ".txt")).read_bytes()
                ).hexdigest()
                == expected,
                "Executed source differs",
            )
    setup = load("setup-failure-01/completion.json")
    require(
        setup["version_completed"] is False and setup["tls_result_present"] is False,
        "Setup failure scope differs",
    )
    require(
        load("setup-failure-01/session-statistics.json")["calls"][0]["status"] == 112,
        "Setup failure differs",
    )
    require(
        load("observations/live-storage.json")["free"] > 128 * 1024 * 1024,
        "Insufficient trace headroom",
    )
    expected = json.loads((ROOT / "windows-amd64-first-login/bundle-manifest.json").read_text())
    require(load("observations/bundle-before.json") == expected, "Pinned bundle differs")
    complete = load("observations/completion.json")
    require(
        complete["timeout_seconds"] == 30 and complete["version_timed_out"] is False,
        "Recorded startup outcome differs",
    )
    require(load("observations/version.json")["exit_status"] == 0, "Version failed")
    require(
        load("observations/decode.json") == {"exit_status": 0, "timed_out": False},
        "Trace decode failed",
    )
    stats = load("observations/session-statistics.json")
    require(
        stats["events_lost"] == stats["buffers_lost"] == 0
        and stats["circular_wrap_possible"] is False,
        "Trace loss or wrap",
    )
    require(all(c["status"] == 0 for c in stats["calls"]), "Recorder API failed")
    processes = load("trace-summary.json")["processes"]
    require(
        len(processes) == 13 and all(p["exit_code"] == 0 for p in processes),
        "Go process outcome differs",
    )


def check_timing() -> None:
    fixture = load("fixture-bindings.json")
    earlier = json.loads(
        (ROOT / "windows-amd64-phase-study/observations/inventory.json").read_text()
    )["added_file_sha256"]
    require(
        all(earlier[name] == digest for name, digest in fixture.items()), "Reused fixture differs"
    )
    require(
        hashlib.sha256((DATA / "fixture-certificate.pem").read_bytes()).hexdigest()
        == fixture["fixture-current/cert.pem"],
        "Fixture certificate differs",
    )
    version = load("observations/version.json")
    spawn = load("observations/spawn.json")
    trace = load("trace-summary.json")
    timing = trace["version_timing"]
    actual = dict(
        total_seconds=version["after"]["monotonic"] - version["before"]["monotonic"],
        creation_seconds=spawn["after"]["monotonic"] - spawn["before"]["monotonic"],
        after_creation_seconds=version["after"]["monotonic"] - spawn["after"]["monotonic"],
    )
    require(
        all(abs(value - timing[key]) < 0.000001 for key, value in actual.items()),
        "Timing summary differs",
    )
    require(timing["version_pid"] == spawn["pid"], "Version process identity differs")
    require(
        sum(p["pid"] == spawn["pid"] for p in trace["processes"]) == 1,
        "Version process missing from trace",
    )
    conversion = load("conversion.json")
    require(
        conversion["source_unchanged"] is True and conversion["qemu_compare_exit"] == 0,
        "Collection conversion differs",
    )
    require(
        hashlib.sha256((DATA / "conversion-runner.c.txt").read_bytes()).hexdigest()
        == conversion["runner_source_sha256"],
        "Converter source differs",
    )


def check_tls(data: Path = DATA) -> None:
    sys.path.insert(0, str(ROOT.parents[1]))
    from tools.platform_checks import existing_clients, go_shutdown

    cases = json.loads((data / "observations/cases.json").read_text())
    require(len(cases) == 12, "TLS case count differs")
    for index, expected in enumerate(cases, 1):
        folder = data / "observations" / f"request-{index:02d}"
        row = json.loads((folder / "observation.json").read_text())
        argv = row["argv"]
        require(
            argv[argv.index("--groups") + 1] == "H,C"
            and argv[argv.index("--profile") + 1] == "default",
            "Ordinary request configuration differs",
        )
        operation = argv[argv.index("--operation") + 1]
        body = existing_clients.request_body(operation, (index - 1) % 3)
        response = json.dumps(dict(operation_id=operation, ok=True)).encode("ascii") + b"\n"
        require(row["events"][-1]["stage"] == "client.process_return", "Process exit absent")
        process = subprocess.CompletedProcess(
            argv,
            row["events"][-1]["returncode"],
            stdout=(folder / "stdout.bin").read_bytes(),
            stderr=(folder / "stderr.bin").read_bytes(),
        )
        require(
            go_shutdown.assess(process, row["captures"], operation, body, response)
            == expected
            == row["assessment"],
            "Original assessment differs",
        )
    summary = go_shutdown.summarize(cases, True)
    require(
        summary == json.loads((data / "observations/result.json").read_text())
        and summary["all_clean"] is True,
        "Original normal TLS summary differs",
    )


def check_private(root: Path, data_root: Path = DATA) -> None:
    for name, expected in json.loads(
        (data_root / "private-capture-hashes.json").read_text()
    ).items():
        path = root / name
        require(path.stat().st_size == expected["bytes"], "Private capture size differs")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        require(digest.hexdigest() == expected["sha256"], "Private capture hash differs")
    counts: Counter[str] = Counter()
    matches: Counter[str] = Counter()
    starts: list[dict[str, Any]] = []
    exits: dict[int, dict[str, Any]] = {}
    # All raw files were authenticated above; this is locally generated Windows XML.
    for _, event in ET.iterparse(root / "events.xml", events=("end",)):  # noqa: S314
        if event.tag.rsplit("}", 1)[-1] != "Event":
            continue
        system, fields = event.find("{*}System"), event.find("{*}EventData")
        if system is None:
            raise ValueError("System event missing")
        provider, clock = system.find("{*}Provider"), system.find("{*}TimeCreated")
        if provider is None or clock is None:
            raise ValueError("Provider or timestamp missing")
        name = provider.get("Name", provider.get("Guid", ""))
        counts[name] += 1
        data = {x.get("Name"): x.text for x in fields} if fields is not None else {}
        event_id = system.findtext("{*}EventID")
        if any("go-amd64.exe" in str(value).casefold() for value in data.values()):
            matches[str((name, event_id))] += 1
            if name == "Microsoft-Windows-Kernel-Process" and event_id in ["1", "2"]:
                row = dict(time=clock.get("SystemTime"), data=data)
                if event_id == "1":
                    starts.append(row)
                else:
                    exits[int(str(data["ProcessID"]))] = row
        event.clear()
    processes = [
        dict(
            pid=int(s["data"]["ProcessID"]),
            parent_pid=int(s["data"]["ParentProcessID"]),
            start=s["time"],
            exit=exits[int(s["data"]["ProcessID"])]["time"],
            exit_code=int(exits[int(s["data"]["ProcessID"])]["data"]["ExitCode"]),
            image=s["data"]["ImageName"],
        )
        for s in starts
    ]
    expected = json.loads((data_root / "trace-summary.json").read_text())
    require(
        dict(counts) == expected["provider_counts"]
        and dict(matches) == expected["go_event_counts"],
        "Derived event counts differ",
    )
    require(processes == expected["processes"], "Derived Go process records differ")


if __name__ == "__main__":
    check_records()
    check_timing()
    check_tls()
    if len(sys.argv) == 2:
        check_private(Path(sys.argv[1]))
    elif len(sys.argv) != 1:
        raise ValueError("Optional argument: private collected-v2 directory")
    original_args = sys.argv[:]
    try:
        sys.argv = [str(ROOT / "check_local_closeout.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        sys.argv = original_args
    print("Cold replay verified: timeout not reproduced; normal TLS 12/12; zero trace loss.")
