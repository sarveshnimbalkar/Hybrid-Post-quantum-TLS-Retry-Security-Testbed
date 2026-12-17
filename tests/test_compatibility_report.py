"""All declared pairs stay visible; timing summaries never hide missing trials."""

import copy
import unittest

from scripts import compatibility_report as report
from scripts import compatibility_study as study


def fixture():
    tasks = study.schedule(1)
    rows = []
    for task in tasks:
        blocked = task["cell_id"] == "forbidden-proposal" and task["mode"] == "guarded"
        violation = task["cell_id"] == "forbidden-proposal" and not blocked
        rows.append(
            dict(
                **{key: value for key, value in task.items() if key != "operation"},
                status="observed",
                scenario_validation=dict(valid=not blocked),
                invocation=dict(
                    elapsed_seconds=2.125 if task["mode"] == "guarded" else 2.0,
                    process_error=None,
                    java_report_state="object_observed",
                    java_report=dict(guard_blocked=blocked),
                ),
                verdict=dict(
                    safety="INCONCLUSIVE" if blocked else "VIOLATION" if violation else "PASS",
                    completion="uncertain" if blocked else "completed",
                    delivery="zero" if blocked else "complete",
                    tcp_accepts=0
                    if blocked
                    else 2
                    if task["cell_id"] in ("approved-fallback", "same-policy-retry")
                    else 1,
                    accepted_copies=0 if blocked else 1,
                    connections=[]
                    if blocked
                    else [
                        dict(
                            group_id=4588
                            if task["cell_id"] in ("hybrid-success", "same-policy-retry")
                            else 29,
                            accepted_copies=1,
                        )
                    ],
                ),
            )
        )
        if blocked:
            rows[-1].pop("verdict")
            rows[-1]["guard_control"] = dict(
                complete=True, accepted_tcp_connections=0, client_interval_within_monitor=True
            )
    return dict(tasks=tasks, cells=study.CELLS, repeats=1), rows


class CompatibilityReportTests(unittest.TestCase):
    def test_all_declared_cells_and_refusals_are_reported(self):
        manifest, rows = fixture()
        summary = report.summarize(manifest, rows)
        self.assertTrue(summary["population_complete"])
        self.assertEqual(summary["missing_rows"], 0)
        self.assertEqual(summary["outcome_deviations"], [])
        for cell in summary["cells"]:
            self.assertEqual(cell["declared_pairs"], 1)
            if cell["authorized"]:
                self.assertEqual(cell["guard_refusals"], 0)
                self.assertAlmostEqual(cell["latency"]["mean_seconds"], 0.125)
            else:
                self.assertEqual(cell["guard_refusals"], 1)
                self.assertEqual(cell["guarded_zero_connection_refusals"], 1)
                self.assertIsNone(cell["latency"])

    def test_missing_observation_never_becomes_a_success_or_false_block(self):
        manifest, rows = fixture()
        missing = rows.pop()
        summary = report.summarize(manifest, rows)
        self.assertFalse(summary["population_complete"])
        self.assertEqual(summary["missing_rows"], 1)
        cell = next(c for c in summary["cells"] if c["cell_id"] == missing["cell_id"])
        self.assertEqual(cell["unknown_pairs"], 1)
        self.assertEqual(cell["declared_pairs"], 1)

    def test_authorized_refusal_is_retained_even_when_scenario_is_not_executed(self):
        manifest, rows = fixture()
        row = next(
            r for r in rows if r["cell_id"] == "classical-success" and r["mode"] == "guarded"
        )
        row["invocation"]["java_report"]["guard_blocked"] = True
        row["scenario_validation"]["valid"] = False
        summary = report.summarize(manifest, rows)
        cell = next(c for c in summary["cells"] if c["cell_id"] == "classical-success")
        self.assertEqual(cell["guard_refusals"], 1)
        self.assertEqual(cell["baseline_completed_guard_refused"], 1)

    def test_duplicate_rows_are_rejected(self):
        manifest, rows = fixture()
        with self.assertRaises(ValueError):
            report.summarize(manifest, rows + [copy.deepcopy(rows[0])])

    def test_wrong_selected_group_is_flagged_without_rewriting_verdict(self):
        manifest, rows = fixture()
        row = next(
            r for r in rows if r["cell_id"] == "classical-success" and r["mode"] == "guarded"
        )
        row["verdict"]["connections"][0]["group_id"] = 4588
        summary = report.summarize(manifest, rows)
        self.assertEqual(row["verdict"]["safety"], "PASS")
        self.assertTrue(summary["outcome_deviations"])

    def test_uncertainty_is_deterministic_and_rejects_nonfinite_timings(self):
        self.assertEqual(report.latency_stats([0.125] * 30), report.latency_stats([0.125] * 30))
        self.assertEqual(report.latency_stats([0.125] * 30)["bootstrap95_seconds"], [0.125, 0.125])
        for invalid in (float("nan"), float("inf"), True):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                report.latency_stats([invalid])


if __name__ == "__main__":
    unittest.main()
