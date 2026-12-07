"""Count and interval contracts: catch invented denominators and hidden flakes."""

import unittest

from . import statistics_v4 as stats


class StatisticsV4Tests(unittest.TestCase):
    def test_wilson_uses_actual_integer_trials(self):
        self.assertTrue(hasattr(stats, "wilson95"))
        low, high = stats.wilson95(0, 10)
        self.assertAlmostEqual(low, 0)
        self.assertAlmostEqual(high, 0.2775328, places=6)
        low, high = stats.wilson95(5, 10)
        self.assertAlmostEqual(low, 0.2365931, places=6)
        self.assertAlmostEqual(high, 0.7634069, places=6)
        for counts in ((True, 2), (1, False), (1.0, 2), (3, 2), (-1, 2), (0, 0)):
            with self.assertRaises(ValueError):
                stats.wilson95(*counts)

    def test_joint_tuple_flakes_include_connection_counts(self):
        self.assertTrue(hasattr(stats, "summarize_repeats"))
        row = dict(
            safety="PASS",
            completion="completed",
            delivery="complete",
            tcp_accepts=1,
            accepted_copies=1,
        )
        result = stats.summarize_repeats([row, row, dict(row, tcp_accepts=2)])
        self.assertEqual(result["n"], 3)
        self.assertEqual(result["flake_count"], 1)
        self.assertEqual(result["counts"]["safety"], {"PASS": 3})
        self.assertEqual(result["metrics"]["safety_pass"]["successes"], 3)
        self.assertEqual(result["metrics"]["safety_pass"]["trials"], 3)
        self.assertEqual(stats.summarize_repeats([])["n"], 0)
        with self.assertRaises(ValueError):
            stats.summarize_repeats([dict(row, tcp_accepts=True)])

    def test_empty_intervals_and_bad_categories_are_explicit(self):
        self.assertIsNone(stats.summarize_repeats([])["metrics"]["flake"]["wilson95"])
        for category in ([], {}, None):
            with self.assertRaises(ValueError):
                stats.summarize_repeats([dict(safety=category)])
