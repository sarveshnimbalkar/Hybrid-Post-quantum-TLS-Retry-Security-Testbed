"""Execution eligibility is independent of delivery and policy classification."""

import copy
import unittest

from .execution_v3 import validate_execution


def fixture(script=("R", "D", "S"), profile="hybrid-off"):
    case = dict(script=list(script), cap_profile=profile, after_connections=1)
    events, observations, caps = [], [], []
    for i, token in enumerate(script, 1):
        events.append(
            dict(
                kind="tcp_accept",
                connection_id=f"server:{i}",
                attempt_id="op:1",
                details=dict(peer_port=40000 + i),
            )
        )
        fault = None
        if token in ("R", "D"):
            fault = dict(
                attempt_id="op:1",
                connection_id=i,
                token=token,
                # Scenario tokens describe synthetic faults, not credentials.
                direction="client_to_server" if token == "R" else "server_to_client",  # noqa: S105
                trigger_index=1,
                trigger_seen=True,
                action_applied=True,
                held_bytes=123,
                forwarded_trigger_bytes=0,
                error=None,
            )
        resets = (
            [
                dict(side=s, linger_set=True, close_returned=True, error=None)
                for s in ("client", "upstream")
            ]
            # Scenario tokens describe synthetic faults, not credentials.
            if token == "R"  # noqa: S105
            else []
        )
        observations.append(
            dict(
                connection_id=i,
                upstream_local_port=40000 + i,
                script_event=token,
                fault=fault,
                reset_outcomes=resets,
                relay_closed=True,
            )
        )
        classical = (profile == "hybrid-off" and i > 1) or (profile == "hybrid-on" and i <= 1)
        caps.append(
            dict(
                attempt_id="op:1",
                accept_index=i,
                server_mode="classical" if classical else "both",
                listener_port=4444,
            )
        )
    return dict(
        schema="operation-evidence/v3",
        operation_id="op",
        cleanup_ok=True,
        server_capture=dict(events=events, complete=True),
        wire=dict(observations=observations, complete=True),
        capability_events=caps,
    ), case


class ExecutionV3Tests(unittest.TestCase):
    def test_realistic_scripts_and_schedule_accept(self):
        for profile in ("stable-both", "hybrid-off", "hybrid-on"):
            e, c = fixture(profile=profile)
            before = copy.deepcopy(e)
            self.assertEqual(validate_execution(e, c), dict(valid=True, reasons=[]))
            self.assertEqual(e, before)

    def test_journal_mutations_reject(self):
        for key, value in [
            ("token", "D"),
            ("direction", "server_to_client"),
            ("trigger_index", 2),
            ("trigger_index", True),
            ("trigger_seen", False),
            ("action_applied", False),
            ("held_bytes", 0),
            ("held_bytes", True),
            ("forwarded_trigger_bytes", 1),
            ("forwarded_trigger_bytes", False),
            ("error", "missed"),
            ("attempt_id", "other"),
            ("connection_id", 2),
            ("connection_id", True),
        ]:
            with self.subTest(key=key, value=value):
                e, c = fixture()
                e["wire"]["observations"][0]["fault"][key] = value
                self.assertFalse(validate_execution(e, c)["valid"])

    def test_missing_journals_and_wrong_script_event_reject(self):
        for token in ("R", "D"):
            for field, value in [("fault", None), ("script_event", "S")]:
                e, c = fixture((token,))
                e["wire"]["observations"][0][field] = value
                self.assertFalse(validate_execution(e, c)["valid"])
        e, c = fixture(("S",))
        e["wire"]["observations"][0]["fault"] = {}
        self.assertFalse(validate_execution(e, c)["valid"])

    def test_reset_requires_both_successful_socket_outcomes(self):
        for mutate in [
            lambda r: r.pop(),
            lambda r: r[0].update(side="upstream"),
            lambda r: r[0].update(linger_set=False),
            lambda r: r[0].update(close_returned=False),
            lambda r: r[1].update(error="failed"),
        ]:
            e, c = fixture()
            mutate(e["wire"]["observations"][0]["reset_outcomes"])
            self.assertFalse(validate_execution(e, c)["valid"])

    def test_connection_and_capability_mutations_reject(self):
        mutations = [
            lambda e: e.pop("capability_events"),
            lambda e: e["capability_events"].pop(),
            lambda e: e["capability_events"][1].update(accept_index=1),
            lambda e: e["capability_events"][0].update(accept_index=True),
            lambda e: e["capability_events"][0].update(attempt_id="other"),
            lambda e: e["capability_events"][1].update(server_mode="both"),
            lambda e: e["capability_events"][1].update(listener_port=5555),
            lambda e: e["capability_events"][0].update(listener_port=True),
            lambda e: e["wire"]["observations"][0].update(connection_id=2),
            lambda e: e["wire"]["observations"][0].update(connection_id=True),
            lambda e: e["wire"]["observations"][0].update(upstream_local_port=1),
            lambda e: e["wire"]["observations"][0].update(relay_closed=False),
            lambda e: e["server_capture"]["events"][0].update(attempt_id="other"),
            lambda e: e["server_capture"]["events"].pop(),
            lambda e: e["server_capture"].update(complete=False),
            lambda e: e["wire"].update(complete=False),
            lambda e: e.update(cleanup_ok=False),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                e, c = fixture()
                mutation(e)
                self.assertFalse(validate_execution(e, c)["valid"])

    def test_ordinals_sort_but_accept_order_must_match(self):
        e, c = fixture()
        e["wire"]["observations"].reverse()
        self.assertTrue(validate_execution(e, c)["valid"])
        e["server_capture"]["events"].reverse()
        self.assertFalse(validate_execution(e, c)["valid"])

    def test_bad_inputs_fail_closed(self):
        for value in (None, [], {}, True):
            e, c = fixture()
            self.assertFalse(validate_execution(value, c)["valid"])
            self.assertFalse(validate_execution(e, value)["valid"])
        for field in ("server_capture", "wire", "capability_events"):
            for value in (None, True, {}, [None]):
                e, c = fixture()
                e[field] = value
                self.assertFalse(validate_execution(e, c)["valid"])

    def test_bounds_and_absent_fields_fail_closed(self):
        for key, value in [
            ("script", []),
            ("script", ["R"] * 4),
            ("script", ["unknown"]),
            ("after_connections", True),
            ("after_connections", 0),
            ("cap_profile", "unknown"),
        ]:
            e, c = fixture()
            c[key] = value
            self.assertFalse(validate_execution(e, c)["valid"])
        e, c = fixture()
        e["wire"]["observations"][0]["fault"].pop("error")
        self.assertFalse(validate_execution(e, c)["valid"])
        e, c = fixture(("S",))
        e["wire"]["observations"][0].pop("fault")
        self.assertFalse(validate_execution(e, c)["valid"])

    def test_default_script_tail_is_success(self):
        e, c = fixture(("S", "S", "S"))
        c["script"] = ["S"]
        self.assertTrue(validate_execution(e, c)["valid"])

    def test_recorded_response_matches_success_or_http_error_script(self):
        for token, status in [("S", 200), ("5", 503)]:
            e, c = fixture((token,))
            e["server_capture"]["events"].append(
                dict(kind="response_written", connection_id="server:1", details=dict(status=status))
            )
            self.assertTrue(validate_execution(e, c)["valid"])
            e["server_capture"]["events"][-1]["details"]["status"] = 503 if status == 200 else 200
            self.assertFalse(validate_execution(e, c)["valid"])
