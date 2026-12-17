"""Prepare a fresh Linux manifest; the maintained repeat driver stays unchanged."""

import argparse
import json
import platform
import tempfile
from pathlib import Path

from pqc_model.policy import canonical_hash
from pqc_model.repeat_v4 import freeze

ROOT = Path(__file__).resolve().parents[1]
LINUX_CONDITIONS = (
    "Linux ARM64 Docker runtime with container-loopback networking only; "
    "no idle-sleep prevention is requested on this platform; host/manual suspension "
    "remains possible; no display, lock or power-plan changes"
)


def require_runtime() -> None:
    if (
        platform.system() != "Linux"
        or platform.machine() not in ("aarch64", "arm64")
        or not Path("/.dockerenv").is_file()
    ):
        raise RuntimeError("pinned Linux ARM64 Docker runtime required")


def prepare(registry: Path, capabilities: Path, manifest: Path) -> str:
    require_runtime()
    destination = Path(manifest).absolute()
    if not destination.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError("manifest must be inside the repository")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(str(destination))
    with tempfile.TemporaryDirectory(prefix="pqc-linux-freeze-") as directory:
        temporary = Path(directory) / "manifest.json"
        freeze(registry, capabilities, temporary, repeats=30, concurrency=3)
        frozen = json.loads(temporary.read_text(encoding="utf-8"))
        frozen["execution_conditions"] = LINUX_CONDITIONS
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as output:
            json.dump(frozen, output, indent=2)
            output.write("\n")
    return canonical_hash(frozen)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--capability-record", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    print(prepare(args.registry, args.capability_record, args.manifest))


if __name__ == "__main__":
    main()
