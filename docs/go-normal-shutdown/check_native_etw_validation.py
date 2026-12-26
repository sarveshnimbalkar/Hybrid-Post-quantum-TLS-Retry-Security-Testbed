"""Check saved native ETW validation without executing a Windows workload."""

import hashlib
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "native-etw-validation"
hashes = json.loads((DATA / "record-hashes.json").read_text())
if set(hashes) != {
    f.name for f in DATA.iterdir() if f.is_file() and f.name != "record-hashes.json"
}:
    raise ValueError("Record hash coverage differs")
for name, expected in hashes.items():
    if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Native validation record changed: " + name)
sources = json.loads((DATA / "source-hashes.json").read_text())
for name, expected in sources.items():
    if hashlib.sha256((DATA / (name + ".txt")).read_bytes()).hexdigest() != expected:
        raise ValueError("Executed native controller binding differs")
completion = json.loads((DATA / "completion.json").read_text())
stats = json.loads((DATA / "session-statistics.json").read_text())
summary = json.loads((DATA / "validation-summary.json").read_text())
if not completion["workload_complete"] or not completion["report_complete"]:
    raise ValueError("Native ETW validation did not complete")
if completion["go_launches"] != 0 or completion["tls_requests"] != 0:
    raise ValueError("Declared recorder-only validation scope differs")
if stats["events_lost"] or stats["buffers_lost"] or stats["circular_wrap_possible"]:
    raise ValueError("Native trace was incomplete")
if any(call["status"] != 0 for call in stats["calls"]):
    raise ValueError("Native recorder API failed")
if summary["marker_event_count"] < 1 or summary["cmd_image_event_count"] < 1:
    raise ValueError("Validation stimuli absent from trace")
if not all(
    name in summary["provider_event_counts"]
    for name in ("Microsoft-Windows-Kernel-Process", "Microsoft-Windows-Kernel-File")
):
    raise ValueError("Required provider coverage differs")
runpy.run_path(str(ROOT / "check_windows_cold_start.py"))
print(
    "Native process/file recorder validated with zero event loss; no Go/TLS workload executed by this verifier."
)
