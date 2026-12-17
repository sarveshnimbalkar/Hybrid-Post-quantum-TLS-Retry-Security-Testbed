"""Retain read-only quality-tool output without installing dependencies or fixing code."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import NotRequired, TypedDict

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = (
    ("ruff", ("ruff", "check", ".", "--output-format", "json")),
    ("format", ("ruff", "format", "--check", ".")),
    ("mypy", ("mypy",)),
    ("radon-cc", ("radon", "cc", "pqc_model", "scripts", "analysis", "-j")),
    ("radon-mi", ("radon", "mi", "pqc_model", "scripts", "analysis", "-j")),
    ("vulture", ("vulture", "pqc_model", "scripts", "analysis", "contrib", "deployment")),
    (
        "ruff-extended",
        (
            "ruff",
            "check",
            ".",
            "--extend-select",
            "C90,B,SIM,UP,S",
            "--config",
            "lint.mccabe.max-complexity=15",
            "--output-format",
            "json",
        ),
    ),
)


class _Outcome(TypedDict):
    exit_code: int | None
    stdout: str
    stderr: str
    error: NotRequired[str]


class ToolResult(TypedDict):
    command: Sequence[str]
    seconds: float
    exit_code: int | None
    # Stream fields are removed only after writing the corresponding log files.
    stdout: NotRequired[str]
    stderr: NotRequired[str]
    error: NotRequired[str]


class BaselineReport(TypedDict):
    tools: dict[str, ToolResult]
    source_sha256: dict[str, str]
    source_after_sha256: dict[str, str]
    source_unchanged: bool
    scope: str


def source_hashes(root: Path) -> dict[str, str]:
    """Hash tracked audit inputs, excluding evidence and acquisition artifacts."""
    git = shutil.which("git")
    if git is None:
        raise FileNotFoundError("git is required to enumerate tracked audit inputs")
    # The executable is resolved locally and all Git arguments are fixed; no shell is used.
    paths = (
        subprocess.check_output(  # noqa: S603
            [
                git,
                "ls-files",
                "-z",
                "--",
                "pqc_model",
                "scripts",
                "analysis",
                "contrib",
                "deployment",
                "pyproject.toml",
                "requirements-quality.txt",
            ],
            cwd=root,
        )
        .decode("utf-8")
        .split("\0")
    )
    return {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in paths
        if name and Path(name).suffix in (".py", ".toml", ".txt")
    }


def _text(value: str | bytes | None) -> str:
    return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""


def run_tool(command: Sequence[str], root: Path, timeout: float) -> ToolResult:
    started = time.monotonic()
    outcome: _Outcome
    try:
        # Commands use the explicitly selected Python and fixed tool arguments, without a shell.
        result = subprocess.run(  # noqa: S603
            command,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
        outcome = dict(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
    except subprocess.TimeoutExpired as exc:
        outcome = dict(
            exit_code=None, stdout=_text(exc.stdout), stderr=_text(exc.stderr), error="timeout"
        )
    except OSError as exc:
        outcome = dict(exit_code=None, stdout="", stderr=str(exc), error="launch_failed")
    return dict(command=command, seconds=time.monotonic() - started, **outcome)


def collect(root: Path, output: Path, python: Path, timeout: float = 180) -> BaselineReport:
    if not 0 < timeout <= 3600:
        raise ValueError("timeout must be between 1 and 3600 seconds")
    output.mkdir(parents=True, exist_ok=False)
    before = source_hashes(root)
    results: dict[str, ToolResult] = {}
    for name, arguments in COMMANDS:
        result = run_tool([str(python), "-m", *arguments], root, timeout)
        (output / (name + ".stdout")).write_text(result.pop("stdout"), encoding="utf-8")
        (output / (name + ".stderr")).write_text(result.pop("stderr"), encoding="utf-8")
        results[name] = result
        # Persist each completed tool before starting the next one.
        temporary = output / "report.json.tmp"
        temporary.write_text(json.dumps(dict(tools=results), indent=2) + "\n", encoding="utf-8")
        temporary.replace(output / "report.json")
    after = source_hashes(root)
    report: BaselineReport = dict(
        tools=results,
        source_sha256=before,
        source_after_sha256=after,
        source_unchanged=before == after,
        scope="Quality tools only; not a test-suite or golden-output acceptance gate",
    )
    temporary = output / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "report.json")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    report = collect(ROOT, args.output.resolve(), args.python.resolve(), args.timeout)
    print(json.dumps({name: item["exit_code"] for name, item in report["tools"].items()}))
    return int(
        not report["source_unchanged"]
        or any(item["exit_code"] != 0 for item in report["tools"].values())
    )


if __name__ == "__main__":
    raise SystemExit(main())
