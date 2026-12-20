"""Contracts for observational normal-request diagnostics, without live failures."""

import base64
import json
import subprocess
import unittest
from types import SimpleNamespace
from typing import cast

from tools.platform_checks import go_shutdown as observer


class ShutdownObserverTests(unittest.TestCase):
    def test_shutdown_error_is_counted_without_erasing_application_completion(self):
        clean = dict(application_complete=True, strict_pass=True, shutdown_errors=[])
        failed = dict(
            application_complete=True, strict_pass=False, shutdown_errors=["WinError 10054"]
        )
        summary = observer.summarize([clean] * 11 + [failed], True)
        self.assertTrue(summary["complete"])
        self.assertEqual(summary["application_completed"], 12)
        self.assertEqual(summary["strict_passed"], 11)
        self.assertEqual(summary["endpoint_errors"], 1)
        self.assertFalse(summary["all_clean"])

    def test_partial_population_cannot_pass(self):
        clean = dict(application_complete=True, strict_pass=True, shutdown_errors=[])
        summary = observer.summarize([clean] * 11, True)
        self.assertFalse(summary["complete"])
        self.assertFalse(summary["all_clean"])

    def test_source_drift_cannot_pass(self):
        clean = dict(application_complete=True, strict_pass=True, shutdown_errors=[])
        self.assertFalse(observer.summarize([clean] * 12, False)["all_clean"])

    def test_c_shutdown_exception_has_a_separate_phase_event(self):
        trace = observer.Trace()
        frame = SimpleNamespace(f_code=SimpleNamespace(co_name="unwrap", co_filename="ssl.py"))
        trace.profile(
            cast("observer.FrameType", frame), "c_exception", SimpleNamespace(__name__="shutdown")
        )
        self.assertEqual(trace.events[0]["stage"], "ssl.unwrap.c_exception.shutdown")

    def test_completed_http_with_reset_remains_strict_failure(self):
        response = b"OK"
        body = b"{}"
        operation = "a" * 32
        raw = dict(attempts=[dict(status=200, response_b64=base64.b64encode(response).decode())])
        process = subprocess.CompletedProcess([], 0, json.dumps(raw).encode(), b"")
        capture = dict(
            request_line=f"POST /operations/{operation} HTTP/1.1\r\n",
            body_b64=base64.b64encode(body).decode(),
            session=dict(protocol="TLSv1.3"),
            error="TLS shutdown: ConnectionResetError: WinError 10054",
        )
        result = observer.assess(process, [capture], operation, body, response)
        self.assertTrue(result["application_complete"])
        self.assertFalse(result["strict_pass"])
        self.assertEqual(len(result["shutdown_errors"]), 1)


if __name__ == "__main__":
    unittest.main()
