"""Exercise strict acceptance using actual unittest outcomes."""
import io
import unittest

from scripts.check_suite import campaign_ok, run_suite


class GateTests(unittest.TestCase):
    def outcome(self, method):
        class Sample(unittest.TestCase):
            def runTest(self):
                method(self)
        return run_suite(unittest.TestSuite([Sample()]), stream=io.StringIO())

    def test_pass(self):
        self.assertEqual(self.outcome(lambda case: case.assertTrue(True)), 0)

    def test_failure(self):
        self.assertEqual(self.outcome(lambda case: case.fail('real failure')), 1)

    def test_skip(self):
        self.assertEqual(self.outcome(lambda case: case.skipTest('missing tool')), 1)

    def test_error(self):
        def error(case):
            raise RuntimeError('real error')
        self.assertEqual(self.outcome(error), 1)

    def test_empty_suite(self):
        self.assertEqual(run_suite(unittest.TestSuite(), stream=io.StringIO()), 1)

    def test_campaign_accepts_expected_seeded_violations(self):
        self.assertTrue(campaign_ok(dict(status='completed', rows=2,
            execution_failures=0, model_mismatches=0, observer_disagreements=0,
            verdicts={'VIOLATION': 1})))

    def test_campaign_rejects_missing_or_nonzero_fields(self):
        clean = dict(status='completed', rows=2, execution_failures=0,
                     model_mismatches=0, observer_disagreements=0)
        for key in ('execution_failures', 'model_mismatches', 'observer_disagreements'):
            with self.subTest(key=key):
                self.assertFalse(campaign_ok({**clean, key: 1}))
                self.assertFalse(campaign_ok({k: v for k, v in clean.items() if k != key}))
