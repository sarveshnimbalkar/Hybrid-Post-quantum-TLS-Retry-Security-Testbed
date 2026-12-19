"""Reproduce the legacy cleanup table from committed reports; reject stale sources."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any, cast

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def require(condition: object, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    for name, digest in load(HERE / "frozen-hashes.json").items():
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest,
            "frozen input drift: " + name,
        )
    audit = load(HERE / "final-audit-complete/report.json")
    require(audit["passed"] and audit["source_unchanged"], "audit not accepted")
    require(
        all(stage["exit_code"] == 0 for stage in audit["stages"].values()), "audit stage failure"
    )
    coverage = load(HERE / "legacy-complete-coverage.json")["files"]
    rows = json.loads((HERE / "complexity.json").read_text(encoding="utf-8"))
    require(set(coverage) == {row["module"] for row in rows}, "missing legacy coverage")
    print("| Module | Maximum Radon complexity, before → after | Line coverage |")
    print("| --- | --- | --- |")
    for row in rows:
        name = row["module"]
        require(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == row["sha256"],
            "stale source: " + name,
        )
        require(row["max_after"] <= 15, "complexity target exceeded: " + name)
        summary = coverage[name]["summary"]
        covered, total = summary["covered_lines"], summary["num_statements"]
        require(
            type(covered) is int and type(total) is int and 0 <= covered <= total and total > 0,
            "invalid coverage counts",
        )
        require(covered * 100 >= 90 * total, "coverage below 90%: " + name)
        print(f"| {name} | {row['max_before']} → {row['max_after']} | {covered / total:.2%} |")
    docker = (HERE / "verification/complete-docker.log").read_text(encoding="utf-8")
    counts = [int(n) for n in re.findall(r"^Ran (\d+) tests", docker, re.MULTILINE)]
    require(counts == [364, 22, 19] and docker.count("EXIT 0") == 3, "pinned suite mismatch")
    print(f"\nPinned suite: {sum(counts)} passed. Audit stages and golden comparison passed.")


if __name__ == "__main__":
    main()
