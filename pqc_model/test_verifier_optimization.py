"""Verify the historical integrity CLI rejects disabled assertion guards."""

import sys
import unittest
from pathlib import Path
from unittest import mock


class OriginalPathReached(Exception):
    pass


class VerifierOptimizationTests(unittest.TestCase):
    def namespace(self, optimization):
        source = Path(__file__).resolve().parents[1] / "analysis/phase4/verify_completed.py"
        namespace = {"__name__": "verifier_guard_test", "__file__": str(source)}
        # The verifier prepends its project root during import; isolate that side effect.
        with mock.patch.object(sys, "path", list(sys.path)):
            # Execute only source-controlled verifier code to test its optimization guard.
            exec(  # noqa: S102
                compile(
                    source.read_text(encoding="utf-8"), str(source), "exec", optimize=optimization
                ),
                namespace,
            )
        namespace["Path"] = mock.Mock(side_effect=OriginalPathReached)
        return namespace

    def test_optimized_execution_rejected_before_any_acquisition_path_access(self):
        namespace = self.namespace(1)
        with self.assertRaisesRegex(RuntimeError, "requires assertions"):
            namespace["main"]()
        namespace["Path"].assert_not_called()

    def test_normal_execution_enters_original_path_without_touching_artifacts(self):
        namespace = self.namespace(0)
        with self.assertRaises(OriginalPathReached):
            namespace["main"]()
        namespace["Path"].assert_called_once_with("artifacts/phase4-n30")


if __name__ == "__main__":
    unittest.main()
