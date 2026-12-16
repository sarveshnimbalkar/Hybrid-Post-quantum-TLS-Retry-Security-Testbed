"""Properties over synthetic, internally consistent evidence populations.

Run explicitly with the optional requirements-audit.txt environment. Event
order and contradictory additions are deliberately outside these properties:
they change the meaning of a connection's lifecycle or invalidate its witness.
"""

import copy
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from pqc_model.compare_v4 import classify
from pqc_model.evidence_v3 import assess
from pqc_model.test_evidence_v3 import envelope

GROUPS = st.lists(st.sampled_from([29, 4588]), min_size=1, max_size=6)


def parsed(groups):
    return [
        dict(connection_id=i + 1, status="observed", selected_group=group, errors=[])
        for i, group in enumerate(groups)
    ]


class ClassifierProperties(unittest.TestCase):
    @settings(max_examples=50, deadline=None)
    @given(GROUPS)
    def test_deterministic_and_does_not_mutate_inputs(self, groups):
        evidence = envelope(groups)
        original = copy.deepcopy(evidence)
        extraction = parsed(groups)
        original_extraction = copy.deepcopy(extraction)
        self.assertEqual(assess(evidence), assess(copy.deepcopy(evidence)))
        self.assertEqual(
            classify(evidence, extraction, linkage=True),
            classify(copy.deepcopy(evidence), copy.deepcopy(extraction), linkage=True),
        )
        self.assertEqual(evidence, original)
        self.assertEqual(extraction, original_extraction)

    @settings(max_examples=50, deadline=None)
    @given(st.lists(st.sampled_from([29, 4588]), max_size=6))
    def test_added_independent_connections_preserve_valid_violation(self, additions):
        groups = [29, *additions]
        evidence = envelope(groups)
        self.assertEqual(assess(evidence)["safety"], "VIOLATION")
        self.assertEqual(classify(evidence, parsed(groups), linkage=True)["safety"], "VIOLATION")

    @settings(max_examples=50, deadline=None)
    @given(GROUPS, st.sampled_from(["operation_id", "payload_sha256", "server_capture", "wire"]))
    def test_removing_required_operation_evidence_never_passes(self, groups, field):
        evidence = envelope(groups)
        evidence.pop(field)
        self.assertNotEqual(assess(evidence)["safety"], "PASS")

    @settings(max_examples=50, deadline=None)
    @given(
        GROUPS,
        st.sampled_from(
            ["allowed_group_ids", "operation_id", "server_capture", "wire", "cleanup_ok"]
        ),
    )
    def test_comparator_missing_required_contract_never_passes(self, groups, field):
        evidence = envelope(groups)
        evidence.pop(field)
        self.assertNotEqual(classify(evidence, parsed(groups), linkage=True)["safety"], "PASS")

    @settings(max_examples=50, deadline=None)
    @given(GROUPS, st.data())
    def test_independent_observation_and_parsed_permutations(self, groups, data):
        evidence = envelope(groups)
        extraction = parsed(groups)
        original_assessment = assess(evidence)
        original_classification = classify(evidence, extraction, linkage=True)
        evidence["wire"]["observations"] = list(
            data.draw(st.permutations(evidence["wire"]["observations"]), label="observations")
        )
        extraction = list(data.draw(st.permutations(extraction), label="parsed"))
        self.assertEqual(assess(evidence), original_assessment)
        self.assertEqual(classify(evidence, extraction, linkage=True), original_classification)


if __name__ == "__main__":
    unittest.main()
