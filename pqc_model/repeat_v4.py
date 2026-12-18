"""Tagged, resumable Phase 4 repeats on the declared six-case client matrix.

N counts actual attempted executions; failed executions are retained, never
replaced with invented verdicts. Thread concurrency is part of preregistration.
"""

import argparse
import base64
import errno
import hashlib
import json
import os
import subprocess
import time
import uuid
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
from statistics import median
from typing import Any, cast

from .awake_v4 import keep_awake
from .capture_v4 import TraceSequenceRelay
from .compare_v4 import ablation_suite, comparison_counts
from .evaluate_v3 import (
    CASES,
    PROFILES,
    _checked_capabilities,
    hypothesis,
    registry,
    write_json,
)
from .evaluate_v3 import (
    source_fingerprints as source_fingerprints,
)
from .execution_v3 import validate_execution
from .fixture_pin_v4 import fixture_fingerprints as fixture_fingerprints
from .observer_v4 import _scapy, parse_connection
from .operation import Operation
from .policy import canonical_hash
from .runtime_v3 import run_case
from .statistics_v4 import summarize_repeats

_Record = dict[str, Any]


def population(repeats: int) -> list[_Record]:
    if type(repeats) is not int or not 1 <= repeats <= 30:
        raise ValueError("repeat count must be 1..30")
    return [
        dict(
            case_id=case["case_id"],
            configuration=profile if stack == "curl" else stack + "-" + profile,
            repeat=trial,
        )
        for trial in range(repeats)
        for case in CASES
        for stack, profiles in PROFILES.items()
        for profile in profiles
    ]


def dependency_fingerprints() -> dict[str, str]:
    _scapy()
    import scapy

    root = Path(scapy.__file__).resolve().parent
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*.py")}


def freeze(
    registry_path: Path | str,
    capability_record: Path | str,
    path: Path | str,
    repeats: int = 30,
    concurrency: int = 3,
) -> str:
    if type(concurrency) is not int or not 1 <= concurrency <= 3:
        raise ValueError("concurrency must be 1..3")
    tasks = population(repeats)
    clients = registry(registry_path)
    capabilities = _checked_capabilities(clients, json.loads(Path(capability_record).read_text()))
    if {c["name"] for c in clients} != {x["configuration"] for x in tasks}:
        raise ValueError("repeat registry names must identify the fixed stack/profile pairs")
    manifest = dict(
        schema="repeat-campaign/v4",
        scope="six selected cases x eleven configurations; not exhaustive TLS",
        repeats=repeats,
        concurrency=concurrency,
        tasks=tasks,
        cases=CASES,
        clients=clients,
        capabilities=capabilities,
        source_sha256=source_fingerprints(clients),
        scapy_sha256=dependency_fingerprints(),
        fixture_sha256=fixture_fingerprints(),
        original_predictions=[
            dict(case_id=case["case_id"], configuration=c["name"], prediction=hypothesis(case, c))
            for case in CASES
            for c in clients
        ],
        operations={
            c["case_id"]: dict(
                operation_id=(op := Operation.create()).operation_id, payload=op.payload.decode()
            )
            for c in CASES
        },
        hypotheses=dict(
            H1="Named default retry configurations preserve their explicit hybrid offer",
            H2="Named narrowing wrappers can deliver classical plaintext; positive controls, not vulnerable defaults",
            H3="A per-connection checker matches operation-level verdicts only when request-to-connection linkage exists",
            H4="Named hybrid guard controls prevent violating delivery, with measured availability/latency tradeoffs",
            H5="Retain original model predictions and report every disagreement",
        ),
        prior_knowledge="Phase 3 outcomes and Phase 4 feasibility pilots already observed; this is not blind replication",
        interpretation_boundary="Prior pilot already contains unlinked matches; H3 is not assumed true and will be reported negative/conditional; finite baselines not universal proof",
        confidence="Wilson 95% descriptive intervals; shared host and concurrency do not establish independent trials",
        execution_conditions="Temporary process-scoped Windows automatic-idle-sleep request; no display/lock/power-plan changes; manual sleep still possible",
        unmeasured=[
            "approved compatibility fallback false blocks",
            "independent packet capture ground truth",
        ],
    )
    with Path(path).open("x", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    return canonical_hash(manifest)


def summarize(rows: Sequence[_Record], repeats: int) -> _Record:
    expected = population(repeats)
    seen = {(r["case_id"], r["configuration"], r["repeat"]) for r in rows}
    complete = (
        len(rows) == len(expected) == len(seen)
        and seen == {(r["case_id"], r["configuration"], r["repeat"]) for r in expected}
        and all(r.get("execution_status") != "unknown" for r in rows)
    )
    series = []
    for key in dict.fromkeys((r["case_id"], r["configuration"]) for r in rows):
        selected = [r for r in rows if (r["case_id"], r["configuration"]) == key]
        measured = [r for r in selected if "observed" in r]
        elapsed = [
            r["client_elapsed_seconds"]
            for r in measured
            if r.get("client_elapsed_seconds") is not None
        ]
        series.append(
            dict(
                case_id=key[0],
                configuration=key[1],
                attempted=len(selected),
                execution_errors=sum("error" in r for r in selected),
                statistics=summarize_repeats([r["observed"] for r in measured]),
                median_client_elapsed_seconds=median(elapsed) if elapsed else None,
            )
        )
    compared = [
        r for r in rows if "observed" in r and "ablations" in r and "postprocessing_error" not in r
    ]
    reference = [r["observed"]["safety"] for r in compared]
    comparisons = (
        {
            name: comparison_counts(reference, [r["ablations"][name]["safety"] for r in compared])
            for name in compared[0]["ablations"]
        }
        if compared
        else {}
    )
    return dict(
        schema="repeat-summary/v4",
        expected_rows=len(expected),
        completed_rows=len(rows),
        population_complete=complete,
        repeats_requested=repeats,
        execution_errors=sum("error" in r for r in rows),
        unknown_executions=sum(r.get("execution_status") == "unknown" for r in rows),
        postprocessing_errors=sum("postprocessing_error" in r for r in rows),
        comparison_rows=len(compared),
        scenario_failures=sum(
            not r.get("scenario_validation", {}).get("valid", False) for r in rows
        ),
        model_mismatch_rows=sum(bool(r.get("model_mismatches")) for r in rows),
        comparisons=comparisons,
        series=series,
        confidence_scope="Descriptive Wilson intervals, not proof of independent trials",
        compatibility_false_blocks=None,
    )


def _measure(task: _Record, manifest: Mapping[str, Any], output: Path) -> _Record:
    clients = {c["name"]: c for c in manifest["clients"]}
    cases = {c["case_id"]: c for c in manifest["cases"]}
    binding = manifest["operations"][task["case_id"]]
    op = Operation(binding["operation_id"], binding["payload"].encode())
    target = (
        output
        / "runs"
        / (
            f"{task['repeat']:02d}-{task['case_id']}-{task['configuration']}-"
            + uuid.uuid4().hex[:8]
        )
    )
    row = dict(task)
    started = time.monotonic()
    try:
        result = run_case(
            cases[task["case_id"]],
            clients[task["configuration"]],
            target,
            operation=op,
            relay_factory=TraceSequenceRelay,
        )
        row.update(
            observed=result["verdict"],
            scenario_validation=validate_execution(result["envelope"], cases[task["case_id"]]),
            evidence_path=(target / "evidence.json").relative_to(output).as_posix(),
        )
        invocation = result["envelope"]["client_invocations"][0]
        row["client_elapsed_seconds"] = (invocation["finished_ns"] - invocation["started_ns"]) / 1e9
    except Exception as e:
        row["error"] = repr(e)
        row["partial_output"] = target.relative_to(output).as_posix()
    row["elapsed_seconds"] = time.monotonic() - started
    return row


def _execute(index: int, task: _Record, manifest: Mapping[str, Any], output: Path) -> _Record:
    """Persist intent before starting, and the actual result before returning.

    A crash between these writes leaves an explicit unknown attempt on resume;
    it never authorizes an extra execution to replace that attempt.
    """
    write_json(output / "started" / f"{index:04d}.json", task)
    try:
        row = _measure(task, manifest, output)
    except Exception as exc:
        row = dict(task, error=repr(exc), execution_status="unknown")
    if "observed" in row:
        row = _bind_measurement(row, manifest, output)
    write_json(output / "rows" / f"{index:04d}.json", row)
    return row


def _contained(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()):
        raise ValueError("evidence path escapes output")
    return target


def _runtime_ids(envelope: Mapping[str, Any]) -> list[str]:
    return sorted({e["connection_id"].split("/")[0] for e in envelope["server_capture"]["events"]})


def _bind_measurement(row: _Record, manifest: Mapping[str, Any], output: Path) -> _Record:
    evidence = _contained(output, row["evidence_path"])
    run_root = evidence.parent
    envelope = json.loads(evidence.read_text())
    binding = dict(
        schema="repeat-execution-binding/v4",
        execution_id=uuid.uuid4().hex,
        task={k: row[k] for k in ("case_id", "configuration", "repeat")},
        manifest_sha256=canonical_hash(manifest),
        evidence_sha256=hashlib.sha256(evidence.read_bytes()).hexdigest(),
        artifacts_sha256=hashlib.sha256((run_root / "artifacts.json").read_bytes()).hexdigest(),
        runtime_run_ids=_runtime_ids(envelope),
    )
    write_json(run_root / "repeat-binding.json", binding)
    return dict(
        row,
        binding_sha256=hashlib.sha256((run_root / "repeat-binding.json").read_bytes()).hexdigest(),
    )


def _validate_saved_evidence(row: _Record, output: Path, manifest: Mapping[str, Any]) -> _Record:
    from .evidence_v3 import assess

    evidence = _contained(output, row["evidence_path"])
    run_root = evidence.parent
    binding_path = run_root / "repeat-binding.json"
    if hashlib.sha256(binding_path.read_bytes()).hexdigest() != row.get("binding_sha256"):
        raise ValueError("saved execution binding digest mismatch")
    binding = json.loads(binding_path.read_text())
    task = {k: row[k] for k in ("case_id", "configuration", "repeat")}
    if (
        binding["task"] != task
        or binding["manifest_sha256"] != canonical_hash(manifest)
        or binding["evidence_sha256"] != hashlib.sha256(evidence.read_bytes()).hexdigest()
        or binding["artifacts_sha256"]
        != hashlib.sha256((run_root / "artifacts.json").read_bytes()).hexdigest()
    ):
        raise ValueError("saved execution binding mismatch")
    artifacts = json.loads((run_root / "artifacts.json").read_text())
    if type(artifacts) is not dict or not {evidence.name, "case.json"} <= set(artifacts):
        raise ValueError("saved evidence has no artifact binding")
    for relative, digest in artifacts.items():
        artifact = _contained(run_root, relative)
        if hashlib.sha256(artifact.read_bytes()).hexdigest() != digest:
            raise ValueError("saved evidence artifact changed: " + relative)
    envelope = json.loads(evidence.read_text())
    case = next(c for c in manifest["cases"] if c["case_id"] == row["case_id"])
    client = next(c for c in manifest["clients"] if c["name"] == row["configuration"])
    if json.loads((run_root / "case.json").read_text()) != dict(case=case, client=client):
        raise ValueError("saved case/configuration mismatch")
    operation = manifest["operations"][row["case_id"]]
    if (
        envelope.get("operation_id") != operation["operation_id"]
        or envelope.get("payload_sha256")
        != hashlib.sha256(operation["payload"].encode()).hexdigest()
        or envelope.get("allowed_group_ids") != [4588]
        or binding["runtime_run_ids"] != _runtime_ids(envelope)
    ):
        raise ValueError("saved operation/policy/runtime identity mismatch")
    if assess(envelope) != row["observed"]:
        raise ValueError("saved verdict does not match evidence")
    return cast(_Record, binding)


def _recover_rows(
    output: Path, tasks: Sequence[_Record], manifest: Mapping[str, Any] | None = None
) -> dict[int, _Record]:
    saved: dict[int, _Record] = {}
    seen_paths = set()
    seen_executions = set()
    seen_runtime_ids: set[str] = set()
    for p in (output / "rows").glob("*.json"):
        i = int(p.stem)
        row = json.loads(p.read_text())
        if (
            i in saved
            or not 0 <= i < len(tasks)
            or any(row.get(k) != v for k, v in tasks[i].items())
        ):
            raise ValueError("invalid saved task identity")
        if "observed" in row:
            binding = _validate_saved_evidence(row, output, cast(Mapping[str, Any], manifest))
            evidence = str(_contained(output, row["evidence_path"]))
            runtime_ids = set(binding["runtime_run_ids"])
            if (
                evidence in seen_paths
                or binding["execution_id"] in seen_executions
                or runtime_ids & seen_runtime_ids
            ):
                raise ValueError("saved execution/evidence/runtime ID reused")
            seen_paths.add(evidence)
            seen_executions.add(binding["execution_id"])
            seen_runtime_ids.update(runtime_ids)
        saved[i] = row
    for p in (output / "started").glob("*.json"):
        i = int(p.stem)
        task = json.loads(p.read_text())
        if not 0 <= i < len(tasks) or task != tasks[i]:
            raise ValueError("invalid started task identity")
        if i not in saved:
            row = dict(
                task,
                error="interrupted after durable start; execution outcome unknown; not rerun",
                execution_status="unknown",
            )
            write_json(output / "rows" / f"{i:04d}.json", row)
            saved[i] = row
    return saved


def _postprocess(row: _Record, manifest: Mapping[str, Any], output: Path) -> _Record:
    row = dict(row)
    for key in ("extraction", "ablations", "model_mismatches", "postprocessing_error"):
        row.pop(key, None)
    if "observed" not in row:
        return row
    try:
        e = json.loads(_contained(output, row["evidence_path"]).read_text())
        parsed = []
        for obs in e["wire"]["observations"]:
            trace = obs["wire_trace"]
            p = cast(
                _Record,
                parse_connection(
                    base64.b64decode(trace["client_b64"], validate=True),
                    base64.b64decode(trace["server_b64"], validate=True),
                ),
            )
            p["connection_id"] = obs["connection_id"]
            if trace["errors"]:
                p["status"] = "unknown"
                p["errors"].extend(trace["errors"])
            parsed.append(p)
        row["scenario_validation"] = validate_execution(
            e, next(c for c in manifest["cases"] if c["case_id"] == row["case_id"])
        )
        row["extraction"] = parsed
        row["ablations"] = ablation_suite(e, parsed)
        expected = next(
            x["prediction"]
            for x in manifest["original_predictions"]
            if x["case_id"] == row["case_id"] and x["configuration"] == row["configuration"]
        )
        row["model_mismatches"] = {
            k: dict(expected=v, observed=row["observed"].get(k))
            for k, v in expected.items()
            if type(v) is not type(row["observed"].get(k)) or v != row["observed"].get(k)
        }
    except Exception as exc:
        row.pop("ablations", None)
        row["postprocessing_error"] = repr(exc)
    return row


@contextmanager
def _driver_lock(output: Path) -> Iterator[None]:
    """One active driver per output, with an OS lock released on process exit."""
    with (output / ".driver.lock").open("a+b") as handle:
        # msvcrt locks byte ranges. Keep a persistent byte, never truncate the
        # file or delete it on unlock (another process may hold its descriptor).
        handle.seek(0, 2)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                # Windows-only locking APIs are absent from the host stubs.
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)  # type: ignore[attr-defined]
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            raise RuntimeError("another active campaign driver owns this output") from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                # Windows-only locking APIs are absent from the host stubs.
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)  # type: ignore[attr-defined]
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def run(
    manifest_path: Path | str, tag: str, output: Path | str, *, resume: bool = False
) -> _Record:
    path = Path(manifest_path).resolve()
    raw = path.read_bytes()
    m = json.loads(raw)
    if (
        m.get("schema") != "repeat-campaign/v4"
        or m.get("tasks") != population(m.get("repeats"))
        or type(m.get("concurrency")) is not int
        or not 1 <= m["concurrency"] <= 3
    ):
        raise ValueError("invalid repeat manifest")
    clients = m["clients"]
    from .evaluate_v3 import _validate_clients

    _validate_clients(clients)
    _checked_capabilities(clients, list(m["capabilities"].values()))
    if m["cases"] != CASES:
        raise ValueError("case population changed")
    if set(m["operations"]) != {c["case_id"] for c in CASES}:
        raise ValueError("invalid operation population")
    for binding in m["operations"].values():
        if (
            type(binding.get("operation_id")) is not str
            or len(binding["operation_id"]) != 32
            or any(c not in "0123456789abcdef" for c in binding["operation_id"])
            or type(binding.get("payload")) is not str
            or json.loads(binding["payload"]).get("operation_id") != binding["operation_id"]
        ):
            raise ValueError("operation payload identity mismatch")
    expected_predictions = [
        dict(case_id=c["case_id"], configuration=client["name"], prediction=hypothesis(c, client))
        for c in CASES
        for client in clients
    ]
    if m["original_predictions"] != expected_predictions:
        raise ValueError("prediction binding changed")
    root = Path(__file__).resolve().parents[1]
    rel = path.relative_to(root).as_posix()
    # Require an annotated local tag. This is explicitly tagged, not a claim of
    # cryptographic signing or publication. No tag is pushed by this driver.
    if (
        # Run local Git for repository binding checks with arguments and no shell.
        subprocess.check_output(  # noqa: S603
            # Git is an intentional PATH dependency; arguments run without a shell.
            # Git is an intentional PATH dependency; arguments run without a shell.
            ["git", "cat-file", "-t", "refs/tags/" + tag],  # noqa: S607
            cwd=root,
            text=True,  # noqa: S607
        ).strip()
        != "tag"
    ):
        raise ValueError("an annotated preregistration tag is required")
    # Run local Git for repository binding checks with arguments and no shell.
    commit = subprocess.check_output(  # noqa: S603
        # Git is an intentional PATH dependency; arguments run without a shell.
        # Git is an intentional PATH dependency; arguments run without a shell.
        ["git", "rev-parse", tag + "^{commit}"],  # noqa: S607
        cwd=root,
        text=True,  # noqa: S607
    ).strip()
    # Run local Git for repository binding checks with arguments and no shell. Git is an intentional PATH dependency; arguments run without a shell.
    if subprocess.check_output(["git", "show", commit + ":" + rel], cwd=root) != raw:  # noqa: S603, S607
        raise ValueError("tag does not bind manifest bytes")
    if (
        source_fingerprints(clients) != m["source_sha256"]
        or dependency_fingerprints() != m["scapy_sha256"]
        or fixture_fingerprints() != m["fixture_sha256"]
    ):
        raise ValueError("source/runtime/dependency changed after freeze")
    output = Path(output).resolve()
    manifest_hash = canonical_hash(m)
    if not resume:
        output.mkdir(parents=True, exist_ok=False)
        write_json(output / "manifest.json", m)
    elif canonical_hash(json.loads((output / "manifest.json").read_text())) != manifest_hash:
        raise ValueError("resume output belongs to another manifest")
    with _driver_lock(output), keep_awake():
        return _run_locked(m, path, raw, clients, output, tag, commit, manifest_hash)


def _run_locked(
    m: _Record,
    path: Path,
    raw: bytes,
    clients: list[_Record],
    output: Path,
    tag: str,
    commit: str,
    manifest_hash: str,
) -> _Record:
    (output / "rows").mkdir(exist_ok=True)
    (output / "started").mkdir(exist_ok=True)
    saved = _recover_rows(output, m["tasks"], m)
    # Recompute every derived comparison from raw evidence, including on resume.
    for i, row in saved.items():
        row = _postprocess(row, m, output)
        write_json(output / "rows" / f"{i:04d}.json", row)
        saved[i] = row
    with ThreadPoolExecutor(max_workers=m["concurrency"]) as executor:
        futures = {}
        try:
            for i, t in enumerate(m["tasks"]):
                if i not in saved:
                    futures[executor.submit(_execute, i, t, m, output)] = i
        except BaseException:
            for future in futures:
                future.cancel()
            raise
        _collect_results(futures, m, output, saved)
    if (
        path.read_bytes() != raw
        or source_fingerprints(clients) != m["source_sha256"]
        or dependency_fingerprints() != m["scapy_sha256"]
        or fixture_fingerprints() != m["fixture_sha256"]
    ):
        raise ValueError(
            "manifest/source/runtime changed during campaign; partial records retained"
        )
    rows = [saved[i] for i in sorted(saved)]
    write_json(output / "results.json", rows)
    summary = summarize(rows, m["repeats"])
    summary.update(
        preregistration_tag=tag, preregistration_commit=commit, manifest_sha256=manifest_hash
    )
    write_json(output / "summary.json", summary)
    return summary


def _collect_results(
    futures: Mapping[Future[_Record], int],
    m: Mapping[str, Any],
    output: Path,
    saved: dict[int, _Record],
) -> None:
    try:
        for future in as_completed(futures):
            i = futures[future]
            row = future.result()
            row = _postprocess(row, m, output)
            write_json(output / "rows" / f"{i:04d}.json", row)
            saved[i] = row
            write_json(output / "progress.json", dict(completed=len(saved), total=len(m["tasks"])))
    except BaseException:
        for future in futures:
            future.cancel()
        raise


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--run", action="store_true")
    p.add_argument("--registry", type=Path)
    p.add_argument("--capability-record", type=Path)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--output", type=Path)
    p.add_argument("--tag")
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    if a.freeze:
        if not a.registry or not a.capability_record:
            p.error("freeze requires registry and capability record")
        result: str | _Record = freeze(a.registry, a.capability_record, a.manifest)
    else:
        if not a.tag or not a.output:
            p.error("run requires tag and output")
        result = run(a.manifest, a.tag, a.output, resume=a.resume)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
