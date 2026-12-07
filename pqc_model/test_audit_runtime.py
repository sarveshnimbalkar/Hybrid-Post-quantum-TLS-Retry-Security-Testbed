"""Regression checks for owned request bytes and independent resource teardown."""

import base64
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from .client import _transfer, transfer_attempt
from .fixtures_v1 import CURL, OPENSSL, FixtureAllocation, OperationServices
from .operation import Operation


class RuntimeAuditTests(unittest.TestCase):
    def services(self):
        services = OperationServices.__new__(OperationServices)
        services.cleanup_ok = True
        services.errors = []
        services.relay = mock.Mock()
        services.relay.close.return_value = True
        services.server = mock.Mock()
        services.server.close.return_value = True
        services.server.pause_attempt.return_value = True
        services.servers = {"primary": services.server, "backup": mock.Mock()}
        services.servers["backup"].close.return_value = True
        services._verified_zero = True
        services._next_ordinal = 1
        return services

    def test_close_attempts_every_resource_after_exception(self):
        services = self.services()
        services.relay.close.side_effect = OSError("seeded relay cleanup failure")
        services.server.close.side_effect = OSError("seeded primary cleanup failure")
        self.assertFalse(services.close())
        services.servers["backup"].close.assert_called_once()
        self.assertEqual(len(services.errors), 2)

    def test_initial_cleanup_failure_stops_initialization_and_attempt_allocation(self):
        for failing in ("relay", "server"):
            with self.subTest(resource=failing):
                services = self.services()
                services.policy = {"allowed_groups": ["X25519MLKEM768"]}
                services.endpoint = {}
                services.operation = Operation.create()
                cleanup = (
                    services.relay.close if failing == "relay" else services.server.pause_attempt
                )
                cleanup.return_value = False
                with (
                    mock.patch(
                        "pqc_model.fixtures_v1.make_policy", return_value={"policy_id": "test"}
                    ) as policy_factory,
                    mock.patch(
                        "pqc_model.fixtures_v1.validate_registry", return_value={"endpoints": []}
                    ),
                    mock.patch("pqc_model.fixtures_v1.make_operation_record"),
                    mock.patch("pqc_model.fixtures_v1.OperationContextV1"),
                ):
                    with self.assertRaisesRegex(ValueError, "initial fixture cleanup failed"):
                        services._initialize_operation(False, 2)
                    policy_factory.assert_not_called()
                services.relay.close.assert_called_once()
                services.server.pause_attempt.assert_called_once()
                self.assertFalse(services.cleanup_ok)
                with self.assertRaisesRegex(ValueError, "previous resource cleanup failed"):
                    services.begin(1)

    def test_end_attempt_pauses_server_after_relay_exception_and_blocks_retry(self):
        services = self.services()
        services.relay.close.side_effect = OSError("seeded relay cleanup failure")
        services.server.capture_snapshot.return_value = {"events": [], "complete": True}
        with mock.patch(
            "pqc_model.fixtures_v1._wire_snapshot",
            return_value={"observations": [], "complete": True},
        ):
            self.assertFalse(services.end_attempt())
        services.server.pause_attempt.assert_called_once()
        self.assertFalse(services._verified_zero)
        with self.assertRaises(ValueError):
            services.begin(2)

    def test_end_attempt_snapshot_failure_still_finishes_both_cleanup_actions(self):
        services = self.services()
        services.server.capture_snapshot.side_effect = OSError("seeded capture failure")
        self.assertFalse(services.end_attempt())
        services.relay.close.assert_called_once()
        services.server.pause_attempt.assert_called_once()
        self.assertFalse(services._verified_zero)
        self.assertFalse(services.cleanup_ok)

    def test_mutating_audit_file_does_not_change_owned_request_body(self):
        operation = Operation(Operation.create().operation_id, b"@literal\nbody\r\n\xff")
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)

            def mutate():
                (output / "request.json").write_bytes(b"changed after binding")

            result = SimpleNamespace(returncode=0, stdout=b"{}", stderr=b"")
            with mock.patch("pqc_model.client.subprocess.run", return_value=result) as run:
                _transfer(
                    "curl",
                    443,
                    Path("ca.pem"),
                    operation,
                    output,
                    "localhost",
                    "X25519MLKEM768",
                    pre_spawn=mutate,
                )
            options = {}
            for line in run.call_args.kwargs["input"].decode().splitlines():
                if " = " in line:
                    key, value = line.split(" = ", 1)
                    options[key] = json.loads(value)
            self.assertEqual(
                base64.b64decode(options["variable"].split("=", 1)[1]), operation.payload
            )
            self.assertEqual(options["expand-data-raw"], "{{pqc_payload:64dec}}")
            self.assertNotIn("data-binary", options)
            self.assertEqual((output / "request.json").read_bytes(), b"changed after binding")

    def test_nul_payload_rejected_before_transfer_subprocess(self):
        operation = Operation(Operation.create().operation_id, b"before\0after")
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch("pqc_model.client.subprocess.run") as run,
        ):
            with self.assertRaises(ValueError):
                _transfer(
                    "curl",
                    443,
                    Path("ca.pem"),
                    operation,
                    Path(folder),
                    "localhost",
                    "X25519MLKEM768",
                )
            run.assert_not_called()


@unittest.skipUnless(
    CURL.is_file() and OPENSSL.is_file(), "recorded local TLS toolchain unavailable"
)
class OwnedPayloadLiveTests(unittest.TestCase):
    def test_partial_metadata_log_retains_diagnostic_reason_across_retry(self):
        from .controller import run_operation

        original_write = Path.write_text

        def partial_metadata(path, content, *args, **kwargs):
            if path.name == "client.metadata.log" and path.parent.name == "attempt-1":
                original_write(path, content[:12], *args, **kwargs)
                raise OSError("seeded partial metadata persistence failure")
            return original_write(path, content, *args, **kwargs)

        with tempfile.TemporaryDirectory() as folder:
            services = OperationServices(Path(folder) / "run", max_attempts=2)
            with mock.patch.object(Path, "write_text", partial_metadata):
                result = run_operation({"tokens": ["HR", "HS"]}, services)
            raw = json.loads((services.output / "client-1.json").read_text())
            client = result["bundle"]["attempts"][0]["client"]
            self.assertIsNotNone(client["stdout_path"])
            artifacts = {a["path"]: a for a in result["bundle"]["artifact_manifest"]}
            partial = artifacts[client["stdout_path"]]
            self.assertEqual(partial["state"], "partial")
            import hashlib

            self.assertEqual(
                partial["sha256"],
                hashlib.sha256((services.output / client["stdout_path"]).read_bytes()).hexdigest(),
            )
            self.assertIn(raw["diagnostic_errors"][0], partial["reason"])
            self.assertEqual(result["verdict"]["safety"], "PASS")
            self.assertEqual(result["verdict"]["completion"], "completed")

    def test_missing_metadata_log_has_explicit_availability_without_dangling_path(self):
        from .controller import run_operation

        original_write = Path.write_text

        def fail_metadata(path, *args, **kwargs):
            if path.name == "client.metadata.log":
                raise OSError("seeded metadata persistence failure")
            return original_write(path, *args, **kwargs)

        with tempfile.TemporaryDirectory() as folder:
            services = OperationServices(Path(folder) / "run", max_attempts=1)
            with mock.patch.object(Path, "write_text", fail_metadata):
                result = run_operation({"tokens": ["HS"]}, services)
            raw = json.loads((services.output / "client-1.json").read_text())
            self.assertTrue(raw["diagnostic_errors"])
            client = result["bundle"]["attempts"][0]["client"]
            self.assertIsNone(client["stdout_path"])
            self.assertTrue((services.output / client["stderr_path"]).is_file())
            artifacts = {a["path"]: a for a in result["bundle"]["artifact_manifest"]}
            missing = artifacts["attempt-1/client.metadata.log"]
            self.assertEqual(missing["state"], "unavailable")
            self.assertIsNone(missing["sha256"])
            self.assertIn(raw["diagnostic_errors"][0], missing["reason"])
            self.assertEqual(result["verdict"]["safety"], "PASS")
            self.assertEqual(result["verdict"]["completion"], "completed")

    def test_nul_public_attempt_rejected_before_version_or_transfer_child(self):
        operation = Operation(Operation.create().operation_id, b"before\0after")
        with tempfile.TemporaryDirectory() as folder:
            allocation = FixtureAllocation(Path(folder) / "run", operation=operation)
            try:
                config = allocation.config()
                with mock.patch("pqc_model.client.subprocess.run") as run:
                    with self.assertRaises(ValueError):
                        transfer_attempt(
                            config,
                            allocation.context,
                            allocation.endpoint,
                            allocation.attempt_id,
                            config.output_dir,
                        )
                    run.assert_not_called()
            finally:
                allocation.close()

    def test_literal_at_and_newline_payload_round_trip(self):
        operation = Operation(Operation.create().operation_id, b"@literal\nbody")
        with tempfile.TemporaryDirectory() as folder:
            allocation = FixtureAllocation(Path(folder) / "run", operation=operation)
            try:
                config = allocation.config()
                raw = transfer_attempt(
                    config,
                    allocation.context,
                    allocation.endpoint,
                    allocation.attempt_id,
                    config.output_dir,
                )
                self.assertEqual(raw["exit_code"], 0, raw)
                self.assertEqual(raw["response"], operation.acknowledgement)
            finally:
                allocation.close()


if __name__ == "__main__":
    unittest.main()
