"""Contracts for normal existing-client verification; no model scenarios."""

import base64
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from pqc_model.clients_v3 import curl_command
from tools.platform_checks import existing_clients as probe


class ExistingClientTests(unittest.TestCase):
    def test_all_normal_samples_fit_the_existing_java_input_contract(self):
        operation = "a" * 32
        for index in range(3):
            body = probe.request_body(operation, index)
            self.assertTrue(1 <= len(body) <= 4096)
            self.assertEqual(json.loads(body)["operation_id"], operation)

    def test_java_and_go_use_only_default_profile_and_fixed_initial_offer(self):
        for kind in ("java", "go"):
            argv = probe.client_argv(
                kind, Path("client"), Path(tempfile.gettempdir()), 4433, "a" * 32, b"{}"
            )
            self.assertEqual(argv[argv.index("--profile") + 1], "default")
            self.assertEqual(argv[argv.index("--groups") + 1], "H,C")

    def test_curl_argv_is_the_unmodified_existing_default_builder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            operation = "a" * 32
            body = probe.request_body(operation, 0)
            selected = (root / "curl").resolve()
            actual = probe.client_argv("curl", selected, root, 4433, operation, body)
            expected = curl_command(
                curl=selected,
                profile="curl-default-retries",
                port=4433,
                ca=(root / "cert.pem").resolve(),
                operation_id=operation,
                payload=body,
                groups=("X25519MLKEM768", "X25519"),
            )
            self.assertEqual(actual, expected)
            self.assertNotIn("--retry", actual)
            self.assertNotIn("--insecure", actual)

    def test_successful_go_response_is_checked_and_multiple_attempts_rejected(self):
        response = b'{"ok":true}\n'
        attempt = dict(status=200, response_b64=base64.b64encode(response).decode("ascii"))
        one = subprocess.CompletedProcess([], 0, json.dumps(dict(attempts=[attempt])).encode(), b"")
        probe.validate_client("go", one, response)
        two = subprocess.CompletedProcess(
            [], 0, json.dumps(dict(attempts=[attempt, attempt])).encode(), b""
        )
        with self.assertRaisesRegex(ValueError, "exactly one"):
            probe.validate_client("go", two, response)

    def test_nonzero_process_cannot_become_pass_from_stdout(self):
        result = subprocess.CompletedProcess([], 1, b"response", b"failed")
        with self.assertRaisesRegex(RuntimeError, "exited 1"):
            probe.validate_client("curl", result, b"response")

    def test_java_failure_flag_cannot_become_pass_from_http_status(self):
        body = dict(attempts=[dict(status=200)], success=False, guard_blocked=False)
        result = subprocess.CompletedProcess([], 0, json.dumps(body).encode(), b"")
        with self.assertRaisesRegex(ValueError, "normal completion"):
            probe.validate_client("java", result, b"response")

    def test_incompatible_curl_fails_instead_of_removing_required_flags(self):
        for text in ("curl 8.7.1 OpenSSL/3.5.5", "curl 8.20.0 Schannel"):
            with (
                patch.object(probe, "curl_candidates", return_value=[Path("native curl")]),
                patch.object(
                    probe, "checked", return_value=dict(returncode=0, stdout=text, stderr="")
                ),
                self.assertRaisesRegex(RuntimeError, "Unchanged curl argv requires"),
            ):
                probe.select_curl(None, {})

    def test_shutdown_error_is_retained_with_http_data_and_still_fails_acceptance(self):
        operation = "a" * 32
        body = b"{}"
        context = MagicMock()
        connection = context.wrap_socket.return_value.__enter__.return_value
        connection.makefile.return_value = io.BytesIO(
            f"POST /operations/{operation} HTTP/1.1\r\nContent-Length: 2\r\n\r\n".encode() + body
        )
        connection.unwrap.side_effect = ConnectionResetError("cleanup reset")
        with patch.object(probe.normal_tls, "session", return_value=dict(protocol="TLSv1.3")):
            capture = probe.serve_one(MagicMock(), context, b"OK")
        self.assertEqual(base64.b64decode(capture["body_b64"]), body)
        self.assertIn("cleanup reset", capture["error"])
        with self.assertRaisesRegex(ValueError, "exactly|Expected one"):
            probe.validate_capture([capture], operation, body)


if __name__ == "__main__":
    unittest.main()
