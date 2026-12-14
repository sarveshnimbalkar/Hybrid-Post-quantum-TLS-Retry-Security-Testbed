"""Isolated mutant execution contracts."""

import ast
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import mutation_v4 as mutation


class MutationV4Tests(unittest.TestCase):
    def test_mutation_copies_source_without_generated_runs_or_test_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repository = root / "repository"
            package = repository / "pqc_model"
            runs = package / "runs"
            runs.mkdir(parents=True)
            (runs / "disposable-key.pem").write_text("synthetic marker, not a key")
            (package / "evidence_v3.py").write_text("# synthetic classifier source\n")
            (repository / "scripts").mkdir()
            (repository / "scripts" / "check_suite.py").write_text("# synthetic gate\n")

            def inspect_copy(path, timeout):
                self.assertTrue((path / "pqc_model" / "evidence_v3.py").is_file())
                self.assertTrue((path / "scripts" / "check_suite.py").is_file())
                self.assertFalse((path / "pqc_model" / "runs").exists())
                return dict(status="invalid", returncode=1, stdout="", stderr="synthetic gate")

            with patch.object(mutation, "_execute", side_effect=inspect_copy):
                report = mutation.run_mutations(repository, root / "output")
            self.assertEqual(report["mutants"], [])

    def test_three_mutants_compile_and_change_actual_classifier(self):
        self.assertTrue(hasattr(mutation, "mutate_source"))
        source = (Path(__file__).parent / "evidence_v3.py").read_text()
        for operator in ("flip_membership", "ignore_plaintext", "weaken_pass"):
            changed = mutation.mutate_source(source, operator)
            self.assertNotEqual(ast.dump(ast.parse(source)), ast.dump(ast.parse(changed)))
            compile(changed, "mutant", "exec")
        with self.assertRaises(ValueError):
            mutation.mutate_source("x = 1", "flip_membership")

    def test_runner_distinguishes_assertions_errors_survivals_timeouts(self):
        self.assertTrue(hasattr(mutation, "run_mutations"))
        cases = [
            (subprocess.CompletedProcess([], 0, "Ran 26 tests\nOK", ""), "survived"),
            (subprocess.CompletedProcess([], 1, "Ran 26 tests\nFAILED (failures=1)", ""), "killed"),
            (subprocess.CompletedProcess([], 1, "Ran 1 test\nFAILED (errors=1)", ""), "invalid"),
            (subprocess.TimeoutExpired([], 1), "timeout"),
        ]
        for outcome, status in cases:
            with self.subTest(status=status), tempfile.TemporaryDirectory() as output:
                with patch.object(
                    mutation.subprocess,
                    "run",
                    side_effect=[subprocess.CompletedProcess([], 0, "Ran 26 tests\nOK", "")]
                    + [outcome] * 3,
                ):
                    report = mutation.run_mutations(
                        Path(__file__).resolve().parents[1], Path(output)
                    )
                self.assertEqual([r["status"] for r in report["mutants"]], [status] * 3)
                self.assertTrue((Path(output) / "report.json").exists())

    def test_bad_baseline_prevents_mutation_claims(self):
        with tempfile.TemporaryDirectory() as output:
            with patch.object(
                mutation.subprocess,
                "run",
                return_value=subprocess.CompletedProcess(
                    [], 1, "Ran 1 test\nFAILED (errors=1)", ""
                ),
            ):
                report = mutation.run_mutations(Path(__file__).resolve().parents[1], Path(output))
            self.assertEqual(report["mutants"], [])
            self.assertEqual(report["baseline"]["status"], "invalid")
