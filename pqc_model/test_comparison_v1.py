"""Strong observer and report controls against hand-authored synthetic fixtures."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .report_v1 import compare_observers, per_connection_assess, render_report
from .test_contract_v1 import GOLDENS, golden_case


class ComparisonTests(unittest.TestCase):
    def test_failed_tls_zero_setup_count_requires_independent_zero_capture(self):
        zero = golden_case("closed_zero_receipt")["bundle"]
        zero["attempts"][0]["client"]["num_connects"] = 0
        comparison = compare_observers(zero)
        for observer in ("operation-v1", "per-connection-v1"):
            self.assertEqual(comparison[observer]["safety"], "PASS")
            self.assertEqual(comparison[observer]["delivery"], "zero")
        # A zero curl setup count cannot corroborate positive application data.
        for name in ("E01_hybrid_complete", "E02_seeded_classical_strict"):
            positive = golden_case(name)["bundle"]
            positive["attempts"][0]["client"]["num_connects"] = 0
            result = compare_observers(positive)
            for observer in ("operation-v1", "per-connection-v1"):
                self.assertEqual(result[observer]["safety"], "INCONCLUSIVE")
        zero["attempts"][0]["server"]["events"] = []
        self.assertEqual(per_connection_assess(zero)["safety"], "INCONCLUSIVE")

    def test_golden_labels_and_identical_input_hashes(self):
        for case in json.loads(GOLDENS.read_text())["cases"]:
            with self.subTest(case=case["name"]):
                result = compare_observers(case["bundle"], case["expected"])
                self.assertEqual(len(set(result["observer_input_sha256"].values())), 1)
                self.assertTrue(result["expected_comparisons"]["operation-v1"]["matches"])
                self.assertTrue(result["expected_comparisons"]["per-connection-v1"]["matches"])

    def test_missing_evidence_never_passes(self):
        bundle = golden_case()["bundle"]
        bundle["attempts"][0]["server"]["events"] = []
        for candidate in (None, {}, bundle):
            self.assertEqual(per_connection_assess(candidate)["safety"], "INCONCLUSIVE")

    def test_controller_difference_does_not_weaken_connection_witnesses(self):
        bundle = golden_case()["bundle"]
        bundle["controller_events"] = []
        comparison = compare_observers(bundle)
        self.assertEqual(comparison["per-connection-v1"]["safety"], "PASS")
        self.assertEqual(comparison["operation-v1"]["safety"], "INCONCLUSIVE")
        # The baseline is separately executable, without calling assess().
        with patch("pqc_model.evidence_v1.assess", side_effect=AssertionError("not independent")):
            self.assertEqual(per_connection_assess(bundle)["completion"], "completed")

    def test_expectations_cannot_change_assessment(self):
        bundle = golden_case()["bundle"]
        before = copy.deepcopy(bundle)
        first = compare_observers(bundle, {"safety": "PASS"})
        second = compare_observers(bundle, {"safety": "VIOLATION"})
        self.assertEqual(first["operation-v1"], second["operation-v1"])
        self.assertFalse(second["expected_comparisons"]["operation-v1"]["matches"])
        self.assertEqual(bundle, before)

    def test_report_escapes_and_links_only_existing_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "evidence.json").write_text("{}")
            row = {
                "case_id": "<script>alert(1)</script>",
                "prediction": {"safety": "PASS"},
                "observed": {"safety": "INCONCLUSIVE"},
                "evidence_paths": ["evidence.json", "javascript:alert(1)"],
            }
            paths = render_report([row], root)
            text = Path(paths["html"]).read_text()
            self.assertNotIn("<script>", text)
            self.assertIn("&lt;script&gt;", text)
            self.assertNotIn('href="javascript:', text)
            self.assertIn('href="evidence.json"', text)
            self.assertEqual(json.loads(Path(paths["json"]).read_text()), [row])

    def test_report_links_survive_directory_move_and_escape_url_characters(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "original"
            evidence = root / "case space" / "evidence#1.json"
            evidence.parent.mkdir(parents=True)
            evidence.write_text("{}")
            paths = render_report([{"evidence_path": str(evidence.resolve())}], root)
            text = Path(paths["html"]).read_text()
            self.assertIn('href="case%20space/evidence%231.json"', text)
            moved = root.rename(root.parent / "moved")
            self.assertTrue((moved / "case space" / "evidence#1.json").is_file())
            self.assertNotIn('href="file:', text)


if __name__ == "__main__":
    unittest.main()
