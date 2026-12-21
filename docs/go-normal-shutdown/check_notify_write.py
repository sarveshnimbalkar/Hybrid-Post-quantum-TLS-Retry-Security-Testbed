"""Verify retained write observations offline; never reruns a TLS request."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from describe_notify_write import describe

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
GIT = shutil.which("git")
if GIT is None:
    raise FileNotFoundError("Git required for offline source provenance")

for run in (50815513993, 50815882028, 50816208401):
    folder = ROOT / f"notify-write-{run}"
    for name, expected in json.loads((folder / "record-hashes.json").read_text()).items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved write record changed: " + name)
    receipt = json.loads((folder / "run.json").read_text())
    if re.fullmatch(r"[0-9a-f]{40}", receipt["headSha"]) is None:
        raise ValueError("Invalid source commit")
    for name, expected in json.loads((folder / "source-manifest.json").read_text()).items():
        if (
            not name.startswith(
                ("tools/platform_checks/", ".github/workflows/", "docs/go-normal-shutdown/")
            )
            or ".." in Path(name).parts
        ):
            raise ValueError("Unexpected source path")
        # Read-only Git object lookup; validated commit/path, argument list, no shell.
        data = subprocess.check_output([GIT, "show", receipt["headSha"] + ":" + name], cwd=REPO)  # noqa: S603
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Diagnostic source provenance changed: " + name)
    manifest = json.loads((folder / "raw-manifest.json").read_text())
    summary = json.loads((folder / "normal/summary.json").read_text())
    if not summary["source_unchanged"] or summary["observed_count"] != 3:
        raise ValueError("Source changed or declared population incomplete")
    for name, record in manifest.items():
        if name == "normal/existing-go.exe":
            if record["sha256"] != summary["binary_sha256"]:
                raise ValueError("Retained target identity differs")
            continue  # Full executable retained in the external raw archive.
        data = (folder / name).read_bytes()
        if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError("Raw record differs: " + name)
    observations = []
    for index in range(1, 4):
        normal = folder / "normal"
        trace_dir, request = normal / f"trace-{index:02}", normal / f"request-{index:02}"
        trace = json.loads((trace_dir / "trace.json").read_text())
        original = json.loads((request / "observation.json").read_text())
        interpretation = describe(trace, original)
        observations.append(
            dict(case=index, assessment=original["assessment"], observation=interpretation)
        )
        if run == 50815513993:
            if (
                trace.get("stacks")
                or trace.get("exit_observed")
                or original["assessment"]["connection_count"]
            ):
                raise ValueError("Setup failure unexpectedly contains live observations")
            continue
        functions = [
            "crypto/tls.(*Conn).closeNotify",
            "crypto/tls/conn.go:1035",
            "crypto/tls/conn.go:1037",
            "crypto/tls/conn.go:1478",
        ]
        if run == 50816208401:
            functions.append("crypto/tls/conn.go:954")
        if trace["trace_functions"] != functions or set(
            trace["installed_tracepoints"].values()
        ) != set(functions):
            raise ValueError("Requested/installed marker population differs")
        for marker in trace["resolved_tracepoints"].values():
            if marker["id"] <= 0 or not marker["addrs"]:
                raise ValueError("Marker has no resolved address")
        client = json.loads((request / "stdout.bin").read_bytes())
        if len(client["attempts"]) != 1 or len(client["attempts"][0]["connections"]) != 1:
            raise ValueError("Unexpected attempt/connection population")
        if trace.get("exit_observed") is not True or trace.get("exit_status") != 0:
            raise ValueError("Target exit missing/nonzero")
        if trace["target_argv"][1:] != original["argv"][1:]:
            raise ValueError("Target arguments differ")
        for stream in ("stdout.bin", "stderr.bin"):
            if (trace_dir / stream).read_bytes() != (request / stream).read_bytes():
                raise ValueError("Forwarded stream differs")
        if interpretation["successful_local_notification_write_markers"] != 1:
            raise ValueError("Expected local nil-error write marker missing")
        if interpretation["failed_local_notification_write_markers"] != 0:
            raise ValueError("Unexpected write-error branch")
        if (
            run == 50816208401
            and interpretation["underlying_return_then_nil_error_same_goroutine"] != 1
        ):
            raise ValueError("Underlying return/success pair missing")
    if observations != json.loads((folder / "write-observations.json").read_text()):
        raise ValueError("Derived observations differ")
    expected = 0 if run == 50815513993 else 3
    if summary["application_completed"] != expected or summary["strict_passed"] != expected:
        raise ValueError("Original endpoint outcomes differ")
baseline = json.loads(
    (REPO / "docs/legacy-cleanup-2026-12-19/final-audit-complete/report.json").read_text()
)["source_sha256"]
for name, expected in baseline.items():
    if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Original model input changed: " + name)
if (
    hashlib.sha256((REPO / "tests/golden/invariants.json").read_bytes()).hexdigest()
    != "0b0882b1579e98677f17a8fff65d10b0fd0173e717bc46f83803c515fca8216c"
):
    raise ValueError("Golden invariants changed")
print(
    "Write populations verified; setup failures retained; original/golden hashes unchanged; no TLS requests executed."
)
