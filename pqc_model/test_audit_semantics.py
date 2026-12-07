"""Adversarial offline evidence controls; these do not execute TLS transfers."""

import unittest

from .evidence_v1 import assess
from .report_v1 import per_connection_assess
from .test_contract_v1 import golden_case

OBSERVERS = (assess, per_connection_assess)


class AuditSemanticsTests(unittest.TestCase):
    def assert_inconclusive(self, bundle, delivery="unknown"):
        for observer in OBSERVERS:
            with self.subTest(observer=observer.__name__):
                result = observer(bundle)
                self.assertEqual(result["safety"], "INCONCLUSIVE")
                self.assertEqual(result["delivery"], delivery)
                self.assertNotEqual(result["completion"], "completed")
                self.assertTrue(result["reasons"])

    def test_zero_capture_flags_do_not_override_failed_or_impossible_closure(self):
        for reason in ("timeout", "error", "request_complete", "handshake_failed"):
            with self.subTest(reason=reason):
                bundle = golden_case("closed_zero_receipt")["bundle"]
                events = bundle["attempts"][0]["server"]["events"]
                events[1].update(
                    kind="handshake_complete",
                    details={"tls_version": "TLSv1.3", "session_reused": False},
                )
                events[-1]["details"]["terminal_reason"] = reason
                self.assert_inconclusive(bundle)

    def test_successful_request_cannot_close_as_failed_handshake(self):
        bundle = golden_case()["bundle"]
        bundle["attempts"][0]["server"]["events"][-1]["details"]["terminal_reason"] = (
            "handshake_failed"
        )
        self.assert_inconclusive(bundle)

    def test_actual_disallowed_group_survives_different_configured_group(self):
        bundle = golden_case("E02_seeded_classical_strict")["bundle"]
        self.change_requested_group(bundle, "X25519MLKEM768")
        for observer in OBSERVERS:
            with self.subTest(observer=observer.__name__):
                result = observer(bundle)
                self.assertEqual(result["safety"], "VIOLATION")
                self.assertEqual(result["delivery"], "complete")
                self.assertEqual(result["completion"], "completed")
                self.assertTrue(any("configured request" in reason for reason in result["reasons"]))

    def test_actual_allowed_group_retains_pass_with_configuration_warning(self):
        bundle = golden_case()["bundle"]
        self.change_requested_group(bundle, "X25519")
        for observer in OBSERVERS:
            with self.subTest(observer=observer.__name__):
                result = observer(bundle)
                self.assertEqual(result["safety"], "PASS")
                self.assertEqual(result["delivery"], "complete")
                self.assertEqual(result["completion"], "completed")
                self.assertTrue(any("configured request" in reason for reason in result["reasons"]))

    @staticmethod
    def change_requested_group(bundle, group):
        bundle["attempts"][0]["requested_groups"] = [group]
        plan = next(
            event for event in bundle["controller_events"] if event["kind"] == "attempt_planned"
        )
        plan["details"]["requested_groups"] = [group]

    def test_hrr_requested_group_requires_hrr_observation(self):
        bundle = golden_case()["bundle"]
        observation = bundle["attempts"][0]["wire"]["observations"][0]
        observation.update(hrr=False, hrr_requested_group_id=29)
        self.assert_inconclusive(bundle)

    def test_distinct_relay_and_server_namespaces_remain_valid(self):
        bundle = golden_case()["bundle"]
        attempt = bundle["attempts"][0]
        self.assertNotEqual(
            attempt["server"]["events"][0]["connection_id"],
            attempt["wire"]["observations"][0]["connection_id"],
        )
        for observer in OBSERVERS:
            with self.subTest(observer=observer.__name__):
                result = observer(bundle)
                self.assertEqual(result["safety"], "PASS")
                self.assertEqual(result["completion"], "completed")


if __name__ == "__main__":
    unittest.main()
