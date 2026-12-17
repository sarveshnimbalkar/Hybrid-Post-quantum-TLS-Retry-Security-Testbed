"""Reporting refuses input drift and preserves a reviewable document boundary."""

import tempfile
import unittest
from pathlib import Path

from scripts import reproduce_results as report


class ResultsGenerationTests(unittest.TestCase):
    def test_saved_populations_and_mismatches_are_preserved(self):
        text = report.render(report.ROOT)
        for number in ("1,579", "281", "120", "1,680", "300", "1,980"):
            self.assertIn(number, text)
        self.assertIn("retained 169 rows", text)
        self.assertIn("prediction; 158 remain", text)
        self.assertEqual(text, report.render(report.ROOT))

    def test_hash_mismatch_is_rejected_before_json_parsing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").write_bytes(b"not json")
            with self.assertRaisesRegex(ValueError, "SHA256"):
                report.load(root, dict(path="data", sha256="wrong"))

    def test_paths_cannot_escape_root(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(ValueError, "repository"),
        ):
            report.load(Path(directory), dict(path="../escape", sha256="wrong"))

    def test_duplicate_identity_or_boolean_repeat_is_rejected(self):
        row = dict(
            case_id="success",
            configuration="java-default",
            repeat=0,
            observed=dict(safety="PASS"),
            scenario_validation=dict(valid=True),
            model_mismatches={},
        )
        pin = dict(cases=1, configurations=1, rows=2, repeats=2, key="phase4")
        for repeat in (0, True):
            with self.subTest(repeat=repeat), self.assertRaises(ValueError):
                report.analyze([row, dict(row, repeat=repeat)], pin)

    def test_invalid_scenarios_and_mismatches_remain_in_population(self):
        rows = [
            dict(
                case_id="success",
                configuration="java-narrow",
                repeat=i,
                observed=dict(safety="VIOLATION"),
                scenario_validation=dict(valid=(i == 0)),
                model_mismatches={"delivery": "difference"},
            )
            for i in (0, 1)
        ]
        pin = dict(cases=1, configurations=1, rows=2, repeats=2, key="phase4")
        counts = report.analyze(rows, pin)
        self.assertEqual(counts["verdicts"]["VIOLATION"], 2)
        self.assertEqual(counts["invalid"], 1)
        self.assertEqual(counts["mismatches"], 2)
        self.assertEqual(counts["valid_mismatches"], 1)

    def test_mismatch_never_overwrites_output_in_check_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "RESULTS.md"
            target.write_text("original")
            self.assertFalse(report.emit("replacement", target, write=False))
            self.assertEqual(target.read_text(), "original")
            self.assertTrue(report.emit("replacement", target, write=True))
            self.assertEqual(target.read_text(), "replacement")
            self.assertTrue(report.emit("replacement", target, write=False))


if __name__ == "__main__":
    unittest.main()
