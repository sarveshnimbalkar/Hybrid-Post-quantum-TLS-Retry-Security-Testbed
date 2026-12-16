"""Offline runner failure and selection controls."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import check_audit
from scripts.check_suite import run_suite


class AuditRunnerTests(unittest.TestCase):
    def test_empty_stage_plan_cannot_pass(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(check_audit, "source_hashes", return_value={}),
            patch.object(check_audit, "stages", return_value=[]),
        ):
            self.assertFalse(check_audit.collect(Path(directory) / "fresh")["passed"])

    def test_failed_report_replace_retains_previous_complete_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            check_audit.write_report(output, {"passed": False})
            with (
                patch.object(Path, "replace", side_effect=OSError("interrupted")),
                self.assertRaisesRegex(OSError, "interrupted"),
            ):
                check_audit.write_report(output, {"passed": True})
            self.assertEqual(json.loads((output / "report.json").read_text()), {"passed": False})
            self.assertTrue((output / "report.json.tmp").is_file())

    def test_optional_golden(self):
        output = Path("audit-test-output")
        self.assertNotIn("golden", dict(check_audit.stages(output)))
        self.assertIn("golden", dict(check_audit.stages(output, True)))

    def test_refuse_reuse(self):
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(FileExistsError):
            check_audit.collect(Path(directory))

    def test_failure_propagates(self):
        for code in (1, None):
            with (
                tempfile.TemporaryDirectory() as directory,
                patch.object(check_audit, "source_hashes", return_value={}),
                patch.object(
                    check_audit,
                    "run_tool",
                    return_value=dict(exit_code=code, stdout="out", stderr="failure"),
                ) as run,
            ):
                output = Path(directory) / "fresh"
                report = check_audit.collect(output)
                self.assertFalse(report["passed"])
                self.assertEqual(run.call_count, 1)
                self.assertEqual((output / "audit.stderr").read_text(), "failure")
                self.assertTrue((output / "report.json").exists())

    def test_empty_and_skipped_rejected(self):
        self.assertEqual(run_suite(unittest.TestSuite(), stream=io.StringIO()), 1)
        case = unittest.FunctionTestCase(lambda: None)
        case.setUp = lambda: self.skipTest("control")
        self.assertEqual(run_suite(unittest.TestSuite([case]), stream=io.StringIO()), 1)


class StrictAuditTests(unittest.TestCase):
    def test_expected_failure_rejected(self):
        class Expected(unittest.TestCase):
            @unittest.expectedFailure
            def test_control(self):
                self.fail("control")

        with patch("sys.stderr", new_callable=io.StringIO):
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(Expected)
            self.assertEqual(check_audit.strict_suite(suite), 1)


class InputHashTests(unittest.TestCase):
    def test_controls_and_generated_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "tests").mkdir()
            control = root / "tests/test_new.py"
            control.write_text("before")
            before = check_audit.source_hashes(root)
            (root / "artifacts/audit/new").mkdir(parents=True)
            (root / "artifacts/audit/new/report.json").write_text("generated")
            self.assertEqual(before, check_audit.source_hashes(root))
            control.write_text("after")
            self.assertNotEqual(before, check_audit.source_hashes(root))
            before = check_audit.source_hashes(root)
            (root / "Makefile").write_text("audit: changed")
            self.assertNotEqual(before, check_audit.source_hashes(root))

    def test_control_drift_fails_report(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(
                check_audit,
                "source_hashes",
                side_effect=[{"tests/new.py": "a"}, {"tests/new.py": "b"}],
            ),
            patch.object(
                check_audit,
                "run_tool",
                side_effect=lambda *args: dict(exit_code=0, stdout="", stderr=""),
            ),
        ):
            self.assertFalse(check_audit.collect(Path(directory) / "new")["passed"])
