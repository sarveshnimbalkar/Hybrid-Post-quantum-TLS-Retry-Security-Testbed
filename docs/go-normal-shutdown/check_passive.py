"""Verify saved normal-request records without executing TLS or model studies."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "passive-coverage"


def main() -> None:
    manifest = json.loads((ROOT / "record-hashes.json").read_text())
    for name, expected in manifest.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved passive record changed: " + name)
    print("Run | HTTP complete | Strict clean | Reset 10054 | Abort 10053")
    for run in (50631815327, 50663894794, 50664495521):
        folder = ROOT / str(run) / "observations"
        summary = json.loads((folder / "summary.json").read_text())
        rows = [
            json.loads(p.read_text()) for p in sorted(folder.glob("request-*/observation.json"))
        ]
        if len(rows) != 12 or summary["declared_count"] != 12 or not summary["source_unchanged"]:
            raise ValueError("Incomplete or changed observation population")
        assessments = [row["assessment"] for row in rows]
        application = sum(a["application_complete"] is True for a in assessments)
        strict = sum(a["strict_pass"] is True for a in assessments)
        errors = [error for a in assessments for error in a["shutdown_errors"]]
        if application != summary["application_completed"] or strict != summary["strict_passed"]:
            raise ValueError("Summary disagrees with individual requests")
        inventory = json.loads((folder / "inventory.json").read_text())
        if inventory["source_sha256"] != inventory["source_after_sha256"]:
            raise ValueError("Observed source changed")
        resets = sum("10054" in error for error in errors)
        aborts = sum("10053" in error for error in errors)
        print(f"{run} | {application}/12 | {strict}/12 | {resets} | {aborts}")


if __name__ == "__main__":
    main()
