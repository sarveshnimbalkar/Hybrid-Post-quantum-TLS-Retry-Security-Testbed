"""Behavior checks for campaign freeze, comparison and explicit scope."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class EvaluatorV2Tests(unittest.TestCase):
    def test_comparator_rejects_path_and_fault_mutations(self):
        import importlib.util

        self.assertIsNotNone(
            importlib.util.find_spec("pqc_model.evaluate_v2"), "v2 evaluator missing"
        )
        from pqc_model.evaluate_v2 import compare_execution

        prediction = dict(
            safety="PASS",
            completion="failed",
            delivery="zero",
            accepted_copies=0,
            duplicate_delivery=False,
            executed_attempts=1,
            tcp_accepts=1,
            depth=1,
            attempts=[
                dict(
                    ordinal=1,
                    # Scenario tokens describe synthetic faults, not credentials.
                    token="HR",  # noqa: S106
                    execution="fault_applied",
                    requested_groups=["H"],
                    offered_groups=["H"],
                    server_mode="both",
                    negotiated_group=None,
                    status=None,
                    fault_executed=True,
                    receipt_positive=False,
                    transport_completed=False,
                    application_completed=False,
                    expected_hrr=False,
                )
            ],
        )
        actual = copy.deepcopy(prediction)
        actual["attempts"][0]["hrr"] = False
        envelope = {
            "bundle": {
                "attempts": [
                    {
                        "ordinal": 1,
                        "attempt_id": "operation:1",
                        "server": {
                            "events": [
                                dict(
                                    kind="tcp_accept",
                                    attempt_id="operation:1",
                                    connection_id="server:1",
                                )
                            ]
                        },
                        "fault": dict(
                            attempt_id="operation:1",
                            connection_id="server:1",
                            # Scenario tokens describe synthetic faults, not credentials.
                            token="R",  # noqa: S106
                            trigger_seen=True,
                            action_applied=True,
                            trigger_index=1,
                            held_bytes=40,
                            error=None,
                            forwarded_trigger_bytes=0,
                            direction="client_to_server",
                        ),
                    }
                ]
            }
        }
        self.assertTrue(compare_execution(prediction, actual, envelope)["matches"])
        for field, value in [
            ("tcp_accepts", 2),
            ("accepted_copies", True),
            ("safety", "INCONCLUSIVE"),
        ]:
            changed = copy.deepcopy(actual)
            changed[field] = value
            self.assertFalse(compare_execution(prediction, changed, envelope)["matches"], field)
        for field, value in [
            ("token", "CR"),
            ("hrr", True),
            ("execution", "completed"),
            ("receipt_positive", True),
        ]:
            changed = copy.deepcopy(actual)
            changed["attempts"][0][field] = value
            self.assertFalse(compare_execution(prediction, changed, envelope)["matches"], field)
        changed = copy.deepcopy(envelope)
        changed["bundle"]["attempts"][0]["fault"]["forwarded_trigger_bytes"] = 1
        self.assertFalse(compare_execution(prediction, actual, changed)["matches"])
        for field, value in [
            ("token", "D"),
            ("direction", "server_to_client"),
            ("connection_id", None),
            ("connection_id", "another-connection"),
            ("attempt_id", "another-operation:1"),
        ]:
            with self.subTest(fault_field=field, value=value):
                changed = copy.deepcopy(envelope)
                changed["bundle"]["attempts"][0]["fault"][field] = value
                self.assertFalse(compare_execution(prediction, actual, changed)["matches"])
        for accepts in ([], envelope["bundle"]["attempts"][0]["server"]["events"] * 2):
            with self.subTest(accept_count=len(accepts)):
                changed = copy.deepcopy(envelope)
                changed["bundle"]["attempts"][0]["server"]["events"] = accepts
                self.assertFalse(compare_execution(prediction, actual, changed)["matches"])
        self.assertFalse(
            compare_execution(prediction, {**actual, "attempts": []}, envelope)["matches"]
        )
        suffix = copy.deepcopy(prediction)
        suffix["attempts"].append(dict(ordinal=2, execution="unexecuted"))
        self.assertTrue(compare_execution(suffix, actual, envelope)["matches"])
        changed = copy.deepcopy(actual)
        changed["attempts"].append(dict(ordinal=2, execution="completed"))
        self.assertFalse(compare_execution(suffix, changed, envelope)["matches"])

    def test_freezes_all_rows_and_bindings_before_first_runtime_failure(self):
        from pqc_model.evaluate_v2 import evaluate

        calls = []
        matched_operations = {}
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "campaign"

            def fail(case, output, **kwargs):
                manifest = json.loads((out / "manifest.json").read_text())
                self.assertEqual(len(manifest["rows"]), 9)
                self.assertEqual(manifest["observer_comparison"], "not_performed_v2")
                self.assertNotIn("prediction", case)
                binding = manifest["request_bindings"][case["case_id"]]
                self.assertEqual(binding["payload_sha256"], kwargs["operation"].payload_sha256)
                self.assertEqual(kwargs["operation"].operation_id, binding["operation_id"])
                previous = matched_operations.setdefault(case["case_id"], kwargs["operation"])
                self.assertIs(previous, kwargs["operation"])
                self.assertEqual(
                    manifest["rows"][len(calls)]["policy"]["max_attempts"], len(case["tokens"])
                )
                calls.append(case["case_id"])
                raise RuntimeError("deliberate execution boundary failure")

            with patch("pqc_model.evaluate_v2.run_operation_v2", side_effect=fail):
                result = evaluate(out, smoke=True)
            self.assertEqual(len(calls), 9)
            self.assertEqual(result["summary"]["execution_failures"], 9)
            self.assertNotIn("observer_disagreements", result["summary"])
            self.assertEqual(result["summary"]["observer_comparison"], "not_performed_v2")
            with self.assertRaises(FileExistsError):
                evaluate(out, smoke=True)

    def test_manifest_tampering_is_rejected(self):
        from pqc_model.evaluate_v2 import evaluate

        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "campaign"

            def tamper(*args, **kwargs):
                path = out / "manifest.json"
                m = json.loads(path.read_text())
                m["bound"] = 3
                path.write_text(json.dumps(m))
                raise RuntimeError("boundary")

            # Keep explicit nested scopes for fixture and patch lifetimes.
            with patch("pqc_model.evaluate_v2.run_operation_v2", side_effect=tamper):  # noqa: SIM117
                with self.assertRaisesRegex(RuntimeError, "manifest changed"):
                    evaluate(out, smoke=True)

    def test_explicit_scope_and_smoke_constraints(self):
        from pqc_model.evaluate_v2 import select_rows

        self.assertEqual(len(select_rows(2, smoke=True)), 9)
        self.assertEqual(len(select_rows(1, all_cases=True)), 384)
        for options in (
            {},
            {"smoke": True, "all_cases": True},
            {"smoke": True, "bound": 1},
            {"smoke": True, "after_connections": 2},
        ):
            with self.assertRaises(ValueError):
                select_rows(**options)
