"""Offline model assertions; these do not claim executed TLS coverage."""

import copy
import json
import unittest
from pathlib import Path

from .generator_v1 import enumerate_cases, enumeration_counts
from .model_v1 import predict
from .policy import canonical_hash, make_policy


class GeneratorTests(unittest.TestCase):
    def test_counts_and_order(self):
        for bound, counts in [(1, (6, 6, 0)), (2, (42, 30, 12)), (3, (258, 126, 132))]:
            cases = enumerate_cases(bound)
            self.assertEqual(tuple(enumeration_counts(bound).values()), counts)
            self.assertEqual(cases, enumerate_cases(bound))
            self.assertEqual(len({case["case_id"] for case in cases}), counts[1])
            self.assertEqual(cases[0], {"case_id": f"v1-k{bound}-HS", "tokens": ["HS"]})
            self.assertTrue(
                all(all(token[1] != "S" for token in case["tokens"][:-1]) for case in cases)
            )
            self.assertTrue(
                all(case["case_id"] == f"v1-k{bound}-" + "_".join(case["tokens"]) for case in cases)
            )
        self.assertEqual(enumerate_cases(3)[-1]["tokens"], ["CD", "CD", "CD"])

    def test_invalid_bounds(self):
        for bound in (0, 4, True, 1.0, "3", None):
            with self.subTest(bound=bound), self.assertRaises(ValueError):
                enumerate_cases(bound)

    def test_transition_gates_and_absorbing_stop(self):
        strict, compat = make_policy(max_attempts=3), make_policy(True, 3)
        case = {"case_id": "control", "tokens": ["CR", "HS"]}
        guarded = predict(case, strict, "guarded-v1")
        self.assertEqual(guarded["completion"], "blocked")
        self.assertEqual(guarded["attempts"][1]["execution"], "unexecuted")
        self.assertFalse(guarded["attempts"][0]["fault_executed"])
        case["tokens"] = ["HR", "CS"]
        self.assertEqual(predict(case, strict, "seeded-unguarded-v1")["safety"], "VIOLATION")
        self.assertEqual(predict(case, compat, "guarded-v1")["completion"], "completed")
        self.assertEqual(
            predict(case, strict, "fail-stop-v1")["attempts"][1]["execution"], "unexecuted"
        )

    def test_prediction_is_detached_and_frozen_manifest_matches(self):
        root = Path(__file__).parent / "testdata" / "v1"
        manifest = json.loads((root / "cases.json").read_text())
        expectations = json.loads((root / "expected.json").read_text())
        self.assertEqual(manifest["cases"], enumerate_cases(3))
        self.assertEqual(manifest["cases_sha256"], canonical_hash(manifest["cases"]))
        self.assertEqual(
            expectations["predictions_sha256"], canonical_hash(expectations["predictions"])
        )
        for label in expectations["predictions"]:
            case = next(case for case in manifest["cases"] if case["case_id"] == label["case_id"])
            policy = make_policy(label["policy_name"] == "compat-v1", 3)
            prediction = predict(case, policy, label["arm"])
            self.assertEqual(prediction, label["prediction"])
            before = copy.deepcopy(prediction)
            runtime = {"safety": "INCONCLUSIVE", "case": copy.deepcopy(case)}
            runtime["case"]["tokens"].clear()
            self.assertEqual(prediction, before)


if __name__ == "__main__":
    unittest.main()
