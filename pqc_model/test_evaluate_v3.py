"""Preregistration and predictions are separate from observed verdicts."""

import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .test_evidence_v3 import envelope


def clients_at(root):
    rows = []
    for stack, profiles in [
        ("curl", ("curl-default-retries", "curl-retry", "curl-retry-all-errors")),
        ("go", ("default", "retry", "narrow", "guarded")),
        ("java", ("default", "retry", "narrow", "guarded")),
    ]:
        binary = root / (stack + ".exe")
        binary.write_bytes(stack.encode())
        command = [str(binary)]
        if stack == "java":
            home = root / "jdk"
            (home / "bin").mkdir(parents=True)
            binary = home / "bin" / "java.exe"
            binary.write_bytes(b"java executable")
            (home / "lib").mkdir()
            (home / "lib" / "modules").write_bytes(b"JDK TLS implementation")
            (home / "conf" / "security").mkdir(parents=True)
            (home / "conf" / "security" / "java.security").write_bytes(b"provider configuration")
            (home / "bin" / "jvm.dll").write_bytes(b"JVM native implementation")
            command = [str(binary)]
            classes = root / "classes"
            classes.mkdir()
            (classes / "Main.class").write_bytes(b"fixture class")
            command += ["-cp", str(classes), "Main"]
        rows.extend(
            dict(name=stack + "-" + p, stack=stack, profile=p, command=command.copy())
            for p in profiles
        )
    return rows


def fake_probe(case, client, output, **kwargs):
    output = Path(output)
    output.mkdir(parents=True)
    e = envelope((4588 if client["groups"] == ["H"] else 29,))
    e["allowed_group_ids"] = [4588, 29]
    e["client_invocations"] = [dict(command=client["command"] + ["--fixture"])]
    (output / "evidence.json").write_text(json.dumps(e))
    (output / "case.json").write_text(json.dumps(dict(case=case, client=client)))
    return dict(envelope=e, output=str(output))


class EvaluateV3Tests(unittest.TestCase):
    def test_transient_windows_replacement_error_is_bounded_and_visible(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        error = PermissionError("replacement temporarily denied")
        error.winerror = 5
        with (
            patch.object(m, "_WINDOWS", True),
            patch.object(m, "_write_json_once", side_effect=[error, None]) as write,
            patch.object(m.time, "sleep"),
        ):
            m.write_json(Path("progress.json"), {"completed": 1})
            self.assertEqual(write.call_count, 2)
        with (
            patch.object(m, "_WINDOWS", True),
            patch.object(m, "_write_json_once", side_effect=error) as write,
            patch.object(m.time, "sleep"),
        ):
            with self.assertRaises(PermissionError):
                m.write_json(Path("progress.json"), {})
            self.assertEqual(write.call_count, 6)
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with (  # noqa: SIM117
            patch.object(m, "_WINDOWS", False),
            patch.object(m, "_write_json_once", side_effect=error),
            patch.object(m.time, "sleep"),
        ):
            with self.assertRaises(PermissionError):
                m.write_json(Path("progress.json"), {})

    def test_hypotheses_distinguish_native_retry_options(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        case = dict(script=["R", "S"], cap_profile="stable-both")
        self.assertEqual(
            m.hypothesis(case, dict(stack="curl", profile="curl-retry"))["tcp_accepts"], 1
        )
        self.assertEqual(
            m.hypothesis(case, dict(stack="curl", profile="curl-retry-all-errors"))["tcp_accepts"],
            2,
        )
        case = dict(script=["5", "S"], cap_profile="stable-both")
        self.assertEqual(
            m.hypothesis(case, dict(stack="curl", profile="curl-retry"))["accepted_copies"], 2
        )

    def test_narrowing_is_labelled_wrapper_positive_control(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        case = dict(script=["R", "S"], cap_profile="hybrid-off")
        self.assertEqual(
            m.hypothesis(case, dict(stack="go", profile="narrow"))["safety"], "VIOLATION"
        )
        self.assertEqual(
            m.hypothesis(case, dict(stack="go", profile="retry"))["accepted_copies"], 0
        )

    def test_no_exhaustive_or_independent_observer_claim(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        self.assertEqual(len(m.CASES), 6)
        self.assertTrue(all("script" in c for c in m.CASES))

    def test_registry_requires_exact_profiles_and_same_runtime_per_stack(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            path = root / "clients.json"
            path.write_text(json.dumps(clients))
            self.assertEqual(m.registry(path), clients)
            for mutate in (
                lambda c: c.pop(),
                lambda c: c[1]["command"].append("--different"),
                lambda c: c[0].update(groups=["C"]),
            ):
                bad = copy.deepcopy(clients)
                mutate(bad)
                path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    m.registry(path)

    def test_probe_records_bind_runtime_case_and_raw_hashes(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                records = m.capabilities(clients, root / "probes")
            self.assertEqual(len(records), 3)
            for record in records:
                self.assertEqual(record["client"]["stack"], record["stack"])
                self.assertTrue(record["runtime_sha256"])
                self.assertEqual(len(record["probes"]), 2)
                self.assertTrue(
                    all(p["evidence_sha256"] and p["case_sha256"] for p in record["probes"])
                )
            m.freeze(clients, root / "probes" / "capabilities.json", root / "manifest.json")

    def test_relabelled_probe_and_mutated_runtime_are_rejected(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                records = m.capabilities(clients, root / "probes")
            cap = root / "probes" / "capabilities.json"
            changed = copy.deepcopy(records)
            changed[1]["probes"] = changed[0]["probes"]
            cap.write_text(json.dumps(changed))
            with self.assertRaises(ValueError):
                m.freeze(clients, cap, root / "bad.json")
            self.assertFalse((root / "bad.json").exists())
            cap.write_text(json.dumps(records))
            Path(clients[0]["command"][0]).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                m.freeze(clients, cap, root / "bad.json")

    def test_manifest_mutations_are_rejected_before_output_or_process(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                m.capabilities(clients, root / "probes")
            path = root / "manifest.json"
            m.freeze(clients, root / "probes" / "capabilities.json", path)
            manifest = json.loads(path.read_text())
            m._validate_manifest(manifest)
            for mutate in (
                lambda v: v["rows"][0]["client"]["command"].append("--unprobed"),
                lambda v: v["rows"].pop(),
                lambda v: v["rows"][0]["case"].update(script=["R"]),
                lambda v: v["operations"]["success"].update(operation_id="wrong"),
            ):
                bad = copy.deepcopy(manifest)
                mutate(bad)
                path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    m._validate_manifest(bad)
                with (
                    patch.object(m.subprocess, "check_output") as git,
                    patch.object(m, "run_case") as run,
                ):
                    with self.assertRaises(ValueError):
                        m.evaluate(path, root / "results")
                    git.assert_not_called()
                    run.assert_not_called()
                self.assertFalse((root / "results").exists())

    def test_raw_probe_hash_and_actual_case_binding_are_both_required(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                records = m.capabilities(clients, root / "probes")
            cap = root / "probes" / "capabilities.json"
            probe = records[0]["probes"][0]
            path = Path(probe["case_path"])
            original = path.read_bytes()
            wrong = json.loads(original)
            wrong["client"]["command"] = [str(root / "wrong.exe")]
            path.write_text(json.dumps(wrong))
            with self.assertRaisesRegex(ValueError, "hash changed"):
                m.freeze(clients, cap, root / "bad.json")
            probe["case_sha256"] = m._file_hash(path)
            cap.write_text(json.dumps(records))
            with self.assertRaisesRegex(ValueError, "actual client"):
                m.freeze(clients, cap, root / "bad.json")
            path.write_bytes(original)
            probe["case_sha256"] = m._file_hash(path)
            evidence = Path(probe["evidence_path"])
            raw = json.loads(evidence.read_text())
            raw["client_invocations"][0]["command"] = [str(root / "wrong.exe")]
            evidence.write_text(json.dumps(raw))
            probe["evidence_sha256"] = m._file_hash(evidence)
            cap.write_text(json.dumps(records))
            with self.assertRaisesRegex(ValueError, "invocation"):
                m.freeze(clients, cap, root / "bad.json")

    def test_added_java_class_changes_admitted_runtime(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                m.capabilities(clients, root / "probes")
            (root / "classes" / "New.class").write_bytes(b"new class")
            with self.assertRaisesRegex(ValueError, "runtime"):
                m.freeze(clients, root / "probes" / "capabilities.json", root / "bad.json")

    def test_capability_capture_requires_the_fixed_registry_before_allocation(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            clients.pop()
            with patch.object(m, "run_case") as run:
                with self.assertRaises(ValueError):
                    m.capabilities(clients, root / "bad")
                run.assert_not_called()
            self.assertFalse((root / "bad").exists())

    def test_campaign_summary_requires_final_unchanged_manifest_and_sources(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        for mutation in ("none", "source", "manifest"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                clients = clients_at(root)
                with patch.object(m, "run_case", side_effect=fake_probe):
                    m.capabilities(clients, root / "probes")
                path = root / "manifest.json"
                m.freeze(clients, root / "probes" / "capabilities.json", path)
                raw = path.read_bytes()
                manifest = json.loads(raw)
                state = {"ran": False}

                def measure(*args, **kwargs):
                    # Callback completes within this iteration before captured variables change.
                    state["ran"] = True  # noqa: B023
                    # Callback completes within this iteration before captured variables change.
                    if mutation == "manifest":  # noqa: B023
                        # Callback completes within this iteration before captured variables change.
                        path.write_text("changed during campaign")  # noqa: B023
                    return {"verdict": {"safety": "PASS"}}

                def fingerprints(*args):
                    return (
                        # Callback completes within this iteration before captured variables change.
                        {} if state["ran"] and mutation == "source" else manifest["source_sha256"]  # noqa: B023
                    )

                with (
                    patch.object(m, "__file__", str(root / "pqc_model" / "evaluate_v3.py")),
                    patch.object(m.subprocess, "check_output", side_effect=["commit-hash", raw]),
                    patch.object(m, "source_fingerprints", side_effect=fingerprints),
                    patch.object(m, "run_case", side_effect=measure),
                ):
                    if mutation == "none":
                        summary = m.evaluate(path, root / "results")
                        self.assertEqual(summary["status"], "completed")
                        self.assertEqual(summary["rows"], 66)
                    else:
                        with self.assertRaisesRegex(ValueError, "changed"):
                            m.evaluate(path, root / "results")
                        self.assertTrue((root / "results" / "progress.json").is_file())
                        self.assertFalse((root / "results" / "summary.json").exists())

    def test_java_fingerprints_cover_modules_security_and_native_runtime(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            client = next(c for c in clients if c["stack"] == "java")
            original = m.runtime_fingerprints(client)
            for relative in ("lib/modules", "conf/security/java.security", "bin/jvm.dll"):
                path = root / "jdk" / relative
                self.assertIn(str(path.resolve()), original)
                path.write_bytes(path.read_bytes() + b"changed")
                self.assertNotEqual(original, m.runtime_fingerprints(client))
            self.assertTrue(set(original) <= set(m.source_fingerprints(clients)))

    def test_changed_jdk_implementation_cannot_reuse_capability_admission(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            with patch.object(m, "run_case", side_effect=fake_probe):
                m.capabilities(clients, root / "probes")
            (root / "jdk" / "lib" / "modules").write_bytes(b"changed TLS implementation")
            with self.assertRaisesRegex(ValueError, "runtime"):
                m.freeze(clients, root / "probes" / "capabilities.json", root / "bad.json")

    def test_curl_fingerprints_cover_colocated_tls_libraries(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            client = clients[0]
            libraries = [
                root / name for name in ("msys-curl-4.dll", "msys-ssl-3.dll", "msys-crypto-3.DLL")
            ]
            for library in libraries:
                library.write_bytes(b"initial implementation")
            original = m.runtime_fingerprints(client)
            for library in libraries:
                self.assertIn(str(library.resolve()), original)
                before = m.runtime_fingerprints(client)
                library.write_bytes(b"changed TLS implementation")
                self.assertNotEqual(before, m.runtime_fingerprints(client))
            self.assertEqual(list(original), sorted(set(original)))
            self.assertTrue(set(original) <= set(m.source_fingerprints(clients)))

    def test_changed_curl_library_cannot_reuse_capability_admission(self):
        m = importlib.import_module("pqc_model.evaluate_v3")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            clients = clients_at(root)
            library = root / "msys-curl-4.dll"
            library.write_bytes(b"original libcurl")
            with patch.object(m, "run_case", side_effect=fake_probe):
                m.capabilities(clients, root / "probes")
            library.write_bytes(b"changed libcurl")
            with self.assertRaisesRegex(ValueError, "runtime"):
                m.freeze(clients, root / "probes" / "capabilities.json", root / "bad.json")
            self.assertFalse((root / "bad.json").exists())
