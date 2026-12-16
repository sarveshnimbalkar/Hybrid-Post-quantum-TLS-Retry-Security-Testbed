"""Seeded exceptional paths verify diagnostic retention, not TLS attacks."""

import contextlib
import copy
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from . import client, demo
from .operation import Operation


class TransferFailureEvidenceTests(unittest.TestCase):
    def test_timeout_retains_partial_output_for_bytes_and_text(self):
        for stdout, stderr in (
            (b'{"http_code":', b"partial TLS diagnostic\xff"),
            ('{"http_code":', "partial TLS diagnostic"),
        ):
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with self.subTest(output_type=type(stdout).__name__):  # noqa: SIM117
                with tempfile.TemporaryDirectory(prefix="pqc-timeout-") as folder:
                    output = pathlib.Path(folder)
                    failure = subprocess.TimeoutExpired(
                        "seeded-curl", 8, output=stdout, stderr=stderr
                    )
                    with mock.patch.object(client.subprocess, "run", side_effect=failure):
                        result = client.transfer(
                            "seeded-curl", 443, "seeded-ca.pem", Operation.create(), output
                        )
                    self.assertIsNone(result["exit_code"])
                    self.assertTrue(result["error"])
                    self.assertEqual(result["metadata"], {})
                    self.assertEqual(
                        (output / "client.metadata.log").read_text(encoding="utf-8"),
                        '{"http_code":',
                    )
                    expected = (
                        stderr.decode("utf-8", errors="replace")
                        if isinstance(stderr, bytes)
                        else stderr
                    )
                    self.assertEqual(
                        (output / "client.stderr.log").read_text(encoding="utf-8"), expected
                    )

    def test_spawn_failure_records_unavailable_exit_and_empty_logs(self):
        with tempfile.TemporaryDirectory(prefix="pqc-spawn-") as folder:
            output = pathlib.Path(folder)
            with mock.patch.object(
                client.subprocess, "run", side_effect=FileNotFoundError("seeded missing executable")
            ):
                result = client.transfer(
                    "seeded-missing-curl", 443, "seeded-ca.pem", Operation.create(), output
                )
            self.assertIsNone(result["exit_code"])
            self.assertIn("seeded missing executable", result["error"])
            self.assertEqual(result["metadata"], {})
            for filename in ("client.metadata.log", "client.stderr.log"):
                self.assertEqual((output / filename).read_text(encoding="utf-8"), "")


class RunnerFailureEvidenceTests(unittest.TestCase):
    def run_seeded(
        self,
        *,
        transfer_error=None,
        client_result=None,
        snapshot_error=None,
        relay_close_error=None,
        server_close_ok=True,
        certificate_error=None,
        assessment_error=None,
    ):
        """Use synthetic resources; no TLS, shell, certificates, or network activity."""
        operation = Operation("seeded-operation", b"seeded payload")
        events = [
            {"event": "tcp_accept", "peer_port": 12345},
            {"event": "handshake_complete", "tls_version": "TLSv1.3", "session_reused": False},
            {
                "event": "body_received",
                "byte_count": len(operation.payload),
                "payload_sha256": operation.payload_sha256,
            },
            {"event": "request_accepted", **operation.acknowledgement},
            {"event": "response_written"},
        ]
        observations = [
            {
                "serverhello_seen": True,
                "group": "X25519MLKEM768",
                "relay_closed": True,
                "errors": [],
                "upstream_local_port": 12345,
            }
        ]
        good_client = {
            "exit_code": 0,
            "metadata": {"http_code": 200, "ssl_verify_result": 0, "num_connects": 1},
            "groups": ["X25519MLKEM768"],
            "response": operation.acknowledgement,
        }
        order = []
        server = mock.Mock(server_port=1234)
        relay = mock.Mock(port=2345, observations=observations)

        def close_server():
            order.append("server-close")
            return server_close_ok

        def close_relay():
            order.append("relay-close")
            if relay_close_error:
                raise relay_close_error
            return True

        def snapshot():
            self.assertEqual(order, ["relay-close", "server-close"])
            if snapshot_error:
                raise snapshot_error
            return copy.deepcopy(events)

        server.close.side_effect = close_server
        server.snapshot.side_effect = snapshot
        relay.close.side_effect = close_relay
        with tempfile.TemporaryDirectory(prefix="pqc-run-failure-") as folder:
            root = pathlib.Path(folder)
            curl, openssl = root / "curl.exe", root / "openssl.exe"
            curl.write_bytes(b"seeded binary fixture")
            openssl.write_bytes(b"seeded binary fixture")
            version = subprocess.CompletedProcess(
                [], 0, stdout="seeded OpenSSL/3 version", stderr=""
            )
            with contextlib.ExitStack() as stack:
                stack.enter_context(
                    mock.patch.object(demo.Operation, "create", return_value=operation)
                )
                stack.enter_context(mock.patch.object(demo.subprocess, "run", return_value=version))
                stack.enter_context(
                    mock.patch.object(
                        demo,
                        "make_certificates",
                        side_effect=certificate_error,
                        return_value=(root / "ca", root / "cert", root / "key"),
                    )
                )
                stack.enter_context(mock.patch.object(demo, "LocalTLSServer", return_value=server))
                stack.enter_context(
                    mock.patch.object(
                        demo, "load_relay", return_value=mock.Mock(return_value=relay)
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        demo,
                        "transfer",
                        side_effect=transfer_error,
                        return_value=good_client if client_result is None else client_result,
                    )
                )
                if assessment_error:
                    stack.enter_context(
                        mock.patch.object(demo, "assess", side_effect=assessment_error)
                    )
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                code = demo.run(curl, openssl, root / "runs")
            reports = list((root / "runs").glob("*/result.json"))
            self.assertEqual(len(reports), 1)
            report = json.loads(reports[0].read_text(encoding="utf-8"))
        return code, report, events, observations, server, relay

    def assert_availability(self, report, server, client, wire):
        expected = {"server": server, "client": client, "wire": wire}
        self.assertEqual(report["evidence_availability"], expected)
        self.assertEqual(set(report["missing_evidence"]), {k for k, v in expected.items() if not v})

    def test_transfer_exception_keeps_post_cleanup_server_and_wire_evidence(self):
        code, report, events, wire, server, relay = self.run_seeded(
            transfer_error=RuntimeError("seeded transfer exception after activity")
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assertIn("seeded transfer exception", report["error"])
        self.assertEqual(report["server_events"], events)
        self.assertEqual(report["wire"], wire)
        self.assert_availability(report, True, False, True)
        server.snapshot.assert_called_once()
        server.close.assert_called_once()
        relay.close.assert_called_once()

    def test_timeout_client_result_remains_in_report(self):
        timed_out = {
            "exit_code": None,
            "error": "seeded TimeoutExpired",
            "metadata": {},
            "groups": [],
            "response": None,
        }
        code, report, events, wire, _, _ = self.run_seeded(client_result=timed_out)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(report["client"], timed_out)
        self.assertEqual(report["server_events"], events)
        self.assertEqual(report["wire"], wire)
        self.assert_availability(report, True, True, True)

    def test_server_snapshot_failure_does_not_erase_client_or_wire(self):
        code, report, _, wire, _, _ = self.run_seeded(
            snapshot_error=RuntimeError("seeded snapshot failure")
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assertEqual(report["client"]["exit_code"], 0)
        self.assertEqual(report["wire"], wire)
        self.assertIsNone(report.get("server_events"))
        self.assert_availability(report, False, True, True)

    def test_snapshot_failure_preserves_original_transfer_error_and_wire(self):
        code, report, _, wire, _, _ = self.run_seeded(
            transfer_error=RuntimeError("seeded original transfer failure"),
            snapshot_error=RuntimeError("seeded secondary snapshot failure"),
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assertIn("seeded original transfer failure", report["error"])
        self.assertEqual(report["wire"], wire)
        self.assert_availability(report, False, False, True)

    def test_assessment_exception_keeps_all_captured_evidence(self):
        code, report, events, wire, _, _ = self.run_seeded(
            assessment_error=RuntimeError("seeded assessment failure")
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assertIn("seeded assessment failure", report["error"])
        self.assertEqual(report["client"]["exit_code"], 0)
        self.assertEqual(report["server_events"], events)
        self.assertEqual(report["wire"], wire)
        self.assert_availability(report, True, True, True)

    def test_cleanup_failures_prevent_success_and_keep_evidence(self):
        for failure in (
            dict(relay_close_error=RuntimeError("seeded relay close failure")),
            dict(server_close_ok=False),
        ):
            with self.subTest(failure=failure):
                code, report, events, wire, server, relay = self.run_seeded(**failure)
                self.assertEqual(code, 1)
                self.assertEqual(report["status"], "inconclusive")
                self.assertFalse(report["cleanup_ok"])
                self.assertEqual(report["server_events"], events)
                self.assertEqual(report["wire"], wire)
                self.assert_availability(report, True, True, True)
                server.close.assert_called_once()
                relay.close.assert_called_once()

    def test_early_failure_marks_missing_resources_without_empty_proof(self):
        code, report, _, _, server, relay = self.run_seeded(
            certificate_error=RuntimeError("seeded certificate failure")
        )
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "inconclusive")
        self.assert_availability(report, False, False, False)
        for name in ("server_events", "client", "wire"):
            self.assertIsNone(report.get(name))
        server.close.assert_not_called()
        relay.close.assert_not_called()


if __name__ == "__main__":
    unittest.main()
