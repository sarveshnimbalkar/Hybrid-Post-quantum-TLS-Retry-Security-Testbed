"""Exact execution outputs for decomposition-sensitive edge cases."""

import copy
import unittest

from .execution_v3 import validate_execution
from .test_execution_v3 import fixture


class ExecutionCharacterizationTests(unittest.TestCase):
    def assert_result(self, envelope, case, reasons):
        before = copy.deepcopy((envelope, case))
        self.assertEqual(
            validate_execution(envelope, case), dict(valid=not reasons, reasons=reasons)
        )
        self.assertEqual((envelope, case), before)

    def test_ordinal_failure_retains_preflight_reasons(self):
        e, c = fixture()
        e["server_capture"]["complete"] = False
        e["wire"]["complete"] = False
        e["cleanup_ok"] = False
        e["capability_events"].pop()
        e["wire"]["observations"][0]["connection_id"] = True
        self.assert_result(
            e,
            c,
            [
                "incomplete server capture",
                "incomplete wire capture",
                "incomplete cleanup",
                "connection or capability count mismatch",
                "invalid wire ordinal",
            ],
        )

    def test_shortest_zip_ignores_unpaired_connection_details(self):
        e, c = fixture()
        e["capability_events"] = []
        e["server_capture"]["events"][0]["details"] = None
        self.assert_result(e, c, ["connection or capability count mismatch"])

    def test_missing_responses_are_accepted(self):
        e, c = fixture(("S", "5"))
        self.assert_result(e, c, [])

    def test_missing_listener_restarts_none_sentinel(self):
        e, c = fixture(("S", "S"))
        e["capability_events"][0].pop("listener_port")
        self.assert_result(e, c, ["connection 1: invalid capability listener port"])

    def test_connection_reason_order(self):
        e, c = fixture(("S",))
        e["server_capture"]["events"][0]["details"] = None
        e["server_capture"]["events"][0]["attempt_id"] = None
        o = e["wire"]["observations"][0]
        o.update(relay_closed=False, script_event="D", fault={})
        e["capability_events"][0].update(
            accept_index=True, attempt_id="other", server_mode="classical", listener_port=0
        )
        self.assert_result(
            e,
            c,
            [
                "connection 1: invalid or repeated server peer port",
                "connection 1: server peer order mismatch",
                "connection 1: server attempt mismatch",
                "connection 1: relay capture not closed",
                "connection 1: script event mismatch",
                "connection 1: unexpected or missing fault journal",
                "connection 1: capability accept ordinal mismatch",
                "connection 1: capability attempt mismatch",
                "connection 1: server capability schedule mismatch",
                "connection 1: invalid capability listener port",
            ],
        )

    def test_duplicate_identity_reason_order(self):
        e, c = fixture(("S", "S"))
        e["server_capture"]["events"][1].update(
            connection_id="server:1", details=dict(peer_port=40001)
        )
        self.assert_result(
            e,
            c,
            [
                "connection 2: invalid server connection ID",
                "connection 2: invalid or repeated server peer port",
                "connection 2: server peer order mismatch",
            ],
        )
