"""Freeze comparator results, ordering and exception behavior on synthetic inputs."""

import copy
import json
import unittest
from pathlib import Path

from . import evaluate_v2

BASELINE = (
    Path(__file__).resolve().parents[1]
    / "docs/working-model-2026-12-14/evaluator/comparison-baseline.json"
)


def comparison_cases():
    prediction = {field: 0 for field in evaluate_v2.GLOBAL_FIELDS}
    expected = {field: False for field in evaluate_v2.ATTEMPT_FIELDS}
    expected.update(
        # Scenario tokens describe synthetic faults, not credentials.
        ordinal=1,
        # Scenario tokens describe synthetic faults, not credentials.
        token="HR",  # noqa: S106
        execution="fault_applied",
        fault_executed=True,
        expected_hrr=False,  # noqa: S106
    )
    prediction["attempts"] = [expected, dict(ordinal=2, execution="unexecuted")]
    observed = copy.deepcopy(prediction)
    observed["attempts"] = [{**expected, "hrr": False}]
    fault = dict(
        trigger_seen=True,
        action_applied=True,
        # Scenario tokens describe synthetic faults, not credentials.
        token="R",  # noqa: S106
        attempt_id="a",
        connection_id="c",
        trigger_index=1,
        held_bytes=40,
        error=None,
        forwarded_trigger_bytes=0,
        direction="client_to_server",
    )
    raw = dict(
        ordinal=1,
        attempt_id="a",
        fault=fault,
        server=dict(events=[dict(kind="tcp_accept", attempt_id="a", connection_id="c")]),
    )
    envelope = dict(bundle=dict(attempts=[raw]))
    cases = {"valid": (prediction, observed, envelope)}
    for field in fault:
        for value in (None, False, True, 0, 1, "", "wrong"):
            p, o, e = copy.deepcopy((prediction, observed, envelope))
            e["bundle"]["attempts"][0]["fault"][field] = value
            cases[f"fault:{field}:{value!r}"] = p, o, e
    for name in (
        "mixed",
        "raw_only",
        "bad_fault",
        "bad_events",
        "bad_event",
        "bad_row",
        "missing_prediction",
        "no_fault",
        "missing_observed",
    ):
        p, o, e = copy.deepcopy((prediction, observed, envelope))
        if name == "mixed":
            o["safety"] = True
            # Scenario tokens describe synthetic faults, not credentials.
            o["attempts"][0]["token"] = "CD"  # noqa: S105
            o["attempts"] += [
                dict(ordinal=True),
                dict(ordinal=1),
                dict(ordinal=2),
                dict(ordinal=9),
                dict(ordinal=3),
            ]
            e["bundle"]["attempts"] += [dict(ordinal=False), dict(ordinal=1), dict(ordinal=8)]
        elif name == "raw_only":
            o["attempts"] = []
            e["bundle"]["attempts"].append(dict(ordinal=2))
        elif name == "bad_fault":
            e["bundle"]["attempts"][0]["fault"] = []
        elif name == "bad_events":
            e["bundle"]["attempts"][0]["server"]["events"] = None
        elif name == "bad_event":
            e["bundle"]["attempts"][0]["server"]["events"] = [None]
        elif name == "bad_row":
            o["attempts"] = [None]
        elif name == "missing_prediction":
            del p["safety"]
        elif name == "no_fault":
            p["attempts"][0]["fault_executed"] = False
            e["bundle"]["attempts"][0]["server"] = None
        elif name == "missing_observed":
            o["attempts"] = []
        cases[name] = p, o, e
    return cases


def outcomes(compare):
    results = {}
    for name, arguments in comparison_cases().items():
        before = copy.deepcopy(arguments)
        try:
            results[name] = dict(result=compare(*arguments))
        except (AttributeError, TypeError, KeyError, IndexError) as error:
            results[name] = dict(exception=type(error).__name__, message=str(error))
        if arguments != before:
            raise AssertionError("comparator mutated input: " + name)
    return results


class EvaluatorCharacterizationTests(unittest.TestCase):
    def test_complete_results_and_exceptions(self):
        expected = json.loads(BASELINE.read_text(encoding="utf-8"))
        actual = outcomes(evaluate_v2.compare_execution)
        self.assertEqual(actual, expected)
