import json
import tempfile
import unittest
from pathlib import Path

from analyze_completed import analyze, summarize
from test_eligible_unlinked import evidence


class CompletedAnalysisTests(unittest.TestCase):
    def test_malformed_labels_are_excluded_without_losing_attempts(self):
        for label in ([], {}, True, None):
            with self.subTest(label=label):
                rows = [dict(original=dict(observed=dict(safety=label)), posthoc=None)]
                s = summarize(rows)["all_attempts"]
                self.assertEqual(s["attempted"], 1)
                self.assertEqual(s["comparison"]["rows"], 0)
                self.assertEqual(s["comparison"]["excluded"], 1)

    def test_malformed_cell_identity_is_explicitly_rejected(self):
        for field in ("case_id", "configuration"):
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with self.subTest(field=field):  # noqa: SIM117
                with self.assertRaisesRegex(ValueError, "case_id|configuration"):
                    summarize([dict(original={field: []}, posthoc=None)])

    def test_unrepresentable_latency_is_missing_not_a_report_crash(self):
        s = summarize([dict(original=dict(client_elapsed_seconds=10**400), posthoc=None)])
        self.assertEqual(s["all_attempts"]["attempted"], 1)
        self.assertEqual(s["all_attempts"]["latency"]["valid_samples"], 0)
        self.assertEqual(s["all_attempts"]["latency"]["missing_or_invalid"], 1)

    def test_denominators_errors_and_latency(self):
        rows = [
            dict(
                original=dict(
                    case_id="c",
                    configuration="x",
                    observed=dict(safety="PASS"),
                    scenario_validation=dict(valid=True),
                    client_elapsed_seconds=2,
                    model_mismatches={},
                ),
                posthoc=dict(safety="PASS"),
            ),
            dict(
                original=dict(
                    case_id="c", configuration="x", error="timeout", client_elapsed_seconds=None
                ),
                posthoc=None,
            ),
            dict(
                original=dict(
                    case_id="c",
                    configuration="x",
                    observed=dict(safety="VIOLATION"),
                    scenario_validation=dict(valid=False),
                    client_elapsed_seconds=-1,
                    model_mismatches=dict(safety=dict(expected="PASS", observed="VIOLATION")),
                ),
                posthoc=dict(safety="INCONCLUSIVE"),
            ),
        ]
        s = summarize(rows)
        self.assertEqual(s["all_attempts"]["attempted"], 3)
        self.assertEqual(s["scenario_valid"]["attempted"], 1)
        self.assertEqual(s["all_attempts"]["comparison"]["rows"], 2)
        self.assertEqual(s["all_attempts"]["latency"]["valid_samples"], 1)
        self.assertEqual(s["all_attempts"]["latency"]["missing_or_invalid"], 2)
        self.assertEqual(s["all_attempts"]["model_mismatch_fields"], {"safety": 1})

    def test_empty_subset_null_latency(self):
        s = summarize([])
        self.assertEqual(s["scenario_valid"]["latency"]["median_seconds"], None)
        self.assertEqual(s["all_attempts"]["comparison"]["rows"], 0)

    def test_null_optional_records_remain_unavailable(self):
        s = summarize(
            [
                dict(
                    original=dict(scenario_validation=None, ablations=None, model_mismatches=None),
                    posthoc=None,
                )
            ]
        )
        self.assertEqual(s["scenario_valid"]["attempted"], 0)
        self.assertEqual(s["all_attempts"]["model_mismatch_available"], 0)

    def test_scores_preserves_inputs_and_missing_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            e, p = evidence([None, 29], True)
            (root / "e.json").write_text(json.dumps(e))
            rows = [
                dict(
                    case_id="a",
                    configuration="b",
                    repeat=0,
                    evidence_path="e.json",
                    extraction=p,
                    observed=dict(safety="VIOLATION"),
                    scenario_validation=dict(valid=True),
                ),
                dict(case_id="a", configuration="b", repeat=1, error="unavailable"),
            ]
            path = root / "results.json"
            path.write_text(json.dumps(rows))
            before = path.read_bytes()
            result = analyze(path)
            self.assertEqual(result["rows"][0]["posthoc"]["safety"], "VIOLATION")
            self.assertEqual(result["rows"][0]["original"], rows[0])
            self.assertIsNone(result["rows"][1]["posthoc"])
            self.assertTrue(result["rows"][1]["analysis_error"])
            self.assertEqual(path.read_bytes(), before)

    def test_refuses_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "results.json"
            path.write_text(json.dumps([dict(evidence_path="../escape.json", extraction=[])]))
            row = analyze(path)["rows"][0]
            self.assertIsNone(row["posthoc"])
            self.assertIn("outside", row["analysis_error"])


if __name__ == "__main__":
    unittest.main()
