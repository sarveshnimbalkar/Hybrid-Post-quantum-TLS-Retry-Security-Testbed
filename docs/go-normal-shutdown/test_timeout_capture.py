"""Diagnostic control-flow tests; no subprocess, Go or TLS failure is induced."""

import importlib.util
import subprocess
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "timeout_capture", Path(__file__).with_name("timeout_capture.py")
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Capture module unavailable")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class TimeoutCaptureTests(unittest.TestCase):
    def test_success_does_not_capture(self) -> None:
        calls: list[subprocess.TimeoutExpired] = []
        result = object()
        self.assertIs(MODULE.preserve_timeout(lambda: result, calls.append), result)
        self.assertEqual(calls, [])

    def check_capture_error(self, capture_error: Exception) -> None:
        original = subprocess.TimeoutExpired(
            ["go-amd64.exe", "--version"], 30, output=b"partial", stderr=b"diagnostic"
        )

        def operation() -> None:
            raise original

        def capture(timeout: subprocess.TimeoutExpired) -> None:
            self.assertIs(timeout, original)
            raise capture_error

        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            MODULE.preserve_timeout(operation, capture)
        self.assertIs(caught.exception, original)
        self.assertEqual(caught.exception.timeout, 30)
        self.assertEqual(caught.exception.output, b"partial")
        self.assertEqual(caught.exception.stderr, b"diagnostic")
        self.assertIn("Diagnostic capture failed", original.__notes__[0])

    def test_helper_launch_error_preserves_timeout(self) -> None:
        self.check_capture_error(OSError("launch failed"))

    def test_permission_error_preserves_timeout(self) -> None:
        self.check_capture_error(PermissionError("no access"))

    def test_decode_error_preserves_timeout(self) -> None:
        self.check_capture_error(ValueError("decode failed"))

    def test_successful_capture_keeps_timeout(self) -> None:
        original = subprocess.TimeoutExpired("normal-client", 30)
        calls: list[subprocess.TimeoutExpired] = []

        def operation() -> None:
            raise original

        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            MODULE.preserve_timeout(operation, calls.append)
        self.assertIs(caught.exception, original)
        self.assertEqual(calls, [original])

    def test_unrelated_error_is_not_reclassified(self) -> None:
        original = OSError("process creation failed")
        calls: list[subprocess.TimeoutExpired] = []

        def operation() -> None:
            raise original

        with self.assertRaises(OSError) as caught:
            MODULE.preserve_timeout(operation, calls.append)
        self.assertIs(caught.exception, original)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
