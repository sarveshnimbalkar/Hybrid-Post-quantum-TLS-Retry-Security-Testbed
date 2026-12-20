"""Read-only hash checks and counts for the saved normal shutdown observations."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


def main() -> None:
    for name, expected in json.loads((ROOT / "record-hashes.json").read_text()).items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Observation hash changed: " + name)
    for name, expected in json.loads((ROOT / "source-manifest.json").read_text()).items():
        if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Observed source changed: " + name)
    print("Platform | HTTP complete | Strict clean | Reset 10054 | Abort 10053")
    for platform in ("windows", "macos"):
        folder = ROOT / "ci-50612566425" / platform
        summary = json.loads((folder / "summary.json").read_text())
        paths = sorted(folder.glob("request-*/observation.json"))
        if len(paths) != summary["declared_count"] or not summary["source_unchanged"]:
            raise ValueError("Incomplete/unbound observation population")
        application = strict = resets = aborts = 0
        shutdown_ms = []
        process_ms = []
        for path in paths:
            row = json.loads(path.read_text())
            application += row["assessment"]["application_complete"] is True
            strict += row["assessment"]["strict_pass"] is True
            for error in row["assessment"]["shutdown_errors"]:
                resets += "10054" in error
                aborts += "10053" in error
            names = [event["stage"] for event in row["events"]]
            if "ssl.sendall.return" not in names or "ssl.unwrap.c_call.shutdown" not in names:
                raise ValueError("Required phase observations missing")
            if (
                row["assessment"]["shutdown_errors"]
                and "ssl.unwrap.c_exception.shutdown" not in names
            ):
                raise ValueError("Shutdown error lacks a matching phase observation")
            events = row["events"]
            started = next(
                e["monotonic_ns"] for e in events if e["stage"] == "ssl.unwrap.c_call.shutdown"
            )
            ended = next(
                e["monotonic_ns"]
                for e in events
                if e["stage"] in ("ssl.unwrap.c_return.shutdown", "ssl.unwrap.c_exception.shutdown")
            )
            shutdown_ms.append((ended - started) / 1e6)
            begin = next(e["monotonic_ns"] for e in events if e["stage"] == "client.process_start")
            end = next(e["monotonic_ns"] for e in events if e["stage"] == "client.process_return")
            process_ms.append((end - begin) / 1e6)
        if application != summary["application_completed"] or strict != summary["strict_passed"]:
            raise ValueError("Saved summary does not match individual cases")
        print(
            f"{platform} | {application}/{len(paths)} | {strict}/{len(paths)} | {resets} | {aborts}"
        )
        print(
            f"  shutdown ms: {min(shutdown_ms):.6f}–{max(shutdown_ms):.6f}; process ms: {min(process_ms):.6f}–{max(process_ms):.6f}"
        )


if __name__ == "__main__":
    main()
