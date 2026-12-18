"""Offline, optional Linux ARM64 builds using the pinned image toolchains."""

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import subprocess
import tempfile
import unittest
import uuid
from collections.abc import Iterable, Mapping, Sequence
from importlib.abc import Loader
from importlib.machinery import ModuleSpec
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
GO = Path("/opt/toolchains/go/bin/go")
JAVA = Path("/opt/toolchains/jdk/bin/java")
JAVAC = Path("/opt/toolchains/jdk/bin/javac")
PINS = {
    "go1.27.4.linux-arm64.tar.gz": "3392582988a273a87ab5043ee1b2c9c17a2c3c00580bf9326c47a2e0aaaeac92",
    "jdk-25.0.5.0.3_linux-aarch64_bin.tar.gz": "fcf80d778fde63110d4856d2518f29da72944f4772a6041270887955e4196d92",
}


def registry(binary: Path, classes: Path) -> list[dict[str, Any]]:
    clients: list[dict[str, Any]] = [
        dict(name=p, stack="curl", profile=p, command=["/opt/pqc/bin/curl"])
        for p in ("curl-default-retries", "curl-retry", "curl-retry-all-errors")
    ]
    for stack, command in (
        ("go", [str(binary)]),
        ("java", [str(JAVA), "-cp", str(classes), "Phase3Client"]),
    ):
        clients.extend(
            dict(name=stack + "-" + p, stack=stack, profile=p, command=command)
            for p in ("default", "retry", "narrow", "guarded")
        )
    return clients


def prepare(output: Path) -> None:
    if platform.system() != "Linux" or platform.machine() not in ("aarch64", "arm64"):
        raise RuntimeError("Linux ARM64 is required")
    for tool in (GO, JAVA, JAVAC, Path("/opt/pqc/bin/curl")):
        if not tool.is_file() or not os.access(tool, os.X_OK):
            raise FileNotFoundError("missing executable: " + str(tool))
    output.mkdir(parents=True, exist_ok=False)


def run_logged(
    command: Sequence[str],
    output: Path,
    name: str,
    *,
    cwd: Path = ROOT,
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    try:
        # Explicit local executable argv; no shell or toolchain downloads.
        result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, timeout=180)  # noqa: S603
    except subprocess.TimeoutExpired as exc:
        (output / (name + ".stdout")).write_bytes(exc.stdout or b"")
        (output / (name + ".stderr")).write_bytes(exc.stderr or b"")
        (output / (name + ".error")).write_text(repr(exc))
        raise
    except OSError as exc:
        (output / (name + ".stdout")).write_bytes(b"")
        (output / (name + ".stderr")).write_text(repr(exc))
        (output / (name + ".error")).write_text(repr(exc))
        raise
    (output / (name + ".stdout")).write_bytes(result.stdout)
    (output / (name + ".stderr")).write_bytes(result.stderr)
    if result.returncode:
        raise RuntimeError(f"{name} failed: {result.returncode}")
    return result


def cli_tests(output: Path, classes: Path) -> None:
    # The fixed source-controlled test module is loaded through importlib's dynamic API.
    spec = cast(
        ModuleSpec,
        importlib.util.spec_from_file_location(
            "phase3_java_cli", ROOT / "clients/java/test_cli.py"
        ),
    )
    module: Any = importlib.util.module_from_spec(spec)
    cast(Loader, spec.loader).exec_module(module)
    module.JAVA = JAVA
    # The existing tests derive classes from ROOT; replace only their argv path.
    original = module.subprocess.run

    def invoke(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
        command = [
            str(classes) if x == str(ROOT / "artifacts/java-classes") else x for x in command
        ]
        result: subprocess.CompletedProcess[Any] = original(command, **kwargs)
        return result

    from unittest.mock import patch

    with (
        (output / "java-cli.log").open("w") as stream,
        patch.object(module.subprocess, "run", invoke),
    ):
        result = unittest.TextTestRunner(stream=stream).run(
            unittest.defaultTestLoader.loadTestsFromModule(module)
        )
    check_cli_result(result)


def check_cli_result(result: unittest.TestResult) -> None:
    if (
        not result.wasSuccessful()
        or result.testsRun == 0
        or result.skipped
        or result.expectedFailures
        or result.unexpectedSuccesses
    ):
        raise RuntimeError("Java CLI checks failed or did not fully execute")


def input_hashes() -> dict[str, str]:
    sources = list((ROOT / "clients").rglob("*.go"))
    sources += list((ROOT / "clients").rglob("*.java"))
    sources += [ROOT / "clients/java/test_cli.py", ROOT / "clients/go/go.mod", Path(__file__)]
    sources += list(ROOT.glob("Dockerfile*")) + list(ROOT.glob("compose*.yaml"))
    sources += list(ROOT.glob("compose*.yml"))
    tools = [
        p for home in (GO.parent.parent, JAVA.parent.parent) for p in home.rglob("*") if p.is_file()
    ]
    return {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "<missing>"
        for p in sorted(set(sources + tools))
    }


def digest_files(paths: Iterable[Path]) -> dict[str, str]:
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))}


def finish_manifest(
    output: Path,
    binary: Path,
    classes: Path,
    commands: Sequence[tuple[str, list[str], Path]],
    before: Mapping[str, str],
) -> None:
    after = input_hashes()
    manifest = dict(
        archive_sha256=PINS,
        platform=platform.platform(),
        commands=commands,
        sha256=before,
        input_unchanged=before == after,
        input_sha256_after=after,
        generated_sha256=digest_files(
            [binary, output / "phase3-registry.json"] + list(classes.rglob("*.class"))
        ),
    )
    (output / "build-manifest.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n")
    if not manifest["input_unchanged"]:
        (output / "input-drift.error").write_text(
            "Build source or toolchain inputs changed during execution\n"
        )
        raise RuntimeError("Build source or toolchain inputs changed during execution")


def build(output: Path) -> Path:
    output = output.resolve()
    prepare(output)
    before = input_hashes()
    classes = output / "java-classes"
    classes.mkdir()
    binary = output / "pqc-go-client"
    with tempfile.TemporaryDirectory(prefix="phase3-go-", dir="/tmp") as cache_directory:
        cache_root = Path(cache_directory)
        for directory in ("cache", "modules", "path"):
            (cache_root / directory).mkdir()
        env = dict(
            os.environ,
            GOTOOLCHAIN="local",
            GOPROXY="off",
            GOSUMDB="off",
            CGO_ENABLED="0",
            GOCACHE=str(cache_root / "cache"),
            GOMODCACHE=str(cache_root / "modules"),
            GOPATH=str(cache_root / "path"),
            GOENV="off",
            GOFLAGS="-mod=readonly",
        )
        commands = [
            ("go-version", [str(GO), "version"], ROOT),
            ("java-version", [str(JAVA), "-version"], ROOT),
            ("go-test", [str(GO), "test", "./..."], ROOT / "clients/go"),
            ("go-vet", [str(GO), "vet", "./..."], ROOT / "clients/go"),
            ("go-build", [str(GO), "build", "-o", str(binary), "."], ROOT / "clients/go"),
            (
                "javac",
                [
                    str(JAVAC),
                    "-Xlint:all",
                    "-d",
                    str(classes),
                    str(ROOT / "clients/java/Phase3Client.java"),
                    str(ROOT / "clients/java/Phase3ClientTest.java"),
                ],
                ROOT,
            ),
            ("java-test", [str(JAVA), "-ea", "-cp", str(classes), "Phase3ClientTest"], ROOT),
        ]
        for name, command, cwd in commands:
            run_logged(command, output, name, cwd=cwd, env=env)
    cli_tests(output, classes)
    (output / "phase3-registry.json").write_text(
        json.dumps(registry(binary, classes), indent=2) + "\n"
    )
    finish_manifest(output, binary, classes, commands, before)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(build(args.output or ROOT / "artifacts/phase3-linux" / uuid.uuid4().hex))


if __name__ == "__main__":
    main()
