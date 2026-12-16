"""Strict stdlib-only gates for tests and completed campaign summaries."""

import argparse
import json
import sys
import unittest
from pathlib import Path
from typing import Any, TextIO, cast

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run_suite(suite: unittest.TestSuite, *, stream: TextIO | None = None) -> int:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    return int(not result.wasSuccessful() or bool(result.skipped) or result.testsRun == 0)


def campaign_ok(summary: object) -> bool:
    if type(summary) is not dict:
        return False
    # JSON object values are dynamic; existing exact-type predicates validate each field.
    summary = cast(dict[str, Any], summary)
    keys: tuple[str, ...]
    schema = summary.get("schema")
    if schema == "campaign-summary/v3":
        keys = (
            "execution_failures",
            "model_mismatches",
            "inconclusive_rows",
            "scenario_validation_failures",
        )
        if (
            summary.get("observer_comparison") != "not_performed_v3"
            or "observer_disagreements" in summary
            or summary.get("stacks") != ["curl", "go", "java"]
            or type(summary.get("configurations")) is not int
            or summary["configurations"] != 11
            or type(summary.get("rows")) is not int
            or summary["rows"] != 66
        ):
            return False
    elif schema == "campaign-summary/v2":
        keys = ("execution_failures", "model_mismatches", "inconclusive_rows")
        if (
            summary.get("observer_comparison") != "not_performed_v2"
            or "observer_disagreements" in summary
        ):
            return False
    elif schema in (None, "campaign-summary/v1"):
        keys = ("execution_failures", "model_mismatches", "observer_disagreements")
    else:
        return False
    return (
        summary.get("status") == "completed"
        and type(summary.get("rows")) is int
        and summary["rows"] > 0
        and all(type(summary.get(key)) is int and summary[key] == 0 for key in keys)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--campaign", type=Path)
    mode.add_argument(
        "--legacy", action="store_true", help="Run the legacy test scope with the same strict gate"
    )
    mode.add_argument(
        "--analysis",
        action="store_true",
        help="Run posthoc analysis tests with the same strict gate",
    )
    args = parser.parse_args()
    if args.campaign:
        summary = json.loads(args.campaign.read_text(encoding="utf-8"))
        accepted = campaign_ok(summary)
        print(json.dumps({"accepted": accepted, "summary": summary}, indent=2))
        return int(not accepted)
    if args.legacy:
        suite = unittest.defaultTestLoader.discover(str(ROOT / "archive/topic-selection"))
    elif args.analysis:
        suite = unittest.defaultTestLoader.discover(str(ROOT / "analysis/phase4"))
    else:
        suite = unittest.defaultTestLoader.discover(
            str(ROOT / "pqc_model"), top_level_dir=str(ROOT)
        )
    return run_suite(suite)


if __name__ == "__main__":
    raise SystemExit(main())
