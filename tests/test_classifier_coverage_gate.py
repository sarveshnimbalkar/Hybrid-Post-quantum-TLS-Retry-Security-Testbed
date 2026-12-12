"""Regression tests for per-module, rather than aggregate-only, coverage gates."""

import unittest

from scripts.check_classifier_coverage import CLASSIFIERS, check


class CoverageGateTests(unittest.TestCase):
    def report(self, covered=(90, 90)):
        return {
            "files": {
                name: {"summary": {"num_statements": 100, "covered_lines": count}}
                for name, count in zip(CLASSIFIERS, covered, strict=True)
            }
        }

    def test_aggregate_cannot_hide_undercovered_classifier(self):
        self.assertEqual(len(check(self.report((100, 89)))), 1)
        self.assertEqual(check(self.report()), [])

    def test_missing_classifier_cannot_pass(self):
        report = self.report()
        report["files"].pop(CLASSIFIERS[0])
        self.assertEqual(len(check(report)), 1)

    def test_invalid_counts_are_rejected(self):
        for value in (True, -1, 101, None, float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                check(self.report((value, 90)))

    def test_windows_paths_are_normalized(self):
        report = self.report()
        report["files"] = {name.replace("/", "\\"): data for name, data in report["files"].items()}
        self.assertEqual(check(report), [])
