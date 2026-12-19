"""Differential characterization of frozen controller decision ordering."""

import copy
import json
import sys
import unittest
from pathlib import Path

from pqc_model import evidence_v1 as live
from pqc_model.test_contract_v1 import golden_case
from tests.test_legacy_evidence_cleanup import frozen, outcome, variants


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

    def test_recursion_error_contract_across_caller_depths(self):
        original = frozen(live, "legacy_evidence_v1_before.txt")["_controller_reasons"]
        bundle = golden_case()["bundle"]
        bundle["attempts"][0]["ordinal"] = 2
        previous_limit = sys.getrecursionlimit()

        def nested(function, depth):
            if depth:
                return nested(function, depth - 1)
            return outcome(function, bundle, bundle["attempts"][0])

        try:
            for limit in (80, 120, 300, 1000):
                sys.setrecursionlimit(limit)
                for depth in (0, 5, 10):
                    self.assertEqual(
                        nested(original, depth), nested(live._controller_reasons, depth)
                    )
        finally:
            sys.setrecursionlimit(previous_limit)

    def test_backup_consent_matches_frozen_order_and_errors(self):
        original = frozen(live, "legacy_evidence_v1_before.txt")["_controller_reasons"]
        bundle = golden_case()["bundle"]
        attempt = bundle["attempts"][0]
        attempt["endpoint_id"] = "backup"
        bundle["operation"]["backup_ids"] = ["backup"]
        bundle["policy"]["mode"] = "recovery"
        events = bundle["controller_events"]
        aid = attempt["attempt_id"]
        nonce = "a" * 32
        consent = [
            dict(attempt_id=aid, connection_id=None, kind=kind, details=details)
            for kind, details in (
                (
                    "approval_requested",
                    dict(nonce=nonce, endpoint_id="backup", expires_monotonic_ns=1000),
                ),
                ("approval_decided", dict(nonce=nonce, decision="approved")),
                ("approval_consumed", dict(nonce=nonce)),
            )
        ]
        events[1:1] = consent
        for index, event in enumerate(events):
            event.update(seq=index, monotonic_ns=10 * (index + 1))

        def check(value):
            attempts = value.get("attempts")
            candidate = attempts[0] if isinstance(attempts, list) and attempts else attempt
            self.assertEqual(
                outcome(original, value, candidate),
                outcome(live._controller_reasons, value, candidate),
            )

        consent_reason = "backup transfer lacks ordered, unexpired, one-use bound consent"
        self.assertNotIn(consent_reason, original(bundle, attempt)[0])
        for changed in variants(bundle):
            check(changed)
        duplicated = copy.deepcopy(bundle)
        duplicated["controller_events"].append(
            dict(
                seq=len(events),
                monotonic_ns=100,
                attempt_id="other",
                connection_id=None,
                kind="approval_consumed",
                details=dict(nonce=nonce),
            )
        )
        check(duplicated)
        self.assertIn(consent_reason, original(duplicated, duplicated["attempts"][0])[0])
        missing = copy.deepcopy(bundle)
        del missing["controller_events"][2]
        check(missing)
