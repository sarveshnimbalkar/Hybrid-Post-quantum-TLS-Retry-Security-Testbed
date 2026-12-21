"""Offline controls for entry attribution, never live failure injection."""

import unittest
from typing import Any

from describe_close_branch import HTTP_CLEANUP, NOTIFY, RAW_CLOSE, TLS_CLOSE, describe


def stack(function: str, gid: int, stop: int) -> dict[str, Any]:
    return dict(
        trace_function=function,
        goroutine_id=gid,
        stop_index=stop,
        frames=[dict(function=function), dict(function=TLS_CLOSE), dict(function=HTTP_CLEANUP)],
    )


def trace(stacks: list[dict[str, Any]]) -> dict[str, Any]:
    return dict(
        trace_functions=[TLS_CLOSE, NOTIFY, RAW_CLOSE],
        installed_tracepoints={"1": TLS_CLOSE, "2": NOTIFY, "3": RAW_CLOSE},
        exit_observed=True,
        exit_status=0,
        stacks=stacks,
    )


class CloseBranchTests(unittest.TestCase):
    def test_same_goroutine_notification_then_raw_close(self) -> None:
        row = describe(trace([stack(NOTIFY, 7, 1), stack(RAW_CLOSE, 7, 2)]))
        self.assertTrue(row["notification_path_entry_observed"])
        self.assertTrue(row["notification_before_raw_in_same_goroutine"])
        self.assertFalse(row["bypass_demonstrated"])

    def test_missing_notification_never_proves_bypass(self) -> None:
        row = describe(trace([stack(RAW_CLOSE, 7, 2)]))
        self.assertFalse(row["notification_path_entry_observed"])
        self.assertFalse(row["bypass_demonstrated"])

    def test_different_goroutines_do_not_form_sequence(self) -> None:
        row = describe(trace([stack(NOTIFY, 7, 1), stack(RAW_CLOSE, 8, 2)]))
        self.assertFalse(row["notification_before_raw_in_same_goroutine"])

    def test_unwind_error_retained_as_unlinked_hit(self) -> None:
        hit = stack(NOTIFY, 7, 1)
        hit["frames"][0]["unwind_error"] = "synthetic unavailable frame"
        row = describe(trace([hit]))
        self.assertEqual(row["notification_marker_hits"], 1)
        self.assertFalse(row["notification_path_entry_observed"])

    def test_missing_receipt_is_not_silently_accepted(self) -> None:
        with self.assertRaisesRegex(ValueError, "receipt missing"):
            describe({"stacks": []})

    def test_registered_notification_only_mode(self) -> None:
        row = trace([stack(NOTIFY, 7, 0)])
        row["trace_functions"] = [NOTIFY]
        row["installed_tracepoints"] = {"1": NOTIFY}
        result = describe(row)
        self.assertTrue(result["notification_path_entry_observed"])
        self.assertFalse(result["underlying_close_entry_requested"])
        self.assertFalse(result["notification_before_raw_in_same_goroutine"])


if __name__ == "__main__":
    unittest.main()
