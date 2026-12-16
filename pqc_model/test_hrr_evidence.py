"""HRR key-share selection must agree with a recorded final ServerHello."""

import unittest

from .evaluate_v1 import compare_execution
from .evidence_v1 import assess, validate_bundle
from .model_v1 import predict
from .report_v1 import per_connection_assess
from .test_contract_v1 import golden_case


class HRREvidenceTests(unittest.TestCase):
    def test_conflicting_selected_and_final_groups_cannot_establish_pass(self):
        # This fails if either classifier ignores a contradictory HRR selection.
        for case, selected_groups in (
            ("E01_hybrid_complete", (0, 29, 65535)),
            ("compat_classical_complete", (0, 4588, 65535)),
        ):
            for selected in selected_groups:
                bundle = golden_case(case)["bundle"]
                bundle["attempts"][0]["wire"]["observations"][0].update(
                    hrr=True, hrr_requested_group_id=selected
                )
                # Keep explicit nested scopes for fixture and patch lifetimes.
                with self.subTest(case=case, selected=selected, boundary="schema"):  # noqa: SIM117
                    with self.assertRaises(ValueError):
                        validate_bundle(bundle)
                for observer in (assess, per_connection_assess):
                    with self.subTest(case=case, selected=selected, observer=observer.__name__):
                        result = observer(bundle)
                        self.assertEqual(result["safety"], "INCONCLUSIVE")
                        self.assertNotEqual(result["completion"], "completed")

    def test_cookie_only_and_matching_hrr_preserve_valid_completion(self):
        # Cookie-only HRR does not select a group; blanket HRR rejection is wrong.
        for case, final_group in (("E01_hybrid_complete", 4588), ("compat_classical_complete", 29)):
            for selected in (None, final_group):
                bundle = golden_case(case)["bundle"]
                bundle["attempts"][0]["wire"]["observations"][0].update(
                    hrr=True, hrr_requested_group_id=selected
                )
                for observer in (assess, per_connection_assess):
                    with self.subTest(case=case, selected=selected, observer=observer.__name__):
                        result = observer(bundle)
                        self.assertEqual(result["safety"], "PASS")
                        self.assertEqual(result["completion"], "completed")
                        self.assertEqual(result["delivery"], "complete")

    def test_hrr_before_failed_handshake_does_not_require_a_final_group(self):
        bundle = golden_case("closed_zero_receipt")["bundle"]
        bundle["attempts"][0]["wire"]["observations"][0].update(hrr=True, hrr_requested_group_id=29)
        for observer in (assess, per_connection_assess):
            with self.subTest(observer=observer.__name__):
                result = observer(bundle)
                self.assertEqual(result["safety"], "PASS")
                self.assertEqual(result["delivery"], "zero")
                self.assertNotEqual(result["completion"], "completed")

    def test_execution_comparison_rejects_contradictory_hrr_evidence(self):
        bundle = golden_case()["bundle"]
        prediction = predict({"case_id": "HS", "tokens": ["HS"]}, bundle["policy"], "guarded-v1")
        self.assertTrue(compare_execution(prediction, bundle)["matches"])
        bundle["attempts"][0]["wire"]["observations"][0].update(hrr=True, hrr_requested_group_id=29)
        result = compare_execution(prediction, bundle)
        self.assertFalse(result["matches"])
        self.assertTrue(result["mismatches"])


if __name__ == "__main__":
    unittest.main()
