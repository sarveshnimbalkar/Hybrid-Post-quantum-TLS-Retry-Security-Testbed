"""Runtime provenance checks; metadata is attribution, never attestation."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import fixtures_v1


class ProvenanceTests(unittest.TestCase):
    def test_policy_block_retains_image_metadata_in_artifact_manifest(self):
        from .controller import run_operation
        from .toolchain import CURL, OPENSSL

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metadata = root / "shared-image.json"
            metadata.write_text(json.dumps([{"Id": "sha256:" + "a" * 64, "RepoDigests": []}]))
            with patch.dict("os.environ", {"PQC_CONTAINER_METADATA": str(metadata)}):
                services = fixtures_v1.OperationServices(
                    root / "blocked", max_attempts=1, curl=CURL, openssl=OPENSSL
                )
                result = run_operation({"tokens": ["CS"], "arm": "guarded-v1"}, services)
            self.assertEqual(result["verdict"]["completion"], "blocked")
            manifest = {item["path"]: item for item in result["bundle"]["artifact_manifest"]}
            self.assertIn("container-image.raw.json", manifest)
            self.assertEqual(
                manifest["container-image.raw.json"]["sha256"],
                hashlib.sha256(metadata.read_bytes()).hexdigest(),
            )

    def test_each_run_preserves_metadata_when_shared_inspect_file_is_replaced(self):
        from .toolchain import CURL, OPENSSL

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            metadata = root / "shared-image.json"
            for index, image in enumerate(("a", "b")):
                raw = json.dumps([{"Id": "sha256:" + image * 64, "RepoDigests": []}]).encode()
                metadata.write_bytes(raw)
                output = root / f"run-{index}"
                with patch.dict("os.environ", {"PQC_CONTAINER_METADATA": str(metadata)}):
                    fixtures_v1.run_fixture(output, curl=CURL, openssl=OPENSSL)
                snapshot = output / "container-image.raw.json"
                self.assertTrue(snapshot.is_file(), "Run lost its original Docker inspect metadata")
                self.assertEqual(snapshot.read_bytes(), raw)
                bundle = json.loads((output / "evidence.json").read_text())
                entry = next(a for a in bundle["artifact_manifest"] if a["path"] == snapshot.name)
                self.assertEqual(entry["sha256"], hashlib.sha256(raw).hexdigest())
                self.assertEqual(
                    bundle["environment"]["runtime_provenance"]["container"]["metadata_sha256"],
                    entry["sha256"],
                )
            self.assertNotEqual(
                (root / "run-0/container-image.raw.json").read_bytes(), metadata.read_bytes()
            )

    def test_native_runtime_explicitly_records_detection_limits(self):
        # Missing container attribution must not be mistaken for an image identity.
        with patch.dict("os.environ", {}, clear=True):
            value = fixtures_v1._runtime_provenance(marker_paths=())
        self.assertEqual(value["container"]["status"], "not-container-detected")
        self.assertIsNone(value["container"]["image_id"])
        self.assertFalse(value["container"]["verified"])
        self.assertIn("not proof", value["container"]["limitations"])
        self.assertEqual(
            value["python_ssl_module"]["sha256"],
            hashlib.sha256(Path(value["python_ssl_module"]["path"]).read_bytes()).hexdigest(),
        )

    def test_container_metadata_keeps_hash_and_unverified_host_attribution(self):
        with tempfile.TemporaryDirectory() as folder:
            marker = Path(folder) / ".dockerenv"
            marker.touch()
            metadata = Path(folder) / "identity.json"
            raw = json.dumps([{"Id": "sha256:" + "a" * 64, "RepoDigests": []}]).encode()
            metadata.write_bytes(raw)
            with patch.dict("os.environ", {"PQC_CONTAINER_METADATA": str(metadata)}, clear=True):
                value = fixtures_v1._runtime_provenance(marker_paths=(marker,))["container"]
        self.assertEqual(value["status"], "container-detected")
        self.assertEqual(value["image_id"], "sha256:" + "a" * 64)
        self.assertEqual(value["metadata_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertFalse(value["verified"])
        self.assertEqual(value["identity_source"], "host-supplied-json")

    def test_invalid_or_missing_metadata_cannot_be_an_image_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            metadata = Path(folder) / "identity.json"
            for raw in ("{", '{"image_id":"latest"}'):
                metadata.write_text(raw)
                # Keep explicit nested scopes for fixture and patch lifetimes.
                with patch.dict(  # noqa: SIM117
                    "os.environ", {"PQC_CONTAINER_METADATA": str(metadata)}, clear=True
                ):
                    with self.assertRaises(ValueError):
                        fixtures_v1._runtime_provenance(marker_paths=())
        with patch.dict("os.environ", {"PQC_CONTAINER": "1"}, clear=True):
            value = fixtures_v1._runtime_provenance(marker_paths=())["container"]
        self.assertEqual(value["status"], "container-declared")
        self.assertIsNone(value["image_id"])
        self.assertFalse(value["verified"])

    def test_environment_extension_validated_and_legacy_fixture_preserved(self):
        from .evidence_v1 import validate_bundle

        bundle = json.loads((Path(__file__).parent / "testdata/v1/evidence.json").read_text())[
            "cases"
        ][0]["bundle"]
        validate_bundle(bundle)
        with patch.dict("os.environ", {}, clear=True):
            bundle["environment"]["runtime_provenance"] = fixtures_v1._runtime_provenance(
                marker_paths=()
            )
        validate_bundle(bundle)
        bundle["environment"]["runtime_provenance"]["container"]["verified"] = True
        with self.assertRaises(ValueError):
            validate_bundle(bundle)

    def test_unreadable_python_executable_is_explicitly_unavailable(self):
        with patch.object(fixtures_v1.sys, "executable", "missing-python-for-provenance"):
            value = fixtures_v1._runtime_provenance(marker_paths=())
        self.assertIsNone(value["python"]["sha256"])
        self.assertTrue(value["python"]["error"])

    def test_explicit_metadata_path_missing_fails_before_evidence(self):
        # Keep explicit nested scopes for fixture and patch lifetimes.
        with patch.dict(  # noqa: SIM117
            "os.environ", {"PQC_CONTAINER_METADATA": "missing-container-identity.json"}, clear=True
        ):
            with self.assertRaisesRegex(ValueError, "configured container metadata"):
                fixtures_v1._runtime_provenance(marker_paths=())

    def test_m1_run_includes_runtime_attribution(self):
        from .demo import run
        from .toolchain import CURL, OPENSSL

        with tempfile.TemporaryDirectory() as folder:
            run(CURL, OPENSSL, folder)
            result = json.loads(next(Path(folder).glob("*/result.json")).read_text())
            self.assertIn("runtime_provenance", result["environment"])
