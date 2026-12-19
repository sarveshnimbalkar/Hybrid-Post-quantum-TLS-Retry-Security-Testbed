"""Check source-bound candidate triage; preserve raw Vulture warnings and status."""

import hashlib
import importlib.metadata
import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATTERN = re.compile(r"(.+?):(\d+): unused (\w+) '([^']+)' \((\d+)% confidence\)")


def parse(raw: str) -> list[dict[str, Any]]:
    rows = []
    for line in raw.splitlines():
        match = PATTERN.fullmatch(line)
        if match is None:
            raise ValueError("Unrecognized Vulture output: " + line)
        file, number, kind, symbol, confidence = match.groups()
        rows.append(
            dict(
                file=file.replace("\\", "/"),
                line=int(number),
                kind=kind,
                symbol=symbol,
                confidence=int(confidence),
            )
        )
    return rows


def identity(row: Mapping[str, Any]) -> tuple[str, int, str, str, int]:
    return row["file"], row["line"], row["kind"], row["symbol"], row["confidence"]


def review(
    raw: str, ledger: Mapping[str, Any], current_hashes: Mapping[str, str], version: str
) -> dict[str, Any]:
    observed = Counter(identity(row) for row in parse(raw))
    expected = Counter(identity(row) for row in ledger["candidates"])
    stale = [
        name
        for name, digest in ledger["source_sha256"].items()
        if current_hashes.get(name) != digest
    ]
    unknown = list((observed - expected).elements())
    missing = list((expected - observed).elements())
    unreviewed = [
        row["id"]
        for row in ledger["candidates"]
        if row.get("disposition") != "retain"
        or not all(row.get(key) for key in ("reason", "review", "category"))
    ]
    required = {row["file"] for row in ledger["candidates"]} | {"pyproject.toml"}
    unbound = sorted(required - set(ledger["source_sha256"]))
    version_matches = version == ledger["vulture_version"]
    return dict(
        passed=not (stale or unknown or missing or unreviewed or unbound) and version_matches,
        raw_candidates=sum(observed.values()),
        reviewed_candidates=sum(expected.values()),
        unreviewed=unreviewed,
        unbound_sources=unbound,
        unknown=unknown,
        missing=missing,
        stale_sources=stale,
        version_matches=version_matches,
    )


def require(condition: object, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def self_test(raw: str, ledger: Mapping[str, Any], hashes: Mapping[str, str], version: str) -> None:
    require(review(raw, ledger, hashes, version)["passed"], "positive control failed")
    # Reusing a retained schema name elsewhere must still produce a new finding.
    extra = raw + "scripts/new_module.py:9: unused variable 'passed' (60% confidence)\n"
    require(not review(extra, ledger, hashes, version)["passed"], "new same-name warning escaped")
    require(
        not review("\n".join(raw.splitlines()[1:]) + "\n", ledger, hashes, version)["passed"],
        "missing warning escaped",
    )
    pending = dict(ledger)
    pending["candidates"] = [dict(row) for row in ledger["candidates"]]
    pending["candidates"][0]["disposition"] = "pending"
    require(not review(raw, pending, hashes, version)["passed"], "unreviewed candidate escaped")
    unbound = dict(ledger)
    unbound["source_sha256"] = dict(ledger["source_sha256"])
    del unbound["source_sha256"][ledger["candidates"][0]["file"]]
    require(not review(raw, unbound, hashes, version)["passed"], "unbound candidate source escaped")
    changed = dict(hashes)
    changed[next(iter(changed))] = "0" * 64
    require(not review(raw, ledger, changed, version)["passed"], "source drift escaped")
    require(
        not review(raw, ledger, hashes, version + "-changed")["passed"],
        "tool version drift escaped",
    )
    try:
        parse("unexpected tool output")
    except ValueError:
        return
    raise RuntimeError("malformed output escaped")


def main() -> int:
    ledger = json.loads((HERE / "triage.json").read_text(encoding="utf-8"))
    for row in ledger["candidates"]:
        require((HERE / row["review"]).is_file(), "missing review record")
    hashes = {
        name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        for name in ledger["source_sha256"]
    }
    version = importlib.metadata.version("vulture")
    # Scan only the committed source directories, using this environment's Python.
    command = [sys.executable, "-m", "vulture", *ledger["scan_paths"]]
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, check=False, timeout=60
    )  # noqa: S603
    require(result.returncode in (0, 3), "Vulture execution failed: " + result.stderr)
    report = review(result.stdout, ledger, hashes, version)
    if sys.argv[1:] == ["--self-test"]:
        self_test(result.stdout, ledger, hashes, version)
        report["controls"] = (
            "positive; new same-name warning; missing warning; source/tool drift; malformed output"
        )
    elif sys.argv[1:]:
        raise ValueError("Only --self-test is accepted")
    report["raw_vulture_exit_code"] = result.returncode
    report["meaning"] = "Triage current; raw warnings remain visible and unsuppressed"
    print(json.dumps(report, indent=2))
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
