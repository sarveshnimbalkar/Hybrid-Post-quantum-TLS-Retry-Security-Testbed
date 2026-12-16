"""Deterministic offline characterization of controller orchestration."""

import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from . import controller, recovery


class ControllerCharacterizationTests(unittest.TestCase):
    def execute(self, module, scenario):
        calls = []
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            endpoints = [dict(endpoint_id=n, hostname=n, port=443) for n in ("primary", "backup")]
            services = SimpleNamespace(
                operation=SimpleNamespace(operation_id="operation"),
                policy=dict(
                    max_attempts=3,
                    mode="recovery" if scenario.startswith("recovery") else "strict",
                    allowed_groups=["X25519MLKEM768"],
                ),
                registry=dict(endpoints=endpoints),
                endpoint=endpoints[0],
                context=SimpleNamespace(record=dict(operation_id="operation")),
                output=output,
                run_id="run",
                environment={},
                cleanup_ok=True,
                relay=SimpleNamespace(fault_journal=None, observations=[]),
                server=SimpleNamespace(capture_snapshot=lambda: dict(events=[], complete=True)),
            )

            def close():
                calls.append(["close"])
                if scenario == "close_error":
                    raise RuntimeError("close failure")

            services.close = close
            services.begin = lambda *args: calls.append(["begin", *args])
            services.end_attempt = lambda: calls.append(["end"])
            services.config = lambda groups: SimpleNamespace(output_dir=output, groups=groups)
            services.authorize_backup = lambda manager, approval: calls.append(
                ["authorize", approval]
            )

            def validate(policy, endpoint, groups):
                calls.append(["validate", endpoint["endpoint_id"], list(groups)])
                if scenario == "policy_block" or (
                    scenario == "recovery_policy_block" and endpoint["endpoint_id"] == "backup"
                ):
                    raise ValueError("policy failure")

            def transfer(config, context, endpoint, aid, target):
                calls.append(["transfer", aid, endpoint["endpoint_id"]])
                if scenario in ("transfer_error", "diagnostic_error"):
                    raise RuntimeError("transfer failure")
                return dict(attempt_id=aid)

            if scenario == "diagnostic_error":
                services.server.capture_snapshot = MagicMock(
                    side_effect=ValueError("capture failure")
                )

            if scenario == "fault_applied":
                services.relay.fault_journal = dict(
                    monotonic_ns=0, connection_id=99, action_applied=True
                )

            def collect(services, raw, groups, planned):
                aid = raw["attempt_id"]
                return dict(
                    operation={},
                    attempts=[
                        dict(
                            attempt_id=aid,
                            server=dict(events=[dict(kind="tcp_accept", connection_id=7)]),
                        )
                    ],
                    controller_events=[
                        dict(attempt_id=aid, kind="attempt_planned", details={}),
                        dict(attempt_id=aid, kind="attempt_finished", details={}),
                        dict(attempt_id=aid, kind="operation_stopped", details={}),
                    ],
                )

            def assess(bundle):
                calls.append(["assess", len(bundle["attempts"])])
                completed = scenario == "success" or len(bundle["attempts"]) > 1
                return dict(
                    completion="completed" if completed else "incomplete",
                    delivery="positive" if completed else "zero",
                    safety="PASS",
                )

            manager = MagicMock(
                last_decision="rejected" if scenario == "recovery_deny" else "approved"
            )
            manager.select_backup.return_value = endpoints[1]
            manager.challenge.return_value = dict(nonce="nonce", expires_monotonic_ns=500)
            manager.approve.return_value = (
                None if scenario == "recovery_deny" else dict(nonce="nonce")
            )
            provider = MagicMock()
            provider.request.return_value = "response"
            spec = dict(
                tokens=["HR", "HS"], arm="fail-stop-v1" if scenario == "failstop" else "guarded-v1"
            )
            if scenario == "seeded":
                spec["arm"] = "seeded-unguarded-v1"
            if scenario == "invalid":
                spec["tokens"] = []
            stdout = io.StringIO()
            with (
                patch.object(module, "validate_attempt", side_effect=validate),
                patch.object(module, "transfer_attempt", side_effect=transfer),
                patch.object(module, "transfer_seeded_attempt", side_effect=transfer),
                patch.object(module, "collect_bundle", side_effect=collect),
                patch.object(module, "assess", side_effect=assess),
                patch.object(module.time, "monotonic_ns", return_value=100),
                patch.object(recovery, "RecoveryManager", return_value=manager),
                contextlib.redirect_stdout(stdout),
            ):
                result = error = None
                try:
                    result = module.run_operation(spec, services, provider)
                except (ValueError, RuntimeError) as exc:
                    error = (type(exc).__name__, str(exc))
            files = {p.name: json.loads(p.read_text()) for p in output.glob("*.json")}
            if result is not None:
                result["output"] = "ROOT"
            return copy.deepcopy(
                (
                    result,
                    error,
                    calls,
                    files,
                    stdout.getvalue(),
                    [repr(call) for call in provider.mock_calls],
                    [repr(call) for call in manager.mock_calls],
                )
            )

    def test_original_and_refactor_match(self):
        baseline = (
            Path(__file__).parents[1]
            / "docs/working-model-2026-12-14/controller/controller_before.py"
        )
        spec = importlib.util.spec_from_file_location("pqc_model._controller_baseline", baseline)
        original = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(original)
        for scenario in (
            "success",
            "retry",
            "seeded",
            "fault_applied",
            "failstop",
            "policy_block",
            "recovery_approve",
            "recovery_deny",
            "recovery_policy_block",
            "transfer_error",
            "diagnostic_error",
            "close_error",
            "invalid",
        ):
            with self.subTest(scenario=scenario):
                self.assertEqual(
                    self.execute(controller, scenario), self.execute(original, scenario)
                )
