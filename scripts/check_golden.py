"""Offline reassessment gate. Never writes into acquisition directories.

Recording creates a new file exclusively. Verification fails on any changed
output or input digest; source fingerprints are deliberately not verdicts.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "analysis/phase4"))


def digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def contained(root: Path, relative: Any) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("missing relative evidence path")
    target = (root / relative).resolve()
    if Path(relative).is_absolute() or not target.is_relative_to(root.resolve()):
        raise ValueError("evidence path escapes campaign root")
    return target


def equal(actual: Any, expected: Any, label: str) -> None:
    # Compare serialized values: bool and int must not compare equal here.
    if digest(actual) != digest(expected):
        raise ValueError("reassessment differs: " + label)


def artifacts(run_root: Path) -> int:
    manifest = read_json(run_root / "artifacts.json")
    if type(manifest) is not dict or not {"evidence.json", "case.json"} <= set(manifest):
        raise ValueError("missing artifact hash map")
    for relative, expected in manifest.items():
        actual = hashlib.sha256(contained(run_root, relative).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError("artifact hash differs: " + relative)
    return len(manifest)


def reassess(root: Path, count: int, *, phase4: bool = False) -> dict[str, Any]:
    from pqc_model.evidence_v3 import assess
    from pqc_model.execution_v3 import validate_execution

    root = root.resolve()
    rows = read_json(root / "results.json")
    if type(rows) is not list or len(rows) != count:
        raise ValueError(f"expected {count} completed campaign rows")
    outputs: list[dict[str, Any]]
    inputs: list[str]
    identities: set[tuple[Any, Any, Any]]
    outputs, inputs, identities = [], [], set()
    artifact_count = 0
    if phase4:
        from pqc_model.repeat_v4 import _postprocess, _validate_saved_evidence

        manifest = read_json(root / "manifest.json")
    for index, row in enumerate(rows):
        identity = (row["case_id"], row["configuration"], row.get("repeat"))
        if identity in identities:
            raise ValueError("duplicate campaign row identity")
        identities.add(identity)
        evidence = contained(root, row["evidence_path"])
        envelope = read_json(evidence)
        case = read_json(evidence.parent / "case.json")["case"]
        artifact_count += artifacts(evidence.parent)
        observed = assess(envelope)
        scenario = validate_execution(envelope, case)
        equal(observed, row["observed"], f"row {index} verdict")
        equal(scenario, row["scenario_validation"], f"row {index} scenario")
        output = dict(identity=identity, observed=observed, scenario_validation=scenario)
        if phase4:
            _validate_saved_evidence(row, root, manifest)
            rebuilt = _postprocess(row, manifest, root)
            if "postprocessing_error" in rebuilt:
                raise ValueError(rebuilt["postprocessing_error"])
            for field in ("extraction", "ablations", "model_mismatches"):
                equal(rebuilt[field], row[field], f"row {index} {field}")
                output[field] = rebuilt[field]
        outputs.append(output)
        inputs.append(hashlib.sha256(evidence.read_bytes()).hexdigest())
        if (index + 1) % 500 == 0 or index + 1 == count:
            print(f"Reassessed {index + 1}/{count} rows", file=sys.stderr, flush=True)
    return dict(
        rows=len(rows),
        artifact_hashes_checked=artifact_count,
        evidence_sha256=digest(inputs),
        results_sha256=hashlib.sha256((root / "results.json").read_bytes()).hexdigest(),
        outputs_sha256=digest(outputs),
    )


def collect(phase3: Path, phase4: Path) -> dict[str, Any]:
    from analyze_completed import analyze  # type: ignore[import-not-found]

    report: dict[str, Any] = dict(
        schema="offline-golden-invariants/v1",
        phase3=reassess(phase3, 66),
        phase4=reassess(phase4, 1980, phase4=True),
    )
    posthoc = analyze(phase4 / "results.json")
    if any(row["analysis_error"] is not None for row in posthoc["rows"]):
        raise ValueError("posthoc analysis errors prevent golden recording")
    report["posthoc"] = dict(
        decisions_sha256=digest([row["posthoc"] for row in posthoc["rows"]]),
        summary_sha256=digest(posthoc["summary"]),
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase3", type=Path, default=ROOT / "docs/phase3-verification/campaign-final"
    )
    parser.add_argument("--phase4", type=Path, default=ROOT / "artifacts/phase4-n30")
    parser.add_argument("--golden", type=Path, default=ROOT / "tests/golden/invariants.json")
    parser.add_argument("--record", action="store_true", help="Create once; refuses overwrite")
    args = parser.parse_args()
    if args.record and any(
        args.golden.resolve().is_relative_to(root.resolve()) for root in (args.phase3, args.phase4)
    ):
        parser.error("golden output must be outside acquisition directories")
    if args.record and args.golden.exists():
        parser.error("golden already exists; refusing overwrite")
    report = collect(args.phase3, args.phase4)
    if args.record:
        args.golden.parent.mkdir(parents=True, exist_ok=True)
        with args.golden.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write("\n")
    else:
        equal(report, read_json(args.golden), "golden invariant hashes")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
