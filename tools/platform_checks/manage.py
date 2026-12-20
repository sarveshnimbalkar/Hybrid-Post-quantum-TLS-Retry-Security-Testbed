"""Portable local setup and dependency discovery for the normal checks."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from typing import Any

from tools.platform_checks import check

ROOT = Path(__file__).resolve().parents[2]
ENV_NAME = ".venv-platform"
STATE_NAME = "platform-setup.json"


def probe(argv: list[str]) -> dict[str, Any]:
    # Native local runtime probes only; no shell or input from a remote source.
    result = subprocess.run(  # noqa: S603
        argv, capture_output=True, encoding="utf-8", errors="replace", timeout=15, check=False
    )
    return dict(argv=argv, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)


def environment_python(root: Path, *, windows: bool) -> Path:
    return root / ENV_NAME / ("Scripts/python.exe" if windows else "bin/python")


def read_state(root: Path) -> dict[str, str] | None:
    path = root / ENV_NAME / STATE_NAME
    if not path.is_file():
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    required = {"root", "system", "machine", "java_home"}
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError("Unrecognized platform setup receipt; use a fresh checkout/environment")
    if not all(isinstance(item, str) and item for item in value.values()):
        raise ValueError("Invalid platform setup receipt")
    if (
        value["root"] != str(root.resolve())
        or value["system"] != platform.system()
        or value["machine"] != platform.machine()
    ):
        raise ValueError("Environment belongs to another checkout/platform; create a fresh setup")
    return value


def select_home(explicit: Path | None, state: dict[str, str] | None) -> tuple[Path, str]:
    if explicit is not None:
        return explicit.expanduser().resolve(), "--java-home"
    if os.environ.get("JAVA_HOME"):
        return Path(os.environ["JAVA_HOME"]).expanduser().resolve(), "JAVA_HOME"
    if state is not None:
        return Path(state["java_home"]), "saved setup"
    locator = Path("/usr/libexec/java_home")
    if sys.platform == "darwin" and locator.is_file():
        result = probe([str(locator)])
        if result["returncode"] == 0 and result["stdout"].strip():
            return Path(result["stdout"].strip()), "macOS java_home"
    java, _ = check.discover(None, windows=os.name == "nt")
    return java.resolve().parent.parent, "PATH"


def major_version(output: str) -> int:
    match = re.search(r'\b(?:openjdk|java|javac)(?: version)?\s+"?(\d+)', output, re.I)
    if match is None:
        raise ValueError("Could not identify JDK version; select a JDK 17+ with --java-home")
    return int(match.group(1))


def jdk_inventory(home: Path) -> dict[str, Any]:
    java, javac = check.discover(home, windows=os.name == "nt")
    if sys.platform == "darwin" and java.resolve() == Path("/usr/bin/java").resolve():
        raise RuntimeError("macOS Java launcher is not a JDK; select a native JDK with --java-home")
    keytool = home / "bin" / ("keytool.exe" if os.name == "nt" else "keytool")
    if not keytool.is_file():
        raise FileNotFoundError(f"JDK keytool is missing: {keytool}")
    records = {
        "java": probe([str(java), "-version"]),
        "javac": probe([str(javac), "-version"]),
        "keytool": probe([str(keytool), "-help"]),
    }
    if any(record["returncode"] != 0 for record in records.values()):
        raise RuntimeError("Selected JDK is unavailable; install/select a native JDK 17+")
    versions = [
        major_version(records[name]["stdout"] + records[name]["stderr"])
        for name in ("java", "javac")
    ]
    if versions[0] < 17 or versions[0] != versions[1]:
        raise ValueError("java and javac must have the same major version, at least 17")
    return dict(home=str(home), major=versions[0], commands=records)


def python_inventory(executable: Path) -> dict[str, Any]:
    script = (
        "import json,sys,ssl;print(json.dumps(dict(version=list(sys.version_info[:3]),"
        "executable=sys.executable,prefix=sys.prefix,openssl=ssl.OPENSSL_VERSION,"
        "tls13=ssl.HAS_TLSv1_3)))"
    )
    result = probe([str(executable), "-I", "-c", script])
    if result["returncode"]:
        raise RuntimeError("Python environment is unavailable: " + result["stderr"])
    inventory: dict[str, Any] = json.loads(result["stdout"])
    if inventory["version"] < [3, 11, 0] or inventory["tls13"] is not True:
        raise RuntimeError("Python 3.11+ with TLS 1.3 support is required")
    return inventory


def inspect(root: Path, explicit: Path | None) -> dict[str, Any]:
    state = read_state(root)
    home, origin = select_home(explicit, state)
    selected = environment_python(root, windows=os.name == "nt") if state else Path(sys.executable)
    return dict(
        passed=True,
        root=str(root.resolve()),
        system=platform.system(),
        machine=platform.machine(),
        python=python_inventory(selected),
        managed_environment=state is not None,
        jdk_source=origin,
        jdk=jdk_inventory(home),
        scope="setup and normal authenticated TLS/socket interoperability only",
    )


def save_state(root: Path, home: str) -> None:
    value = dict(
        root=str(root.resolve()),
        system=platform.system(),
        machine=platform.machine(),
        java_home=home,
    )
    directory = root / ENV_NAME
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=directory, prefix="setup-", delete=False
        ) as stream:
            temporary = Path(stream.name)
            stream.write(json.dumps(value, indent=2) + "\n")
        temporary.replace(directory / STATE_NAME)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def setup(root: Path, report: dict[str, Any]) -> dict[str, Any]:
    directory = root / ENV_NAME
    created = False
    try:
        if read_state(root) is None:
            # Refuse unrelated/partial directories. Never clear an existing environment.
            directory.mkdir(exist_ok=False)
            created = True
            venv.EnvBuilder(with_pip=False, symlinks=os.name != "nt").create(directory)
        selected = environment_python(root, windows=os.name == "nt")
        report["python"] = python_inventory(selected)
        if Path(report["python"]["prefix"]).resolve() != directory.resolve():
            raise RuntimeError("Created Python does not belong to the managed environment")
        save_state(root, report["jdk"]["home"])
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        if created:
            # Only this invocation's newly created directory is eligible for cleanup.
            shutil.rmtree(directory)
        raise
    report["managed_environment"] = True
    report["next_command"] = [sys.executable, str(root / "platform_check.py"), "tls"]
    return report


def normal_command(root: Path, command: str, report: dict[str, Any], output: Path) -> list[str]:
    helper = "normal_tls.py" if command == "tls" else "check.py"
    return [
        report["python"]["executable"],
        str(root / "tools" / "platform_checks" / helper),
        "--java-home",
        report["jdk"]["home"],
        "--output",
        str(output),
    ]


def output_path(root: Path, supplied: Path | None, command: str) -> Path:
    if supplied is None:
        # mkdtemp reserves a unique parent; the checker creates its fresh result directory.
        parent = root / "artifacts" / "platform-checks"
        parent.mkdir(parents=True, exist_ok=True)
        supplied = Path(tempfile.mkdtemp(prefix=f"{command}-", dir=parent)) / "results"
    return (supplied if supplied.is_absolute() else root / supplied).resolve()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name in ("doctor", "setup", "tls", "socket"):
        subparser = subparsers.add_parser(name)
        subparser.add_argument("--java-home", type=Path)
        subparser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if sys.version_info < (3, 11) or not ssl.HAS_TLSv1_3:  # noqa: UP036
        parser.error("Python 3.11+ with TLS 1.3 support is required")
    try:
        report = inspect(ROOT, args.java_home)
        if args.command == "setup":
            report = setup(ROOT, report)
        if args.command in ("tls", "socket"):
            output = output_path(ROOT, args.output, args.command)
            argv = normal_command(ROOT, args.command, report, output)
            # Fixed standalone helpers only. No shell, model suite, or experiment is launched.
            return subprocess.run(argv, cwd=ROOT, timeout=240, check=False).returncode  # noqa: S603
        if args.output is not None:
            output = output_path(ROOT, args.output, args.command)
            output.mkdir(parents=True, exist_ok=False)
            check.write_json(output / "inventory.json", report)
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps(dict(passed=False, errors=[f"{type(error).__name__}: {error}"])))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
