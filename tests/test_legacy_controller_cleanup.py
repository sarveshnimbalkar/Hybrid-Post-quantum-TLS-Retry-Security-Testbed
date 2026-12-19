"""Differential characterization of frozen controller decision ordering."""

import copy
import json
import unittest
from pathlib import Path

from pqc_model import evidence_v1 as live


class LegacyControllerTests(unittest.TestCase):
    def test_frozen_outputs_and_exceptions(self):
        namespace = dict(vars(live))
        # Execute only the fixed, committed oracle; no runtime/user-provided code.
        exec(  # noqa: S102
            compile(
                Path(__file__).with_name("legacy_controller_before.txt").read_text(),
                "frozen-controller",
                "exec",
            ),
            namespace,
        )
        old = namespace["_controller_reasons"]
        cases = json.loads((Path(live.__file__).parent / "testdata/v1/evidence.json").read_text())[
            "cases"
        ]

        def outcome(function, bundle, attempt):
            try:
                return ("return", function(bundle, attempt))
            except Exception as error:
                return ("error", type(error).__name__, str(error))

        count = 0
        for case in cases:
            for value in (None, False, -1, 0, 1, "", "unexpected"):
                bundle = copy.deepcopy(case["bundle"])
                variants = [bundle]
                for event in bundle["controller_events"]:
                    mutated = copy.deepcopy(bundle)
                    mutated["controller_events"][bundle["controller_events"].index(event)][
                        "monotonic_ns"
                    ] = value
                    variants.append(mutated)
                for variant in variants:
                    for attempt in variant["attempts"]:
                        self.assertEqual(
                            outcome(old, variant, attempt),
                            outcome(live._controller_reasons, variant, attempt),
                        )
                        count += 1
        self.assertGreater(count, 100)
