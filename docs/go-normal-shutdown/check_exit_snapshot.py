"""Verify saved exit evidence offline; strict shutdown failures remain failures."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from describe_exit_snapshot import describe

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
FOLDER = ROOT / "exit-snapshot-51037614640"
GIT = shutil.which("git")
if GIT is None:
    raise FileNotFoundError("Git required for offline source provenance")

for name, expected in json.loads((FOLDER / "record-hashes.json").read_text()).items():
    if hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Saved exit record changed: " + name)
receipt = json.loads((FOLDER / "run.json").read_text())
if re.fullmatch(r"[0-9a-f]{40}", receipt["headSha"]) is None:
    raise ValueError("Invalid diagnostic source commit")
for name, expected in json.loads((FOLDER / "source-manifest.json").read_text()).items():
    if (
        not name.startswith(
            ("tools/platform_checks/", ".github/workflows/", "docs/go-normal-shutdown/")
        )
        or ".." in Path(name).parts
    ):
        raise ValueError("Unexpected source path")
    # Read-only Git lookup; validated commit/path, argument list, no shell.
    data = subprocess.check_output([GIT, "show", receipt["headSha"] + ":" + name], cwd=REPO)  # noqa: S603
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Diagnostic source provenance changed: " + name)
manifest = json.loads((FOLDER / "raw-manifest.json").read_text())
summary = json.loads((FOLDER / "normal/summary.json").read_text())
if (
    not summary["source_unchanged"]
    or not summary["tracing_complete"]
    or summary["observed_count"] != 12
):
    raise ValueError("Incomplete/source-changed diagnostic")
for name, record in manifest.items():
    if name == "normal/existing-go.exe":
        if record["sha256"] != summary["binary_sha256"]:
            raise ValueError("Retained optimized target differs")
        continue  # Full target is retained outside Git with the raw archive.
    data = (FOLDER / name).read_bytes()
    if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
        raise ValueError("Raw record changed: " + name)
observations = []
failed = []
for index in range(1, 13):
    normal = FOLDER / "normal"
    trace_dir, request = normal / f"trace-{index:02}", normal / f"request-{index:02}"
    trace = json.loads((trace_dir / "trace.json").read_text())
    original = json.loads((request / "observation.json").read_text())
    if trace.get("exit_observed") is not True or trace.get("exit_status") != 0:
        raise ValueError("Original target exit missing/nonzero")
    if trace["trace_functions"] != ["os.Exit"] or list(trace["installed_tracepoints"].values()) != [
        "os.Exit"
    ]:
        raise ValueError("Unexpected marker population")
    if trace["target_argv"][1:] != original["argv"][1:]:
        raise ValueError("Target arguments differ")
    for stream in ("stdout.bin", "stderr.bin"):
        if (trace_dir / stream).read_bytes() != (request / stream).read_bytes():
            raise ValueError("Forwarded output differs")
    client = json.loads((request / "stdout.bin").read_bytes())
    if len(client["attempts"]) != 1 or len(client["attempts"][0]["connections"]) != 1:
        raise ValueError("Attempt/connection population differs")
    assessment = original["assessment"]
    if not assessment["application_complete"] or assessment["connection_count"] != 1:
        raise ValueError("Normal HTTP operation incomplete")
    if not assessment["strict_pass"]:
        failed.append(index)
    interpretation = describe(trace, original)
    if (
        not interpretation["snapshot_usable"]
        or interpretation["pending_cleanup_observed"] is not False
    ):
        raise ValueError("Recorded snapshot population differs")
    if trace != summary["traces"][index - 1] or assessment != summary["assessments"][index - 1]:
        raise ValueError("Summary/raw record binding differs")
    observations.append(dict(case=index, assessment=assessment, observation=interpretation))
if (
    failed != [5, 6, 10, 11]
    or summary["strict_passed"] != 8
    or summary["application_completed"] != 12
):
    raise ValueError("Original shutdown outcomes changed")
if observations != json.loads((FOLDER / "exit-observations.json").read_text()):
    raise ValueError("Derived exit observations differ")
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
    "Exit evidence verified: HTTP 12/12; strict 8/12; four failures retained. Original/golden hashes unchanged."
)
