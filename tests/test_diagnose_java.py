"""Diagnostic records must distinguish missing/failed observations from success."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import diagnose_java as diagnostic


class JavaDiagnosticTests(unittest.TestCase):
    def test_plan_is_balanced_and_alternates_trace_order(self):
        plan = diagnostic.plan(2)
        self.assertEqual(len(plan), 32)
        for repeat in (0, 1):
            rows = [row for row in plan if row["repeat"] == repeat]
            self.assertEqual(len({(r["case_id"], r["profile"], r["trace"]) for r in rows}), 16)
        self.assertEqual([r["trace"] for r in plan[:2]], [False, True])
        self.assertEqual([r["trace"] for r in plan[16:18]], [True, False])
        for invalid in (True, 0, -1, 31, 1.5):
            with self.assertRaises(ValueError):
                diagnostic.plan(invalid)

    def test_trace_changes_only_jvm_debug_option(self):
        client = dict(
            stack="java",
            profile="default",
            command=["/jdk/bin/java", "-cp", "classes", "Phase3Client"],
        )
        original = json.loads(json.dumps(client))
        traced = diagnostic.client_for(client, True)
        self.assertEqual(
            traced["command"],
            ["/jdk/bin/java", "-Djavax.net.debug=ssl:handshake", "-cp", "classes", "Phase3Client"],
        )
        self.assertEqual(client, original)
        self.assertEqual(diagnostic.client_for(client, False), original)

    def test_process_timeout_and_java_error_remain_separate(self):
        invocation = dict(
            stderr="",
            error="client timeout",
            returncode=None,
            stdout='{"attempts":[{"error":"SocketException: Socket closed"}]}',
            started_ns=10,
            finished_ns=30,
        )
        observed = diagnostic.invocation_summary(invocation)
        self.assertEqual(observed["process_error"], "client timeout")
        self.assertEqual(
            observed["java_report"]["attempts"][0]["error"], "SocketException: Socket closed"
        )
        for text in ("", "invalid", "null", "[]", "true"):
            invocation["stdout"] = text
            self.assertEqual(
                diagnostic.invocation_summary(invocation)["java_report_state"], "invalid_or_missing"
            )

    def test_failure_is_saved_and_does_not_become_observed_verdict(self):
        task = dict(repeat=0, case_id="success", profile="default", trace=False)
        client = dict(stack="java", profile="default", command=["/jdk/bin/java"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(diagnostic, "run_case", side_effect=OSError("fixture failure")):
                row = diagnostic.measure(0, task, client, root)
            self.assertEqual(row["status"], "execution_error")
            self.assertNotIn("verdict", row)
            self.assertIn("fixture failure", row["error"])
            self.assertEqual(json.loads((root / "rows/0000.json").read_text()), row)
            self.assertTrue((root / "started/0000.json").is_file())

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / "marker"
            marker.write_text("retained")
            with self.assertRaises(FileExistsError):
                diagnostic.run(Path("registry"), root, 1)
            self.assertEqual(marker.read_text(), "retained")

    def test_incomplete_observations_fail_even_with_valid_json(self):
        baseline = dict(
            status="observed",
            invocation=dict(process_error=None, java_report_state="object_observed"),
            scenario_validation=dict(valid=True),
        )
        client = dict(stack="java", profile="default", command=["/jdk/bin/java"])
        for field in ("process_error", "invalid_scenario"):
            row = json.loads(json.dumps(baseline))
            if field == "process_error":
                row["invocation"]["process_error"] = "client timeout"
            else:
                row["scenario_validation"]["valid"] = False
            with (
                self.subTest(field=field),
                tempfile.TemporaryDirectory() as directory,
                patch.object(
                    diagnostic, "registry", return_value=[client, dict(client, profile="retry")]
                ),
                patch.object(diagnostic, "fingerprints", return_value={}),
                patch.object(diagnostic, "measure", return_value=row),
                self.assertRaisesRegex(RuntimeError, "incomplete"),
            ):
                diagnostic.run(Path("registry"), Path(directory) / "fresh", 1)


if __name__ == "__main__":
    unittest.main()
