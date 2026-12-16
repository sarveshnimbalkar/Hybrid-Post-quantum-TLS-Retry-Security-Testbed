"""Offline descriptive comparison; reads only campaign results, summary, manifest."""

import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("safety", "completion", "delivery")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_campaign(folder):
    data, hashes = {}, {}
    for name in ("results", "summary", "manifest"):
        path = folder / (name + ".json")
        raw = path.read_bytes()
        data[name] = json.loads(raw)
        hashes[str(path.resolve())] = digest(raw)
    rows, manifest, summary = (data[k] for k in ("results", "manifest", "summary"))
    cells = {
        (c["case_id"], client["name"]) for c in manifest["cases"] for client in manifest["clients"]
    }
    expected = {(case, config, repeat) for case, config in cells for repeat in range(30)}

    def identity(row):
        if type(row["repeat"]) is not int:
            raise ValueError("repeat identity must be an integer")
        return row["case_id"], row["configuration"], row["repeat"]

    identities = [identity(row) for row in rows]
    tasks = [identity(row) for row in manifest["tasks"]]
    if (
        manifest["repeats"] != 30
        or len(cells) != 66
        or len(expected) != 1980
        or len(rows) != 1980
        or len(set(identities)) != 1980
        or set(identities) != expected
        or len(tasks) != 1980
        or set(tasks) != expected
        or summary.get("population_complete") is not True
        or summary.get("completed_rows") != 1980
        or any(r.get("execution_status") == "unknown" for r in rows)
    ):
        raise ValueError("campaign is incomplete or population identity is invalid")
    return data, hashes, cells


def counts(rows):
    measured = [r for r in rows if isinstance(r.get("observed"), dict)]
    valid = [r for r in measured if r.get("scenario_validation", {}).get("valid") is True]

    def verdicts(selected):
        return {
            field: dict(
                sorted(
                    collections.Counter(
                        (
                            r["observed"][field]
                            if isinstance(r["observed"][field], str)
                            else json.dumps(r["observed"][field], sort_keys=True)
                        )
                        if field in r["observed"]
                        else "<missing>"
                        for r in selected
                    ).items()
                )
            )
            for field in FIELDS
        }

    clusters = collections.Counter()
    for row in rows:
        mismatches = row.get("model_mismatches", {})
        if isinstance(mismatches, dict):
            for field, mismatch in mismatches.items():
                clusters[json.dumps({"field": field, "difference": mismatch}, sort_keys=True)] += 1
    return dict(
        attempts=len(rows),
        observed_rows=len(measured),
        scenario_valid_observed_rows=len(valid),
        all_attempt_verdict_counts=verdicts(measured),
        scenario_valid_verdict_counts=verdicts(valid),
        missing_observed_rows=len(rows) - len(measured),
        execution_error_rows=sum("error" in r for r in rows),
        postprocessing_error_rows=sum("postprocessing_error" in r for r in rows),
        invalid_scenario_rows=sum(
            r.get("scenario_validation", {}).get("valid") is False for r in rows
        ),
        missing_scenario_validation_rows=sum(
            "valid" not in r.get("scenario_validation", {}) for r in rows
        ),
        mismatch_rows=sum(bool(r.get("model_mismatches")) for r in rows),
        field_mismatch_clusters=dict(sorted(clusters.items())),
    )


def analyze(data):
    rows = data["results"]
    return dict(
        aggregate=counts(rows),
        configurations={
            config: counts([r for r in rows if r["configuration"] == config])
            for config in sorted({r["configuration"] for r in rows})
        },
        missing_or_error_rows=[
            {
                k: r[k]
                for k in (
                    "case_id",
                    "configuration",
                    "repeat",
                    "error",
                    "postprocessing_error",
                    "execution_status",
                )
                if k in r
            }
            for r in rows
            if not isinstance(r.get("observed"), dict)
            or "error" in r
            or "postprocessing_error" in r
        ],
    )


def validate_bindings(windows, linux, preregistered):
    if windows["manifest"]["original_predictions"] != linux["manifest"]["original_predictions"]:
        raise ValueError("frozen original predictions differ")
    if linux["manifest"] != preregistered:
        raise ValueError("Linux campaign manifest differs from preregistered manifest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows", type=Path, default=ROOT / "artifacts/phase4-n30")
    parser.add_argument(
        "--linux", type=Path, default=ROOT / "artifacts/linux-repeat-2026-12-17/campaign"
    )
    parser.add_argument(
        "--preregistered-manifest",
        type=Path,
        default=ROOT / "docs/linux-repeat-2026-12-17/manifest.json",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    windows, wh, wc = load_campaign(args.windows)
    linux, lh, lc = load_campaign(args.linux)
    preregistered_raw = args.preregistered_manifest.read_bytes()
    validate_bindings(windows, linux, json.loads(preregistered_raw))
    golden_path = ROOT / "tests/golden/invariants.json"
    golden_raw = golden_path.read_bytes()
    if (
        wh[str((args.windows / "results.json").resolve())]
        != json.loads(golden_raw)["phase4"]["results_sha256"]
    ):
        raise ValueError("Windows results do not match frozen golden SHA256")
    if wc != lc:
        raise ValueError("campaign cells differ")
    report = dict(
        schema="offline-platform-comparison/v1",
        interpretation="Descriptive, noncausal Windows-versus-Linux comparison. Hardware, VM, runtime and time are confounded. Repeat indices are not paired operations. Frozen original predictions are not modified; no model semantics are changed.",
        provenance=dict(
            inputs={
                **wh,
                **lh,
                str(golden_path): digest(golden_raw),
                str(args.preregistered_manifest.resolve()): digest(preregistered_raw),
            },
            script_sha256=digest(Path(__file__).read_bytes()),
        ),
        windows=analyze(windows),
        linux=analyze(linux),
    )
    args.output.mkdir(parents=True, exist_ok=False)
    csv_path = args.output / "cells.csv"
    with csv_path.open("x", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["case_id", "configuration", "windows", "linux"])
        writer.writeheader()
        for case, config in sorted(wc):
            writer.writerow(
                dict(
                    case_id=case,
                    configuration=config,
                    **{
                        name: json.dumps(
                            counts(
                                [
                                    r
                                    for r in data["results"]
                                    if (r["case_id"], r["configuration"]) == (case, config)
                                ]
                            ),
                            sort_keys=True,
                        )
                        for name, data in [("windows", windows), ("linux", linux)]
                    },
                )
            )
    report["provenance"]["cells_csv_sha256"] = digest(csv_path.read_bytes())
    report_path = args.output / "report.json"
    with report_path.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    with (args.output / "SHA256SUMS.json").open("x", encoding="utf-8") as handle:
        json.dump(
            {p.name: digest(p.read_bytes()) for p in (csv_path, report_path)}, handle, indent=2
        )


if __name__ == "__main__":
    main()
