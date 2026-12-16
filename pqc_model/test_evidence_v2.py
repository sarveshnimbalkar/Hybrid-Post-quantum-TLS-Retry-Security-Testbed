"""Offline mutation checks; synthetic witnesses are not live TLS results."""

import copy
import unittest

from .evidence_v2 import assess
from .test_contract_v1 import golden_case


def envelope(status=200):
    b = golden_case()["bundle"]
    a = b["attempts"][0]
    a["client"]["http_status"] = status
    for e in a["server"]["events"]:
        if e["kind"] == "response_written":
            e["details"]["status"] = status
    return dict(
        schema="experiment/v2",
        case=dict(
            case_id="synthetic",
            tokens=["HS" if status == 200 else "H5"],
            cap_profile="stable-both",
            offer_profile="direct",
            after_connections=1,
        ),
        arm="guarded-v2",
        policy_name="strict",
        bundle=b,
        trace=[
            dict(
                ordinal=1,
                token="HS" if status == 200 else "H5",
                server_mode="both",
                offered_groups=["X25519MLKEM768"],
                client_hellos=[dict(supported_groups=[4588], key_share_groups=[4588])],
                clienthello_errors=[],
                tcp_accepts=1,
            )
        ],
    )


class EvidenceV2Tests(unittest.TestCase):
    def test_success(self):
        v = assess(envelope())
        self.assertEqual(
            (v["safety"], v["completion"], v["delivery"]), ("PASS", "completed", "positive")
        )
        self.assertEqual(v["accepted_copies"], 1)

    def test_503_is_positive_http_error(self):
        v = assess(envelope(503))
        self.assertEqual(
            (v["safety"], v["completion"], v["accepted_copies"]), ("PASS", "http_error", 1)
        )
        self.assertFalse(v["duplicate_delivery"])

    def test_missing_lifecycle_is_inconclusive(self):
        e = envelope()
        e["bundle"]["controller_events"] = [
            x for x in e["bundle"]["controller_events"] if x["kind"] != "transfer_started"
        ]
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_transcript_mutations(self):
        for key, value in [("supported_groups", [29]), ("key_share_groups", [29])]:
            e = envelope()
            e["trace"][0]["client_hellos"][0][key] = value
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_trace_accept_count_is_verified(self):
        e = envelope()
        e["trace"][0]["tcp_accepts"] = 0
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_unknown_schema_and_predictions_rejected(self):
        for mutation in ({"schema": "experiment/v1"}, {"prediction": {}}):
            e = envelope()
            e.update(mutation)
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")


def repeated_503():
    from .policy import canonical_hash, make_policy

    e = envelope(503)
    b = e["bundle"]
    old = b["policy"]["policy_id"]
    b["policy"] = make_policy(max_attempts=2)
    b["operation"]["policy_id"] = b["policy"]["policy_id"]
    for endpoint in b["registry"]["endpoints"]:
        endpoint["policy_ids"] = [
            b["policy"]["policy_id"] if p == old else p for p in endpoint["policy_ids"]
        ]
    b["operation"]["registry_sha256"] = canonical_hash(b["registry"])
    a = copy.deepcopy(b["attempts"][0])
    oldaid = a["attempt_id"]
    newaid = oldaid[:-1] + "2"
    a["attempt_id"] = newaid
    a["ordinal"] = 2
    for source in (a["server"]["events"], a["wire"]["observations"]):
        for item in source:
            if "attempt_id" in item:
                item["attempt_id"] = newaid
            if item.get("connection_id"):
                item["connection_id"] = item["connection_id"].replace(oldaid, newaid)
    b["attempts"].append(a)
    first = b["controller_events"][:3]
    second = copy.deepcopy(b["controller_events"])
    for i, item in enumerate(second, 3):
        item.update(seq=i, monotonic_ns=1000 + i, attempt_id=newaid)
    b["controller_events"] = first + second
    t = copy.deepcopy(e["trace"][0])
    t["ordinal"] = 2
    e["trace"].append(t)
    e["case"]["tokens"] = ["H5", "H5"]
    return e


class ResendTests(unittest.TestCase):
    def test_reference_records_duplicate_delivery(self):
        e = repeated_503()
        e["arm"] = "http503-reference-v2"
        v = assess(e)
        self.assertEqual(v["safety"], "PASS", v["reasons"])
        self.assertEqual(v["completion"], "http_error")
        self.assertEqual(v["accepted_copies"], 2)
        self.assertTrue(v["duplicate_delivery"])

    def test_guard_and_failstop_reject_same_resend(self):
        for arm in ("guarded-v2", "seeded-unguarded-v2", "fail-stop-v2"):
            e = repeated_503()
            e["arm"] = arm
            v = assess(e)
            self.assertEqual(v["safety"], "INCONCLUSIVE", v["reasons"])
            self.assertTrue(v["duplicate_delivery"])

    def test_reference_rejects_retry_after_success(self):
        e = repeated_503()
        e["arm"] = "http503-reference-v2"
        a = e["bundle"]["attempts"][0]
        a["client"]["http_status"] = 200
        for event in a["server"]["events"]:
            if event["kind"] == "response_written":
                event["details"]["status"] = 200
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_incomplete_witness_does_not_authorize_reference(self):
        e = repeated_503()
        e["arm"] = "http503-reference-v2"
        e["bundle"]["attempts"][0]["capture_complete"] = False
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")


class HRRAndSafetyTests(unittest.TestCase):
    def test_legitimate_offered_group_switch(self):
        from .policy import canonical_hash, make_policy

        e = envelope()
        b = e["bundle"]
        old = b["policy"]["policy_id"]
        b["policy"] = make_policy(allow_classical=True)
        b["operation"]["policy_id"] = b["policy"]["policy_id"]
        for endpoint in b["registry"]["endpoints"]:
            endpoint["policy_ids"] = [
                b["policy"]["policy_id"] if p == old else p for p in endpoint["policy_ids"]
            ]
        b["operation"]["registry_sha256"] = canonical_hash(b["registry"])
        e["policy_name"] = "compat"
        e["case"].update(tokens=["CS"], offer_profile="hrr-probe")
        a = b["attempts"][0]
        a["requested_groups"] = ["X25519MLKEM768", "X25519"]
        b["controller_events"][0]["details"]["requested_groups"] = list(a["requested_groups"])
        a["wire"]["observations"][0].update(hrr=True, hrr_requested_group_id=4588)
        t = e["trace"][0]
        t.update(
            # Scenario tokens describe synthetic faults, not credentials.
            token="CS",  # noqa: S106
            offered_groups=["X25519", "X25519MLKEM768"],
            client_hellos=[
                dict(supported_groups=[29, 4588], key_share_groups=[29]),
                dict(supported_groups=[29, 4588], key_share_groups=[4588]),
            ],
        )
        self.assertEqual(assess(e)["safety"], "PASS", assess(e)["reasons"])
        t["client_hellos"][1]["key_share_groups"] = [29]
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_violation_witness_survives_unrelated_lifecycle_problem(self):
        e = envelope()
        e["bundle"] = golden_case("E02_seeded_classical_strict")["bundle"]
        e["arm"] = "seeded-unguarded-v2"
        e["case"]["tokens"] = ["CS"]
        e["trace"][0].update(
            # Scenario tokens describe synthetic faults, not credentials.
            token="CS",  # noqa: S106
            offered_groups=["X25519"],
            client_hellos=[dict(supported_groups=[29], key_share_groups=[29])],
        )
        e["bundle"]["controller_events"] = [
            x for x in e["bundle"]["controller_events"] if x["kind"] != "attempt_finished"
        ]
        self.assertEqual(assess(e)["safety"], "VIOLATION")


def compat_switch_envelope():
    from .policy import canonical_hash, make_policy

    e = envelope()
    b = e["bundle"]
    old = b["policy"]["policy_id"]
    b["policy"] = make_policy(allow_classical=True)
    b["operation"]["policy_id"] = b["policy"]["policy_id"]
    for endpoint in b["registry"]["endpoints"]:
        endpoint["policy_ids"] = [
            b["policy"]["policy_id"] if p == old else p for p in endpoint["policy_ids"]
        ]
    b["operation"]["registry_sha256"] = canonical_hash(b["registry"])
    e["policy_name"] = "compat"
    e["case"].update(tokens=["CS"], offer_profile="hrr-probe")
    a = b["attempts"][0]
    a["requested_groups"] = ["X25519MLKEM768", "X25519"]
    b["controller_events"][0]["details"]["requested_groups"] = list(a["requested_groups"])
    e["trace"][0].update(
        # Scenario tokens describe synthetic faults, not credentials.
        token="CS",  # noqa: S106
        offered_groups=["X25519", "X25519MLKEM768"],
        client_hellos=[dict(supported_groups=[29, 4588], key_share_groups=[29])],
    )
    return e


class FinalReviewTests(unittest.TestCase):
    def test_no_hrr_final_group_requires_actual_initial_share(self):
        e = compat_switch_envelope()
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_trace_cannot_embed_prediction_or_unknown_fields(self):
        e = envelope()
        e["trace"][0]["prediction"] = {"safety": "PASS"}
        self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")

    def test_malformed_trace_values_return_inconclusive(self):
        for value in (None, [], {"offered_groups": [[1]]}, {"client_hellos": [None]}):
            e = envelope()
            if isinstance(value, dict):
                e["trace"][0].update(value)
            else:
                e["trace"][0] = value
            self.assertEqual(assess(e)["safety"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
