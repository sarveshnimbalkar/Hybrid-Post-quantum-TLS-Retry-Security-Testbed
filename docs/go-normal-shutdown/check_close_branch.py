"""Verify saved normal-close observations without opening a TLS connection."""

import hashlib
import json
from pathlib import Path

from describe_close_branch import describe

ROOT = Path(__file__).resolve().parent
BINARY = "19e62f7661488e265caaee2a27271f90ad8d2f0c97842c6a86ec956b65ac0b3a"

for run, expected_strict in ((50810570679, 3), (50812039468, 2)):
    folder = ROOT / f"close-branch-{run}"
    hashes = json.loads((folder / "record-hashes.json").read_text())
    for name, expected in hashes.items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved record changed: " + name)
    manifest = json.loads((folder / "raw-manifest.json").read_text())
    for name, receipt in manifest.items():
        if name == "normal/existing-go.exe":
            if receipt["sha256"] != BINARY:
                raise ValueError("Target identity changed")
            continue  # Executable is retained in the external raw backup.
        data = (folder / name).read_bytes()
        if len(data) != receipt["bytes"] or hashlib.sha256(data).hexdigest() != receipt["sha256"]:
            raise ValueError("Raw record changed: " + name)
    summary = json.loads((folder / "normal/summary.json").read_text())
    if not summary["source_unchanged"] or not summary["tracing_complete"]:
        raise ValueError("Incomplete tracing or changed source")
    if summary["observed_count"] != 3 or summary["binary_sha256"] != BINARY:
        raise ValueError("Population or binary changed")
    observations = []
    strict = 0
    for index in range(1, 4):
        normal = folder / "normal"
        trace_dir = normal / f"trace-{index:02}"
        request = normal / f"request-{index:02}"
        trace = json.loads((trace_dir / "trace.json").read_text())
        original = json.loads((request / "observation.json").read_text())
        observation = describe(trace)
        if not observation["target_exit_observed"] or observation["target_exit_status"] != 0:
            raise ValueError("Target exit unavailable/nonzero")
        if trace["target_argv"][1:] != original["argv"][1:]:
            raise ValueError("Target arguments changed")
        for stream in ("stdout.bin", "stderr.bin"):
            if (trace_dir / stream).read_bytes() != (request / stream).read_bytes():
                raise ValueError("Forwarded streams differ")
        assessment = original["assessment"]
        if not assessment["application_complete"] or assessment["connection_count"] != 1:
            raise ValueError("Original normal request incomplete")
        if observation["notification_entries_linked_to_http_cleanup"] != 1:
            raise ValueError("Notification caller entry unavailable")
        strict += assessment["strict_pass"] is True
        observations.append(dict(case=index, assessment=assessment, observation=observation))
    if observations != json.loads((folder / "entry-observations.json").read_text()):
        raise ValueError("Derived entry observations differ")
    if strict != expected_strict or summary["strict_passed"] != strict:
        raise ValueError("Original strict results changed")
print("Both fixed populations verified: HTTP 6/6; strict 5/6; failure retained.")
