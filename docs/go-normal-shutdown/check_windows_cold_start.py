"""Check the bounded version-only startup comparison without launching clients."""

import hashlib
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "windows-amd64-cold-start/cpu2-settled"
hashes = json.loads((DATA / "record-hashes.json").read_text())
if set(hashes) != {
    f.name for f in DATA.iterdir() if f.is_file() and f.name != "record-hashes.json"
}:
    raise ValueError("Startup record hash coverage differs")
for name, expected in hashes.items():
    if hashlib.sha256((DATA / name).read_bytes()).hexdigest() != expected:
        raise ValueError("Startup study record changed: " + name)
inventory = json.loads((DATA / "inventory.json").read_text())
result = json.loads((DATA / "result.json").read_text())
prior = ROOT / "windows-amd64-kernel"
original = json.loads((prior / "native/inventory.json").read_text())
if inventory["source_and_binary_sha256"] != original["source_and_binary_sha256"]:
    raise ValueError("Startup comparison used a different pinned bundle")
if (
    hashlib.sha256((DATA / "controller-source.txt").read_bytes()).hexdigest()
    != inventory["script_sha256"]
):
    raise ValueError("Executed startup controller binding differs")
if (inventory["native_machine"], inventory["process_machine"], inventory["cpu_count"]) != (
    0x8664,
    0,
    2,
):
    raise ValueError("Declared full amd64 two-vCPU environment differs")
if inventory["relevant_environment"] != {"GOMAXPROCS": None, "GODEBUG": None}:
    raise ValueError("Plain runtime environment differs")
if inventory["timeout_seconds"] != 30 or inventory["declared_plain_probes"] != 3:
    raise ValueError("Original timeout or declared population changed")
if not result["source_unchanged"] or result["tls_requests"] != 0 or len(result["probes"]) != 3:
    raise ValueError("Study source, version-only scope or population differs")
elapsed = []
for index, row in enumerate(result["probes"], 1):
    if row != json.loads((DATA / f"{index}.json").read_text()):
        raise ValueError("Per-launch record and summary differ")
    if row["index"] != index or row["initialization_trace"] or row["timeout_seconds"] != 30:
        raise ValueError("Plain launch identity or timeout differs")
    if row["timed_out"] or row["exit_status"] != 0 or row["tls_requests"] != 0:
        raise ValueError("Saved plain launch did not pass")
    if (DATA / f"{index}.stderr.bin").read_bytes():
        raise ValueError("Unexpected version stderr")
    if (DATA / f"{index}.stdout.bin").read_bytes() != (
        prior / "version-cpu1/stdout.bin"
    ).read_bytes():
        raise ValueError("Version output differs from pinned executable")
    elapsed.append(row["after"]["monotonic"] - row["before"]["monotonic"])
scope = json.loads((DATA / "scope.json").read_text())
if scope["initial_fresh_install_recreated"] or scope["conditional_trace_triggered"]:
    raise ValueError("Study scope was relabeled")
runpy.run_path(str(ROOT / "check_windows_amd64.py"))
print("Settled two-vCPU version probes passed: " + ", ".join(f"{value:.3f}s" for value in elapsed))
print(
    "Original fresh-install timeout remains unresolved; no TLS requests executed by this study/verifier."
)
