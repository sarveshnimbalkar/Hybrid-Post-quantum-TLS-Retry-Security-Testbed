"""Per-connection scenario selection must not depend on predicted results."""

import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from .test_evidence_v3 import envelope


class RuntimeV3Tests(unittest.TestCase):
    def module(self):
        return importlib.import_module("pqc_model.runtime_v3")

    def test_script_fallback_and_validation(self):
        module = self.module()
        self.assertEqual(module.event_for(["R", "5"], 1), "R")
        self.assertEqual(module.event_for(["R", "5"], 2), "5")
        self.assertEqual(module.event_for(["R", "5"], 3), "S")
        for script, ordinal in [([], 1), (["X"], 1), (["S"], True), (["R"], 0)]:
            with self.assertRaises(ValueError):
                module.event_for(script, ordinal)

    def test_curl_config_has_boolean_flags_and_owned_values(self):
        module = self.module()
        command = [
            "/curl",
            "-q",
            "--silent",
            "--retry-all-errors",
            "--curves",
            "X25519",
            "--header",
            "Content-Type: application/json",
            "https://localhost:1/operations/a",
        ]
        config = module.curl_config(command)
        self.assertIn("retry-all-errors\n", config)
        self.assertIn('header = "Content-Type: application/json"', config)
        self.assertIn('url = "https://localhost:1/operations/a"', config)
        with self.assertRaises(ValueError):
            module.curl_config(["/curl", "-q", "--unknown"])

    def test_invalid_spec_never_allocates_output(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad"
            with self.assertRaises(ValueError):
                module.run_case({"script": ["X"]}, {}, p)
            self.assertFalse(p.exists())

    def mocked_run(
        self,
        root,
        capture,
        observations,
        spawn_error=None,
        *,
        client=None,
        expected_environment_curl=None,
    ):
        module = self.module()
        server = MagicMock(server_port=12345)
        server.capability_events = []
        server.capture_snapshot.return_value = copy.deepcopy(capture)
        server.close.return_value = True
        relay = MagicMock(port=12346)
        relay.observations = copy.deepcopy(observations)
        relay.close.return_value = True
        process = SimpleNamespace(returncode=0, stdout=b"client output", stderr=b"")
        with (
            patch.object(module, "_environment", return_value={"fixture": "mocked"}) as environment,
            patch.object(
                module,
                "make_certificates",
                return_value=tuple(root / n for n in ("ca.pem", "cert.pem", "key.pem")),
            ),
            patch.object(module, "SequenceServer", return_value=server),
            patch.object(module, "SequenceRelay", return_value=relay),
            patch.object(
                module.subprocess, "run", side_effect=spawn_error, return_value=process
            ) as spawn,
        ):
            result = module.run_case(
                dict(script=["S", "S"], cap_profile="stable-both"),
                client
                or dict(
                    stack="go", name="mock", command=[str(root / "client.exe")], profile="default"
                ),
                root / "result",
                curl=root / "default-curl.exe",
            )
        if expected_environment_curl is not None:
            self.assertEqual(environment.call_args.args[0], expected_environment_curl)
        server.close.assert_called_once()
        relay.close.assert_called_once()
        self.assertEqual(spawn.call_count, 1)
        return result

    def test_curl_environment_measures_selected_executable_instead_of_default(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            selected = root / "selected-curl.exe"
            result = self.mocked_run(
                root,
                dict(events=[], complete=False),
                [],
                client=dict(
                    stack="curl",
                    name="selected-curl",
                    command=[str(selected)],
                    profile="curl-default-retries",
                    groups=["H"],
                ),
                expected_environment_curl=selected,
            )
            # The provenance assertion above must describe the binary invoked here.
            self.assertEqual(
                result["envelope"]["client_invocations"][0]["command"][0], str(selected)
            )

    def test_failed_spawn_preserves_raw_evidence_and_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = self.mocked_run(
                root, dict(events=[], complete=False), [], OSError("seeded spawn failure")
            )
            output = Path(result["output"])
            raw = json.loads((output / "client.raw.json").read_text())
            self.assertIn("seeded spawn failure", raw["error"])
            self.assertIsNone(raw["returncode"])
            self.assertEqual(result["verdict"]["safety"], "INCONCLUSIVE")
            self.assertEqual(result["verdict"]["delivery"], "unknown")
            self.assertEqual(result["envelope"]["client_invocations"], [raw])
            manifest = json.loads((output / "artifacts.json").read_text())
            self.assertTrue({"evidence.json", "client.raw.json", "verdict.json"} <= set(manifest))

    def test_reordered_actual_peer_ports_invalidate_complete_coverage(self):
        e = envelope()
        e["wire"]["observations"].reverse()
        with tempfile.TemporaryDirectory() as d:
            result = self.mocked_run(Path(d), e["server_capture"], e["wire"]["observations"])
            self.assertFalse(result["envelope"]["wire"]["complete"])
            self.assertEqual(result["verdict"]["safety"], "INCONCLUSIVE")
            checks = json.loads((Path(result["output"]) / "execution-checks.json").read_text())
            self.assertEqual(checks, {"connection_order_matches": False})

    def test_setup_failure_persists_diagnostic_before_reraising(self):
        module = self.module()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with patch.object(module, "_environment", side_effect=OSError("seeded setup failure")):  # noqa: SIM117
                with self.assertRaisesRegex(OSError, "seeded setup failure"):
                    module.run_case(
                        dict(script=["S"], cap_profile="stable-both"),
                        dict(stack="go", command=[str(root / "client.exe")], profile="default"),
                        root / "result",
                    )
            failure = json.loads((root / "result" / "failure.raw.json").read_text())
            self.assertIn("seeded setup failure", failure["error"])
            self.assertEqual(failure["stage"], "setup_or_invocation")

    def test_fault_reset_receipts_are_retained_by_value(self):
        module = self.module()
        relay = module.SequenceRelay(12345, ["R"], "operation:1")
        worker = MagicMock()
        worker.fault_journal = {"token": "R", "action_applied": False}
        worker.reset_outcomes = [{"side": "client", "error": "seeded reset failure"}]
        observation = {"connection_id": 1}
        with patch.object(module, "V2Relay", return_value=worker):
            relay._forward(MagicMock(), observation)
        self.assertEqual(observation["reset_outcomes"], worker.reset_outcomes)
        self.assertEqual(observation["fault"], worker.fault_journal)
        worker.reset_outcomes[0]["error"] = "changed after snapshot"
        self.assertEqual(observation["reset_outcomes"][0]["error"], "seeded reset failure")
