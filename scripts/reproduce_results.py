"""Reproduce docs/RESULTS.md from pinned committed aggregate results, offline."""

import argparse
import collections
import hashlib
import itertools
import json
import os
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, TypedDict, cast

ROOT = Path(__file__).resolve().parents[1]


class FilePin(TypedDict):
    path: str
    sha256: str


class StudyPin(FilePin):
    key: str
    label: str
    link: str
    repeats: int
    rows: int
    cases: int
    configurations: int


class StudyCounts(TypedDict):
    verdicts: collections.Counter[str]
    invalid: int
    mismatches: int
    valid_mismatches: int


def load(root: Path, pin: FilePin) -> list[dict[str, Any]]:
    path = (root / pin["path"]).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("result input must stay inside repository")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("SHA256 mismatch: " + pin["path"])
    # Hash-bound JSON remains validated by the existing population checks.
    return cast(list[dict[str, Any]], json.loads(raw))


def identity(row: Mapping[str, Any], pin: StudyPin) -> tuple[str, str, int]:
    repeat = 0 if pin["key"] == "phase3" else row["repeat"]
    if type(repeat) is not int or not 0 <= repeat < pin["repeats"]:
        raise ValueError("invalid repeat identity")
    return row["case_id"], row["configuration"], repeat


def validate_population(rows: Sequence[Mapping[str, Any]], pin: StudyPin) -> None:
    cases = {row["case_id"] for row in rows}
    configs = {row["configuration"] for row in rows}
    identities = [identity(row, pin) for row in rows]
    expected = set(itertools.product(cases, configs, range(pin["repeats"])))
    if (
        len(rows) != pin["rows"]
        or len(cases) != pin["cases"]
        or len(configs) != pin["configurations"]
        or len(set(identities)) != len(rows)
        or set(identities) != expected
    ):
        raise ValueError("population identities are incomplete or duplicated")


def analyze(rows: Sequence[Mapping[str, Any]], pin: StudyPin) -> StudyCounts:
    validate_population(rows, pin)
    verdicts: collections.Counter[str] = collections.Counter()
    invalid = mismatches = valid_mismatches = 0
    mismatch_key = "mismatches" if pin["key"] == "phase3" else "model_mismatches"
    for row in rows:
        safety = row["observed"]["safety"]
        valid = row["scenario_validation"]["valid"]
        if safety not in ("PASS", "VIOLATION", "INCONCLUSIVE") or type(valid) is not bool:
            raise ValueError("invalid observed safety or scenario validation")
        if safety == "VIOLATION" and not row["configuration"].endswith("-narrow"):
            raise ValueError("violation outside seeded narrowing configurations")
        verdicts[safety] += 1
        invalid += not valid
        mismatches += bool(row[mismatch_key])
        valid_mismatches += bool(row[mismatch_key]) and valid
    return dict(
        verdicts=verdicts, invalid=invalid, mismatches=mismatches, valid_mismatches=valid_mismatches
    )


def render(root: Path) -> str:
    pins = cast(
        list[StudyPin], json.loads((root / "docs/results-inputs.json").read_text(encoding="utf-8"))
    )
    golden = json.loads((root / "tests/golden/invariants.json").read_text(encoding="utf-8"))
    if [pin["key"] for pin in pins] != ["phase3", "phase4", "linux"]:
        raise ValueError("expected three ordered study bindings")
    table = [
        "| Study | Population | PASS | VIOLATION | INCONCLUSIVE | Invalid scenarios | Prediction mismatches |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    counts: dict[str, StudyCounts] = {}
    for pin in pins:
        if pin["key"] in golden and pin["sha256"] != golden[pin["key"]]["results_sha256"]:
            raise ValueError("input pin differs from original golden SHA256")
        values = analyze(load(root, pin), pin)
        counts[pin["key"]] = values
        v = values["verdicts"]
        unit = "repeat" if pin["repeats"] == 1 else "repeats"
        population = f"{pin['cases']} cases × {pin['configurations']} configurations × {pin['repeats']} {unit}: {pin['rows']:,} rows"
        table.append(
            f"| [{pin['label']}]({pin['link']}) | {population} | "
            f"{v['PASS']:,} | {v['VIOLATION']:,} | {v['INCONCLUSIVE']:,} | "
            f"{values['invalid']:,} | {values['mismatches']:,} |"
        )
    reference = counts["phase4"]
    template = (root / "docs/RESULTS.template.md").read_text(encoding="utf-8")
    return template.format(
        measurements="\n".join(table),
        reference_violations=reference["verdicts"]["VIOLATION"],
        reference_mismatches=reference["mismatches"],
        valid_reference_mismatches=reference["valid_mismatches"],
    )


def emit(text: str, output: Path, *, write: bool) -> bool:
    raw = text.encode("utf-8")
    if not write:
        return output.is_file() and output.read_bytes() == raw
    # This is an operator-owned documentation target, never an evidence path.
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(raw)
        if output.exists():
            os.chmod(temporary, output.stat().st_mode & 0o777)
        temporary.replace(output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    accepted = emit(render(ROOT), ROOT / "docs/RESULTS.md", write=args.write)
    print(json.dumps(dict(matches=accepted, written=args.write)))
    return int(not accepted)


if __name__ == "__main__":
    raise SystemExit(main())
