"""Mutation tests for operation-wide measurement classification."""

import copy
import unittest

from .evidence_v3 import assess, capability_admission


def envelope(groups=(4588, 4588), status=200):
    events, observations = [], []
    digest = "a" * 64
    for i, group in enumerate(groups):

        def emit(kind, **details):
            events.append(
                dict(
                    seq=len(events),
                    monotonic_ns=len(events) + 1,
                    attempt_id="op:1",
                    # Callback completes within this iteration before captured variables change.
                    connection_id=f"server:{i}",  # noqa: B023
                    kind=kind,
                    details=details,
                )
            )

        emit("tcp_accept", peer_port=40000 + i)
        emit("handshake_complete", tls_version="TLSv1.3", session_reused=False)
        emit("plaintext_read", byte_count=100, cumulative_count=100, plaintext_sha256="b" * 64)
        emit("body_received", byte_count=12, payload_sha256=digest)
        emit("request_accepted", operation_id="op", payload_sha256=digest)
        emit("response_written", status=status, operation_id="op", payload_sha256=digest)
        emit(
            "connection_closed",
            capture_started=True,
            capture_complete=True,
            plaintext_total=100,
            terminal_reason="request_complete",
        )
        observations.append(
            dict(
                connection_id=i + 1,
                upstream_local_port=40000 + i,
                relay_closed=True,
                errors=[],
                serverhello_seen=True,
                group_id=group,
                client_hellos=[dict(supported_groups=[group], key_share_groups=[group])],
                group="ignored diagnostic label",
                hrr=False,
                hrr_requested_group_id=None,
            )
        )
    return dict(
        schema="operation-evidence/v3",
        operation_id="op",
        payload_sha256=digest,
        allowed_group_ids=[4588],
        server_capture=dict(events=events, complete=True),
        wire=dict(observations=observations, complete=True),
        cleanup_ok=True,
        client_invocations=[],
    )


class EvidenceV3Tests(unittest.TestCase):
    def test_numeric_group_flip_cannot_erase_classical_violation(self):
        e = envelope((29,))
        self.assertEqual(assess(e)["safety"], "VIOLATION")
        e["wire"]["observations"][0]["group_id"] = 4588
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_foreign_attempts_cannot_supply_safe_or_violating_witnesses(self):
        for group in (4588, 29):
            e = envelope((group,))
            for event in e["server_capture"]["events"]:
                event["attempt_id"] = "foreign:1"
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")
            self.assertFalse(capability_admission([e], (group,))["admitted"])

    def test_nonresumption_flag_requires_exact_false(self):
        for value in (0, 1, None, "false", [], {}):
            e = envelope((4588,))
            e["server_capture"]["events"][1]["details"]["session_reused"] = value
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE", repr(value))

    def test_missing_malformed_and_inconsistent_client_hello_cannot_pass(self):
        for hellos in (
            None,
            [],
            [None],
            [{}],
            [dict(supported_groups=[True], key_share_groups=[True])],
            [dict(supported_groups=[4588], key_share_groups=[29])],
            [dict(supported_groups=[4588, 4588], key_share_groups=[4588])],
        ):
            e = envelope((4588,))
            e["wire"]["observations"][0]["client_hellos"] = hellos
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE", repr(hellos))

    def test_valid_hrr_switch_is_allowed_but_contradictory_switch_is_not(self):
        e = envelope((4588,))
        w = e["wire"]["observations"][0]
        w.update(
            hrr=True,
            hrr_requested_group_id=4588,
            client_hellos=[
                dict(supported_groups=[29, 4588], key_share_groups=[29]),
                dict(supported_groups=[29, 4588], key_share_groups=[4588]),
            ],
        )
        self.assertEqual(assess(e)["safety"], "PASS")
        w["client_hellos"][1]["key_share_groups"] = [29]
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_multiple_connections_are_independently_correlated(self):
        result = assess(envelope())
        self.assertEqual(result["safety"], "PASS")
        self.assertEqual(result["accepted_copies"], 2)
        self.assertTrue(result["duplicate_delivery"])
        self.assertEqual(result["completion"], "completed")

    def test_disallowed_plaintext_survives_missing_other_connection(self):
        e = envelope((29, 4588))
        e["wire"]["observations"].pop()
        self.assertEqual(assess(e)["safety"], "VIOLATION")

    def test_mutations_never_pass(self):
        mutations = [
            lambda e: e["server_capture"].update(complete=False),
            lambda e: e["wire"].update(complete=False),
            lambda e: e.update(cleanup_ok=False),
            lambda e: e["wire"]["observations"][0].update(upstream_local_port=1),
            lambda e: e["wire"]["observations"][0].update(group_id=True),
            lambda e: e["server_capture"]["events"][2]["details"].update(cumulative_count=101),
            lambda e: e["server_capture"]["events"][-1]["details"].update(plaintext_total=0),
            lambda e: e["server_capture"]["events"].pop(),
            lambda e: e["wire"]["observations"].append(copy.deepcopy(e["wire"]["observations"][0])),
            lambda e: e["server_capture"]["events"][4]["details"].update(payload_sha256="c" * 64),
            lambda e: e["server_capture"]["events"][1]["details"].update(session_reused=True),
        ]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                e = envelope()
                mutation(e)
                self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_missing_capture_is_unknown_not_zero(self):
        e = envelope()
        e["server_capture"] = dict(events=[], complete=False)
        self.assertEqual(assess(e)["delivery"], "unknown")

    def test_zero_failed_handshake_requires_closed_preparser_capture(self):
        e = envelope((4588,))
        ev = e["server_capture"]["events"]
        ev[:] = [ev[0], ev[-1]]
        ev.insert(
            1,
            dict(
                seq=1,
                monotonic_ns=2,
                attempt_id="op:1",
                connection_id="server:0",
                kind="handshake_failed",
                details={"reason": "reset"},
            ),
        )
        for i, x in enumerate(ev):
            x["seq"] = i
            x["monotonic_ns"] = i + 1
        ev[-1]["details"].update(plaintext_total=0, terminal_reason="handshake_failed")
        e["wire"]["observations"][0].update(serverhello_seen=False, group_id=None)
        self.assertEqual(assess(e)["delivery"], "zero")
        self.assertEqual(assess(e)["safety"], "PASS")

    def test_http_error_is_distinct_from_delivery_and_safety(self):
        r = assess(envelope(status=503))
        self.assertEqual(
            (r["safety"], r["completion"], r["delivery"]), ("PASS", "http_error", "complete")
        )

    def test_positive_partial_plaintext_on_disallowed_group_is_violation(self):
        e = envelope((29,))
        ev = e["server_capture"]["events"]
        ev[:] = [
            x
            for x in ev
            if x["kind"] not in ("body_received", "request_accepted", "response_written")
        ]
        for i, x in enumerate(ev):
            x["seq"] = i
        ev[-1]["details"].update(capture_complete=False, terminal_reason="timeout")
        e["server_capture"]["complete"] = False
        r = assess(e)
        self.assertEqual(r["safety"], "VIOLATION")
        self.assertEqual(r["delivery"], "partial")

    def test_bad_envelopes_do_not_raise_or_claim_zero(self):
        for value in (
            None,
            [],
            {},
            dict(schema="operation-evidence/v3"),
            {"allowed_group_ids": [True]},
        ):
            r = assess(value)
            self.assertEqual(r["safety"], "INCONCLUSIVE")
            self.assertEqual(r["delivery"], "unknown")

    def test_admission_requires_actual_success_for_each_group(self):
        e = envelope((4588, 29))
        e["allowed_group_ids"] = [4588, 29]
        self.assertTrue(capability_admission([e])["admitted"])
        self.assertFalse(capability_admission([envelope()])["admitted"])
        e["wire"]["observations"][1]["group_id"] = True
        self.assertFalse(capability_admission([e])["admitted"])

    def test_input_is_not_mutated(self):
        e = envelope()
        before = copy.deepcopy(e)
        assess(e)
        self.assertEqual(e, before)

    def test_prehandshake_capture_and_boolean_count_are_rejected(self):
        for mutate in (
            lambda ev: ev[1]["details"].update(tls_version="TLSv1.2"),
            lambda ev: ev[2]["details"].update(byte_count=1, cumulative_count=True),
            lambda ev: ev[1].update(seq=1000),
        ):
            e = envelope((4588,))
            mutate(e["server_capture"]["events"])
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_no_complete_operation_when_capture_is_empty(self):
        e = envelope(())
        r = assess(e)
        self.assertEqual((r["safety"], r["delivery"]), ("INCONCLUSIVE", "unknown"))

    def test_malformed_unrelated_event_does_not_erase_violation(self):
        e = envelope((29,))
        e["server_capture"]["events"].append(None)
        self.assertEqual(assess(e)["safety"], "VIOLATION")

    def test_impossible_lifecycle_is_not_pass(self):
        e = envelope((4588,))
        ev = e["server_capture"]["events"]
        ev[1], ev[0] = ev[0], ev[1]
        for i, event in enumerate(ev):
            event["seq"] = i
            event["monotonic_ns"] = i + 1
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_arbitrary_bad_metadata_stays_bounded(self):
        for value in (None, True, [], {}, "bad"):
            for target, key in (
                ("event", "peer_port"),
                ("wire", "upstream_local_port"),
                ("wire", "group_id"),
            ):
                e = envelope()
                d = (
                    e["server_capture"]["events"][0]["details"]
                    if target == "event"
                    else e["wire"]["observations"][0]
                )
                d[key] = value
                self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_boolean_cumulative_count_is_not_an_integer_witness(self):
        e = envelope((4588,))
        ev = e["server_capture"]["events"]
        ev[2]["details"].update(byte_count=1, cumulative_count=True)
        ev[3]["details"]["byte_count"] = 1
        ev[-1]["details"]["plaintext_total"] = 1
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_impossible_handshake_before_tcp_accept_is_not_positive_witness(self):
        e = envelope((29,))
        ev = e["server_capture"]["events"]
        ev[0], ev[1] = ev[1], ev[0]
        for i, event in enumerate(ev):
            event["seq"] = i
            event["monotonic_ns"] = i + 1
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_bad_capability_requirements_do_not_raise(self):
        for required in (None, True, 29, {}, [True]):
            self.assertFalse(capability_admission([], required)["admitted"])

    def test_failed_handshake_close_contradicts_successful_handshake_and_plaintext(self):
        e = envelope((4588,))
        e["server_capture"]["events"][-1]["details"]["terminal_reason"] = "handshake_failed"
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")
