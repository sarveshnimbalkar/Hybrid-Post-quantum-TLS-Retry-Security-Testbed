"""Fail when either measured classifier is missing or below its coverage gate."""

import argparse
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

CLASSIFIERS = ("pqc_model/evidence_v3.py", "pqc_model/compare_v4.py")


def check(report: Mapping[str, Any], threshold: int = 90) -> list[str]:
    failures = []
    files = {name.replace("\\", "/"): value for name, value in report["files"].items()}
    for name in CLASSIFIERS:
        if name not in files:
            failures.append(name + ": missing measurement")
            continue
        summary = files[name]["summary"]
        statements = summary["num_statements"]
        covered = summary["covered_lines"]
        if (
            type(statements) is not int
            or statements <= 0
            or type(covered) is not int
            or not 0 <= covered <= statements
        ):
            raise ValueError("invalid coverage counts for " + name)
        if covered * 100 < threshold * statements:
            failures.append(f"{name}: {covered}/{statements} lines below {threshold}%")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="JSON from python -m coverage json")
    args = parser.parse_args()
    failures = check(json.loads(args.report.read_text(encoding="utf-8")))
    print(json.dumps(dict(passed=not failures, threshold=90, failures=failures), indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
