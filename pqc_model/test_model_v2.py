import importlib.util
import unittest


class V2Tests(unittest.TestCase):
    def test_v2_modules_exist(self):
        self.assertIsNotNone(
            importlib.util.find_spec("pqc_model.generator_v2"), "v2 generator missing"
        )
        self.assertIsNotNone(importlib.util.find_spec("pqc_model.model_v2"), "v2 model missing")

    def test_counts_and_transition_sensitive_pruning(self):
        from pqc_model.generator_v2 import enumerate_cases, enumeration_counts

        for bound, counts in [(1, (48, 48, 0)), (2, (432, 344, 88)), (3, (3504, 2168, 1336))]:
            self.assertEqual(
                enumeration_counts(bound),
                dict(zip(("raw", "kept", "pruned"), counts, strict=False)),
            )
        cases = enumerate_cases(3)
        self.assertEqual(
            [
                sum(c["cap_profile"] == cap and c["offer_profile"] == "direct" for c in cases)
                for cap in ("stable-both", "hybrid-off", "hybrid-on")
            ],
            [344, 392, 400],
        )

    def test_literal_transitions_receipts_and_guards(self):
        from pqc_model.model_v2 import predict

        def run(
            tokens,
            cap="stable-both",
            offer="direct",
            arm="seeded-unguarded-v2",
            policy="compat",
            n=1,
        ):
            return predict(
                dict(tokens=tokens, cap_profile=cap, offer_profile=offer, after_connections=n),
                policy,
                arm,
            )

        row = run(["HR", "HS", "CS"], "hybrid-off")
        self.assertEqual(
            [r["execution"] for r in row["attempts"]],
            ["fault_applied", "handshake_refused", "completed"],
        )
        self.assertEqual(row["tcp_accepts"], 3)
        self.assertEqual(run(["CS"], offer="hrr-probe")["attempts"][0]["expected_hrr"], True)
        self.assertEqual(run(["HS"], "hybrid-on")["attempts"][0]["execution"], "handshake_refused")
        self.assertEqual(run(["HD"], "hybrid-on")["attempts"][0]["fault_executed"], False)
        self.assertEqual(run(["HR"], "hybrid-on")["attempts"][0]["fault_executed"], True)
        self.assertEqual(
            run(["HS"], offer="hrr-probe", arm="guarded-v2", policy="strict")["completion"],
            "blocked",
        )
        row = run(["C5", "CS"], arm="http503-reference-v2")
        self.assertEqual(
            (row["accepted_copies"], row["duplicate_delivery"], row["completion"]),
            (2, True, "completed"),
        )
        self.assertEqual(run(["C5", "CS"], arm="guarded-v2")["accepted_copies"], 1)
        self.assertEqual(run(["CR", "CS"], arm="fail-stop-v2")["executed_attempts"], 1)
        row = run(["C5", "HR"], arm="http503-reference-v2", policy="strict")
        self.assertEqual((row["delivery"], row["safety"]), ("zero", "PASS"))
        row = run(["C5", "HR"], arm="seeded-unguarded-v2", policy="strict")
        self.assertEqual((row["delivery"], row["safety"]), ("positive", "VIOLATION"))

    def test_invalid_contract(self):
        from pqc_model.generator_v2 import enumerate_cases
        from pqc_model.model_v2 import predict

        for bound in (0, 4, True):
            with self.assertRaises(ValueError):
                enumerate_cases(bound)
        for patch in (
            {"tokens": []},
            {"tokens": ["XX"]},
            {"after_connections": True},
            {"offer_profile": "unknown"},
            {"cap_profile": "unknown"},
        ):
            case = dict(
                tokens=["HS"],
                cap_profile="stable-both",
                offer_profile="direct",
                after_connections=1,
            )
            case.update(patch)
            with self.assertRaises(ValueError):
                predict(case)


class FrozenV2Tests(unittest.TestCase):
    def test_frozen_corpus_and_full_prediction_manifest(self):
        import hashlib
        import json
        from pathlib import Path

        from pqc_model.generator_v2 import enumerate_cases
        from pqc_model.model_v2 import ARMS, predict

        root = Path(__file__).parent / "testdata" / "v2"
        self.assertTrue((root / "cases.json").is_file(), "frozen v2 corpus missing")
        self.assertTrue((root / "expected.json").is_file(), "full prediction manifest missing")
        cases = json.loads((root / "cases.json").read_text())
        manifest = json.loads((root / "expected.json").read_text())
        self.assertEqual(cases, enumerate_cases(3))

        def canonical(x):
            return json.dumps(x, sort_keys=True, separators=(",", ":")).encode()

        self.assertEqual(hashlib.sha256(canonical(cases)).hexdigest(), manifest["cases_sha256"])
        rows = [predict(c, p, a) for c in cases for p in ("strict", "compat") for a in ARMS]
        self.assertEqual(len(rows), 17344)
        self.assertEqual(
            hashlib.sha256(canonical(rows)).hexdigest(), manifest["predictions_sha256"]
        )


class CumulativeV2Tests(unittest.TestCase):
    def test_503_transport_is_not_application_success_and_survives_later_failure(self):
        from pqc_model.model_v2 import predict

        row = predict(
            dict(word=["C5", "HR"], cap_profile="stable-both", offer_profile="direct"),
            "compat",
            "http503-reference-v2",
        )
        self.assertEqual(row["completion"], "http_error")
        self.assertEqual(row["delivery"], "positive")
        self.assertFalse(row["attempts"][0]["application_completed"])
        self.assertTrue(row["attempts"][0]["transport_completed"])
        row = predict(
            dict(word=["CD", "HS"], cap_profile="stable-both", offer_profile="hrr-probe"),
            "compat",
            "guarded-v2",
        )
        self.assertTrue(row["attempts"][0]["expected_hrr"])
        self.assertIsNone(row["attempts"][0]["negotiated_group"])


if __name__ == "__main__":
    unittest.main()
