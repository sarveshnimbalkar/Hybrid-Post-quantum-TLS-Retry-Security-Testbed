"""Frozen pre-refactor outputs for synthetic records; no live TLS or acquisition."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from . import compare_v4, controller, evaluate_v2, evidence_v3, execution_v3
from . import test_runtime_v3 as runtime_tests
from .test_evidence_v3 import envelope
from .test_execution_v3 import fixture


def evidence_cases():
    cases = {"allowed": envelope((4588,)), "violation": envelope((29,))}
    cases["mixed"] = envelope((29, 4588))
    cases["http_error"] = envelope((4588,), status=503)
    for name, section, field, value in (
        ("incomplete_server", "server_capture", "complete", False),
        ("missing_events", "server_capture", "events", None),
        ("missing_wire", "wire", "observations", []),
    ):
        case = envelope((4588,))
        case[section][field] = value
        cases[name] = case
    for name, field, value in (
        ("bool_group", "group_id", True),
        ("unknown_group", "group_id", None),
        ("ambiguous_port", "upstream_local_port", 40001),
        ("wire_error", "errors", ["capture truncated"]),
    ):
        case = envelope((4588,))
        case["wire"]["observations"][0][field] = value
        cases[name] = case
    cases["missing_object"] = None
    cases["missing_schema"] = {}
    return cases


def observed_outputs():
    outputs = {}
    for name, case in evidence_cases().items():
        original = copy.deepcopy(case)
        outputs["assess:" + name] = evidence_v3.assess(case)
        if case and isinstance(case["server_capture"]["events"], list):
            outputs["connection:" + name] = evidence_v3._connection(
                "server:0",
                [e for e in case["server_capture"]["events"] if e["connection_id"] == "server:0"],
                case["wire"]["observations"],
                case["allowed_group_ids"],
                case["operation_id"],
                case["payload_sha256"],
            )
        if case != original:
            raise AssertionError("assessment mutated input: " + name)
    for groups in ((4588,), (29,), (4588, 29)):
        for linkage in (False, True):
            parsed = [
                dict(connection_id=i + 1, status="observed", selected_group=g, errors=[])
                for i, g in enumerate(groups)
            ]
            for mode in ("complete", "unknown_extractor", "missing_extractor"):
                modified = copy.deepcopy(parsed)
                if mode == "unknown_extractor":
                    modified[-1].update(status="unknown", errors=["truncated"])
                elif mode == "missing_extractor":
                    modified = []
                key = f"classify:{groups}:{linkage}:{mode}"
                outputs[key] = compare_v4.classify(envelope(groups), modified, linkage=linkage)
    execution, case = fixture()
    outputs["execution:valid"] = execution_v3.validate_execution(execution, case)
    for name, mutate in (
        ("missing_capture", lambda e: e.pop("server_capture")),
        ("cleanup_failure", lambda e: e.update(cleanup_ok=False)),
        (
            "missed_fault",
            lambda e: e["wire"]["observations"][0]["fault"].update(action_applied=False),
        ),
        ("reordered_connections", lambda e: e["wire"]["observations"].reverse()),
    ):
        changed = copy.deepcopy(execution)
        mutate(changed)
        outputs["execution:" + name] = execution_v3.validate_execution(changed, case)
    prediction = dict(
        safety="PASS",
        completion="blocked",
        delivery="zero",
        accepted_copies=0,
        duplicate_delivery=False,
        executed_attempts=0,
        tcp_accepts=0,
        depth=1,
        attempts=[dict(ordinal=1, execution="unexecuted")],
    )
    actual = {**prediction, "attempts": []}
    outputs["compare:unexecuted"] = evaluate_v2.compare_execution(prediction, actual, {})
    for name, change in (
        ("bool_count", {"tcp_accepts": False}),
        ("missing_count", {"tcp_accepts": None}),
        ("unexpected_attempt", {"attempts": [dict(ordinal=1, execution="completed")]}),
        ("duplicate_attempt", {"attempts": [dict(ordinal=1), dict(ordinal=1)]}),
    ):
        outputs["compare:" + name] = evaluate_v2.compare_execution(
            prediction, {**actual, **change}, {}
        )
    return outputs


class AuditCharacterizationTests(unittest.TestCase):
    def test_linked_positive_witness_survives_incomplete_capture(self):
        for section in ("server_capture", "wire"):
            with self.subTest(section=section):
                case = envelope((29,))
                case[section]["complete"] = False
                parsed = [dict(connection_id=1, status="observed", selected_group=29, errors=[])]
                self.assertEqual(
                    compare_v4.classify(case, parsed, linkage=True),
                    dict(safety="VIOLATION", linkage=True, reasons=[]),
                )

    def test_malformed_later_connection_retains_frozen_exception_result(self):
        case = envelope((29, 4588))
        case["server_capture"]["events"][-1]["details"] = None
        parsed = [
            dict(connection_id=i + 1, status="observed", selected_group=g, errors=[])
            for i, g in enumerate((29, 4588))
        ]
        self.assertEqual(
            compare_v4.classify(case, parsed, linkage=True),
            dict(
                safety="INCONCLUSIVE",
                linkage=True,
                reasons=["invalid evidence: 'NoneType' object has no attribute 'get'"],
            ),
        )

    def test_frozen_complete_outputs_and_reason_order(self):
        expected = json.loads(
            (Path(__file__).parent / "testdata" / "audit-characterization.json").read_text(
                encoding="utf-8"
            )
        )
        actual = observed_outputs()
        self.assertEqual(actual.keys(), expected.keys())
        for name in expected:
            with self.subTest(case=name):
                self.assertEqual(actual[name], expected[name])

    def test_controller_invalid_scripts_do_not_allocate_attempts(self):
        for tokens, arm, mode, reason in (
            ([], "guarded-v1", "core", "invalid bounded token script"),
            (["HS"] * 4, "guarded-v1", "core", "invalid bounded token script"),
            (["UNKNOWN"], "guarded-v1", "core", "invalid bounded token script"),
            (["HS"], "unknown", "core", "unknown execution arm"),
            (["HS"], "seeded-unguarded-v1", "recovery", "recovery never uses"),
        ):
            with self.subTest(tokens=tokens, arm=arm, mode=mode):
                services = SimpleNamespace(policy=dict(max_attempts=3, mode=mode), begin=Mock())
                with self.assertRaisesRegex(ValueError, reason):
                    controller._run_operation(dict(tokens=tokens, arm=arm), services)
                services.begin.assert_not_called()

    def test_runtime_missing_capture_and_failed_spawn_stop_inconclusive(self):
        helper = runtime_tests.RuntimeV3Tests()
        for failure in (None, OSError("characterized missing client")):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                result = helper.mocked_run(
                    Path(directory), dict(events=[], complete=False), [], failure
                )
                verdict = result["verdict"]
                self.assertEqual(
                    {
                        k: verdict[k]
                        for k in ("safety", "completion", "delivery", "accepted_copies")
                    },
                    dict(
                        safety="INCONCLUSIVE",
                        completion="uncertain",
                        delivery="unknown",
                        accepted_copies=0,
                    ),
                )
