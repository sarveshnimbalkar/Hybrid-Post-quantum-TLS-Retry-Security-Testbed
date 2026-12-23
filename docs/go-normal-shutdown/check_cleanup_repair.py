"""Verify local normal-cleanup records; do not imply native Windows acceptance."""

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
DATA = ROOT / "cleanup-local-repair"
GIT = shutil.which("git")
if GIT is None:
    raise FileNotFoundError("Git required for original-source contract verification")


def function_text(source: str, name: str) -> str:
    found = re.search(r"^func " + re.escape(name) + r"\(.*?(?=^func |\Z)", source, re.M | re.S)
    if found is None:
        raise ValueError("Missing Go function: " + name)
    return found.group()


for name, expected in json.loads((DATA / "root-hashes.json").read_text()).items():
    if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Repair metadata changed: " + name)
verification = json.loads((DATA / "verification.json").read_text())
if (
    hashlib.sha256((REPO / "clients/go/normal_cleanup_test.go").read_bytes()).hexdigest()
    != verification["go_test_source_sha256"]
):
    raise ValueError("Normal cleanup tests differ from verified tests")
strict_hashes = json.loads((DATA / "strict-source-hashes.json").read_text())
for name in (
    "tools/platform_checks/go_shutdown.py",
    "tools/platform_checks/existing_clients.py",
    "tools/platform_checks/normal_tls.py",
    "pqc_model/clients_v3.py",
):
    # Fixed source names, read-only object lookup, argument list, no shell.
    original = subprocess.check_output([GIT, "show", "1690dd04:" + name], cwd=REPO)  # noqa: S603
    if (
        hashlib.sha256(original).hexdigest() != strict_hashes[name]
        or hashlib.sha256((REPO / name).read_bytes()).hexdigest() != strict_hashes[name]
    ):
        raise ValueError("Strict endpoint/observer source changed: " + name)
current = (REPO / "clients/go/main.go").read_text()
# Static read-only Git object; resolved executable, fixed arguments, no shell.
before = subprocess.check_output([GIT, "show", "1690dd04:clients/go/main.go"], cwd=REPO, text=True)  # noqa: S603
contracts = json.loads((DATA / "source-contracts.json").read_text())
if hashlib.sha256(current.encode()).hexdigest() != contracts["repaired_go_sha256"]:
    raise ValueError("Repaired Go source differs from verified source")
if hashlib.sha256(before.encode()).hexdigest() != contracts["baseline_go_sha256"]:
    raise ValueError("Original Go source binding differs")
checks = {
    name: function_text(before, name) == function_text(current, name)
    for name in ("stamp", "decodePayload", "profilePlan", "retryable", "main")
}
checks["run_policy_and_json"] = function_text(before, "run") == function_text(
    current, "run"
).replace('requestOnce(opts, offer, i+1, *profile == "default")', "requestOnce(opts, offer, i+1)")
for name in ("requestOptions", "connectionRecord", "attemptRecord"):
    pattern = r"^type " + name + r" struct \{.*?^\}"
    left, right = re.search(pattern, before, re.M | re.S), re.search(pattern, current, re.M | re.S)
    checks[name] = left is not None and right is not None and left.group() == right.group()
pattern = r"\tcurves :=.*?\ttransport :=[^\n]+"
left, right = re.search(pattern, before, re.S), re.search(pattern, current, re.S)
checks["group_and_tls_configuration"] = (
    left is not None and right is not None and left.group() == right.group()
)
checks["http_request_and_response"] = (
    before[before.index("\tendpoint :=") : before.index("\trecord.FinishedAt = stamp()")]
    == current[
        current.index("\tendpoint :=") : current.index("\t// Complete normal-profile teardown")
    ]
)
if checks != contracts["checks"] or not all(checks.values()):
    raise ValueError("Application, policy or schema contract changed")
for label in ("initial", "tls-eof", "tcp-eof"):
    folder = DATA / label
    for name, expected in json.loads((DATA / (label + "-hashes.json")).read_text()).items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != expected:
            raise ValueError("Saved local request record changed: " + label + "/" + name)
    summary = json.loads((folder / "summary.json").read_text())
    inventory = json.loads((folder / "inventory.json").read_text())
    cases = json.loads((folder / "cases.json").read_text())
    if (
        inventory["source_sha256"] != inventory["source_after_sha256"]
        or not summary["source_unchanged"]
    ):
        raise ValueError("Sources changed during normal observations")
    if (
        label == "tcp-eof"
        and inventory["source_sha256"]["clients/go/main.go"] != contracts["repaired_go_sha256"]
    ):
        raise ValueError("Final normal observations use another Go source")
    if not summary["all_clean"] or summary["observed_count"] != 12 or len(cases) != 12:
        raise ValueError("Normal acceptance incomplete or failed")
    if summary["strict_passed"] != 12 or summary["endpoint_errors"] != 0 or summary["errors"]:
        raise ValueError("Strict endpoint failures present")
    for index in range(1, 13):
        request = folder / f"request-{index:02}"
        original = json.loads((request / "observation.json").read_text())
        assessment = original["assessment"]
        client = json.loads((request / "stdout.bin").read_bytes())
        if (
            client["schema"] != "go-client/v3"
            or client["profile"] != "default"
            or len(client["attempts"]) != 1
        ):
            raise ValueError("Normal profile/schema/attempt population differs")
        attempt = client["attempts"][0]
        if attempt["configured_groups"] != "H,C" or len(attempt["connections"]) != 1:
            raise ValueError("Group list or connection population differs")
        if (
            assessment != cases[index - 1]
            or not assessment["strict_pass"]
            or not assessment["application_complete"]
        ):
            raise ValueError("Original endpoint assessment differs")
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
    "Final local strict acceptance 12/12; development populations retained; 11 contracts and model/golden hashes unchanged. Native Windows acceptance is verified separately by check_windows_native.py."
)
