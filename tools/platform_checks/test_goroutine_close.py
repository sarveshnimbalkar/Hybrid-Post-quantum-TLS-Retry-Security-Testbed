"""Offline metadata controls; no live TLS or debugger faults."""

import unittest

from tools.platform_checks.goroutine_close import trace_valid


class GoroutineTraceTests(unittest.TestCase):
    def test_exit_without_stack_is_not_complete(self) -> None:
        self.assertFalse(trace_valid({"exit_observed": True, "stacks": []}))

    def test_missing_target_exit_is_not_complete(self) -> None:
        self.assertFalse(trace_valid({"exit_observed": False, "stacks": []}))

    def test_goroutine_and_caller_frames_are_required(self) -> None:
        self.assertFalse(
            trace_valid(
                {
                    "exit_observed": True,
                    "stacks": [
                        {"goroutine_id": 7, "frames": [{"function": "crypto/tls.(*Conn).Close"}]}
                    ],
                }
            )
        )
        self.assertTrue(
            trace_valid(
                {
                    "exit_observed": True,
                    "stacks": [
                        {
                            "goroutine_id": 7,
                            "frames": [
                                {"function": "crypto/tls.(*Conn).Close"},
                                {"function": "net/http.(*persistConn).closeLocked"},
                            ],
                        }
                    ],
                }
            )
        )


if __name__ == "__main__":
    unittest.main()
