"""Independent, hand-authored offline contract controls; no live TLS claims.

Expected labels live outside the exact bundle passed to the classifier. Fixture
CA/binary/source hashes identify synthetic placeholders, not executed artifacts.
"""

import copy
import dataclasses
import hashlib
import json
import pathlib
import tempfile
import unittest

from . import evidence_v1, policy
from .operation import Operation

GOLDENS = pathlib.Path(__file__).parent / "testdata" / "v1" / "evidence.json"


def golden_case(name="E01_hybrid_complete"):
    """Return an independent mutable copy, including separate expected labels."""
    cases = json.loads(GOLDENS.read_text(encoding="utf-8"))["cases"]
    return next(case for case in cases if case["name"] == name)


def independent_hash(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


class PolicyContractTests(unittest.TestCase):
    def setUp(self):
        self.bundle = golden_case()["bundle"]

    def test_canonical_hash_is_sorted_compact_utf8(self):
        value = {"z": [1, "\u03bb"], "a": True}
        self.assertEqual(policy.canonical_hash(value), independent_hash(value))
        self.assertEqual(
            policy.canonical_hash(value), policy.canonical_hash({"a": True, "z": [1, "\u03bb"]})
        )

    def test_policy_factory_matches_frozen_strict_snapshot(self):
        self.assertEqual(policy.make_policy(), self.bundle["policy"])
        compatible = policy.make_policy(allow_classical=True)
        self.assertEqual(compatible["allowed_groups"], ["X25519MLKEM768", "X25519"])
        self.assertEqual(policy.validate_policy(compatible), compatible)

    def test_policy_rejects_tampered_hash_and_unknown_fields(self):
        for key, value in (("policy_id", "0" * 64), ("extra", True)):
            with self.subTest(key=key):
                candidate = copy.deepcopy(self.bundle["policy"])
                candidate[key] = value
                with self.assertRaises(ValueError):
                    policy.validate_policy(candidate)

    def test_policy_rejects_bool_as_attempt_count_and_bad_semantics(self):
        changes = [
            ("max_attempts", True),
            ("max_attempts", 0),
            ("max_attempts", 4),
            ("require_ca", 1),
            ("require_hostname", False),
            ("tls_version", "TLSv1.2"),
            ("allowed_groups", ["X25519"]),
            ("mode", "other"),
        ]
        for key, value in changes:
            with self.subTest(key=key, value=value):
                candidate = copy.deepcopy(self.bundle["policy"])
                candidate[key] = value
                candidate["policy_id"] = independent_hash(
                    {k: v for k, v in candidate.items() if k != "policy_id"}
                )
                with self.assertRaises(ValueError):
                    policy.validate_policy(candidate)

    def test_registry_offline_schema_and_duplicate_ids(self):
        registry = self.bundle["registry"]
        self.assertEqual(policy.validate_registry(registry, check_files=False), registry)
        mutations = [
            lambda r: r.update(revision=True),
            lambda r: r.update(unknown=True),
            lambda r: r["endpoints"].append(copy.deepcopy(r["endpoints"][0])),
            lambda r: r["endpoints"][0].update(port=True),
            lambda r: r["endpoints"][0].update(priority=True),
            lambda r: r["endpoints"][0].update(address="localhost"),
            lambda r: r["endpoints"][0].update(ca_sha256="bad"),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                candidate = copy.deepcopy(registry)
                mutate(candidate)
                with self.assertRaises(ValueError):
                    policy.validate_registry(candidate, check_files=False)

    def test_operation_hash_identity_and_types(self):
        b = self.bundle
        self.assertEqual(
            policy.validate_operation(b["operation"], b["policy"], b["registry"]), b["operation"]
        )
        mutations = [
            ("payload_length", True),
            ("payload_length", 0),
            ("payload_length", 4097),
            ("payload_sha256", "bad"),
            ("operation_id", "not-uuid"),
            ("registry_sha256", "0" * 64),
            ("policy_id", "0" * 64),
            ("primary_id", "unregistered"),
            ("backup_ids", ["primary"]),
            ("extra", 1),
        ]
        for key, value in mutations:
            with self.subTest(key=key):
                candidate = copy.deepcopy(b["operation"])
                candidate[key] = value
                with self.assertRaises(ValueError):
                    policy.validate_operation(candidate, b["policy"], b["registry"])

    def test_operation_factory_binds_actual_payload_bytes(self):
        b = self.bundle
        op = Operation("abcdef0123456789abcdef0123456789", b"synthetic test bytes")
        result = policy.make_operation_record(op, b["policy"], b["registry"], "primary")
        self.assertEqual(result["operation_id"], op.operation_id)
        self.assertEqual(result["payload_length"], len(op.payload))
        self.assertEqual(result["payload_sha256"], hashlib.sha256(op.payload).hexdigest())
        self.assertEqual(result["registry_sha256"], independent_hash(b["registry"]))

    def test_attempt_guard_and_exact_authorization(self):
        b = self.bundle
        endpoint = b["registry"]["endpoints"][0]
        policy.validate_attempt(b["policy"], endpoint, ("X25519MLKEM768",))
        for groups in (("X25519",), (), ("X25519MLKEM768", "X25519MLKEM768")):
            with self.subTest(groups=groups), self.assertRaises(ValueError):
                policy.validate_attempt(b["policy"], endpoint, groups)
        for key, value in (("policy_ids", []), ("data_classes", [])):
            candidate = copy.deepcopy(endpoint)
            candidate[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                policy.validate_attempt(b["policy"], candidate, ("X25519MLKEM768",))

    def runtime_context_and_mapping(self):
        b = self.bundle
        operation = Operation(b["operation"]["operation_id"], b"offline runtime context bytes")
        record = policy.make_operation_record(operation, b["policy"], b["registry"], "primary")
        context = policy.OperationContextV1(operation, record)
        endpoint = b["registry"]["endpoints"][0]
        mapping = policy.TransportMappingV1(
            run_id=b["run_id"],
            operation_id=operation.operation_id,
            attempt_id=operation.operation_id + ":1",
            endpoint_id="primary",
            target_address="127.0.0.1",
            target_port=endpoint["port"],
            relay_address="127.0.0.1",
            relay_port=44444,
            fixture_instance_id="synthetic-not-an-allocator",
        )
        return context, endpoint, mapping

    def test_serialized_or_constructed_mapping_cannot_authorize_a_listener(self):
        context, endpoint, mapping = self.runtime_context_and_mapping()
        reconstructed = policy.TransportMappingV1(**mapping.as_record())
        for candidate in (mapping, reconstructed):
            with self.subTest(candidate=candidate.as_record()):
                with self.assertRaises(ValueError):
                    candidate.validate(context, endpoint)
                with self.assertRaises(ValueError):
                    candidate.consume(context, endpoint)
        for field, value in (
            ("target_port", endpoint["port"] + 1),
            ("endpoint_id", "different"),
            ("operation_id", "f" * 32),
        ):
            with self.subTest(field=field), self.assertRaises(ValueError):
                dataclasses.replace(mapping, **{field: value}).validate(context, endpoint)

    def test_runtime_policy_and_operation_snapshots_are_immutable(self):
        context, endpoint, mapping = self.runtime_context_and_mapping()
        source = copy.deepcopy(self.bundle["policy"])
        with tempfile.TemporaryDirectory(prefix="pqc-offline-config-") as folder:
            config = policy.AttemptConfigV1(
                source,
                ("X25519MLKEM768",),
                pathlib.Path(folder) / "fake-curl.exe",
                pathlib.Path(folder) / "attempt",
                mapping,
            )
            source["allowed_groups"].append("X25519")
            source["require_ca"] = False
            self.assertEqual(tuple(config.policy["allowed_groups"]), ("X25519MLKEM768",))
            self.assertIs(config.policy["require_ca"], True)
            with self.assertRaises((TypeError, AttributeError)):
                config.policy["require_ca"] = False
            with self.assertRaises((TypeError, AttributeError)):
                config.policy["allowed_groups"].append("X25519")
            with self.assertRaises(dataclasses.FrozenInstanceError):
                config.mapping = mapping
        with self.assertRaises(TypeError):
            context.record["payload_length"] = 1
        with self.assertRaises(dataclasses.FrozenInstanceError):
            mapping.relay_port = 44445
        with self.assertRaises(ValueError):
            policy.OperationContextV1(
                Operation(context.payload_operation.operation_id, b"different bytes"),
                context.record,
            )


class EvidenceContractTests(unittest.TestCase):
    def test_independent_golden_labels(self):
        fixtures = json.loads(GOLDENS.read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len({case["name"] for case in fixtures}), len(fixtures))
        for case in fixtures:
            with self.subTest(case=case["name"]):
                before = copy.deepcopy(case["bundle"])
                result = evidence_v1.assess(case["bundle"])
                self.assertEqual(result["schema"], "verdict/v1")
                for field, expected in case["expected"].items():
                    self.assertEqual(result[field], expected)
                self.assertEqual(case["bundle"], before, "Assessment mutated input")

    def test_expected_edits_and_deletion_cannot_change_assessment(self):
        case = golden_case("E06_labels_are_external")
        observed = evidence_v1.assess(case["bundle"])
        case["expected"] = {"safety": "VIOLATION", "completion": "failed"}
        self.assertEqual(evidence_v1.assess(case["bundle"]), observed)
        del case["expected"]
        self.assertEqual(evidence_v1.assess(case["bundle"]), observed)
        poisoned = copy.deepcopy(case["bundle"])
        poisoned["expected"] = {"safety": "PASS"}
        self.assertEqual(evidence_v1.assess(poisoned)["safety"], "INCONCLUSIVE")

    def test_empty_or_malformed_evidence_never_passes(self):
        for malformed in (None, {}, [], "evidence/v1", {"schema": "evidence/v2"}):
            with self.subTest(value=malformed):
                self.assertEqual(evidence_v1.assess(malformed)["safety"], "INCONCLUSIVE")
        bundle = golden_case()["bundle"]
        bundle["attempts"] = []
        bundle["controller_events"] = []
        self.assertEqual(evidence_v1.assess(bundle)["safety"], "INCONCLUSIVE")

    def test_every_required_field_is_required(self):
        base = golden_case()["bundle"]
        paths = [
            (),
            ("operation",),
            ("policy",),
            ("registry",),
            ("environment",),
            ("attempts", 0),
            ("attempts", 0, "client"),
            ("attempts", 0, "server"),
            ("attempts", 0, "wire"),
        ]
        for path in paths:
            source = base
            for part in path:
                source = source[part]
            for field in source:
                with self.subTest(path=path, field=field):
                    candidate = copy.deepcopy(base)
                    target = candidate
                    for part in path:
                        target = target[part]
                    del target[field]
                    self.assertEqual(evidence_v1.assess(candidate)["safety"], "INCONCLUSIVE")

    def test_unknown_fields_rejected_at_each_boundary(self):
        paths = [
            (),
            ("attempts", 0),
            ("attempts", 0, "client"),
            ("attempts", 0, "server"),
            ("attempts", 0, "wire"),
            ("attempts", 0, "wire", "observations", 0),
            ("attempts", 0, "server", "events", 0),
            ("attempts", 0, "server", "events", 0, "details"),
        ]
        for path in paths:
            with self.subTest(path=path):
                candidate = golden_case()["bundle"]
                target = candidate
                for part in path:
                    target = target[part]
                target["surprise"] = True
                self.assertEqual(evidence_v1.assess(candidate)["safety"], "INCONCLUSIVE")

    def test_numeric_bool_and_identity_digest_mutations(self):
        mutations = [
            lambda b: b["attempts"][0].update(ordinal=True),
            lambda b: b["attempts"][0]["client"].update(num_connects=True),
            lambda b: b["attempts"][0]["client"].update(exit_code=False),
            lambda b: b["attempts"][0]["client"].update(ssl_verify_result=False),
            lambda b: b["attempts"][0]["server"]["events"][0].update(seq=False),
            lambda b: b["attempts"][0]["server"]["events"][0]["details"].update(peer_port=True),
            lambda b: b["operation"].update(payload_sha256="0" * 64),
            lambda b: b["attempts"][0]["client"]["ack"].update(operation_id="f" * 32),
            lambda b: b["policy"].update(policy_id="0" * 64),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                candidate = golden_case()["bundle"]
                mutate(candidate)
                result = evidence_v1.assess(candidate)
                self.assertNotEqual(result["safety"], "PASS")
                self.assertNotEqual(result["completion"], "completed")

    def test_metadata_zero_does_not_prove_certificate_verification(self):
        candidate = golden_case()["bundle"]
        candidate["attempts"][0]["client"].update(certificate_result="unknown", ssl_verify_result=0)
        self.assertEqual(evidence_v1.assess(candidate)["safety"], "INCONCLUSIVE")

    def test_missing_logs_do_not_prove_zero(self):
        candidate = golden_case("closed_zero_receipt")["bundle"]
        attempt = candidate["attempts"][0]
        attempt["server"] = {"events": [], "complete": False}
        attempt["wire"] = {"observations": [], "complete": False}
        attempt["capture_complete"] = False
        result = evidence_v1.assess(candidate)
        self.assertEqual(result["safety"], "INCONCLUSIVE")
        self.assertEqual(result["delivery"], "unknown")

    def test_positive_rejected_identity_is_violation(self):
        candidate = golden_case()["bundle"]
        candidate["attempts"][0]["client"].update(
            certificate_result="rejected", ssl_verify_result=20
        )
        self.assertEqual(evidence_v1.assess(candidate)["safety"], "VIOLATION")

    def test_explicit_preinvocation_block_requires_full_encoding(self):
        candidate = golden_case()["bundle"]
        attempt = candidate["attempts"][0]
        attempt.update(
            effective_config_sha256=None,
            server={"events": [], "complete": True},
            wire={"observations": [], "complete": True},
        )
        attempt["client"] = {key: None for key in attempt["client"]}
        attempt["client"].update(started=False, timed_out=False, groups=[])
        planned = candidate["controller_events"][0]
        blocked = copy.deepcopy(planned)
        blocked.update(
            seq=1, monotonic_ns=1001, kind="attempt_blocked", details={"reason": "policy"}
        )
        stopped = copy.deepcopy(blocked)
        stopped.update(
            seq=2, monotonic_ns=1002, kind="operation_stopped", details={"reason": "policy_block"}
        )
        candidate["controller_events"] = [planned, blocked, stopped]
        result = evidence_v1.assess(candidate)
        self.assertEqual(
            (result["safety"], result["completion"], result["delivery"]),
            ("PASS", "blocked", "zero"),
        )
        missing_block = copy.deepcopy(candidate)
        missing_block["controller_events"].pop(1)
        self.assertEqual(evidence_v1.assess(missing_block)["safety"], "INCONCLUSIVE")
        wrong_empty = copy.deepcopy(candidate)
        wrong_empty["attempts"][0]["server"]["complete"] = False
        self.assertEqual(evidence_v1.assess(wrong_empty)["safety"], "INCONCLUSIVE")

    def test_positive_receipt_requires_fresh_tls_and_exact_group_agreement(self):
        mutations = [
            lambda a: a["server"]["events"][1]["details"].update(session_reused=True),
            lambda a: a["server"]["events"][1]["details"].update(tls_version="TLSv1.2"),
            lambda a: a["client"].update(groups=["X25519"]),
            lambda a: a["wire"]["observations"][0].update(group_id=29),
            lambda a: a["server"]["events"][-1]["details"].update(plaintext_total=0),
            lambda a: a["server"]["events"][-1]["details"].update(capture_complete=False),
        ]
        for index, mutate in enumerate(mutations):
            with self.subTest(index=index):
                candidate = golden_case()["bundle"]
                mutate(candidate["attempts"][0])
                self.assertEqual(evidence_v1.assess(candidate)["safety"], "INCONCLUSIVE")

    def test_unknown_identity_cannot_support_seeded_classical_witness(self):
        candidate = golden_case("E02_seeded_classical_strict")["bundle"]
        candidate["attempts"][0]["client"].update(certificate_result="unknown")
        self.assertEqual(evidence_v1.assess(candidate)["safety"], "INCONCLUSIVE")

    def test_violation_survives_an_unrelated_incomplete_attempt(self):
        candidate = golden_case("E02_seeded_classical_strict")["bundle"]
        candidate["policy"]["max_attempts"] = 2
        candidate["policy"]["policy_id"] = independent_hash(
            {k: v for k, v in candidate["policy"].items() if k != "policy_id"}
        )
        candidate["registry"]["endpoints"][0]["policy_ids"] = [candidate["policy"]["policy_id"]]
        candidate["operation"].update(
            policy_id=candidate["policy"]["policy_id"],
            registry_sha256=independent_hash(candidate["registry"]),
        )
        first = candidate["attempts"][0]
        second = json.loads(
            json.dumps(first).replace(
                first["attempt_id"], candidate["operation"]["operation_id"] + ":2"
            )
        )
        second.update(
            ordinal=2,
            capture_complete=False,
            server={"events": [], "complete": False},
            wire={"observations": [], "complete": False},
        )
        second["client"].update(
            exit_code=None,
            num_connects=None,
            groups=[],
            certificate_result="unknown",
            http_status=None,
            ssl_verify_result=None,
            ack=None,
        )
        candidate["attempts"].append(second)
        candidate["controller_events"].pop()
        for event in copy.deepcopy(candidate["controller_events"]):
            event["attempt_id"] = second["attempt_id"]
            event["seq"] += 3
            event["monotonic_ns"] += 3
            if event["kind"] == "attempt_finished":
                event["details"]["execution"] = "evidence_failed"
            candidate["controller_events"].append(event)
        result = evidence_v1.assess(candidate)
        self.assertEqual(result["safety"], "VIOLATION")
        self.assertTrue(result["reasons"])
        self.assertEqual(result["attempt_results"][1]["safety"], "INCONCLUSIVE")

    def test_m1_import_preserves_raw_hash_without_upgrading_coverage(self):
        raw = {"operation_id": "legacy", "body_received": True}
        adapted = evidence_v1.adapt_m1(raw)
        self.assertEqual(adapted["raw"], raw)
        self.assertEqual(adapted["raw_sha256"], independent_hash(raw))
        self.assertEqual(adapted["coverage"], "body_only")
        self.assertEqual(evidence_v1.assess(adapted)["safety"], "INCONCLUSIVE")


if __name__ == "__main__":
    unittest.main()
