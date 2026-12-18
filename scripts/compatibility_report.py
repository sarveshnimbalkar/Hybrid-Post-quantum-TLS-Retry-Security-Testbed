"""Offline descriptive reporting for the separate compatibility-policy study."""

import argparse
import collections
import hashlib
import json
import math
import random
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypedDict, cast

from pqc_model.evaluate_v3 import write_json
from pqc_model.statistics_v4 import wilson95
from scripts.compatibility_study import SEED, measurement_issues, outcome_findings

_Record = dict[str, Any]
_Identity = tuple[str, int, str]
_Pair = tuple[_Record | None, _Record | None]


class LatencyStats(TypedDict):
    n: int
    mean_seconds: float | None
    median_seconds: float | None
    bootstrap95_seconds: list[float] | None


def latency_stats(values: Sequence[float]) -> LatencyStats:
    if any(type(value) not in (int, float) or not math.isfinite(value) for value in values):
        raise ValueError("latency differences must be finite numbers")
    n = len(values)
    interval: list[float] | None = None
    if n > 1:
        generator = random.Random(SEED)  # noqa: S311 -- deterministic bootstrap
        bootstrap = sorted(sum(generator.choices(values, k=n)) / n for _ in range(10000))
        interval = [bootstrap[math.floor(p * 9999)] for p in (0.025, 0.975)]
    return dict(
        n=n,
        mean_seconds=statistics.mean(values) if n else None,
        median_seconds=statistics.median(values) if n else None,
        bootstrap95_seconds=interval,
    )


def java_report(row: Mapping[str, Any] | None) -> _Record:
    report = row.get("invocation", {}).get("java_report") if row else None
    return cast(_Record, report) if type(report) is dict else {}


def refused(row: Mapping[str, Any] | None) -> bool:
    return java_report(row).get("guard_blocked") is True


def completed(row: Mapping[str, Any] | None) -> bool:
    return (
        bool(row)
        and cast(Mapping[str, Any], row).get("verdict", {}).get("completion") == "completed"
    )


def row_identity(row: Mapping[str, Any]) -> _Identity:
    if type(row["repeat"]) is not int:
        raise ValueError("row repeat must be an integer")
    return row["cell_id"], row["repeat"], row["mode"]


def index_rows(
    manifest: Mapping[str, Any], rows: Sequence[_Record]
) -> tuple[dict[_Identity, _Record], int]:
    expected = {row_identity(task) for task in manifest["tasks"]}
    identities = [row_identity(row) for row in rows]
    if (
        len(expected) != len(manifest["tasks"])
        or len(set(identities)) != len(rows)
        or not set(identities) <= expected
    ):
        raise ValueError("unexpected or duplicate population identity")
    return dict(zip(identities, rows, strict=True)), len(expected) - len(rows)


def mode_counts(rows: Sequence[_Record | None]) -> _Record:
    def categories(field: str) -> dict[str, int]:
        return dict(
            sorted(
                collections.Counter(
                    str(
                        row.get("verdict", {}).get(
                            field,
                            "<not_assessed_guard_control>"
                            if "guard_control" in row
                            else "<missing>",
                        )
                    )
                    if row
                    else "<missing>"
                    for row in rows
                ).items()
            )
        )

    groups = collections.Counter(
        str(connection.get("group_id", "<missing>"))
        for row in rows
        if row
        for connection in row.get("verdict", {}).get("connections", [])
    )
    return dict(
        declared=len(rows),
        missing=sum(row is None for row in rows),
        safety=categories("safety"),
        completion=categories("completion"),
        delivery=categories("delivery"),
        connection_group_counts=dict(sorted(groups.items())),
        explicit_guard_refusals=sum(refused(row) for row in rows),
    )


def pair_differences(pairs: Sequence[_Pair], cell: _Record) -> tuple[LatencyStats, LatencyStats]:
    primary: list[float] = []
    successful: list[float] = []
    for baseline, guarded in pairs:
        if (
            not baseline
            or not guarded
            or measurement_issues(baseline, cell)
            or measurement_issues(guarded, cell)
        ):
            continue
        times = [row["invocation"]["elapsed_seconds"] for row in (baseline, guarded)]
        if any(type(t) not in (int, float) or not math.isfinite(t) or t < 0 for t in times):
            raise ValueError("process durations must be finite nonnegative numbers")
        difference = times[1] - times[0]
        primary.append(difference)
        if completed(baseline) and completed(guarded):
            successful.append(difference)
    return latency_stats(primary), latency_stats(successful)


def refusal_summary(guarded: Sequence[_Record | None]) -> _Record:
    observed_guarded = [
        row for row in guarded if type(java_report(row).get("guard_blocked")) is bool
    ]
    refusals = sum(refused(row) for row in observed_guarded)
    zero_connection_refusals = sum(
        refused(row)
        and row.get("guard_control", {}).get("complete") is True
        and type(row.get("guard_control", {}).get("accepted_tcp_connections")) is int
        and row.get("guard_control", {}).get("accepted_tcp_connections") == 0
        for row in guarded
        if row
    )
    return dict(
        guard_refusals=refusals,
        refusal_observed_trials=len(observed_guarded),
        guard_refusal_wilson95=list(wilson95(refusals, len(observed_guarded)))
        if observed_guarded
        else None,
        guarded_zero_connection_refusals=zero_connection_refusals,
    )


def cell_summary(cell: _Record, repeats: int, indexed: Mapping[_Identity, _Record]) -> _Record:
    pairs = [
        (
            indexed.get((cell["cell_id"], repeat, "baseline")),
            indexed.get((cell["cell_id"], repeat, "guarded")),
        )
        for repeat in range(repeats)
    ]
    baseline = [pair[0] for pair in pairs]
    guarded = [pair[1] for pair in pairs]
    primary, successful = pair_differences(pairs, cell) if cell["authorized"] else (None, None)
    return dict(
        cell_id=cell["cell_id"],
        authorized=cell["authorized"],
        declared_pairs=repeats,
        unknown_pairs=sum(a is None or b is None for a, b in pairs),
        baseline=mode_counts(baseline),
        guarded=mode_counts(guarded),
        baseline_completed_guard_refused=sum(completed(a) and refused(b) for a, b in pairs),
        **refusal_summary(guarded),
        latency=primary,
        success_matched_latency=successful,
        timing_missing_or_invalid_pairs=repeats - primary["n"] if primary is not None else None,
    )


def summarize(manifest: Mapping[str, Any], rows: list[_Record]) -> _Record:
    indexed, missing = index_rows(manifest, rows)
    cells = {cell["cell_id"]: cell for cell in manifest["cells"]}
    issues = [
        dict(
            identity=list(row_identity(row)), reasons=measurement_issues(row, cells[row["cell_id"]])
        )
        for row in rows
    ]
    return dict(
        population_complete=missing == 0,
        declared_rows=len(manifest["tasks"]),
        recorded_rows=len(rows),
        missing_rows=missing,
        measurement_issues=[issue for issue in issues if issue["reasons"]],
        outcome_deviations=outcome_findings(rows, cells),
        cells=[cell_summary(cell, manifest["repeats"], indexed) for cell in manifest["cells"]],
        interpretation="Descriptive paired guard-entrypoint measurements; startup/class-loading included; shared-host trials not assumed independent",
    )


def load_inputs(root: Path) -> tuple[_Record, list[_Record], dict[str, str]]:
    manifest_raw = (root / "manifest.json").read_bytes()
    results_raw = (root / "acquisition/results.json").read_bytes()
    integrity = json.loads((root / "acquisition/integrity.json").read_bytes())
    if (
        integrity["source_unchanged"] is not True
        or hashlib.sha256(manifest_raw).hexdigest() != integrity["manifest_sha256"]
        or hashlib.sha256(results_raw).hexdigest() != integrity["results_sha256"]
    ):
        raise ValueError("integrity or aggregate SHA256 mismatch")
    return (
        json.loads(manifest_raw),
        json.loads(results_raw),
        dict(
            manifest_sha256=integrity["manifest_sha256"], results_sha256=integrity["results_sha256"]
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest, rows, hashes = load_inputs(args.study)
    summary = summarize(manifest, rows)
    summary["inputs"] = hashes
    args.output.mkdir(parents=True, exist_ok=False)
    write_json(args.output / "summary.json", summary)
    print(
        json.dumps(
            {key: summary[key] for key in ("population_complete", "recorded_rows", "missing_rows")}
        )
    )
    return int(
        not summary["population_complete"]
        or bool(summary["measurement_issues"])
        or bool(summary["outcome_deviations"])
    )


if __name__ == "__main__":
    raise SystemExit(main())
