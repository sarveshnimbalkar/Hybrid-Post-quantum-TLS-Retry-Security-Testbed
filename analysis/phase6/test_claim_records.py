import hashlib
import unittest

from claim_records import bind_text, check_records, normalized_claim


class ClaimRecordTests(unittest.TestCase):
    def test_normalization_preserves_wording_and_removes_only_markers(self):
        text = "  Count  2 [claim:C001] [evidence:E001,E005] [@E001] "
        self.assertEqual(normalized_claim(text), "Count 2")

    def test_binding_is_idempotent_and_never_asserts_human_verification(self):
        text = "## Results\nCount 2. [evidence:E001,E005]\n"
        bound, rows = bind_text(text)
        rebound, again = bind_text(bound)
        self.assertEqual((bound, rows), (rebound, again))
        self.assertEqual(rows[0]["verification_status"], "unverified")
        self.assertEqual(rows[0]["evidence_ids"], "E001;E005")
        self.assertEqual(rows[0]["claim_text_sha256"], hashlib.sha256(b"Count 2.").hexdigest())
        check_records(bound, rows, {"E001", "E005"})

    def test_wording_edit_is_detected(self):
        bound, rows = bind_text("Count 2. [evidence:E001]\n")
        with self.assertRaisesRegex(ValueError, "hash"):
            check_records(bound.replace("Count 2", "Count 3"), rows, {"E001"})

    def test_unknown_evidence_is_rejected(self):
        bound, rows = bind_text("A result. [evidence:E099]\n")
        with self.assertRaisesRegex(ValueError, "evidence"):
            check_records(bound, rows, {"E001"})

    def test_duplicate_claim_and_malformed_evidence_fail_closed(self):
        with self.assertRaises(ValueError):
            bind_text("Bad. [evidence:garbage]\n")
        with self.assertRaises(ValueError):
            bind_text("A. [claim:C001] [evidence:E001]\nB. [claim:C001] [evidence:E001]\n")
