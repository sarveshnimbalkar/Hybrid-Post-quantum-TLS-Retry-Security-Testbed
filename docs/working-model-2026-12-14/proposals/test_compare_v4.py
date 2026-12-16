"""Observer comparisons use shared observations, never expected labels."""

import copy
import importlib
import unittest

from .test_evidence_v3 import envelope


class CompareV4Tests(unittest.TestCase):
    def test_contradictory_receipt_order_cannot_supply_a_violation(self):
        m = importlib.import_module("pqc_model.compare_v4")
        for renumber in (False, True):
            for linkage in (False, True):
                with self.subTest(renumber=renumber, linkage=linkage):
                    e = envelope((29,))
                    events = e["server_capture"]["events"]
                    events[1], events[2] = events[2], events[1]
                    if renumber:
                        for i, event in enumerate(events):
                            event["seq"] = i
                    self.assertEqual(
                        m.classify(e, self.parsed((29,)), linkage=linkage)["safety"],
                        "INCONCLUSIVE",
                    )

    def test_zero_receipt_requires_exact_capture_installation(self):
        m = importlib.import_module("pqc_model.compare_v4")
        for started in (True, False, None, 0, 1, "true"):
            for linkage in (False, True):
                with self.subTest(started=started, linkage=linkage):
                    e = envelope((29,))
                    events = e["server_capture"]["events"]
                    events[:] = [
                        event
                        for event in events
                        if event["kind"]
                        in ("tcp_accept", "handshake_complete", "connection_closed")
                    ]
                    for i, event in enumerate(events):
                        event["seq"] = i
                    events[-1]["details"].update(capture_started=started, plaintext_total=0)
                    self.assertEqual(
                        m.classify(e, self.parsed((29,)), linkage=linkage)["safety"],
                        "PASS" if started is True else "INCONCLUSIVE",
                    )

    def test_invalid_other_sequence_does_not_erase_valid_positive_witness(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((29, 4588))
        events = e["server_capture"]["events"]
        events[-1]["seq"] += 1
        self.assertEqual(
            m.classify(e, self.parsed((29, 4588)), linkage=True)["safety"], "VIOLATION"
        )

    def test_unknown_event_and_float_wire_port_cannot_support_a_verdict(self):
        m = importlib.import_module("pqc_model.compare_v4")
        for group in (4588, 29):
            for malformed in ("event", "port"):
                for linkage in (True, False):
                    with self.subTest(group=group, malformed=malformed, linkage=linkage):
                        e = envelope((group,))
                        if malformed == "event":
                            event = copy.deepcopy(e["server_capture"]["events"][1])
                            event["kind"] = "garbage"
                            e["server_capture"]["events"].insert(2, event)
                            for i, item in enumerate(e["server_capture"]["events"]):
                                item["seq"] = i
                        else:
                            wire = e["wire"]["observations"][0]
                            wire["upstream_local_port"] = float(wire["upstream_local_port"])
                        self.assertEqual(
                            m.classify(e, self.parsed((group,)), linkage=linkage)["safety"],
                            "INCONCLUSIVE",
                        )

    def test_ablation_records_actual_field_loss_without_mutating_sources(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((29, 4588))
        p = self.parsed((29, 4588))
        before = copy.deepcopy((e, p))
        results = m.ablation_suite(e, p)
        self.assertEqual(results["full_linkage"]["safety"], "VIOLATION")
        self.assertEqual(results["without_linkage"]["safety"], "INCONCLUSIVE")
        self.assertEqual(results["without_negotiated_group"]["safety"], "INCONCLUSIVE")
        self.assertEqual(results["without_plaintext_receipt"]["safety"], "INCONCLUSIVE")
        self.assertEqual(results["without_partial_receipt_counts"]["safety"], "INCONCLUSIVE")
        self.assertEqual((e, p), before)

    def test_orphan_receipt_cannot_be_ignored(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588,))
        event = copy.deepcopy(e["server_capture"]["events"][2])
        event.update(connection_id="orphan", seq=len(e["server_capture"]["events"]))
        e["server_capture"]["events"].append(event)
        self.assertEqual(
            m.classify(e, self.parsed((4588,)), linkage=True)["safety"], "INCONCLUSIVE"
        )

    def test_reused_wire_identity_cannot_hide_classical_receipt(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588, 29))
        e["wire"]["observations"][1]["connection_id"] = 1
        self.assertEqual(
            m.classify(e, self.parsed((4588, 29)), linkage=True)["safety"], "INCONCLUSIVE"
        )

    def parsed(self, groups):
        return [
            dict(connection_id=i + 1, status="observed", selected_group=g, errors=[])
            for i, g in enumerate(groups)
        ]

    def test_linked_classical_receipt_is_violation_unlinked_ambiguous(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588, 29))
        p = self.parsed((4588, 29))
        self.assertEqual(m.classify(e, p, linkage=True)["safety"], "VIOLATION")
        self.assertEqual(m.classify(e, p, linkage=False)["safety"], "INCONCLUSIVE")

    def test_all_groups_allowed_does_not_require_receipt_linkage(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588,))
        self.assertEqual(m.classify(e, self.parsed((4588,)), linkage=False)["safety"], "PASS")

    def test_unlinked_all_classical_receipt_is_still_decidable(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((29,))
        self.assertEqual(m.classify(e, self.parsed((29,)), linkage=False)["safety"], "VIOLATION")

    def test_missing_wire_or_capture_is_not_safe(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588,))
        self.assertEqual(m.classify(e, [], linkage=True)["safety"], "INCONCLUSIVE")
        e["server_capture"]["complete"] = False
        self.assertEqual(
            m.classify(e, self.parsed((4588,)), linkage=True)["safety"], "INCONCLUSIVE"
        )

    def test_error_does_not_erase_another_valid_violation(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((29, 4588))
        p = self.parsed((29, 4588))
        p[1].update(status="unknown", errors=["truncated"])
        self.assertEqual(m.classify(e, p, linkage=True)["safety"], "VIOLATION")

    def test_input_not_mutated(self):
        m = importlib.import_module("pqc_model.compare_v4")
        e = envelope((4588,))
        p = self.parsed((4588,))
        a, b = copy.deepcopy(e), copy.deepcopy(p)
        m.classify(e, p, linkage=True)
        self.assertEqual(e, a)
        self.assertEqual(p, b)
