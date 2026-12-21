"""Retain the exact compiled client while running the unchanged normal observer."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from types import FrameType
from typing import Any

from tools.platform_checks import check, go_shutdown
from tools.platform_checks import existing_clients as clients


class BinaryRecorder:
    """Main-thread return observer; copies bytes, never patches a function or argv."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory
        self.count = 0
        self.receipt: dict[str, Any] = {}
        self.errors: list[str] = []

    def profile(self, frame: FrameType, event: str, arg: Any) -> None:
        if (
            event != "return"
            or frame.f_code is not clients.prepare.__code__
            or frame.f_locals.get("kind") != "go"
        ):
            return
        self.count += 1
        if self.count != 1:
            self.errors.append("Expected exactly one compiled Go executable")
            return
        if not isinstance(arg, tuple) or len(arg) != 2 or not isinstance(arg[0], Path):
            self.errors.append("Go preparation did not return an executable path")
            return
        source = arg[0]
        target = self.directory / source.name
        try:
            with source.open("rb") as incoming, target.open("xb") as outgoing:
                shutil.copyfileobj(incoming, outgoing)
            before = hashlib.sha256(source.read_bytes()).hexdigest()
            copied = hashlib.sha256(target.read_bytes()).hexdigest()
            if before != copied or target.stat().st_size == 0:
                self.errors.append("Compiled executable snapshot differs from source")
            self.receipt = dict(
                source_path=str(source),
                retained_path=str(target),
                source_sha256=before,
                retained_sha256=copied,
                bytes=target.stat().st_size,
            )
        except OSError as error:
            # A missing snapshot is a diagnostic failure; original requests still run unchanged.
            self.errors.append(f"{type(error).__name__}: {error}")


def run(output: Path, home: Path | None, go: Path | None) -> dict[str, Any]:
    output.mkdir(parents=True, exist_ok=False)
    binary = output / "binary"
    binary.mkdir()
    recorder = BinaryRecorder(binary)
    before = clients.hashes()
    observer = Path(go_shutdown.__file__)
    observer_before = hashlib.sha256(observer.read_bytes()).hexdigest()
    previous = sys.getprofile()
    try:
        sys.setprofile(recorder.profile)
        summary = go_shutdown.run(output / "observations", home, go)
    finally:
        sys.setprofile(previous)
    unchanged = (
        before == clients.hashes()
        and observer_before == hashlib.sha256(observer.read_bytes()).hexdigest()
    )
    accepted = bool(unchanged and recorder.count == 1 and recorder.receipt and not recorder.errors)
    result = dict(
        normal_summary=summary,
        snapshot_accepted=accepted,
        original_sources_unchanged=unchanged,
        prepare_returns=recorder.count,
        binary=recorder.receipt,
        errors=recorder.errors,
        observer_sha256=observer_before,
        wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        method="main-thread prepare return profile; byte copy before first request; original run/argv/I/O unchanged",
    )
    check.write_json(output / "binary-receipt.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--java-home", type=Path)
    parser.add_argument("--go", type=Path)
    args = parser.parse_args()
    result = run(args.output.resolve(), args.java_home, args.go)
    print(json.dumps(result, indent=2))
    return 0 if result["snapshot_accepted"] and result["normal_summary"]["all_clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
