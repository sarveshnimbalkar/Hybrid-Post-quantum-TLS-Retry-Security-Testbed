"""Offline controls for incomplete exit snapshots and timing limits."""

import unittest
from typing import Any

from describe_exit_snapshot import describe


def trace() -> dict[str, Any]:
    return dict(
        snapshot_complete=True,
        exit_observed=True,
        exit_goroutines=[
            dict(goroutine_id=1, frames=[dict(function="os.Exit"), dict(function="main.main")])
        ],
        stacks=[
            dict(
                trace_function="os.Exit",
                goroutine_id=1,
                observed_utc_ns="2000000",
                frames=[dict(function="os.Exit"), dict(function="main.main")],
            )
        ],
    )


class ExitSnapshotTests(unittest.TestCase):
    def test_complete_snapshot_without_cleanup_is_not_a_write_success_claim(self) -> None:
        out = describe(trace(), {})
        self.assertTrue(out["snapshot_usable"])
        self.assertFalse(out["pending_cleanup_observed"])
        self.assertIn("not proof", out["limit"])

    def test_incomplete_snapshot_is_inconclusive(self) -> None:
        value = trace()
        value["snapshot_complete"] = False
        self.assertIsNone(describe(value, {})["pending_cleanup_observed"])

    def test_duplicate_identity_is_inconclusive(self) -> None:
        value = trace()
        value["exit_goroutines"] *= 2
        self.assertFalse(describe(value, {})["snapshot_usable"])

    def test_unwind_error_is_inconclusive(self) -> None:
        value = trace()
        value["exit_goroutines"][0]["frames"][0]["unwind_error"] = "unavailable"
        self.assertFalse(describe(value, {})["snapshot_usable"])

    def test_missing_exit_marker_is_inconclusive(self) -> None:
        value = trace()
        value["stacks"] = []
        self.assertFalse(describe(value, {})["snapshot_usable"])

    def test_cleanup_is_reported_when_present(self) -> None:
        value = trace()
        value["exit_goroutines"].append(
            dict(goroutine_id=2, frames=[dict(function="crypto/tls.(*Conn).closeNotify")])
        )
        self.assertEqual(describe(value, {})["cleanup_goroutines"], [2])

    def test_exception_order_only_uses_observed_utc_receipts(self) -> None:
        events = dict(events=[dict(stage="ssl.unwrap.c_exception.shutdown", utc_ns=1000000)])
        self.assertTrue(describe(trace(), events)["exception_before_exit_receipt"])
        events["events"][0]["utc_ns"] = 3000000
        self.assertFalse(describe(trace(), events)["exception_before_exit_receipt"])


class InvalidExitMetadata(unittest.TestCase):
    def test_boolean_marker_identity_is_not_goroutine_one(self) -> None:
        value = trace()
        value["stacks"][0]["goroutine_id"] = True
        self.assertFalse(describe(value, {})["snapshot_usable"])

    def test_missing_function_is_inconclusive(self) -> None:
        value = trace()
        value["exit_goroutines"][0]["frames"][0]["function"] = None
        self.assertFalse(describe(value, {})["snapshot_usable"])
