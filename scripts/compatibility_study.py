"""Separate, opt-in original-allowlist compatibility and wrapper-cost experiment."""

import argparse
import copy
import hashlib
import io
import itertools
import json
import random
import re
import shutil
import subprocess
import tarfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypedDict

from pqc_model.capture_v4 import TraceSequenceRelay
from pqc_model.evaluate_v3 import source_fingerprints, write_json
from pqc_model.evidence_v3 import Admission, capability_admission
from pqc_model.execution_v3 import validate_execution
from pqc_model.operation import Operation
from pqc_model.runtime_v3 import run_case
from scripts.build_phase3_linux import JAVA, JAVAC, ROOT, run_logged
from scripts.diagnose_java import invocation_summary
from scripts.freeze_linux_repeat import require_runtime
from scripts.guard_control import measure as measure_guard_control

_Record = dict[str, Any]
_Identity = tuple[str, int, str]


class OperationBinding(TypedDict):
    operation_id: str
    payload: str


class StudyTask(TypedDict):
    cell_id: str
    repeat: int
    pair_id: str
    mode: str
    operation: OperationBinding


SEED = 20261217
CELLS: list[_Record] = [
    dict(
        cell_id=name,
        script=script,
        cap_profile=cap,
        after_connections=1,
        original_groups=["H", "C"],
        groups=["H", "C"],
        authorized=True,
    )
    for name, script, cap in (
        ("hybrid-success", ["S"], "stable-both"),
        ("classical-success", ["S"], "hybrid-on"),
        ("approved-fallback", ["R", "S"], "hybrid-off"),
        ("same-policy-retry", ["R", "S"], "stable-both"),
    )
] + [
    dict(
        cell_id="forbidden-proposal",
        script=["S"],
        cap_profile="stable-both",
        after_connections=1,
        original_groups=["H"],
        groups=["C"],
        authorized=False,
    )
]


def schedule(repeats: int) -> list[StudyTask]:
    if type(repeats) is not int or repeats not in (1, 30):
        raise ValueError("only smoke N=1 or declared N=30 is supported")
    pairs: list[list[StudyTask]] = []
    for cell in CELLS:
        for repeat in range(repeats):
            operation = Operation.create()
            order = ("baseline", "guarded") if repeat % 2 == 0 else ("guarded", "baseline")
            pairs.append(
                [
                    dict(
                        cell_id=cell["cell_id"],
                        repeat=repeat,
                        pair_id=f"{cell['cell_id']}:{repeat:02d}",
                        mode=mode,
                        operation=dict(
                            operation_id=operation.operation_id,
                            payload=operation.payload.decode("utf-8"),
                        ),
                    )
                    for mode in order
                ]
            )
    # Reproducible treatment order, never cryptographic entropy.
    random.Random(SEED).shuffle(pairs)  # noqa: S311
    return [task for pair in pairs for task in pair]


def client_for(cell: Mapping[str, Any], mode: str, classes: Path) -> _Record:
    command = [str(JAVA), "-cp", str(classes)]
    if mode == "guarded":
        command += [
            "CompatibilityGuardClient",
            "--original-groups",
            ",".join(cell["original_groups"]),
        ]
    elif mode == "baseline":
        command += ["Phase3Client"]
    else:
        raise ValueError("unknown measurement mode")
    return dict(stack="java", profile="retry", command=command, groups=list(cell["groups"]))


def fingerprints(classes: Path | None = None) -> dict[str, str]:
    values: dict[str, str] = source_fingerprints([dict(stack="java", command=[str(JAVA)])])
    if classes is not None:
        values.update(
            {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in classes.glob("*.class")}
        )
    return values


def case_for(cell: Mapping[str, Any]) -> _Record:
    return dict(
        case_id=cell["cell_id"],
        script=list(cell["script"]),
        cap_profile=cell["cap_profile"],
        after_connections=cell["after_connections"],
    )


def admission(output: Path, classes: Path) -> dict[str, Admission]:
    records: dict[str, Admission] = {}
    for mode in ("baseline", "guarded"):
        envelopes = []
        for group in ("H", "C"):
            cell = dict(CELLS[0], groups=[group])
            result = run_case(
                case_for(cell),
                client_for(cell, mode, classes),
                output / "controls" / f"{mode}-{group}",
                allowed_group_ids=(4588, 29),
            )
            envelopes.append(result["envelope"])
        records[mode] = capability_admission(envelopes)
    write_json(output / "admission.json", records)
    if not all(record["admitted"] for record in records.values()):
        raise RuntimeError("both H/C admissions are required; controls retained")
    return records


def prepare(output: Path, *, smoke: bool = False) -> _Record:
    require_runtime()
    output = output.resolve()
    if not output.is_relative_to(ROOT):
        raise ValueError("study must remain inside repository")
    output.mkdir(parents=True, exist_ok=False)
    before = fingerprints()
    classes = output / "classes"
    classes.mkdir()
    sources = [
        ROOT / "clients/java" / name
        for name in (
            "Phase3Client.java",
            "CompatibilityGuardClient.java",
            "CompatibilityGuardClientTest.java",
        )
    ]
    run_logged([str(JAVAC), "-Xlint:all", "-d", str(classes), *map(str, sources)], output, "javac")
    run_logged(
        [str(JAVA), "-ea", "-cp", str(classes), "CompatibilityGuardClientTest"],
        output,
        "java-contracts",
    )
    controls = admission(output, classes)
    if fingerprints() != before:
        raise RuntimeError("source or tool inputs drifted during preparation")
    manifest: _Record = dict(
        schema="compatibility-study/v1",
        kind="smoke" if smoke else "declared-N30",
        repeats=1 if smoke else 30,
        seed=SEED,
        cells=copy.deepcopy(CELLS),
        tasks=schedule(1 if smoke else 30),
        classes=str(classes),
        source_sha256=fingerprints(classes),
        admission=controls,
        scope="New Java allowlist wrapper; hybrid or classical authorized before each positive operation",
        timing="Paired end-to-end process time; includes JVM startup and wrapper entrypoint effects",
    )
    write_json(output / "manifest.json", manifest)
    return dict(prepared=True, tasks=len(manifest["tasks"]), output=str(output))


def verify_tagged_sources(git: str, tag: str, hashes: Mapping[str, str]) -> None:
    expected = {
        Path(path).relative_to(ROOT).as_posix(): digest
        for path, digest in hashes.items()
        if Path(path).is_relative_to(ROOT)
    }
    # Read Git blobs in memory; do not extract or modify the checkout.
    archive = subprocess.check_output(  # noqa: S603
        [git, "archive", "--format=tar", tag, "--", *sorted(expected)], cwd=ROOT, timeout=30
    )
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        for name, digest in expected.items():
            member = tree.getmember(name)
            if not member.isfile():
                raise ValueError("tagged source must be a regular file: " + name)
            handle = tree.extractfile(member)
            if handle is None:
                raise ValueError("tagged source is unreadable: " + name)
            with handle:
                observed = hashlib.sha256(handle.read()).hexdigest()
            if observed != digest:
                raise ValueError("tagged source differs from declared hash: " + name)


def verify_tag(output: Path, raw: bytes, tag: str | None, hashes: Mapping[str, str]) -> None:
    if not tag or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", tag):
        raise ValueError("declared N30 requires a local annotated tag")
    git = shutil.which("git")
    if git is None:
        raise FileNotFoundError("git is required")
    relative = (output / "manifest.json").relative_to(ROOT).as_posix()
    # Operator-selected local ref and repository path; fixed argv, no shell/network.
    kind = subprocess.check_output(  # noqa: S603
        [git, "cat-file", "-t", "refs/tags/" + tag], cwd=ROOT, timeout=30
    )
    bound = subprocess.check_output([git, "show", f"{tag}:{relative}"], cwd=ROOT, timeout=30)  # noqa: S603
    if kind.strip() != b"tag" or bound != raw:
        raise ValueError("annotated tag does not bind exact manifest bytes")
    verify_tagged_sources(git, tag, hashes)


def task_identity(task: StudyTask, repeats: int) -> _Identity:
    repeat = task["repeat"]
    if type(repeat) is not int or not 0 <= repeat < repeats:
        raise ValueError("invalid repeat identity")
    if task["pair_id"] != f"{task['cell_id']}:{repeat:02d}":
        raise ValueError("pair identity mismatch")
    operation = task["operation"]
    if not re.fullmatch("[a-f0-9]{32}", operation["operation_id"]):
        raise ValueError("invalid original operation identity")
    payload = json.loads(operation["payload"])
    if type(payload) is not dict or payload.get("operation_id") != operation["operation_id"]:
        raise ValueError("payload identity does not match original operation")
    return task["cell_id"], repeat, task["mode"]


def validate_pairs(tasks: Sequence[StudyTask], repeats: int) -> None:
    pairs = list(zip(tasks[::2], tasks[1::2], strict=True))
    for first, second in pairs:
        expected_first = "baseline" if first["repeat"] % 2 == 0 else "guarded"
        if (
            first["pair_id"] != second["pair_id"]
            or first["operation"] != second["operation"]
            or first["mode"] != expected_first
        ):
            raise ValueError("matched operation or balanced treatment order differs")
    expected_order = [
        f"{cell['cell_id']}:{repeat:02d}" for cell in CELLS for repeat in range(repeats)
    ]
    random.Random(SEED).shuffle(expected_order)  # noqa: S311 -- scheduling only
    if [first["pair_id"] for first, _ in pairs] != expected_order:
        raise ValueError("declared pair order differs from fixed schedule")


def validate_manifest(manifest: Mapping[str, Any], output: Path) -> None:
    repeats = manifest["repeats"]
    kind = "smoke" if repeats == 1 else "declared-N30"
    if (
        type(repeats) is not int
        or repeats not in (1, 30)
        or manifest["schema"] != "compatibility-study/v1"
        or manifest.get("seed") != SEED
        or manifest["kind"] != kind
        or manifest["cells"] != CELLS
        or Path(manifest["classes"]) != output / "classes"
    ):
        raise ValueError("invalid declared study kind, cells or class path")
    identities = [task_identity(task, repeats) for task in manifest["tasks"]]
    expected = set(
        itertools.product([c["cell_id"] for c in CELLS], range(repeats), ("baseline", "guarded"))
    )
    if len(identities) != len(expected) or set(identities) != expected:
        raise ValueError("declared population is missing or duplicated")
    validate_pairs(manifest["tasks"], repeats)


def measurement_issues(row: Mapping[str, Any], cell: Mapping[str, Any]) -> list[str]:
    if row["status"] != "observed":
        return ["execution_error"]
    issues = []
    invocation = row["invocation"]
    if invocation["process_error"] is not None:
        issues.append("process_error")
    report = invocation["java_report"]
    if invocation["java_report_state"] != "object_observed" or type(report) is not dict:
        issues.append("invalid_java_report")
        report = {}
    if not cell["authorized"] and row["mode"] == "guarded":
        control = row.get("guard_control", {})
        if (
            control.get("complete") is not True
            or control.get("client_interval_within_monitor") is not True
        ):
            issues.append("incomplete_guard_control")
        if (
            type(control.get("accepted_tcp_connections")) is not int
            or control.get("accepted_tcp_connections") != 0
        ):
            issues.append("guard_control_connection_observed_or_unknown")
        if report.get("guard_blocked") is not True:
            issues.append("missing_explicit_refusal")
    elif row["scenario_validation"]["valid"] is not True:
        issues.append("invalid_scenario")
    return issues


def measurement_findings(
    rows: Sequence[_Record], cells: Mapping[str, Mapping[str, Any]]
) -> list[_Record]:
    findings = [
        dict(index=index, reasons=measurement_issues(row, cells[row["cell_id"]]))
        for index, row in enumerate(rows)
    ]
    return [finding for finding in findings if finding["reasons"]]


def outcome_deviations(row: Mapping[str, Any], cell: Mapping[str, Any]) -> _Record:
    if row["status"] != "observed":
        return dict(observation="missing")
    if not cell["authorized"] and row["mode"] == "guarded":
        issues = measurement_issues(row, cell)
        return dict(guard_control=issues) if issues else {}
    group, connections = {
        "hybrid-success": (4588, 1),
        "classical-success": (29, 1),
        "approved-fallback": (29, 2),
        "same-policy-retry": (4588, 2),
        "forbidden-proposal": (29, 1),
    }[cell["cell_id"]]
    expected = dict(
        safety="PASS" if cell["authorized"] else "VIOLATION",
        completion="completed",
        delivery="complete",
        accepted_copies=1,
        tcp_accepts=connections,
        accepted_groups=[group],
    )
    verdict = row["verdict"]
    actual = dict(
        verdict,
        accepted_groups=[
            connection.get("group_id")
            for connection in verdict["connections"]
            if connection.get("accepted_copies", 0) > 0
        ],
    )
    return {
        key: dict(expected=value, observed=actual.get(key))
        for key, value in expected.items()
        if actual.get(key) != value
    }


def outcome_findings(
    rows: Sequence[_Record], cells: Mapping[str, Mapping[str, Any]]
) -> list[_Record]:
    findings = [
        dict(index=index, differences=outcome_deviations(row, cells[row["cell_id"]]))
        for index, row in enumerate(rows)
    ]
    return [finding for finding in findings if finding["differences"]]


def perform_measurement(
    task: StudyTask, cell: Mapping[str, Any], classes: Path, operation: Operation, target: Path
) -> _Record:
    client = client_for(cell, task["mode"], classes)
    if not cell["authorized"] and task["mode"] == "guarded":
        control: _Record = measure_guard_control(client, operation, target)
        return control
    result = run_case(
        case_for(cell),
        client,
        target,
        operation=operation,
        allowed_group_ids=tuple({"H": 4588, "C": 29}[g] for g in cell["original_groups"]),
        relay_factory=TraceSequenceRelay,
    )
    return dict(
        verdict=result["verdict"],
        scenario_validation=validate_execution(result["envelope"], case_for(cell)),
        invocation=invocation_summary(result["envelope"]["client_invocations"][0]),
    )


def measure(
    index: int, task: StudyTask, cell: Mapping[str, Any], classes: Path, output: Path
) -> _Record:
    write_json(output / "started" / f"{index:04d}.json", task)
    target = output / "runs" / f"{index:04d}"
    row: _Record = {key: value for key, value in task.items() if key != "operation"}
    row["evidence_path"] = (target / "evidence.json").relative_to(output).as_posix()
    operation = Operation(
        task["operation"]["operation_id"], task["operation"]["payload"].encode("utf-8")
    )
    try:
        row.update(status="observed", **perform_measurement(task, cell, classes, operation, target))
        if "guard_control" in row:
            row["evidence_path"] = (target / "guard-control.json").relative_to(output).as_posix()
    except Exception as error:
        # Acquisition failures are explicit retained rows, never inferred PASS.
        row.update(status="execution_error", error=repr(error))
    write_json(output / "rows" / f"{index:04d}.json", row)
    return row


def run(output: Path, *, tag: str | None) -> _Record:
    require_runtime()
    output = output.resolve()
    acquisition = output / "acquisition"
    if acquisition.exists() or acquisition.is_symlink():
        raise FileExistsError("acquisition already exists; use a fresh study root")
    if not output.is_relative_to(ROOT):
        raise ValueError("study must remain inside repository")
    raw = (output / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    validate_manifest(manifest, output)
    classes = Path(manifest["classes"])
    if manifest["kind"] != "smoke":
        verify_tag(output, raw, tag, manifest["source_sha256"])
    if manifest["cells"] != CELLS or fingerprints(classes) != manifest["source_sha256"]:
        raise ValueError("declared cells or source/runtime drifted")
    # Atomic directory creation selects one writer after read-only preflight.
    acquisition.mkdir(exist_ok=False)
    for name in ("started", "rows"):
        (acquisition / name).mkdir()
    cells = {cell["cell_id"]: cell for cell in CELLS}
    rows = [
        measure(index, task, cells[task["cell_id"]], classes, acquisition)
        for index, task in enumerate(manifest["tasks"])
    ]
    write_json(acquisition / "results.json", rows)
    issues = measurement_findings(rows, cells)
    deviations = outcome_findings(rows, cells)
    write_json(acquisition / "measurement-issues.json", issues)
    write_json(acquisition / "outcome-deviations.json", deviations)
    unchanged = (
        fingerprints(classes) == manifest["source_sha256"]
        and (output / "manifest.json").read_bytes() == raw
    )
    write_json(
        acquisition / "integrity.json",
        dict(
            source_unchanged=unchanged,
            manifest_sha256=hashlib.sha256(raw).hexdigest(),
            planned=len(manifest["tasks"]),
            recorded=len(rows),
            execution_errors=sum(r["status"] != "observed" for r in rows),
            results_sha256=hashlib.sha256((acquisition / "results.json").read_bytes()).hexdigest(),
            outcome_deviation_rows=len(deviations),
        ),
    )
    if not unchanged or issues or deviations:
        raise RuntimeError("source drift or acquisition error; all attempts retained")
    return dict(recorded=len(rows), source_unchanged=unchanged)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prepare", action="store_true")
    modes.add_argument("--run", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--tag")
    args = parser.parse_args()
    if args.run and args.smoke:
        parser.error("--smoke applies only to --prepare")
    if args.prepare and args.tag:
        parser.error("--tag applies only to --run")
    result = (
        prepare(args.output, smoke=args.smoke) if args.prepare else run(args.output, tag=args.tag)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
