"""Full repeat scope is explicit and requires preregistration before execution."""

import hashlib
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


class RepeatV4Tests(unittest.TestCase):
    def bound_fixture(self, m, output, task, manifest, folder):
        run = output / "runs" / folder
        run.mkdir(parents=True)
        operation = manifest["operations"][task["case_id"]]
        evidence = dict(
            operation_id=operation["operation_id"],
            payload_sha256=hashlib.sha256(operation["payload"].encode()).hexdigest(),
            allowed_group_ids=[4588],
            server_capture={"events": [{"connection_id": folder + "/attempt/server:1"}]},
        )
        m.write_json(run / "evidence.json", evidence)
        m.write_json(
            run / "case.json",
            dict(
                case=manifest["cases"][0],
                client=next(c for c in manifest["clients"] if c["name"] == task["configuration"]),
            ),
        )
        (run / "raw.json").write_text("original")
        m.write_json(
            run / "artifacts.json",
            {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in run.iterdir()},
        )
        row = dict(task, observed={"safety": "PASS"}, evidence_path=f"runs/{folder}/evidence.json")
        self.assertTrue(
            callable(getattr(m, "_bind_measurement", None)), "execution binding missing"
        )
        return m._bind_measurement(row, manifest, output)

    def manifest_fixture(self, tasks):
        return dict(
            tasks=tasks,
            cases=[{"case_id": tasks[0]["case_id"]}],
            clients=[{"name": t["configuration"]} for t in tasks],
            operations={tasks[0]["case_id"]: {"operation_id": "a" * 32, "payload": "payload"}},
        )

    def test_resume_rejects_other_configuration_same_verdict_and_duplicate_run(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        tasks = m.population(2)
        selected = [tasks[0], tasks[1], tasks[66]]
        manifest = self.manifest_fixture(selected)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()
            a = self.bound_fixture(m, output, selected[0], manifest, "a")
            b = self.bound_fixture(m, output, selected[1], manifest, "b")
            swapped = dict(a, evidence_path=b["evidence_path"], binding_sha256=b["binding_sha256"])
            m.write_json(output / "rows" / "0000.json", swapped)
            with patch("pqc_model.evidence_v3.assess", return_value=a["observed"]):
                with self.assertRaisesRegex(ValueError, "binding|configuration"):
                    m._recover_rows(output, selected, manifest)
                m.write_json(output / "rows" / "0000.json", a)
                duplicated = dict(a, **selected[2])
                m.write_json(output / "rows" / "0002.json", duplicated)
                with self.assertRaisesRegex(ValueError, "binding|reused"):
                    m._recover_rows(output, selected, manifest)

    def test_interrupt_cancels_pending_futures_before_executor_shutdown(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        futures = {Mock(): 0, Mock(): 1}
        self.assertTrue(
            callable(getattr(m, "_collect_results", None)), "cancellation guard missing"
        )
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with patch.object(m, "as_completed", side_effect=KeyboardInterrupt):  # noqa: SIM117
            with self.assertRaises(KeyboardInterrupt):
                m._collect_results(futures, {}, Path("."), {})
        for future in futures:
            future.cancel.assert_called_once()

    def test_population_is_every_registered_case_configuration_repeat(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        rows = m.population(30)
        self.assertEqual(len(rows), 1980)
        self.assertEqual(rows[0]["configuration"], "curl-default-retries")
        self.assertEqual(len({(r["case_id"], r["configuration"], r["repeat"]) for r in rows}), 1980)
        self.assertTrue(
            all(
                sum(
                    x["case_id"] == r["case_id"] and x["configuration"] == r["configuration"]
                    for x in rows
                )
                == 30
                for r in rows[:11]
            )
        )

    def test_invalid_repeats_rejected(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        for n in (True, 0, -1, 31, "30"):
            with self.assertRaises(ValueError):
                m.population(n)

    def test_summary_does_not_fabricate_missing_repeats(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        summary = m.summarize([], 30)
        self.assertEqual(summary["completed_rows"], 0)
        self.assertEqual(summary["expected_rows"], 1980)
        self.assertFalse(summary["population_complete"])

    def test_worker_persists_start_and_measurement_before_return(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        task = m.population(1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()

            def measure(task, manifest, output):
                self.assertTrue((output / "started" / "0000.json").is_file())
                return dict(task, error="measured failure")

            with patch.object(m, "_measure", side_effect=measure):
                self.assertTrue(callable(getattr(m, "_execute", None)), "durable worker missing")
                row = m._execute(0, task, {}, output)
            self.assertEqual(json.loads((output / "rows" / "0000.json").read_text()), row)

    def test_started_without_result_is_preserved_unknown_not_reexecuted(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        tasks = m.population(1)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()
            m.write_json(output / "started" / "0000.json", tasks[0])
            self.assertTrue(callable(getattr(m, "_recover_rows", None)), "resume recovery missing")
            rows = m._recover_rows(output, tasks)
            self.assertIn(0, rows)
            self.assertEqual(rows[0]["execution_status"], "unknown")
            self.assertNotIn("observed", rows[0])
            self.assertTrue((output / "rows" / "0000.json").is_file())

    def test_parse_failure_preserves_observed_and_excludes_comparison(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        row = dict(
            m.population(1)[0],
            observed=dict(
                safety="PASS",
                completion="failed",
                delivery="zero",
                tcp_accepts=1,
                accepted_copies=0,
            ),
            evidence_path="missing.json",
        )
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(
                callable(getattr(m, "_postprocess", None)), "safe postprocessor missing"
            )
            result = m._postprocess(row, {}, Path(tmp))
        self.assertEqual(result["observed"], row["observed"])
        self.assertIn("postprocessing_error", result)
        summary = m.summarize([result], 1)
        self.assertEqual(summary["postprocessing_errors"], 1)
        self.assertEqual(summary["comparison_rows"], 0)
        self.assertEqual(summary["series"][0]["statistics"]["n"], 1)

    def test_worker_exception_is_saved_and_permanent_write_error_propagates(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        task = m.population(1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()
            with patch.object(m, "_measure", side_effect=RuntimeError("worker failed")):
                self.assertTrue(callable(getattr(m, "_execute", None)), "durable worker missing")
                row = m._execute(0, task, {}, output)
            self.assertIn("worker failed", row["error"])
            self.assertNotIn("observed", row)
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with patch.object(m, "write_json", side_effect=OSError("disk failed")):  # noqa: SIM117
                with self.assertRaisesRegex(OSError, "disk failed"):
                    m._execute(1, task, {}, output)

    def test_resume_rejects_missing_evidence_for_saved_verdict(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        tasks = m.population(1)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()
            m.write_json(
                output / "rows" / "0000.json",
                dict(tasks[0], observed={}, evidence_path="missing.json"),
            )
            self.assertTrue(callable(getattr(m, "_recover_rows", None)), "resume recovery missing")
            with self.assertRaises((ValueError, FileNotFoundError)):
                m._recover_rows(output, tasks)

    def test_resume_checks_verdict_and_every_artifact_and_containment(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        tasks = m.population(1)
        manifest = self.manifest_fixture(tasks)
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "rows").mkdir()
            (output / "started").mkdir()
            row = self.bound_fixture(m, output, tasks[0], manifest, "test")
            run = output / "runs" / "test"
            artifact = run / "raw.json"
            artifacts = json.loads((run / "artifacts.json").read_text())
            m.write_json(output / "rows" / "0000.json", row)
            with patch("pqc_model.evidence_v3.assess", return_value=row["observed"]):
                self.assertEqual(m._recover_rows(output, tasks, manifest)[0], row)
                artifact.write_text("changed")
                with self.assertRaisesRegex(ValueError, "artifact changed"):
                    m._recover_rows(output, tasks, manifest)
                artifact.write_text("original")
                m.write_json(
                    run / "artifacts.json", dict(artifacts, **{"../../../../outside": "fake"})
                )
                row = m._bind_measurement(row, manifest, output)
                m.write_json(output / "rows" / "0000.json", row)
                with self.assertRaisesRegex(ValueError, "escapes"):
                    m._recover_rows(output, tasks, manifest)
            m.write_json(run / "artifacts.json", artifacts)
            row = m._bind_measurement(row, manifest, output)
            m.write_json(output / "rows" / "0000.json", row)
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with patch("pqc_model.evidence_v3.assess", return_value={"safety": "VIOLATION"}):  # noqa: SIM117
                with self.assertRaisesRegex(ValueError, "verdict"):
                    m._recover_rows(output, tasks, manifest)

    def test_offline_reprocessing_can_finish_saved_measurement(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        task = m.population(1)[0]
        verdict = dict(
            safety="PASS", completion="failed", delivery="zero", tcp_accepts=1, accepted_copies=0
        )
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            m.write_json(
                output / "evidence.json",
                {
                    "wire": {
                        "observations": [
                            {
                                "connection_id": 1,
                                "wire_trace": {"client_b64": "", "server_b64": "", "errors": []},
                            }
                        ]
                    }
                },
            )
            row = dict(task, observed=verdict, evidence_path="evidence.json")
            manifest = dict(
                cases=[{"case_id": task["case_id"]}],
                original_predictions=[dict(task, prediction=verdict)],
            )
            with patch.object(m, "parse_connection", side_effect=RuntimeError("decoder failed")):
                failed = m._postprocess(row, manifest, output)
            self.assertIn("decoder failed", failed["postprocessing_error"])
            with (
                patch.object(m, "parse_connection", return_value={"errors": []}),
                patch.object(
                    m, "ablation_suite", return_value={"full_linkage": {"safety": "PASS"}}
                ),
                patch.object(m, "validate_execution", return_value={"valid": True}),
            ):
                repaired = m._postprocess(failed, manifest, output)
            self.assertNotIn("postprocessing_error", repaired)
            self.assertEqual(m.summarize([repaired], 1)["comparison_rows"], 1)

    def test_active_driver_lock_rejects_second_and_releases(self):
        m = importlib.import_module("pqc_model.repeat_v4")
        self.assertTrue(callable(getattr(m, "_driver_lock", None)), "single driver guard missing")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            # Keep explicit nested scopes for fixture and patch lifetimes.
            with m._driver_lock(output):  # noqa: SIM117
                with self.assertRaisesRegex(RuntimeError, "active campaign driver"):
                    with m._driver_lock(output):
                        self.fail("second driver entered")
            with m._driver_lock(output):
                self.assertTrue((output / ".driver.lock").is_file())
