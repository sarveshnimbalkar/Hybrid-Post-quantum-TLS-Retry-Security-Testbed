"""Fresh Linux preparation must leave frozen predictions and old files intact."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import freeze_linux_repeat as prepare


class LinuxRepeatPreparationTests(unittest.TestCase):
    def test_only_execution_description_changes(self):
        original = dict(
            schema="repeat-campaign/v4",
            repeats=30,
            concurrency=3,
            tasks=[{"case_id": "success", "repeat": 0}],
            original_predictions=[{"prediction": {"safety": "PASS"}}],
            execution_conditions="original Windows description",
        )

        def freeze(registry, capabilities, path, *, repeats, concurrency):
            self.assertEqual((repeats, concurrency), (30, 3))
            path.write_text(json.dumps(original), encoding="utf-8")

        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(prepare, "ROOT", Path(directory)),
            patch.object(prepare, "require_runtime"),
            patch.object(prepare, "freeze", side_effect=freeze),
        ):
            target = Path(directory) / "new/manifest.json"
            prepare.prepare(Path("registry"), Path("capabilities"), target)
            observed = json.loads(target.read_text())
            self.assertEqual(
                {k for k in original if original[k] != observed[k]}, {"execution_conditions"}
            )
            self.assertEqual(observed["execution_conditions"], prepare.LINUX_CONDITIONS)

    def test_existing_manifest_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "manifest.json"
            target.write_bytes(b"original bytes")
            with (
                patch.object(prepare, "ROOT", Path(directory)),
                patch.object(prepare, "require_runtime"),
                patch.object(prepare, "freeze") as freeze,
                self.assertRaises(FileExistsError),
            ):
                prepare.prepare(Path("registry"), Path("caps"), target)
            self.assertEqual(target.read_bytes(), b"original bytes")
            freeze.assert_not_called()

    def test_outside_repository_is_rejected(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(prepare, "ROOT", Path(directory) / "repo"),
            patch.object(prepare, "require_runtime"),
            self.assertRaisesRegex(ValueError, "repository"),
        ):
            prepare.prepare(Path("registry"), Path("caps"), Path(directory) / "out.json")

    def test_non_linux_runtime_rejected(self):
        with (
            patch.object(prepare.platform, "system", return_value="Darwin"),
            self.assertRaisesRegex(RuntimeError, "Linux ARM64 Docker"),
        ):
            prepare.require_runtime()
