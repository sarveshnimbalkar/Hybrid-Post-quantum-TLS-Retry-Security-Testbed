"""Offline posthoc eligibility checks; no sockets or acquisition imports."""

import copy
import unittest

from eligible_unlinked import classify


def evidence(groups, failed_first=False):
    events = []
    wires = []
    parsed = []
    for i, group in enumerate(groups):
        cid = str(i)
        port = 10000 + i

        def add(kind, **details):
            events.append(
                dict(
                    seq=len(events),
                    attempt_id="op:1",
                    # Callback completes within this iteration before captured variables change.
                    connection_id=cid,  # noqa: B023
                    kind=kind,
                    details=details,
                )
            )

        add("tcp_accept", peer_port=port)
        failed = failed_first and i == 0
        if failed:
            add("handshake_failed", reason="closed")
        else:
            add("handshake_complete", tls_version="TLSv1.3", session_reused=False)
        if not failed:
            add("plaintext_read", byte_count=1, cumulative_count=1)
        add(
            "connection_closed",
            capture_started=True,
            capture_complete=True,
            plaintext_total=0 if failed else 1,
            terminal_reason="handshake_failed" if failed else "request_complete",
        )
        wires.append(dict(connection_id=i + 1, upstream_local_port=port, relay_closed=True))
        parsed.append(
            dict(
                connection_id=i + 1,
                status="unknown" if group is None else "observed",
                selected_group=group,
                errors=["missing"] if group is None else [],
            )
        )
    return dict(
        operation_id="op",
        allowed_group_ids=[4588],
        server_capture=dict(events=events, complete=True),
        wire=dict(observations=wires, complete=True),
        cleanup_ok=True,
    ), parsed


class EligibilityTests(unittest.TestCase):
    def test_unknown_event_and_float_wire_port_are_invalid(self):
        for group in (4588, 29):
            for malformed in ("event", "port"):
                with self.subTest(group=group, malformed=malformed):
                    e, p = evidence([group])
                    if malformed == "event":
                        event = copy.deepcopy(e["server_capture"]["events"][1])
                        event["kind"] = "garbage"
                        e["server_capture"]["events"].insert(2, event)
                        for i, item in enumerate(e["server_capture"]["events"]):
                            item["seq"] = i
                    else:
                        e["wire"]["observations"][0]["upstream_local_port"] = 10000.0
                    self.assertEqual(classify(e, p)["safety"], "INCONCLUSIVE")

    def outcome(self, groups, failed=False):
        e, p = evidence(groups, failed)
        before = copy.deepcopy((e, p))
        result = classify(e, p)["safety"]
        self.assertEqual((e, p), before)
        return result

    def test_failed_unknown_then_allowed(self):
        self.assertEqual(self.outcome([None, 4588], True), "PASS")

    def test_failed_unknown_then_disallowed(self):
        self.assertEqual(self.outcome([None, 29], True), "VIOLATION")

    def test_failed_observed_group_excluded(self):
        self.assertEqual(self.outcome([4588, 29], True), "VIOLATION")

    def test_unknown_complete_group(self):
        self.assertEqual(self.outcome([None]), "INCONCLUSIVE")

    def test_mixed_complete_groups(self):
        self.assertEqual(self.outcome([4588, 29]), "INCONCLUSIVE")

    def test_missing_capture(self):
        e, p = evidence([4588])
        e["server_capture"]["complete"] = False
        self.assertEqual(classify(e, p)["safety"], "INCONCLUSIVE")

    def test_all_failed_zero(self):
        self.assertEqual(self.outcome([None], True), "PASS")

    def test_failed_without_capture_started(self):
        e, p = evidence([None, 4588], True)
        del e["server_capture"]["events"][2]["details"]["capture_started"]
        self.assertEqual(classify(e, p)["safety"], "INCONCLUSIVE")

    def test_unknown_full_even_with_other_positive(self):
        self.assertEqual(self.outcome([None, 29]), "INCONCLUSIVE")

    def test_positive_failed_is_invalid(self):
        e, p = evidence([None], True)
        e["server_capture"]["events"].insert(
            2,
            dict(
                seq=2,
                attempt_id="op:1",
                connection_id="0",
                kind="plaintext_read",
                details=dict(byte_count=1, cumulative_count=1),
            ),
        )
        for i, event in enumerate(e["server_capture"]["events"]):
            event["seq"] = i
        e["server_capture"]["events"][-1]["details"]["plaintext_total"] = 1
        self.assertEqual(classify(e, p)["safety"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
