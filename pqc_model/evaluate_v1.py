"""Freeze a bounded model manifest, execute real cases, and report mismatches."""

import argparse
import json
import time
import uuid
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .controller import run_operation
from .demo import ROOT, write_json
from .evidence_v1 import validate_bundle
from .fixtures_v1 import OperationServices
from .generator_v1 import enumerate_cases, enumeration_counts
from .model_v1 import predict
from .operation import Operation
from .policy import canonical_hash, make_policy
from .report_v1 import compare_expected, compare_observers, render_report

_Record = dict[str, Any]


# Preserve historical/reference parser or classifier decision order; refactor separately with fixtures.
def compare_execution(prediction: Mapping[str, Any], bundle: Mapping[str, Any]) -> _Record:  # noqa: C901
    """A matching safety label cannot hide a missed trigger or wrong path."""
    # Coverage cannot be established by structurally inconsistent evidence,
    # even when its controller labels and final group match the prediction.
    try:
        validate_bundle(bundle)
    except (ValueError, TypeError, KeyError) as exc:
        return {
            "matches": False,
            "mismatches": [{"field": "evidence", "reason": str(exc)}],
            "observed_attempts": [],
        }
    actual = {a["ordinal"]: a for a in bundle["attempts"]}
    observations: list[_Record] = []
    mismatches: list[_Record] = []
    for expected in prediction["attempts"]:
        ordinal = expected["ordinal"]
        attempt = actual.get(ordinal)
        if attempt is None:
            execution, fault_executed = "unexecuted", False
        elif not attempt["client"]["started"]:
            execution, fault_executed = "blocked-by-guard", False
        else:
            finishes = [
                e
                for e in bundle["controller_events"]
                if e["attempt_id"] == attempt["attempt_id"] and e["kind"] == "attempt_finished"
            ]
            execution = finishes[0]["details"]["execution"] if len(finishes) == 1 else "unknown"
            fault = attempt["fault"]
            fault_executed = bool(fault and fault["trigger_seen"] and fault["action_applied"])
        row = {"ordinal": ordinal, "execution": execution, "fault_executed": fault_executed}
        observations.append(row)
        for field in ("execution", "fault_executed"):
            if row[field] != expected[field]:
                mismatches.append(
                    {
                        "ordinal": ordinal,
                        "field": field,
                        "expected": expected[field],
                        "observed": row[field],
                    }
                )
        if attempt is not None:
            token = expected["token"]
            expected_groups = ["X25519MLKEM768"] if token[0] == "H" else ["X25519"]
            if attempt["requested_groups"] != expected_groups:
                mismatches.append(
                    {
                        "ordinal": ordinal,
                        "field": "requested_groups",
                        "expected": expected_groups,
                        "observed": attempt["requested_groups"],
                    }
                )
            fault = attempt["fault"]
            if attempt["client"]["started"]:
                if token[1] == "S":
                    wire_observations = attempt["wire"]["observations"]
                    actual_group = (
                        wire_observations[0]["group"] if len(wire_observations) == 1 else None
                    )
                    actual_group_id = (
                        wire_observations[0]["group_id"] if len(wire_observations) == 1 else None
                    )
                    expected_group = expected_groups[0]
                    expected_group_id = 4588 if token[0] == "H" else 29
                    if (
                        len(wire_observations) != 1
                        or not wire_observations[0]["serverhello_seen"]
                        or actual_group != expected_group
                        or actual_group_id != expected_group_id
                        or attempt["client"]["groups"] != expected_groups
                    ):
                        mismatches.append(
                            {
                                "ordinal": ordinal,
                                "field": "negotiated_group",
                                "expected": expected_group,
                                "observed": {
                                    "wire_group": actual_group,
                                    "wire_group_id": actual_group_id,
                                    "client_groups": attempt["client"]["groups"],
                                },
                            }
                        )
                expected_fault = None if token[1] == "S" else token[1]
                actual_fault = fault["token"] if fault else None
                if actual_fault != expected_fault:
                    mismatches.append(
                        {
                            "ordinal": ordinal,
                            "field": "fault_token",
                            "expected": expected_fault,
                            "observed": actual_fault,
                        }
                    )
                if fault:
                    if fault_executed and (
                        fault["trigger_index"] != 1
                        or fault["held_bytes"] <= 0
                        or fault["error"] is not None
                    ):
                        mismatches.append(
                            {
                                "ordinal": ordinal,
                                "field": "fault_execution_evidence",
                                "expected": {"trigger_index": 1, "held_bytes": ">0", "error": None},
                                "observed": {
                                    key: fault[key]
                                    for key in ("trigger_index", "held_bytes", "error")
                                },
                            }
                        )
                    direction = "client_to_server" if token[1] == "R" else "server_to_client"
                    if fault["direction"] != direction or fault["forwarded_trigger_bytes"] != 0:
                        mismatches.append(
                            {
                                "ordinal": ordinal,
                                "field": "fault_placement",
                                "expected": {"direction": direction, "forwarded_trigger_bytes": 0},
                                "observed": {
                                    "direction": fault["direction"],
                                    "forwarded_trigger_bytes": fault["forwarded_trigger_bytes"],
                                },
                            }
                        )
    extra = sorted(set(actual) - {r["ordinal"] for r in prediction["attempts"]})
    if extra:
        mismatches.append({"extra_ordinals": extra})
    return {"matches": not mismatches, "mismatches": mismatches, "observed_attempts": observations}


def evaluate(
    output: Path | str,
    bound: int = 1,
    arms: Sequence[str] = ("guarded-v1", "seeded-unguarded-v1"),
    repeats: int = 1,
    allow_classical: bool = False,
    case_ids: Sequence[str] | None = None,
) -> _Record:
    if type(repeats) is not int or not 1 <= repeats <= 3:
        raise ValueError("repeats must be 1..3")
    if (
        not arms
        or len(set(arms)) != len(arms)
        or any(a not in ("guarded-v1", "seeded-unguarded-v1", "fail-stop-v1") for a in arms)
    ):
        raise ValueError("invalid execution arms")
    cases = enumerate_cases(bound)
    if case_ids is not None:
        unknown = set(case_ids) - {c["case_id"] for c in cases}
        if unknown:
            raise ValueError("unknown case IDs")
        cases = [case for case in cases if case["case_id"] in case_ids]
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    policy = make_policy(allow_classical, bound)
    frozen: list[_Record] = [
        {"case": case, "arm": arm, "prediction": predict(case, policy, arm)}
        for case in cases
        for arm in arms
    ]
    # Both prevention arms receive byte-identical requests for each script.
    operations = {case["case_id"]: Operation.create() for case in cases}
    manifest = {
        "schema": "campaign/v1",
        "bound": bound,
        "counts": enumeration_counts(bound),
        "selected_cases": len(cases),
        "policy": policy,
        "repeats": repeats,
        "rows": frozen,
        "request_bindings": {
            key: {
                "operation_id": op.operation_id,
                "payload_sha256": op.payload_sha256,
                "payload_length": len(op.payload),
            }
            for key, op in operations.items()
        },
    }
    manifest_hash = canonical_hash(manifest)
    # Predictions are immutable inputs written before any TLS execution.
    write_json(output / "manifest.json", manifest)
    rows: list[_Record] = []
    try:
        for repeat in range(1, repeats + 1):
            for index, item in enumerate(frozen):
                case, arm = item["case"], item["arm"]
                target = output / f"repeat-{repeat}" / f"{index:04d}-{case['case_id']}-{arm}"
                started = time.monotonic()
                row: _Record = {
                    "case_id": case["case_id"],
                    "arm": arm,
                    "repeat": repeat,
                    "prediction": item["prediction"],
                    "seeded_control": arm == "seeded-unguarded-v1",
                }
                try:
                    services = OperationServices(
                        target,
                        max_attempts=bound,
                        allow_classical=allow_classical,
                        operation=operations[case["case_id"]],
                    )
                    execution = run_operation({"tokens": case["tokens"], "arm": arm}, services)
                    observed = execution["verdict"]
                    row.update(
                        observed=observed,
                        comparison=compare_observers(execution["bundle"]),
                        expected_comparison=compare_expected(observed, item["prediction"]),
                        execution_comparison=compare_execution(
                            item["prediction"], execution["bundle"]
                        ),
                        evidence_path=str(target / "evidence.json"),
                        executed_attempts=execution["executed_attempts"],
                        unexecuted_tokens=execution["unexecuted_tokens"],
                    )
                    faults = [a["fault"] for a in execution["bundle"]["attempts"] if a["fault"]]
                    row["faults"] = {
                        "scheduled_executed_attempts": len(faults),
                        "triggered": sum(f["trigger_seen"] for f in faults),
                        "applied": sum(f["action_applied"] for f in faults),
                    }
                    row["execution"] = "completed"
                except Exception as exc:
                    row.update(execution="failed-to-execute", error=repr(exc))
                row["elapsed_seconds"] = time.monotonic() - started
                rows.append(row)
                write_json(
                    output / "progress.json",
                    {
                        "rows_completed": len(rows),
                        "rows_total": len(frozen) * repeats,
                        "last_case": case["case_id"],
                        "arm": arm,
                    },
                )
        if canonical_hash(json.loads((output / "manifest.json").read_text())) != manifest_hash:
            raise RuntimeError("frozen manifest changed during execution")
        verdicts = Counter(r.get("observed", {}).get("safety", "NOT_EXECUTED") for r in rows)
        mismatches = [
            r
            for r in rows
            if r.get("expected_comparison", {}).get("matches") is False
            or r.get("execution_comparison", {}).get("matches") is False
        ]
        failures = sum(r["execution"] != "completed" for r in rows)
        summary = {
            "status": "completed",
            "manifest_sha256": manifest_hash,
            "rows": len(rows),
            "selected_cases": len(cases),
            "repeats": repeats,
            "verdicts": dict(verdicts),
            "model_mismatches": len(mismatches),
            "execution_failures": failures,
            "observer_disagreements": sum(
                not r["comparison"]["agreement"] for r in rows if "comparison" in r
            ),
        }
        write_json(output / "summary.json", summary)
        paths = render_report(rows, output)
        return {"summary": summary, "reports": paths, "output": str(output)}
    finally:
        write_json(output / "results.json", rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bound", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--arms", nargs="+", default=["guarded-v1", "seeded-unguarded-v1"])
    parser.add_argument("--repeats", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--allow-classical", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or ROOT / "pqc_model/runs" / ("campaign-" + uuid.uuid4().hex)
    result = evaluate(output, args.bound, tuple(args.arms), args.repeats, args.allow_classical)
    print(json.dumps(result, indent=2))
    # A completed campaign is unsuccessful when predictions or observers disagree.
    # Deliberately seeded VIOLATION verdicts are valid positive controls.
    return int(
        any(
            result["summary"][key]
            for key in ("execution_failures", "model_mismatches", "observer_disagreements")
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
