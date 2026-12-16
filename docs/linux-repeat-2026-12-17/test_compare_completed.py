"""Synthetic offline report checks; no campaign inputs used."""

import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "comparison", Path(__file__).with_name("compare_completed.py")
)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class ComparisonTests(unittest.TestCase):
    def fixture(self):
        tasks = [
            dict(case_id=str(c), configuration=str(k), repeat=r)
            for c in range(6)
            for k in range(11)
            for r in range(30)
        ]
        return dict(
            results=copy.deepcopy(tasks),
            summary=dict(population_complete=True, completed_rows=1980),
            manifest=dict(
                repeats=30,
                cases=[dict(case_id=str(c)) for c in range(6)],
                clients=[dict(name=str(k)) for k in range(11)],
                tasks=tasks,
                original_predictions=[dict(prediction="frozen")],
            ),
        )

    def load(self, data):
        with tempfile.TemporaryDirectory() as directory:
            for key, value in data.items():
                (Path(directory) / (key + ".json")).write_text(json.dumps(value))
            return M.load_campaign(Path(directory))

    def test_complete_missing_observed_retained(self):
        data, _, cells = self.load(self.fixture())
        report = M.analyze(data)
        self.assertEqual(len(cells), 66)
        self.assertEqual(report["aggregate"]["missing_observed_rows"], 1980)
        self.assertEqual(len(report["missing_or_error_rows"]), 1980)
        self.assertEqual(report["aggregate"]["all_attempt_verdict_counts"]["safety"], {})

    def test_duplicate_rejected(self):
        data = self.fixture()
        data["results"][1] = data["results"][0]
        with self.assertRaises(ValueError):
            self.load(data)

    def test_unknown_rejected(self):
        data = self.fixture()
        data["results"][0]["execution_status"] = "unknown"
        with self.assertRaises(ValueError):
            self.load(data)

    def test_prediction_mismatch_rejected(self):
        windows, linux = self.fixture(), self.fixture()
        M.validate_bindings(windows, linux, linux["manifest"])
        linux["manifest"]["original_predictions"] = []
        with self.assertRaisesRegex(ValueError, "predictions"):
            M.validate_bindings(windows, linux, linux["manifest"])

    def test_preregistration_mismatch_rejected(self):
        data = self.fixture()
        with self.assertRaisesRegex(ValueError, "preregistered"):
            M.validate_bindings(data, data, {})

    def test_string_categories(self):
        result = M.counts([dict(observed=dict(safety="PASS"))])
        self.assertEqual(result["all_attempt_verdict_counts"]["safety"], {"PASS": 1})


if __name__ == "__main__":
    unittest.main()
