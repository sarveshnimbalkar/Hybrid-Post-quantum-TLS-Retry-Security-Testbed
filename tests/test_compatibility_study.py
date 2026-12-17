"""Separate compatibility experiments must preserve original policy and intent."""

import copy
import hashlib
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import compatibility_study as study


class CompatibilityStudyTests(unittest.TestCase):
    def test_schedule_balances_order_and_pairs_original_operations(self):
        plan = study.schedule(30)
        self.assertEqual(len(plan), 300)
        by_pair = {}
        for task in plan:
            by_pair.setdefault(task["pair_id"], []).append(task)
        self.assertEqual(len(by_pair), 150)
        for pair in by_pair.values():
            self.assertEqual({r["mode"] for r in pair}, {"baseline", "guarded"})
            self.assertEqual(pair[0]["operation"], pair[1]["operation"])
        for cell in study.CELLS:
            pairs = [pair for pair in by_pair.values() if pair[0]["cell_id"] == cell["cell_id"]]
            self.assertEqual(sum(pair[0]["mode"] == "guarded" for pair in pairs), 15)

    def test_compatibility_permission_is_explicit_before_invocation(self):
        for cell in study.CELLS:
            if cell["authorized"]:
                self.assertEqual(cell["original_groups"], ["H", "C"])
                self.assertEqual(cell["groups"], ["H", "C"])
            else:
                self.assertEqual(cell["original_groups"], ["H"])
                self.assertEqual(cell["groups"], ["C"])

    def test_guard_command_preserves_original_retry_profile(self):
        cell = study.CELLS[0]
        client = study.client_for(cell, "guarded", Path("/classes"))
        self.assertEqual(client["profile"], "retry")
        self.assertIn("CompatibilityGuardClient", client["command"])
        self.assertEqual(client["command"][-2:], ["--original-groups", "H,C"])
        self.assertNotIn(
            "--original-groups", study.client_for(cell, "baseline", Path("/classes"))["command"]
        )

    def test_existing_acquisition_is_never_restarted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "acquisition").mkdir()
            with patch.object(study, "require_runtime"), self.assertRaises(FileExistsError):
                study.run(root, tag=None)

    def test_repeats_reject_boolean_and_unplanned_population(self):
        for invalid in (True, 0, 2, -1, 31):
            with self.assertRaises(ValueError):
                study.schedule(invalid)

    def test_manifest_rejects_duplicate_trials_and_changed_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = dict(
                schema="compatibility-study/v1",
                kind="declared-N30",
                seed=study.SEED,
                repeats=30,
                cells=copy.deepcopy(study.CELLS),
                classes=str(root / "classes"),
                tasks=study.schedule(30),
            )
            study.validate_manifest(original, root)
            for fault in ("duplicate", "policy", "boolean"):
                candidate = copy.deepcopy(original)
                if fault == "duplicate":
                    candidate["tasks"][1] = candidate["tasks"][0]
                elif fault == "policy":
                    candidate["cells"][0]["original_groups"] = ["H"]
                else:
                    candidate["tasks"][0]["repeat"] = True
                with self.subTest(fault=fault), self.assertRaises(ValueError):
                    study.validate_manifest(candidate, root)

    def test_process_error_and_unexpected_scenario_failure_are_incomplete(self):
        row = dict(
            status="observed",
            mode="guarded",
            verdict=dict(tcp_accepts=0, accepted_copies=0),
            invocation=dict(
                process_error=None,
                java_report_state="object_observed",
                java_report=dict(guard_blocked=False),
            ),
            scenario_validation=dict(valid=True),
        )
        self.assertEqual(study.measurement_issues(row, study.CELLS[0]), [])
        row["invocation"]["process_error"] = "client timeout"
        self.assertIn("process_error", study.measurement_issues(row, study.CELLS[0]))
        row["invocation"]["process_error"] = None
        row["scenario_validation"]["valid"] = False
        self.assertIn("invalid_scenario", study.measurement_issues(row, study.CELLS[0]))
        row["invocation"]["java_report"]["guard_blocked"] = True
        row["guard_control"] = dict(
            complete=True, accepted_tcp_connections=0, client_interval_within_monitor=True
        )
        self.assertEqual(study.measurement_issues(row, study.CELLS[-1]), [])
        row["guard_control"]["complete"] = False
        self.assertIn("incomplete_guard_control", study.measurement_issues(row, study.CELLS[-1]))
        row["guard_control"]["complete"] = True
        row["guard_control"]["accepted_tcp_connections"] = 1
        self.assertIn(
            "guard_control_connection_observed_or_unknown",
            study.measurement_issues(row, study.CELLS[-1]),
        )

    def test_tagged_source_mismatch_is_rejected(self):
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w") as tree:
            info = tarfile.TarInfo("scripts/source.py")
            data = b"original source"
            info.size = len(data)
            tree.addfile(info, io.BytesIO(data))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "scripts/source.py"
            with (
                patch.object(study, "ROOT", root),
                patch.object(study.subprocess, "check_output", return_value=archive.getvalue()),
            ):
                study.verify_tagged_sources(
                    "git", "test", {str(path): hashlib.sha256(data).hexdigest()}
                )
                with self.assertRaisesRegex(ValueError, "tagged source differs"):
                    study.verify_tagged_sources(
                        "git", "test", {str(path): hashlib.sha256(b"changed").hexdigest()}
                    )


if __name__ == "__main__":
    unittest.main()
