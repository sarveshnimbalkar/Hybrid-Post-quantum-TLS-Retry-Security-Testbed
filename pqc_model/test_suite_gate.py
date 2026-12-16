"""Exercise strict acceptance using actual unittest outcomes."""

import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.check_suite import campaign_ok, run_suite


class GateTests(unittest.TestCase):
    def test_analysis_cli_discovers_tests_and_rejects_skips(self):
        script = Path(__file__).resolve().parents[1] / "scripts/check_suite.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts").mkdir()
            runner = root / "scripts/check_suite.py"
            runner.write_bytes(script.read_bytes())
            tests = root / "analysis/phase4"
            tests.mkdir(parents=True)
            for body, expected in (
                ("self.assertTrue(True)", 0),
                ("self.skipTest('missing input')", 1),
            ):
                with self.subTest(body=body):
                    (tests / "test_control.py").write_text(
                        "import unittest\nclass Control(unittest.TestCase):\n"
                        "    def test_control(self):\n        " + body + "\n"
                    )
                    # Run this interpreter on the source-controlled suite gate without a shell.
                    result = subprocess.run(  # noqa: S603
                        [sys.executable, "-B", str(runner), "--analysis"],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, expected, result.stderr)

    def test_v3_requires_three_stacks_and_actual_clean_counts(self):
        clean = dict(
            schema="campaign-summary/v3",
            status="completed",
            rows=66,
            stacks=["curl", "go", "java"],
            configurations=11,
            execution_failures=0,
            model_mismatches=0,
            inconclusive_rows=0,
            scenario_validation_failures=0,
            observer_comparison="not_performed_v3",
        )
        self.assertTrue(campaign_ok(clean))
        for change in [
            dict(stacks=["curl"]),
            dict(configurations=True),
            dict(configurations=5),
            dict(observer_disagreements=0),
            dict(observer_comparison="independent"),
            dict(inconclusive_rows=1),
            dict(model_mismatches=1),
            dict(execution_failures=1),
            dict(rows=1),
            dict(configurations=6),
            dict(scenario_validation_failures=1),
        ]:
            with self.subTest(change=change):
                self.assertFalse(campaign_ok({**clean, **change}))

    def test_legacy_cli_runs_tests_and_rejects_skips(self):
        # A missing legacy-discovery branch must not silently omit these tests.
        script = Path(__file__).resolve().parents[1] / "scripts/check_suite.py"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "scripts").mkdir()
            runner = root / "scripts/check_suite.py"
            runner.write_bytes(script.read_bytes())
            legacy = root / "archive/topic-selection"
            legacy.mkdir(parents=True)
            for body, expected in (
                ("self.assertTrue(True)", 0),
                ("self.skipTest('tool absent')", 1),
            ):
                with self.subTest(body=body):
                    (legacy / "test_control.py").write_text(
                        "import unittest\nclass Control(unittest.TestCase):\n"
                        "    def test_control(self):\n        " + body + "\n"
                    )
                    # Run this interpreter on the source-controlled suite gate without a shell.
                    result = subprocess.run(  # noqa: S603
                        [sys.executable, "-B", str(runner), "--legacy"],
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, expected, result.stderr)

    def outcome(self, method):
        class Sample(unittest.TestCase):
            def runTest(self):
                method(self)

        return run_suite(unittest.TestSuite([Sample()]), stream=io.StringIO())

    def test_pass(self):
        self.assertEqual(self.outcome(lambda case: case.assertTrue(True)), 0)

    def test_failure(self):
        self.assertEqual(self.outcome(lambda case: case.fail("real failure")), 1)

    def test_skip(self):
        self.assertEqual(self.outcome(lambda case: case.skipTest("missing tool")), 1)

    def test_error(self):
        def error(case):
            raise RuntimeError("real error")

        self.assertEqual(self.outcome(error), 1)

    def test_empty_suite(self):
        self.assertEqual(run_suite(unittest.TestSuite(), stream=io.StringIO()), 1)

    def test_campaign_accepts_expected_seeded_violations(self):
        self.assertTrue(
            campaign_ok(
                dict(
                    status="completed",
                    rows=2,
                    execution_failures=0,
                    model_mismatches=0,
                    observer_disagreements=0,
                    verdicts={"VIOLATION": 1},
                )
            )
        )

    def test_campaign_rejects_missing_or_nonzero_fields(self):
        clean = dict(
            status="completed",
            rows=2,
            execution_failures=0,
            model_mismatches=0,
            observer_disagreements=0,
        )
        for key in ("execution_failures", "model_mismatches", "observer_disagreements"):
            with self.subTest(key=key):
                self.assertFalse(campaign_ok({**clean, key: 1}))
                self.assertFalse(campaign_ok({k: v for k, v in clean.items() if k != key}))


class V2CampaignGateTests(unittest.TestCase):
    def test_v2_uses_explicit_inconclusive_count_without_fake_observers(self):
        clean = dict(
            schema="campaign-summary/v2",
            status="completed",
            rows=9,
            execution_failures=0,
            model_mismatches=0,
            inconclusive_rows=0,
            observer_comparison="not_performed_v2",
        )
        self.assertTrue(campaign_ok(clean))
        for key in ("execution_failures", "model_mismatches", "inconclusive_rows", "rows"):
            for value in (True, False, None, -1):
                self.assertFalse(campaign_ok({**clean, key: value}), (key, value))
            self.assertFalse(campaign_ok({k: v for k, v in clean.items() if k != key}), key)
        self.assertFalse(campaign_ok({**clean, "inconclusive_rows": 1}))
        self.assertFalse(campaign_ok({**clean, "schema": "campaign-summary/v999"}))
        self.assertFalse(campaign_ok({**clean, "observer_comparison": "independent"}))
        self.assertFalse(campaign_ok({**clean, "observer_disagreements": 0}))
