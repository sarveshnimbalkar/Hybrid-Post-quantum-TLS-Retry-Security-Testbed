"""Verify saved full-amd64 Windows normal acceptance without running requests."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
DATA = ROOT / "windows-amd64-kernel"
for name, expected in json.loads((DATA / "record-hashes.json").read_text()).items():
    if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Saved Windows record changed: " + name)
inv = json.loads((DATA / "native/inventory.json").read_text())
if (
    inv["system"] != "Windows"
    or inv["machine"] != "AMD64"
    or inv["phase"] != "installed Windows, not WinPE"
):
    raise ValueError("Installed full amd64 Windows environment not established")
if not inv["python"].startswith("3.14.11 ") or inv["kernel_version"] != [10, 0, 26100]:
    raise ValueError("Pinned runtime/kernel identity differs")
manifest = inv["source_and_binary_sha256"]
if (
    hashlib.sha256((DATA / "controller-source.txt").read_bytes()).hexdigest()
    != manifest["run_native.py"]
):
    raise ValueError("Native controller source differs")
for name, expected in manifest.items():
    if name.startswith("source/") and (
        hashlib.sha256((REPO / name.removeprefix("source/")).read_bytes()).hexdigest() != expected
    ):
        raise ValueError("Strict normal-check source changed: " + name)
builds = json.loads((ROOT / "cleanup-local-repair/builds.json").read_text())
result = json.loads((DATA / "native/result.json").read_text())
if not result["all_clean"] or set(result["variants"]) != {"amd64"}:
    raise ValueError("Windows populations incomplete or failed")
for arch in ("amd64",):
    expected = next(
        b["sha256"] for b in builds if b["file"] == f"go-normal-cleanup-tcp-windows-{arch}.exe"
    )
    if manifest[f"bin/go-{arch}.exe"] != expected:
        raise ValueError("Windows executable differs from repaired build")
    folder = DATA / "native" / arch
    summary = json.loads((folder / "summary.json").read_text())
    cases = json.loads((folder / "cases.json").read_text())
    if summary != result["variants"][arch] or len(cases) != 12:
        raise ValueError("Population/summary binding differs")
    if (
        not summary["all_clean"]
        or summary["strict_passed"] != 12
        or summary["endpoint_errors"] != 0
    ):
        raise ValueError("Strict Windows shutdown failed")
    if summary["version_exit_status"] != 0 or not summary["source_unchanged"]:
        raise ValueError("Runtime launch failed or source changed")
    for i in range(1, 13):
        request = folder / f"request-{i:02}"
        record = json.loads((request / "observation.json").read_text())
        assessment = record["assessment"]
        client = json.loads((request / "stdout.bin").read_bytes())
        if (
            assessment != cases[i - 1]
            or not assessment["strict_pass"]
            or not assessment["application_complete"]
            or assessment["shutdown_errors"]
        ):
            raise ValueError("Original endpoint acceptance differs")
        if (
            client["schema"] != "go-client/v3"
            or client["profile"] != "default"
            or len(client["attempts"]) != 1
        ):
            raise ValueError("Request profile/schema/attempt population differs")
        attempt = client["attempts"][0]
        if attempt["configured_groups"] != "H,C" or len(attempt["connections"]) != 1:
            raise ValueError("Group list or connection count differs")
if inv["native_machine"] != 0x8664 or inv["process_machine"] != 0 or not inv["cpu_emulation"]:
    raise ValueError("Native amd64 kernel/process identity differs")
if any(not result[key] for key in ("no_faults", "no_group_narrowing", "no_request_retries")):
    raise ValueError("Declared normal-only scope differs")
summary = result["variants"]["amd64"]
if any(
    summary[key] != 12
    for key in ("declared_count", "observed_count", "application_completed", "strict_passed")
):
    raise ValueError("Fixed normal cohort incomplete")
if len(list(DATA.glob("**/request-*/observation.json"))) != 12:
    raise ValueError("Unexpected TLS observation population")
environment = json.loads((DATA / "controller-environment.json").read_text())
if environment["cpu_count"] != 1 or not environment["cpu_emulation"]:
    raise ValueError("Declared single-vCPU environment differs")
if (
    hashlib.sha256((DATA / "acceptance-wrapper-source.txt").read_bytes()).hexdigest()
    != environment["wrapper_sha256"]
):
    raise ValueError("Executed wrapper source differs")
if environment["original_controller_sha256"] != manifest["run_native.py"]:
    raise ValueError("Original controller binding differs")
if (DATA / "controller-exit-status.txt").read_text().strip() != "0":
    raise ValueError("Acceptance controller failed")
version = json.loads((DATA / "version-cpu1/inventory.json").read_text())
version_result = json.loads((DATA / "version-cpu1/result.json").read_text())
if version["source_and_binary_sha256"] != manifest:
    raise ValueError("Version inventory used a different bundle")
if (
    hashlib.sha256((DATA / "version-cpu1/controller-source.txt").read_bytes()).hexdigest()
    != version["script_sha256"]
):
    raise ValueError("Version probe source binding differs")
if (version["native_machine"], version["process_machine"], version["cpu_count"]) != (0x8664, 0, 1):
    raise ValueError("Version inventory architecture differs")
if (
    version["timeout_seconds"] != 30
    or version_result["timed_out"]
    or version_result["exit_status"] != 0
):
    raise ValueError("Version launch failed or its timeout changed")
if version_result["tls_requests"] != 0 or not version_result["source_unchanged"]:
    raise ValueError("Version-only scope or source preservation differs")
startup = json.loads((DATA / "startup-timeout/inventory.json").read_text())
if startup["source_and_binary_sha256"] != manifest:
    raise ValueError("Preserved startup failure used a different bundle")
if "timed out after 30 seconds" not in (DATA / "startup-timeout/error.txt").read_text():
    raise ValueError("Original startup timeout was not preserved")
provenance = json.loads((DATA / "provenance.json").read_text())
if provenance["physical_amd64_hardware_tested"] or not provenance["cpu_emulation"]:
    raise ValueError("Emulated CPU scope was relabeled")
baseline = json.loads(
    (REPO / "docs/legacy-cleanup-2026-12-19/final-audit-complete/report.json").read_text()
)["source_sha256"]
for name, expected in baseline.items():
    if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Frozen model input changed: " + name)
if (
    hashlib.sha256((REPO / "tests/golden/invariants.json").read_bytes()).hexdigest()
    != "0b0882b1579e98677f17a8fff65d10b0fd0173e717bc46f83803c515fca8216c"
):
    raise ValueError("Golden invariants changed")
print(
    "Full amd64 Windows kernel/processes under CPU emulation: strict 12/12. Frozen model/golden hashes unchanged; no requests executed by this verifier."
)
