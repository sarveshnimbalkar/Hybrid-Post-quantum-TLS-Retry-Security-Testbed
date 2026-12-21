"""Check saved stack attribution and counts; never sends requests or runs clients."""

import hashlib
import json
from pathlib import Path
from typing import Any

from analyze_close_stacks import case_pairs, modules_for_stack, normalize_pc, stack_key
from check_wpr import timestamp_ns

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]


def hashes(root: Path, manifest: Path) -> None:
    for name, expected in json.loads(manifest.read_text()).items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Record/source hash changed: " + name)


def check_event(
    event: dict[str, Any], analysis: dict[str, Any], pairs: dict[tuple[str, str], str]
) -> None:
    data, header = event["data"], event["header"]
    pair = (
        data.get("LocalAddress", data.get("LocalSockAddr", "")),
        data.get("RemoteAddress", data.get("RemoteSockAddr", "")),
    )
    if pairs.get(pair) != event["case"]:
        raise ValueError("Event does not match the original complete client socket pair")
    fragment = event["user_fragment"]
    pcs = list(event["stack"]["pcs"])
    if fragment is not None:
        source_key = stack_key(header, event["stack"])
        if source_key is None or source_key != stack_key(fragment["header"], fragment["stack"]):
            raise ValueError("Stack match/PID/TID correlation differs")
        pcs.extend(fragment["stack"]["pcs"])
    window = event["image_window"]
    mapped = []
    if window is not None:
        if window["load"]["data"]["ProcessId"] != header["Execution"]["ProcessID"]:
            raise ValueError("Go image belongs to another executing process")
        stamp = timestamp_ns(header["TimeCreated"]["SystemTime"])
        if (
            not timestamp_ns(window["load"]["header"]["TimeCreated"]["SystemTime"])
            <= stamp
            <= timestamp_ns(window["unload"]["header"]["TimeCreated"]["SystemTime"])
        ):
            raise ValueError("Go image lifetime mismatch")
        base = int(window["load"]["data"]["ImageBase"], 0)
        mapped = [
            hex(pc)
            for address in pcs
            if (pc := normalize_pc(int(address, 0), base, analysis["pe"])) is not None
        ]
    if mapped != event["normalized_go_pcs"]:
        raise ValueError("ASLR-normalized Go PCs differ")
    if "server_module_frames" in event:
        if int(header["Execution"]["ProcessID"]) != analysis["server"]["pid"] or fragment is None:
            raise ValueError("Server stack belongs to another process")
        stamp = timestamp_ns(fragment["header"]["TimeCreated"]["SystemTime"])
        frames = modules_for_stack(fragment["stack"], stamp, analysis["server"]["modules"])
        if frames != event["server_module_frames"]:
            raise ValueError("Server module/lifetime attribution differs")


def check_dataset(folder: Path) -> dict[str, Any]:
    hashes(folder, folder / "record-hashes.json")
    hashes(REPO, folder / "source-manifest.json")
    pairs, cases = case_pairs(folder / "normal/observations")
    analysis: dict[str, Any] = json.loads((folder / "analysis.json").read_text())
    if analysis["cases"] != cases:
        raise ValueError("Analysis changed original assessments")
    for event in analysis["events"]:
        check_event(event, analysis, pairs)
    receipt = json.loads((folder / "normal/binary-receipt.json").read_text())
    if (
        analysis["binary_sha256"] != receipt["binary"]["retained_sha256"]
        or not receipt["snapshot_accepted"]
    ):
        raise ValueError("Unverified exact executable snapshot")
    completed = sum(row["application_complete"] is True for row in cases.values())
    strict = sum(row["strict_pass"] is True for row in cases.values())
    summary = receipt["normal_summary"]
    if (completed, strict) != (summary["application_completed"], summary["strict_passed"]):
        raise ValueError("Normal summary differs from original cases")
    failures = {name for name, row in cases.items() if not row["strict_pass"]}
    server_abort = {
        e["case"]
        for e in analysis["events"]
        if e["header"]["EventID"] == "1039"
        and int(e["header"]["Execution"]["ProcessID"]) == analysis["server"]["pid"]
    }
    print(
        f"{folder.name}: HTTP {completed}/12; strict {strict}/12; failed cases in server abort context {len(failures & server_abort)}/{len(failures)}"
    )
    return analysis


def main() -> None:
    for run in (50769330309, 50772776635):
        check_dataset(ROOT / f"close-stacks-{run}")
    baseline = REPO / "docs/legacy-cleanup-2026-12-19/final-audit-complete/report.json"
    for name, expected in json.loads(baseline.read_text())["source_sha256"].items():
        if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Original model input changed: " + name)
    golden = hashlib.sha256((REPO / "tests/golden/invariants.json").read_bytes()).hexdigest()
    if golden != "0b0882b1579e98677f17a8fff65d10b0fd0173e717bc46f83803c515fca8216c":
        raise ValueError("Original golden invariants changed")
    print(
        "Original model inputs and golden bytes unchanged. Higher Go close caller remains unassigned."
    )


if __name__ == "__main__":
    main()
