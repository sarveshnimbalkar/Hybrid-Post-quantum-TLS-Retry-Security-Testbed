"""Offline validation of optional Linux bootstrap boundaries."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_phase3_linux as build


class LinuxBuildTests(unittest.TestCase):
    def test_wrong_platform_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            with (
                patch.object(build.platform, "system", return_value="Windows"),
                self.assertRaises(RuntimeError),
            ):
                build.prepare(output)
            self.assertFalse(output.exists())

    def test_missing_tools_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            with (
                patch.object(build.platform, "system", return_value="Linux"),
                patch.object(build.platform, "machine", return_value="aarch64"),
                patch.object(Path, "is_file", return_value=False),
                self.assertRaises(FileNotFoundError),
            ):
                build.prepare(output)
            self.assertFalse(output.exists())

    def test_existing_output_refused(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(build.platform, "system", return_value="Linux"),
            patch.object(build.platform, "machine", return_value="aarch64"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(build.os, "access", return_value=True),
            self.assertRaises(FileExistsError),
        ):
            build.prepare(Path(directory))

    def test_registry_matches_existing_contract(self):
        from pqc_model.evaluate_v3 import _validate_clients

        clients = build.registry(Path("/work/client"), Path("/work/classes"))
        self.assertEqual(_validate_clients(clients), clients)
        self.assertEqual(len(clients), 11)
        self.assertEqual(
            clients[-1]["command"], [str(build.JAVA), "-cp", "/work/classes", "Phase3Client"]
        )

    def test_timeout_preserves_partial_output(self):
        import subprocess

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            error = subprocess.TimeoutExpired(["tool"], 180, output=b"partial\xff", stderr=b"err")
            with (
                patch.object(build.subprocess, "run", side_effect=error),
                self.assertRaises(subprocess.TimeoutExpired),
            ):
                build.run_logged(["tool"], output, "test")
            self.assertEqual((output / "test.stdout").read_bytes(), b"partial\xff")
            self.assertEqual((output / "test.stderr").read_bytes(), b"err")
            self.assertIn("TimeoutExpired", (output / "test.error").read_text())

    def test_spawn_failure_is_logged(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with (
                patch.object(build.subprocess, "run", side_effect=OSError("missing")),
                self.assertRaises(OSError),
            ):
                build.run_logged(["tool"], output, "test")
            self.assertEqual((output / "test.stdout").read_bytes(), b"")
            self.assertIn("missing", (output / "test.stderr").read_text())

    def test_cli_requires_complete_success(self):
        from types import SimpleNamespace

        good = dict(
            testsRun=4,
            skipped=[],
            expectedFailures=[],
            unexpectedSuccesses=[],
            wasSuccessful=lambda: True,
        )
        build.check_cli_result(SimpleNamespace(**good))
        for field, value in [
            ("testsRun", 0),
            ("skipped", ["skip"]),
            ("expectedFailures", ["expected"]),
            ("unexpectedSuccesses", ["unexpected"]),
            ("wasSuccessful", lambda: False),
        ]:
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                build.check_cli_result(SimpleNamespace(**dict(good, **{field: value})))

    def test_failed_build_removes_owned_cache_and_keeps_output(self):
        observed = []

        def fail(command, output, name, **kwargs):
            cache = Path(kwargs["env"]["GOCACHE"]).parent
            observed.append(cache)
            self.assertTrue(cache.is_dir())
            (output / "failure.log").write_text("retained diagnostic")
            raise RuntimeError("build failed")

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "out"
            with (
                patch.object(build, "prepare", side_effect=lambda path: path.mkdir()),
                patch.object(build, "run_logged", side_effect=fail),
                self.assertRaises(RuntimeError),
            ):
                build.build(output)
            self.assertEqual(len(observed), 1)
            self.assertFalse(observed[0].exists())
            self.assertEqual((output / "failure.log").read_text(), "retained diagnostic")

    def test_generated_hashes_and_drift_manifest(self):
        import hashlib
        import json

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            binary = output / "client"
            classes = output / "classes"
            classes.mkdir()
            files = {
                binary: b"binary",
                classes / "Client.class": b"classes",
                output / "phase3-registry.json": b"[]",
            }
            for path, content in files.items():
                path.write_bytes(content)
            before = {"source": "old"}
            for after in (before, {"source": "new"}):
                with patch.object(build, "input_hashes", return_value=after):
                    if before == after:
                        build.finish_manifest(output, binary, classes, [], before)
                    else:
                        with self.assertRaises(RuntimeError):
                            build.finish_manifest(output, binary, classes, [], before)
                manifest = json.loads((output / "build-manifest.json").read_text())
                self.assertEqual(manifest["input_unchanged"], before == after)
                self.assertEqual(manifest["sha256"], before)
                self.assertEqual(
                    manifest["generated_sha256"],
                    {
                        str(path): hashlib.sha256(content).hexdigest()
                        for path, content in files.items()
                    },
                )
            self.assertTrue((output / "input-drift.error").is_file())
