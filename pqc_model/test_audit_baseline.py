"""Failure retention and overwrite guards for the developer audit runner."""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import audit_baseline


class AuditBaselineTests(unittest.TestCase):
    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            marker = output / "report.json"
            marker.write_text("original", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                audit_baseline.collect(output, output, Path("python"))
            self.assertEqual(marker.read_text(encoding="utf-8"), "original")

    def test_tool_timeout_retains_partial_bytes_and_no_success_exit(self):
        timeout = subprocess.TimeoutExpired(["python"], 1, output=b"partial", stderr=b"bad\xff")
        with mock.patch.object(audit_baseline.subprocess, "run", side_effect=timeout):
            result = audit_baseline.run_tool(["python"], Path.cwd(), 1)
        self.assertIsNone(result["exit_code"])
        self.assertEqual(result["error"], "timeout")
        self.assertEqual(result["stdout"], "partial")
        self.assertIn("bad", result["stderr"])

    def test_failed_tool_does_not_erase_later_results_or_hide_source_drift(self):
        outcomes = [
            dict(exit_code=1, stdout="finding", stderr=""),
            dict(exit_code=0, stdout="next tool", stderr=""),
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "audit"
            with (
                mock.patch.object(
                    audit_baseline, "COMMANDS", (("first", ("x",)), ("second", ("y",)))
                ),
                mock.patch.object(
                    audit_baseline, "source_hashes", side_effect=[{"x": "old"}, {"x": "new"}]
                ),
                mock.patch.object(audit_baseline, "run_tool", side_effect=outcomes),
            ):
                report = audit_baseline.collect(root, output, Path("python"))
            self.assertFalse(report["source_unchanged"])
            self.assertEqual(report["tools"]["first"]["exit_code"], 1)
            self.assertEqual(report["tools"]["second"]["exit_code"], 0)
            self.assertEqual((output / "first.stdout").read_text(), "finding")
            self.assertEqual(json.loads((output / "report.json").read_text()), report)


if __name__ == "__main__":
    unittest.main()
