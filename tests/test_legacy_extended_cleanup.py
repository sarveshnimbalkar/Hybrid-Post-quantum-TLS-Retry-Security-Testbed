"""Differential characterization before v2 and posthoc classifier cleanup."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from analysis.phase4 import eligible_unlinked
from pqc_model import evidence_v2
from pqc_model.test_evidence_v2 import envelope
from tests.test_legacy_evidence_cleanup import frozen, outcome, variants


def posthoc(groups, failed):
    path = Path(eligible_unlinked.__file__).with_name("test_eligible_unlinked.py")
    spec = importlib.util.spec_from_file_location("legacy_posthoc_test_fixture", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict("sys.modules", {"eligible_unlinked": eligible_unlinked}):
        spec.loader.exec_module(module)
    return module.evidence(groups, failed)


class LegacyExtendedTests(unittest.TestCase):
    def test_v2_frozen_verdicts(self):
        baseline = frozen(evidence_v2, "legacy_evidence_v2_before.txt")
        original = baseline["assess"]
        for status in (200, 503):
            for value in variants(envelope(status)):
                self.assertEqual(outcome(original, value), outcome(evidence_v2.assess, value))
                bundle = value.get("bundle")
                trace = value.get("trace")
                if (
                    isinstance(bundle, dict)
                    and isinstance(bundle.get("attempts"), list)
                    and isinstance(trace, list)
                ):
                    for attempt, observation in zip(bundle["attempts"], trace, strict=False):
                        for accepted in (0, 1):
                            self.assertEqual(
                                outcome(
                                    baseline["_trace_reasons"],
                                    value.get("case"),
                                    attempt,
                                    observation,
                                    accepted,
                                ),
                                outcome(
                                    evidence_v2._trace_reasons,
                                    value.get("case"),
                                    attempt,
                                    observation,
                                    accepted,
                                ),
                            )

    def test_posthoc_frozen_verdicts(self):
        original = frozen(eligible_unlinked, "legacy_eligible_before.txt")["classify"]
        for groups in ([4588], [29], [None], [4588, 29], [None, 4588]):
            for failed in (False, True):
                evidence, parsed = posthoc(groups, failed)
                for value in variants(dict(evidence=evidence, parsed=parsed)):
                    self.assertEqual(
                        outcome(original, value["evidence"], value["parsed"]),
                        outcome(eligible_unlinked.classify, value["evidence"], value["parsed"]),
                    )
