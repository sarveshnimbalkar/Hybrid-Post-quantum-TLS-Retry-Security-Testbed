"""Exploratory Java socket diagnostics; never a replacement repeat campaign.

Run in the pinned container, or on the original Windows host with its admitted
toolchains. Each invocation uses the unchanged model, deadlines and classifier.
JSSE tracing is an instrumentation intervention and may alter timing.
"""

import argparse
import copy
import hashlib
import json
import platform
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, TypedDict, cast

from pqc_model.evaluate_v3 import CASES, registry, source_fingerprints, write_json
from pqc_model.execution_v3 import validate_execution
from pqc_model.runtime_v3 import run_case

CASE_IDS = ("success", "reset", "drop", "http503")
PROFILES = ("default", "retry")


class DiagnosticTask(TypedDict):
    repeat: int
    case_id: str
    profile: str
    trace: bool


class InvocationSummary(TypedDict):
    process_error: str | None
    returncode: int | None
    elapsed_seconds: float
    java_report_state: str
    java_report: dict[str, Any] | None
    stderr_bytes: int


def plan(repeats: int) -> list[DiagnosticTask]:
    """Balanced exploratory schedule; alternate trace order between repeats."""
    if type(repeats) is not int or not 1 <= repeats <= 30:
        raise ValueError("repeats must be an integer from 1 to 30")
    return [
        dict(repeat=repeat, case_id=case, profile=profile, trace=trace)
        for repeat in range(repeats)
        for case in CASE_IDS
        for profile in PROFILES
        for trace in ((False, True) if repeat % 2 == 0 else (True, False))
    ]


def client_for(client: dict[str, Any], trace: bool) -> dict[str, Any]:
    proposed = copy.deepcopy(client)
    if trace:
        proposed["command"].insert(1, "-Djavax.net.debug=ssl:handshake")
    return proposed


def invocation_summary(invocation: Mapping[str, Any]) -> InvocationSummary:
    try:
        report = json.loads(invocation["stdout"])
    except (ValueError, TypeError):
        report = None
    valid = type(report) is dict
    return dict(
        process_error=invocation["error"],
        returncode=invocation["returncode"],
        elapsed_seconds=(invocation["finished_ns"] - invocation["started_ns"]) / 1e9,
        java_report_state="object_observed" if valid else "invalid_or_missing",
        java_report=cast(dict[str, Any], report) if valid else None,
        stderr_bytes=len(invocation["stderr"].encode("utf-8")),
    )


def measure(
    index: int, task: DiagnosticTask, client: dict[str, Any], output: Path
) -> dict[str, Any]:
    target = output / "runs" / f"{index:04d}"
    for folder in ("started", "rows"):
        (output / folder).mkdir(exist_ok=True)
    write_json(output / "started" / f"{index:04d}.json", task)
    case = next(case for case in CASES if case["case_id"] == task["case_id"])
    row: dict[str, Any] = dict(task, output=target.relative_to(output).as_posix())
    try:
        result = run_case(case, client_for(client, task["trace"]), target)
        row.update(
            status="observed",
            invocation=invocation_summary(result["envelope"]["client_invocations"][0]),
            scenario_validation=validate_execution(result["envelope"], case),
            verdict=result["verdict"],
        )
    except Exception as exc:
        # Preserve setup/measurement/postprocessing failures as explicit rows.
        # No observed verdict is inferred; interrupted intents remain on disk.
        row.update(status="execution_error", error=repr(exc))
    write_json(output / "rows" / f"{index:04d}.json", row)
    return row


def fingerprints(clients: list[dict[str, Any]], registry_path: Path) -> dict[str, str]:
    values: dict[str, str] = source_fingerprints(clients)
    for path in (Path(__file__), registry_path):
        values[str(path.resolve())] = hashlib.sha256(path.read_bytes()).hexdigest()
    return values


def run(registry_path: Path, output: Path, repeats: int) -> dict[str, Any]:
    tasks = plan(repeats)
    # Operator-owned, stable parent directories are required, as in the runner.
    output.mkdir(parents=True, exist_ok=False)
    clients = [
        c for c in registry(registry_path) if c["stack"] == "java" and c["profile"] in PROFILES
    ]
    before = fingerprints(clients, registry_path)
    write_json(
        output / "plan.json",
        dict(
            purpose="exploratory Java socket diagnostics; not causal OS attribution",
            tasks=tasks,
            source_sha256=before,
            python=sys.version,
            platform=platform.platform(),
            capability_admission="not performed; diagnostics do not admit a stack",
        ),
    )
    by_profile = {c["profile"]: c for c in clients}
    rows = [measure(i, task, by_profile[task["profile"]], output) for i, task in enumerate(tasks)]
    after = fingerprints(clients, registry_path)
    summary = dict(
        planned=len(tasks),
        completed=len(rows),
        execution_errors=sum(row["status"] != "observed" for row in rows),
        process_errors=sum(
            row.get("invocation", {}).get("process_error") is not None for row in rows
        ),
        invalid_scenarios=sum(
            row.get("scenario_validation", {}).get("valid") is not True for row in rows
        ),
        invalid_java_reports=sum(
            row.get("invocation", {}).get("java_report_state") == "invalid_or_missing"
            for row in rows
        ),
        source_unchanged=before == after,
        source_after_sha256=after,
        interpretation="Diagnostic observations only; no root-cause or compatibility claim",
    )
    write_json(output / "results.json", rows)
    write_json(output / "summary.json", summary)
    failures = ("execution_errors", "process_errors", "invalid_scenarios", "invalid_java_reports")
    if not summary["source_unchanged"] or any(summary[key] for key in failures):
        raise RuntimeError("diagnostics incomplete or source drifted; inspect retained rows")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--repeats", type=int, default=1, help="1 for smoke; up to 30 per diagnostic cell"
    )
    args = parser.parse_args()
    summary = run(args.registry, args.output, args.repeats)
    print(
        json.dumps(
            {key: value for key, value in summary.items() if key != "source_after_sha256"}, indent=2
        )
    )


if __name__ == "__main__":
    main()
