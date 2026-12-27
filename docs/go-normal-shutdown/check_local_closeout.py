"""Verify local diagnostic closeout and the existing normal TLS/frozen-model chain."""

import hashlib
import json
import runpy
import sys
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "retained-startup-inventory"


def load(name: str) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((DATA / name).read_text()))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_records() -> None:
    records = load("record-hashes.json")
    require(
        set(records)
        == {p.name for p in DATA.iterdir() if p.is_file() and p.name != "record-hashes.json"},
        "Retained record coverage differs",
    )
    for name, expected in records.items():
        require(
            hashlib.sha256((DATA / name).read_bytes()).hexdigest() == expected,
            "Retained record changed: " + name,
        )
    for record, source in [
        ("inventory.json", "inventory-source.txt"),
        ("context.json", "context-source.txt"),
    ]:
        row = load(record)
        require(
            hashlib.sha256((DATA / source).read_bytes()).hexdigest() == row["source_sha256"],
            "Executed source binding differs",
        )
        require(row["completed"] is True and row["admin"] is True, "Retained query incomplete")
        require(
            row["read_only"] is True and row["go_launches"] == row["tls_requests"] == 0,
            "Retained query scope differs",
        )
    inventory = load("inventory.json")
    require(inventory["errors"] == [], "Retained query encountered access/read errors")
    for key in ["user_crash_dumps", "system_minidumps"]:
        require(inventory["scans"][key]["go_dumps"] == [], "Dump finding differs")
    for key in ["wer_archive", "wer_queue"]:
        require(inventory["scans"][key]["go_reports"] == [], "WER finding differs")
    context = load("context.json")
    by_line = {r["line"]: r["text"] for r in context["contexts"]}
    matches = [
        r for f in inventory["scans"]["defender_support"]["records"] for r in f["go_matches"]
    ]
    require(len(matches) == 1, "Recorded Go scan finding differs")
    require(
        all(by_line[r["line"]] == r["text"] for r in matches),
        "Snapshot and earlier inventory disagree",
    )
    closure = load("closure.json")
    require(closure["active_local_model_tasks"] == [], "Local model work still pending")
    require(closure["historical_timeout_fixed"] is False, "Unproven repair claim")
    require(
        closure["verdict_schema_golden_changes"] is False and closure["pushed"] is False,
        "Frozen/local scope differs",
    )


def check_snapshot(path: Path) -> None:
    row = load("context.json")
    raw = path.read_bytes()
    require(len(raw) == row["log_bytes"], "Private log size differs")
    require(hashlib.sha256(raw).hexdigest() == row["log_sha256"], "Private log hash differs")
    lines = raw.decode(row["encoding"], errors="strict").splitlines()
    require(len(lines) == row["line_count"], "Log line count differs")
    hits = [i for i, line in enumerate(lines) if "go-amd64" in line.casefold()]
    require([i + 1 for i in hits] == row["go_match_lines"], "Go match lines differ")
    selected = sorted({j for i in hits for j in range(max(0, i - 12), min(len(lines), i + 13))})
    require(
        [dict(line=i + 1, text=lines[i]) for i in selected] == row["contexts"],
        "Derived context differs",
    )


if __name__ == "__main__":
    check_records()
    if len(sys.argv) == 2:
        check_snapshot(Path(sys.argv[1]))
    elif len(sys.argv) != 1:
        raise ValueError("Optional argument: private support-log.bin snapshot")
    original_args = sys.argv[:]
    try:
        sys.argv = [str(ROOT / "check_phase_study.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
    finally:
        sys.argv = original_args
    print(
        "Retained evidence checked; local diagnosis complete; historical timeout cause remains unknown."
    )
