"""Freeze v2 predictions before an explicitly selected local campaign."""

import argparse
import json
import time
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .demo import write_json
from .generator_v2 import enumerate_cases, enumeration_counts
from .model_v2 import ARMS, predict
from .operation import Operation
from .policy import canonical_hash, make_policy
from .report_v1 import render_report
from .runtime_v2 import run_operation_v2

GLOBAL_FIELDS = (
    "safety",
    "completion",
    "delivery",
    "accepted_copies",
    "duplicate_delivery",
    "executed_attempts",
    "tcp_accepts",
    "depth",
)
ATTEMPT_FIELDS = (
    "token",
    "execution",
    "requested_groups",
    "offered_groups",
    "server_mode",
    "negotiated_group",
    "status",
    "fault_executed",
    "receipt_positive",
    "transport_completed",
    "application_completed",
)
SMOKE = (
    ("stable-both", "direct", ("H5", "HS"), "strict", "guarded-v2"),
    ("stable-both", "direct", ("H5", "HS"), "strict", "http503-reference-v2"),
    ("hybrid-on", "direct", ("HS", "HS"), "strict", "guarded-v2"),
    ("hybrid-off", "direct", ("HR", "HS"), "strict", "guarded-v2"),
    ("hybrid-off", "direct", ("HR", "CS"), "strict", "seeded-unguarded-v2"),
    ("stable-both", "hrr-probe", ("CS",), "compat", "guarded-v2"),
    ("hybrid-on", "hrr-probe", ("HS",), "compat", "guarded-v2"),
    ("stable-both", "hrr-probe", ("CD",), "compat", "guarded-v2"),
    ("hybrid-off", "direct", ("H5", "HS"), "strict", "http503-reference-v2"),
)


_Record = dict[str, Any]


def select_rows(
    bound: int = 2, *, smoke: bool = False, all_cases: bool = False, after_connections: int = 1
) -> list[_Record]:
    if type(smoke) is not bool or type(all_cases) is not bool or smoke == all_cases:
        raise ValueError("select exactly one explicit scope: smoke or all_cases")
    cases = enumerate_cases(bound, after_connections)
    if smoke:
        if bound < 2 or after_connections != 1:
            raise ValueError("smoke requires bound >=2 and N=1")
        index = {(c["cap_profile"], c["offer_profile"], tuple(c["tokens"])): c for c in cases}
        selected = [
            (index[(cap, offer, tokens)], policy, arm) for cap, offer, tokens, policy, arm in SMOKE
        ]
    else:
        selected = [(c, p, a) for c in cases for p in ("strict", "compat") for a in ARMS]
    return [
        dict(
            case=c,
            policy_name=p,
            arm=a,
            prediction=predict(c, p, a),
            policy=make_policy(p == "compat", len(c["tokens"])),
        )
        for c, p, a in selected
    ]


def _index_attempts(
    rows: Sequence[_Record], differences: list[_Record], field: str, reason: str
) -> dict[int, _Record]:
    actual = {}
    for row in rows:
        ordinal = row.get("ordinal")
        if type(ordinal) is not int or ordinal in actual:
            differences.append(
                dict(
                    field=field,
                    observed=ordinal,
                    reason=reason,
                )
            )
        else:
            actual[ordinal] = row
    return actual


def _fault_trigger_matches(fault: Mapping[str, Any], expected: Mapping[str, Any]) -> bool:
    return (
        type(fault.get("trigger_index")) is int
        and fault["trigger_index"] == 1
        and type(fault.get("held_bytes")) is int
        and fault["held_bytes"] > 0
        and fault.get("error") is None
        and type(fault.get("forwarded_trigger_bytes")) is int
        and fault["forwarded_trigger_bytes"] == 0
        and fault.get("direction")
        == ("client_to_server" if expected["token"][1] == "R" else "server_to_client")
    )


def _accepted_connections(attempt: Mapping[str, Any]) -> list[_Record]:
    return [
        event
        for event in attempt.get("server", {}).get("events", [])
        if event.get("kind") == "tcp_accept"
    ]


def _compare_fault(
    expected: Mapping[str, Any],
    attempt: Mapping[str, Any],
    ordinal: int,
    differences: list[_Record],
) -> None:
    fault = attempt.get("fault")
    accepts = _accepted_connections(attempt)
    valid = (
        type(fault) is dict
        and fault.get("trigger_seen") is True
        and fault.get("action_applied") is True
        and fault.get("token") == expected["token"][1]
        and type(fault.get("attempt_id")) is str
        and bool(fault["attempt_id"])
        and fault["attempt_id"] == attempt.get("attempt_id")
        and len(accepts) == 1
        and accepts[0].get("attempt_id") == fault["attempt_id"]
        and type(fault.get("connection_id")) is str
        and bool(fault["connection_id"])
        and fault["connection_id"] == accepts[0].get("connection_id")
        and _fault_trigger_matches(fault, expected)
    )
    if not valid:
        differences.append(dict(ordinal=ordinal, field="fault_execution_evidence", observed=fault))


def compare_execution(
    prediction: Mapping[str, Any], observed: Mapping[str, Any], envelope: Mapping[str, Any]
) -> _Record:
    """Compare all execution fields and applied-fault journal integrity."""
    differences: list[_Record] = []

    def check(field: str, want: object, got: object, ordinal: int | None = None) -> None:
        if type(want) is not type(got) or want != got:
            differences.append(
                dict(
                    field=field,
                    expected=want,
                    observed=got,
                    **({"ordinal": ordinal} if ordinal is not None else {}),
                )
            )

    for field in GLOBAL_FIELDS:
        check(field, prediction[field], observed.get(field))
    actual = _index_attempts(
        observed.get("attempts", []),
        differences,
        "ordinal",
        "invalid or duplicate observed ordinal",
    )
    raw = _index_attempts(
        envelope.get("bundle", {}).get("attempts", []),
        differences,
        "evidence_ordinal",
        "invalid or duplicate evidence ordinal",
    )
    expected_ordinals = {
        r["ordinal"] for r in prediction["attempts"] if r["execution"] != "unexecuted"
    }
    for expected in prediction["attempts"]:
        ordinal = expected["ordinal"]
        row = actual.get(ordinal)
        if expected["execution"] == "unexecuted":
            if row is not None or ordinal in raw:
                differences.append(
                    dict(ordinal=ordinal, field="execution", expected="unexecuted", observed=row)
                )
            continue
        if row is None:
            differences.append(
                dict(
                    ordinal=ordinal, field="attempt", expected="executed or blocked", observed=None
                )
            )
            continue
        for field in ATTEMPT_FIELDS:
            check(field, expected[field], row.get(field), ordinal)
        if expected["expected_hrr"] is not None:
            check("hrr", expected["expected_hrr"], row.get("hrr"), ordinal)
        if expected["fault_executed"]:
            _compare_fault(expected, raw.get(ordinal, {}), ordinal, differences)
    for ordinal in sorted((set(actual) | set(raw)) - expected_ordinals):
        if ordinal not in {r["ordinal"] for r in prediction["attempts"]}:
            differences.append(dict(ordinal=ordinal, field="extra_attempt"))
    return dict(
        matches=not differences,
        mismatches=differences,
        observed_attempts=observed.get("attempts", []),
    )


def evaluate(
    output: Path | str,
    bound: int = 2,
    *,
    smoke: bool = False,
    all_cases: bool = False,
    after_connections: int = 1,
) -> _Record:
    selected = select_rows(
        bound, smoke=smoke, all_cases=all_cases, after_connections=after_connections
    )
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    operations = {
        case_id: Operation.create()
        for case_id in dict.fromkeys(item["case"]["case_id"] for item in selected)
    }
    manifest = dict(
        schema="campaign/v2",
        bound=bound,
        after_connections=after_connections,
        scope="smoke" if smoke else "all",
        counts=enumeration_counts(bound, after_connections),
        rows=selected,
        observer_comparison="not_performed_v2",
        request_bindings={
            key: dict(
                operation_id=op.operation_id,
                payload_sha256=op.payload_sha256,
                payload_length=len(op.payload),
            )
            for key, op in operations.items()
        },
    )
    manifest_hash = canonical_hash(manifest)
    write_json(output / "manifest.json", manifest)
    rows: list[_Record] = []
    try:
        for index, item in enumerate(selected):
            case = item["case"]
            arm = item["arm"]
            policy = item["policy_name"]
            target = output / f"{index:04d}-{case['case_id']}-{policy}-{arm}"
            row: _Record = dict(
                case_id=case["case_id"],
                arm=arm,
                policy_name=policy,
                prediction=item["prediction"],
                seeded_control=arm == "seeded-unguarded-v2",
            )
            started = time.monotonic()
            try:
                result = run_operation_v2(
                    case, target, arm=arm, policy_name=policy, operation=operations[case["case_id"]]
                )
                observed = result["verdict"]
                row.update(
                    execution="completed",
                    observed=observed,
                    execution_comparison=compare_execution(
                        item["prediction"], observed, result["envelope"]
                    ),
                    evidence_path=(target / "evidence-v2.json").relative_to(output).as_posix(),
                )
            except Exception as exc:
                row.update(execution="failed-to-execute", error=repr(exc))
            row["elapsed_seconds"] = time.monotonic() - started
            rows.append(row)
            write_json(
                output / "progress.json",
                dict(
                    rows_completed=len(rows),
                    rows_total=len(selected),
                    last_case=case["case_id"],
                    arm=arm,
                    policy_name=policy,
                ),
            )
        if (
            canonical_hash(json.loads((output / "manifest.json").read_text(encoding="utf-8")))
            != manifest_hash
        ):
            raise RuntimeError("frozen manifest changed during execution")
        summary = dict(
            schema="campaign-summary/v2",
            status="completed",
            manifest_sha256=manifest_hash,
            rows=len(rows),
            selected_cases=len(operations),
            scope=manifest["scope"],
            observer_comparison="not_performed_v2",
            execution_failures=sum(r["execution"] != "completed" for r in rows),
            model_mismatches=sum(
                r.get("execution_comparison", {}).get("matches") is False for r in rows
            ),
            inconclusive_rows=sum(
                r.get("observed", {}).get("safety") == "INCONCLUSIVE"
                or r.get("observed", {}).get("completion") == "uncertain"
                or r.get("observed", {}).get("delivery") == "unknown"
                for r in rows
            ),
        )
        write_json(output / "summary.json", summary)
        return dict(summary=summary, reports=render_report(rows, output), output=str(output))
    finally:
        write_json(output / "results.json", rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--smoke", action="store_true")
    scope.add_argument("--all", dest="all_cases", action="store_true")
    parser.add_argument("--bound", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--after-connections", type=int, default=1)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    result = evaluate(
        args.output or Path("artifacts/campaign-v2") / uuid.uuid4().hex,
        args.bound,
        smoke=args.smoke,
        all_cases=args.all_cases,
        after_connections=args.after_connections,
    )
    print(json.dumps(result, indent=2))
    return int(
        any(
            result["summary"][k]
            for k in ("execution_failures", "model_mismatches", "inconclusive_rows")
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
