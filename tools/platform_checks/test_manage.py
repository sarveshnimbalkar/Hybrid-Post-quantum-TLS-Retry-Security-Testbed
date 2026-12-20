"""Portability and non-destructive setup contracts; no model execution."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import platform_check
from tools.platform_checks import manage


class PortableSetupTests(unittest.TestCase):
    def test_windows_and_macos_environment_paths_with_spaces(self):
        root = Path("checkout with spaces")
        self.assertEqual(
            manage.environment_python(root, windows=True),
            root / ".venv-platform" / "Scripts" / "python.exe",
        )
        self.assertEqual(
            manage.environment_python(root, windows=False),
            root / ".venv-platform" / "bin" / "python",
        )

    def test_saved_environment_cannot_be_reused_from_another_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / manage.ENV_NAME).mkdir()
            manage.save_state(root, str(root / "jdk"))
            path = root / manage.ENV_NAME / manage.STATE_NAME
            value = json.loads(path.read_text())
            value["root"] = str(root / "old checkout")
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, "another checkout/platform"):
                manage.read_state(root)

    def test_saved_environment_cannot_be_reused_on_another_os(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / manage.ENV_NAME).mkdir()
            manage.save_state(root, str(root / "jdk"))
            with (
                patch.object(manage.platform, "system", return_value="Other OS"),
                self.assertRaisesRegex(ValueError, "another checkout/platform"),
            ):
                manage.read_state(root)

    def test_explicit_and_environment_java_choices_override_saved_choice(self):
        state = dict(java_home="saved jdk")
        with patch.dict(os.environ, {"JAVA_HOME": "environment jdk"}):
            selected, origin = manage.select_home(Path("explicit jdk"), state)
            self.assertEqual((selected, origin), (Path("explicit jdk").resolve(), "--java-home"))
            selected, origin = manage.select_home(None, state)
            self.assertEqual((selected, origin), (Path("environment jdk").resolve(), "JAVA_HOME"))
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(manage.select_home(None, state), (Path("saved jdk"), "saved setup"))

    def test_setup_never_clears_an_unmanaged_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = root / manage.ENV_NAME
            env.mkdir()
            marker = env / "do-not-delete.txt"
            marker.write_text("original")
            with self.assertRaises(FileExistsError):
                manage.setup(root, {})
            self.assertEqual(marker.read_text(), "original")

    def test_java_and_compiler_major_versions_must_match(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            (home / "bin").mkdir()
            suffix = ".exe" if os.name == "nt" else ""
            for name in ("java", "javac", "keytool"):
                (home / "bin" / (name + suffix)).touch()
            responses = [
                dict(returncode=0, stdout="", stderr='openjdk version "17.0.1"'),
                dict(returncode=0, stdout="javac 21.0.1", stderr=""),
                dict(returncode=0, stdout="help", stderr=""),
            ]
            with (
                patch.object(manage, "probe", side_effect=responses),
                self.assertRaisesRegex(ValueError, "same major version"),
            ):
                manage.jdk_inventory(home)

    def test_dispatch_anchors_helpers_and_relative_outputs_to_checkout(self):
        root = Path(tempfile.gettempdir()) / "checkout with spaces"
        output = manage.output_path(root, Path("reports with spaces/result"), "tls")
        report = dict(
            python=dict(executable="python with spaces"), jdk=dict(home="jdk with spaces")
        )
        argv = manage.normal_command(root, "tls", report, output)
        self.assertEqual(argv[0], "python with spaces")
        self.assertEqual(argv[1], str(root / "tools/platform_checks/normal_tls.py"))
        self.assertEqual(argv[3], "jdk with spaces")
        self.assertEqual(argv[-1], str((root / "reports with spaces/result").resolve()))

    def test_entrypoint_help_works_from_an_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            # Execute only this checkout's entrypoint with the current interpreter.
            result = subprocess.run(  # noqa: S603
                [sys.executable, str(manage.ROOT / "platform_check.py"), "--help"],
                cwd=directory,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("doctor", result.stdout)
            self.assertIn("tls", result.stdout)

    def test_missing_jdk_is_a_failure_without_creating_report_or_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report"
            with (
                patch.object(manage, "ROOT", root),
                patch.object(
                    sys,
                    "argv",
                    [
                        "platform_check.py",
                        "setup",
                        "--java-home",
                        str(root / "missing jdk"),
                        "--output",
                        str(report),
                    ],
                ),
                patch("builtins.print") as printed,
            ):
                self.assertEqual(manage.main(), 2)
            self.assertFalse(json.loads(printed.call_args.args[0])["passed"])
            self.assertFalse((root / manage.ENV_NAME).exists())
            self.assertFalse(report.exists())

    def test_failed_creation_removes_only_its_own_new_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(manage.venv.EnvBuilder, "create", side_effect=OSError("disk full")),
                self.assertRaisesRegex(OSError, "disk full"),
            ):
                manage.setup(root, {})
            self.assertFalse((root / manage.ENV_NAME).exists())

    def test_bootstrap_only_dispatches_after_runtime_probe_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ("old python", "supported python")]
            for path in paths:
                path.touch()
            completed = [
                subprocess.CompletedProcess([], 1),
                subprocess.CompletedProcess([], 0),
                subprocess.CompletedProcess([], 0),
            ]
            with (
                patch.object(platform_check.sys, "version_info", (3, 9, 0)),
                patch.object(platform_check, "candidates", return_value=paths),
                patch.object(platform_check.subprocess, "run", side_effect=completed) as run,
            ):
                self.assertEqual(platform_check.main(), 0)
            self.assertEqual(len(run.call_args_list), 3)
            self.assertEqual(run.call_args_list[-1].args[0][0], str(paths[1]))
            self.assertEqual(
                run.call_args_list[-1].args[0][1], str(manage.ROOT / "platform_check.py")
            )

    def test_bootstrap_without_supported_python_fails(self):
        with (
            patch.object(platform_check.sys, "version_info", (3, 9, 0)),
            patch.object(platform_check, "candidates", return_value=[]),
            patch("builtins.print") as printed,
        ):
            self.assertEqual(platform_check.main(), 2)
        self.assertIn("Python 3.11+", printed.call_args.args[0])

    def test_bootstrap_does_not_select_unmarked_platform_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = root / ".venv-platform"
            env.mkdir()
            with patch.object(platform_check.shutil, "which", return_value=None):
                self.assertFalse(
                    any(env in path.parents for path in platform_check.candidates(root))
                )
                (env / "platform-setup.json").write_text("{}")
                self.assertTrue(
                    any(env in path.parents for path in platform_check.candidates(root))
                )


if __name__ == "__main__":
    unittest.main()
