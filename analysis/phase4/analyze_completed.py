"""POSTHOC: offline analysis of an explicitly completed repeat-campaign output.

No acquisition imports, extraction reruns, network calls or automatic discovery.
"""

import argparse
import hashlib
import json
import math
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from statistics import mean, median
from typing import Any, cast

from eligible_unlinked import classify

LABELS = {"PASS", "VIOLATION", "INCONCLUSIVE"}
_Record = dict[str, Any]


def _obj(value: object) -> _Record:
    return value if isinstance(value, dict) else {}


def _counts(values: Iterable[object]) -> dict[str, int]:
    return dict(sorted(Counter(json.dumps(v, sort_keys=True) for v in values).items()))


def _label(value: object) -> bool:
    return type(value) is str and value in LABELS


def _elapsed(value: object) -> bool:
    # JSON integers can exceed float range; treat these like other invalid times.
    if type(value) not in (int, float) or cast(int | float, value) < 0:
        return False
    try:
        return math.isfinite(cast(int | float, value))
    except OverflowError:
        return False


def _subset(rows: Sequence[_Record]) -> _Record:
    originals = [r["original"] for r in rows]
    observed = [r.get("observed") if isinstance(r.get("observed"), dict) else {} for r in originals]
    pairs = [
        (o.get("safety"), r["posthoc"].get("safety"))
        for o, r in zip(observed, rows, strict=False)
        if _label(o.get("safety"))
        and isinstance(r.get("posthoc"), dict)
        and _label(r["posthoc"].get("safety"))
    ]
    elapsed = [r.get("client_elapsed_seconds") for r in originals]
    times = sorted(t for t in elapsed if _elapsed(t))
    fields: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    for r in originals:
        mismatches = r.get("model_mismatches")
        if isinstance(mismatches, dict):
            for key, value in mismatches.items():
                fields[key] += 1
                categories[json.dumps(dict(field=key, reported=value), sort_keys=True)] += 1
    return dict(
        attempted=len(rows),
        observed_rows=sum(bool(o) for o in observed),
        execution_errors=sum("error" in r for r in originals),
        unknown_executions=sum(r.get("execution_status") == "unknown" for r in originals),
        original_postprocessing_errors=sum("postprocessing_error" in r for r in originals),
        posthoc_scored=sum(isinstance(r.get("posthoc"), dict) for r in rows),
        posthoc_unscored=sum(not isinstance(r.get("posthoc"), dict) for r in rows),
        observed_distributions={
            field: _counts(o.get(field) for o in observed)
            for field in (
                "safety",
                "completion",
                "delivery",
                "tcp_accepts",
                "accepted_copies",
                "duplicate_delivery",
            )
        },
        original_unlinked_distribution=_counts(
            _obj(_obj(r.get("ablations")).get("without_linkage")).get("safety") for r in originals
        ),
        posthoc_distribution=_counts(
            r["posthoc"].get("safety") if isinstance(r.get("posthoc"), dict) else None for r in rows
        ),
        scenario_validation_distribution=_counts(
            _obj(r.get("scenario_validation")).get("valid") for r in originals
        ),
        comparison=dict(
            rows=len(pairs),
            agreements=sum(a == b for a, b in pairs),
            false_safe=sum(a == "VIOLATION" and b == "PASS" for a, b in pairs),
            false_violation=sum(a == "PASS" and b == "VIOLATION" for a, b in pairs),
            inconclusive=sum(b == "INCONCLUSIVE" for a, b in pairs),
            excluded=len(rows) - len(pairs),
            reference="project operation assessor; not independent ground truth",
        ),
        model_mismatch_rows=sum(bool(r.get("model_mismatches")) for r in originals),
        model_mismatch_available=sum(
            isinstance(r.get("model_mismatches"), dict) for r in originals
        ),
        model_mismatch_fields=dict(fields),
        model_mismatch_categories=dict(categories),
        latency=dict(
            scope="Descriptive original invocation elapsed only; not network latency or independent trials",
            valid_samples=len(times),
            missing_or_invalid=len(rows) - len(times),
            min_seconds=min(times) if times else None,
            median_seconds=median(times) if times else None,
            mean_seconds=mean(times) if times else None,
            max_seconds=max(times) if times else None,
            p95_nearest_rank_seconds=times[math.ceil(0.95 * len(times)) - 1] if times else None,
        ),
    )


def summarize(rows: Sequence[_Record]) -> _Record:
    for row in rows:
        for field in ("case_id", "configuration"):
            value = row["original"].get(field)
            if value is not None and type(value) is not str:
                raise ValueError(field + " must be a string or null")
    valid = [r for r in rows if _obj(r["original"].get("scenario_validation")).get("valid") is True]
    series = []
    keys = dict.fromkeys(
        (r["original"].get("case_id"), r["original"].get("configuration")) for r in rows
    )
    for case, config in keys:
        selected = [
            r
            for r in rows
            if (r["original"].get("case_id"), r["original"].get("configuration")) == (case, config)
        ]
        series.append(
            dict(
                case_id=case,
                configuration=config,
                all_attempts=_subset(selected),
                scenario_valid=_subset(
                    [
                        r
                        for r in selected
                        if _obj(r["original"].get("scenario_validation")).get("valid") is True
                    ]
                ),
            )
        )
    return dict(
        all_attempts=_subset(rows),
        scenario_valid=_subset(valid),
        series=series,
        subset_scope="Scenario-valid subset uses original scenario_validation.valid is True; errors remain in all-attempt denominator.",
    )


def analyze(results_path: Path | str) -> _Record:
    path = Path(results_path).resolve()
    raw = path.read_bytes()
    originals = json.loads(raw)
    if not isinstance(originals, list) or not all(isinstance(r, dict) for r in originals):
        raise ValueError("results.json must contain a list of row objects")
    rows: list[_Record] = []
    for original in originals:
        row: _Record = dict(
            original=original, posthoc=None, analysis_error=None, evidence_sha256=None
        )
        try:
            relative = original.get("evidence_path")
            if not isinstance(relative, str):
                raise ValueError("missing evidence_path")
            evidence_path = (path.parent / relative).resolve()
            if not evidence_path.is_relative_to(path.parent):
                raise ValueError("evidence outside campaign root")
            evidence_raw = evidence_path.read_bytes()
            row["evidence_sha256"] = hashlib.sha256(evidence_raw).hexdigest()
            parsed = original.get("extraction")
            if not isinstance(parsed, list):
                raise ValueError("missing existing extraction; no parser rerun")
            row["posthoc"] = classify(json.loads(evidence_raw), parsed)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            row["analysis_error"] = repr(exc)
        rows.append(row)
    return dict(
        schema="eligible-unlinked-posthoc-completed/v1",
        label="POSTHOC 2026-12-06; not preregistered; completed input asserted by operator",
        input_results_path=str(path),
        input_results_sha256=hashlib.sha256(raw).hexdigest(),
        source_sha256={
            name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("analyze_completed.py", "eligible_unlinked.py")
        },
        rows=rows,
        summary=summarize(rows),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--completed-campaign",
        action="store_true",
        required=True,
        help="Operator asserts acquisition has ended; never use on active data",
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output directory already exists; refusing overwrite")
    report = analyze(args.results)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in [
        ("results.json", report),
        (
            "summary.json",
            dict(
                label=report["label"],
                input_results_sha256=report["input_results_sha256"],
                source_sha256=report["source_sha256"],
                **report["summary"],
            ),
        ),
    ]:
        with (args.output / name).open("x") as handle:
            json.dump(data, handle, indent=2, allow_nan=False)
            handle.write("\n")
    print(json.dumps(report["summary"]["all_attempts"]["comparison"]))


if __name__ == "__main__":
    main()
