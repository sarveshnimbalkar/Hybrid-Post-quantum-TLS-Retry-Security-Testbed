"""Run strict offline audit gates without installing tools or acquiring evidence."""

import argparse
import hashlib
import json
import sys
import unittest
import uuid
from pathlib import Path
from typing import NotRequired, TypedDict

from scripts.audit_baseline import ToolResult, run_tool

ROOT = Path(__file__).resolve().parents[1]

CLASSIFIER_TESTS = (
    "pqc_model.test_compare_v4",
    "pqc_model.test_evidence_v3",
    "pqc_model.test_characterization_audit",
    "pqc_model.test_audit_semantics",
)


class AuditReport(TypedDict):
    passed: bool
    stages: dict[str, ToolResult]
    source_sha256: dict[str, str]
    source_unchanged: NotRequired[bool]


def source_hashes(root: Path) -> dict[str, str]:
    """Hash bounded audit inputs, including controls not yet tracked by Git."""
    paths = set()
    excluded = {"runs", "artifacts", "__pycache__", ".pytest_cache", ".hypothesis"}
    for folder in (
        "pqc_model",
        "scripts",
        "analysis",
        "contrib",
        "deployment",
        "tests",
        ".github/workflows",
    ):
        for path in (root / folder).rglob("*"):
            if (
                path.is_file()
                and not excluded.intersection(path.relative_to(root).parts)
                and (
                    path.suffix in (".py", ".toml", ".txt", ".yaml", ".yml")
                    or path.name.startswith("Dockerfile")
                )
            ):
                paths.add(path)
    for pattern in ("requirements*.txt", "Dockerfile*", "*compose*.yml", "*compose*.yaml"):
        paths.update(path for path in root.glob(pattern) if path.is_file())
    fixtures = (
        "pyproject.toml",
        "Makefile",
        "tests/golden/invariants.json",
        "pqc_model/testdata/audit-characterization.json",
        "docs/working-model-2026-12-14/execution-before.py",
        "docs/working-model-2026-12-14/controller/controller_before.py",
        "docs/working-model-2026-12-14/runtime/runtime_v3_before.py",
        "docs/working-model-2026-12-14/evaluator/comparison-baseline.json",
        "docs/working-model-2026-12-16/client/client.baseline.py",
        "docs/working-model-2026-12-16/server/tls_server.original.py",
        "docs/working-model-2026-12-16/proxy/fault_proxy.original.py",
    )
    paths.update(root / name for name in fixtures if (root / name).is_file())
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(paths)
    }


def strict_suite(suite: unittest.TestSuite) -> int:
    """Audit controls must execute; expected failures do not count as passing."""
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return int(
        not result.wasSuccessful()
        or bool(result.skipped)
        or bool(result.expectedFailures)
        or bool(result.unexpectedSuccesses)
        or result.testsRun == 0
    )


def worker(mode: str) -> int:
    loader = unittest.TestLoader()
    if mode == "audit":
        suite = loader.discover(str(ROOT / "tests"))
    else:
        suite = loader.loadTestsFromNames(CLASSIFIER_TESTS)
    return strict_suite(suite)


def stages(output: Path, golden: bool = False) -> list[tuple[str, list[str]]]:
    python = sys.executable
    commands = [
        ("audit", [python, "-m", "scripts.check_audit", "--worker", "audit"]),
        (
            "coverage",
            [
                python,
                "-m",
                "coverage",
                "run",
                "--data-file",
                str(output / ".coverage"),
                "--source=pqc_model.evidence_v3,pqc_model.compare_v4",
                "-m",
                "scripts.check_audit",
                "--worker",
                "classifier",
            ],
        ),
        (
            "coverage-json",
            [
                python,
                "-m",
                "coverage",
                "json",
                "--data-file",
                str(output / ".coverage"),
                "-o",
                str(output / "coverage.json"),
            ],
        ),
        (
            "coverage-gate",
            [python, "-m", "scripts.check_classifier_coverage", str(output / "coverage.json")],
        ),
        (
            "mutations",
            [python, "-m", "pqc_model.mutation_v4", "--output", str(output / "mutations")],
        ),
    ]
    if golden:
        commands.append(("golden", [python, "-m", "scripts.check_golden"]))
    return commands


def write_report(output: Path, report: AuditReport) -> None:
    """Keep the last complete diagnostic snapshot if a write is interrupted."""
    temporary = output / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output / "report.json")


def collect(output: Path, *, golden: bool = False, timeout: float = 180) -> AuditReport:
    if not 0 < timeout <= 3600:
        raise ValueError("timeout must be positive and at most 3600 seconds")
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    before = source_hashes(ROOT)
    report: AuditReport = dict(passed=False, stages={}, source_sha256=before)
    for name, command in stages(output, golden):
        result = run_tool(command, ROOT, timeout)
        (output / (name + ".stdout")).write_text(result.pop("stdout"), encoding="utf-8")
        (output / (name + ".stderr")).write_text(result.pop("stderr"), encoding="utf-8")
        report["stages"][name] = result
        write_report(output, report)
        if result["exit_code"] != 0:
            break
    report["source_unchanged"] = before == source_hashes(ROOT)
    report["passed"] = (
        bool(report["stages"])
        and report["source_unchanged"]
        and all(item["exit_code"] == 0 for item in report["stages"].values())
    )
    write_report(output, report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--golden", action="store_true")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--worker", choices=("audit", "classifier"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return worker(args.worker)
    output = args.output or ROOT / "artifacts/audit" / str(uuid.uuid4())
    report = collect(output, golden=args.golden, timeout=args.timeout)
    print(json.dumps(dict(passed=report["passed"], output=str(output))))
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
