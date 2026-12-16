"""Execution coverage must stay independent of aggregate verdict agreement."""

import contextlib
import copy
import io
import unittest
from unittest.mock import patch

from . import evaluate_v1
from .evaluate_v1 import compare_execution
from .generator_v1 import enumerate_cases
from .model_v1 import predict
from .policy import make_policy
from .test_contract_v1 import golden_case


class ExecutionComparisonTests(unittest.TestCase):
    def test_cli_rejects_mismatches_and_observer_disagreements(self):
        # Exercise the CLI boundary without repeating expensive TLS campaigns.
        clean = dict(execution_failures=0, model_mismatches=0, observer_disagreements=0)
        for field in clean:
            with (
                self.subTest(field=field),
                patch("sys.argv", ["evaluate_v1"]),
                patch.object(
                    evaluate_v1, "evaluate", return_value={"summary": {**clean, field: 1}}
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(evaluate_v1.main(), 1)

    def test_cli_accepts_expected_seeded_violations(self):
        summary = dict(
            execution_failures=0,
            model_mismatches=0,
            observer_disagreements=0,
            verdicts={"VIOLATION": 1},
        )
        with (
            patch("sys.argv", ["evaluate_v1"]),
            patch.object(evaluate_v1, "evaluate", return_value={"summary": summary}),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(evaluate_v1.main(), 0)

    def test_compat_success_checks_actual_group_not_only_configuration(self):
        bundle = golden_case("compat_classical_complete")["bundle"]
        prediction = predict(
            {"case_id": "CS", "tokens": ["CS"]}, bundle["policy"], "seeded-unguarded-v1"
        )
        self.assertTrue(compare_execution(prediction, bundle)["matches"])
        attempt = bundle["attempts"][0]
        attempt["client"]["groups"] = ["X25519MLKEM768"]
        attempt["wire"]["observations"][0].update(group="X25519MLKEM768", group_id=4588)
        result = compare_execution(prediction, bundle)
        self.assertFalse(result["matches"])
        self.assertTrue(any(row.get("field") == "negotiated_group" for row in result["mismatches"]))

    def test_success_requires_correlated_client_wire_group_and_serverhello(self):
        bundle = golden_case()["bundle"]
        prediction = predict({"case_id": "HS", "tokens": ["HS"]}, bundle["policy"], "guarded-v1")
        self.assertEqual(
            compare_execution(prediction, bundle)["observed_attempts"],
            [{"ordinal": 1, "execution": "completed", "fault_executed": False}],
        )
        for field, value in (("group_id", 29), ("serverhello_seen", False)):
            with self.subTest(field=field):
                bundle = golden_case()["bundle"]
                bundle["attempts"][0]["wire"]["observations"][0][field] = value
                prediction = predict(
                    {"case_id": "HS", "tokens": ["HS"]}, bundle["policy"], "guarded-v1"
                )
                self.assertFalse(compare_execution(prediction, bundle)["matches"])

    def test_fault_coverage_requires_first_trigger_held_bytes_and_no_error(self):
        for token, direction in (("R", "client_to_server"), ("D", "server_to_client")):
            bundle = golden_case("closed_zero_receipt")["bundle"]
            attempt = bundle["attempts"][0]
            attempt["fault"] = {
                "attempt_id": attempt["attempt_id"],
                "connection_id": None,
                "token": token,
                "direction": direction,
                "trigger_index": 1,
                "trigger_seen": True,
                "action_applied": True,
                "held_bytes": 128,
                "forwarded_trigger_bytes": 0,
                "monotonic_ns": 1001,
                "error": None,
            }
            for event in bundle["controller_events"]:
                if event["kind"] == "attempt_finished":
                    event["details"]["execution"] = "fault_applied"
            prediction = predict(
                {"case_id": "H" + token, "tokens": ["H" + token]}, bundle["policy"], "guarded-v1"
            )
            # A pre-handshake fault does not need final negotiated-group evidence.
            self.assertTrue(compare_execution(prediction, bundle)["matches"])
            wrong_token = copy.deepcopy(bundle)
            # Scenario tokens describe synthetic faults, not credentials.
            wrong_token["attempts"][0]["fault"]["token"] = "D" if token == "R" else "R"  # noqa: S105
            self.assertTrue(
                any(
                    row.get("field") == "fault_token"
                    for row in compare_execution(prediction, wrong_token)["mismatches"]
                )
            )
            wrong_group = copy.deepcopy(bundle)
            wrong_group["attempts"][0]["requested_groups"] = ["X25519"]
            self.assertTrue(
                any(
                    row.get("field") == "requested_groups"
                    for row in compare_execution(prediction, wrong_group)["mismatches"]
                )
            )
            for field, value in (
                ("trigger_index", 9),
                ("held_bytes", 0),
                ("error", "capture failed"),
            ):
                with self.subTest(token=token, field=field):
                    candidate = copy.deepcopy(bundle)
                    candidate["attempts"][0]["fault"][field] = value
                    result = compare_execution(prediction, candidate)
                    self.assertFalse(result["matches"])
                    self.assertTrue(
                        any(
                            row.get("field") == "fault_execution_evidence"
                            for row in result["mismatches"]
                        )
                    )

    def test_missed_fault_is_mismatch_even_if_aggregate_verdict_matches(self):
        case = next(c for c in enumerate_cases(1) if c["tokens"] == ["HR"])
        expected = predict(case, make_policy(), "guarded-v1")
        bundle = copy.deepcopy(golden_case("E01_hybrid_complete")["bundle"])
        bundle["attempts"][0]["fault"] = {
            "trigger_seen": False,
            "action_applied": False,
            "token": "R",
            "direction": "client_to_server",
            "forwarded_trigger_bytes": 0,
            "attempt_id": bundle["attempts"][0]["attempt_id"],
            "connection_id": None,
            "trigger_index": 1,
            "held_bytes": 0,
            "monotonic_ns": 1001,
            "error": None,
        }
        for event in bundle["controller_events"]:
            if event["kind"] == "attempt_finished":
                event["details"]["execution"] = "fault_missed"
        actual = compare_execution(expected, bundle)
        self.assertFalse(actual["matches"])
        self.assertTrue(any(row.get("field") == "fault_executed" for row in actual["mismatches"]))

    def test_unexecuted_suffix_is_retained(self):
        case = {"case_id": "test", "tokens": ["CR", "HS"]}
        expected = predict(case, make_policy(max_attempts=2), "guarded-v1")
        bundle = golden_case("E01_hybrid_complete")["bundle"]
        bundle["attempts"][0]["client"]["started"] = False
        bundle["attempts"][0]["requested_groups"] = ["X25519"]
        result = compare_execution(expected, bundle)
        self.assertTrue(result["matches"], result)
        self.assertEqual(result["observed_attempts"][1]["execution"], "unexecuted")


if __name__ == "__main__":
    unittest.main()
