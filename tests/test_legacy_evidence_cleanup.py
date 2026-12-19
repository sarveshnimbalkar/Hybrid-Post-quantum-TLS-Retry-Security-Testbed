"""Pin legacy classifier outputs, reason order and malformed-input exceptions."""

import copy
import json
import unittest
from pathlib import Path

from pqc_model import evidence_v1, report_v1

VALUES = (None, False, True, -1, 0, 1, 2**80, float("nan"), float("inf"), "", "é\r\n", [], {})


def frozen(module, filename):
    namespace = dict(vars(module))
    # Execute only a fixed, committed baseline; never runtime/user-provided code.
    exec(compile(Path(__file__).with_name(filename).read_text(), filename, "exec"), namespace)  # noqa: S102
    return namespace


def paths(value, prefix=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield (*prefix, key)
            yield from paths(child, (*prefix, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield (*prefix, index)
            yield from paths(child, (*prefix, index))


def variants(bundle):
    yield bundle
    for path in paths(bundle):
        for value in VALUES:
            changed = copy.deepcopy(bundle)
            parent = changed
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = value
            yield changed


def outcome(function, *args):
    try:
        return ("return", function(*args))
    except Exception as error:
        return ("error", type(error).__name__, str(error))


class LegacyEvidenceTests(unittest.TestCase):
    def test_frozen_bundle_decisions_and_exceptions(self):
        first = frozen(evidence_v1, "legacy_evidence_v1_before.txt")
        second = frozen(report_v1, "legacy_report_v1_before.txt")
        cases = json.loads(
            (Path(evidence_v1.__file__).parent / "testdata/v1/evidence.json").read_text()
        )["cases"]
        functions = [
            (first["assess"], evidence_v1.assess),
            (second["per_connection_assess"], report_v1.per_connection_assess),
        ]
        count = 0
        for case in cases:
            for bundle in variants(case["bundle"]):
                for original, current in functions:
                    self.assertEqual(outcome(original, bundle), outcome(current, bundle))
                    count += 1
                if isinstance(bundle.get("attempts"), list):
                    for attempt in bundle["attempts"]:
                        for name in ("_controller_reasons", "_assess_attempt"):
                            self.assertEqual(
                                outcome(first[name], bundle, attempt),
                                outcome(getattr(evidence_v1, name), bundle, attempt),
                            )
                            count += 1
                        self.assertEqual(
                            outcome(second["_assess_attempt"], bundle, attempt),
                            outcome(report_v1._assess_attempt, bundle, attempt),
                        )
                        count += 1
        self.assertGreater(count, 1000)
