"""Offline controls for location-only notification write interpretation."""

import unittest
from typing import Any

from describe_notify_write import ALERT, CLEANUP, NOTIFY, UNDERLYING, WRITE, describe


def stack(line: int = 1037) -> dict[str, Any]:
    return dict(
        trace_function=f"crypto/tls/conn.go:{line}",
        goroutine_id=3,
        observed_utc_ns="10",
        frames=[
            dict(function=WRITE, file="D:/sdk/src/crypto/tls/conn.go", line=line),
            dict(function=ALERT),
            dict(function=NOTIFY),
            dict(function=CLEANUP),
        ],
    )


class WriteMarkers(unittest.TestCase):
    def test_no_marker_is_inconclusive(self) -> None:
        self.assertTrue(describe({}, {})["missing_marker_is_inconclusive"])

    def test_success_before_observed_exception(self) -> None:
        out = describe(
            dict(stacks=[stack()]),
            dict(events=[dict(stage="ssl.unwrap.c_exception.shutdown", utc_ns=20)]),
        )
        self.assertEqual(out["successful_local_notification_write_markers"], 1)
        self.assertEqual(out["success_receipt_before_endpoint_exception"], 1)

    def test_after_exception_does_not_become_before(self) -> None:
        out = describe(
            dict(stacks=[stack()]),
            dict(events=[dict(stage="ssl.unwrap.c_exception.shutdown", utc_ns=5)]),
        )
        self.assertEqual(out["success_receipt_before_endpoint_exception"], 0)

    def test_unrelated_write_is_not_notification(self) -> None:
        value = stack()
        value["frames"].pop()
        self.assertTrue(describe(dict(stacks=[value]), {})["missing_marker_is_inconclusive"])

    def test_unwind_error_is_inconclusive(self) -> None:
        value = stack()
        value["frames"][1]["unwind_error"] = "unavailable"
        self.assertTrue(describe(dict(stacks=[value]), {})["missing_marker_is_inconclusive"])

    def test_error_branch_does_not_become_success(self) -> None:
        out = describe(dict(stacks=[stack(1035)]), {})
        self.assertEqual(out["failed_local_notification_write_markers"], 1)
        self.assertEqual(out["successful_local_notification_write_markers"], 0)


class UnderlyingPairs(unittest.TestCase):
    def test_underlying_return_must_precede_success_in_same_goroutine(self) -> None:
        write = stack()
        write["stop_index"] = 2
        underlying = stack(954)
        underlying["frames"][0]["function"] = UNDERLYING
        underlying["stop_index"] = 1
        self.assertEqual(
            describe(dict(stacks=[underlying, write]), {})[
                "underlying_return_then_nil_error_same_goroutine"
            ],
            1,
        )
        underlying["goroutine_id"] = 4
        self.assertEqual(
            describe(dict(stacks=[underlying, write]), {})[
                "underlying_return_then_nil_error_same_goroutine"
            ],
            0,
        )
        underlying["goroutine_id"] = 3
        underlying["stop_index"] = 3
        self.assertEqual(
            describe(dict(stacks=[underlying, write]), {})[
                "underlying_return_then_nil_error_same_goroutine"
            ],
            0,
        )

    def test_missing_underlying_marker_does_not_exclude_buffering(self) -> None:
        self.assertEqual(
            describe(dict(stacks=[stack()]), {})["underlying_return_then_nil_error_same_goroutine"],
            0,
        )
