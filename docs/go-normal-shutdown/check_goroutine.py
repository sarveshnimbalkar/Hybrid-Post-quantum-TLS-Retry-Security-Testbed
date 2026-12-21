"""Verify committed caller evidence without launching Go, TLS or Delve."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
CHAIN = [
    "crypto/tls.(*Conn).Close",
    "net/http.(*persistConn).closeLocked",
    "net/http.(*persistConn).close",
    "net/http.(*persistConn).readLoop.func1",
]

for run in (50780927834, 50781458730):
    folder = ROOT / f"goroutine-{run}"
    for name, expected in json.loads((folder / "record-hashes.json").read_text()).items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved caller record changed: " + name)

folder = ROOT / "goroutine-50781458730/normal"
summary = json.loads((folder / "summary.json").read_text())
if (
    not summary["source_unchanged"]
    or not summary["tracing_complete"]
    or summary["observed_count"] != 3
):
    raise ValueError("Incomplete/source-changed diagnostic")
strict = 0
for index in range(1, 4):
    trace_dir, request = folder / f"trace-{index:02}", folder / f"request-{index:02}"
    trace = json.loads((trace_dir / "trace.json").read_text())
    original = json.loads((request / "observation.json").read_text())
    if trace["exit_observed"] is not True or trace["exit_status"] != 0:
        raise ValueError("Target exit not independently observed")
    if trace["target_argv"][1:] != original["argv"][1:]:
        raise ValueError("Target arguments differ from original observer arguments")
    for stream in ("stdout.bin", "stderr.bin"):
        if (trace_dir / stream).read_bytes() != (request / stream).read_bytes():
            raise ValueError("Forwarded target stream differs")
    if not original["assessment"]["application_complete"]:
        raise ValueError("HTTP operation incomplete")
    strict += original["assessment"]["strict_pass"] is True
    if not trace["stacks"]:
        raise ValueError("No caller stack")
    for stack in trace["stacks"]:
        if stack["goroutine_id"] <= 0 or [f["function"] for f in stack["frames"][:4]] != CHAIN:
            raise ValueError("Observed caller chain differs")
if strict != summary["strict_passed"] or strict != 2:
    raise ValueError("Strict outcomes changed")
baseline = json.loads(
    (REPO / "docs/legacy-cleanup-2026-12-19/final-audit-complete/report.json").read_text()
)["source_sha256"]
for name, expected in baseline.items():
    if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Original model input changed: " + name)
golden = hashlib.sha256((REPO / "tests/golden/invariants.json").read_bytes()).hexdigest()
if golden != "0b0882b1579e98677f17a8fff65d10b0fd0173e717bc46f83803c515fca8216c":
    raise ValueError("Golden invariants changed")
print("Caller chain verified 3/3; HTTP 3/3; strict 2/3; all original hashes unchanged.")
