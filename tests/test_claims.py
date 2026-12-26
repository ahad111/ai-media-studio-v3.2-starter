"""Tests for claim ledger."""
import tempfile
import unittest
from pathlib import Path

from media_studio.claims import Claim, ClaimLedger, ClaimStatus


class TestClaim(unittest.TestCase):
    def test_valid_claim(self):
        c = Claim("c1", "Mustangs run wild in Montana", "src-1", "t-1")
        self.assertEqual(c.status, ClaimStatus.UNVERIFIED)

    def test_empty_text_raises(self):
        with self.assertRaises(ValueError):
            Claim("c1", "  ", "src-1", "t-1")

    def test_frozen(self):
        c = Claim("c1", "Some claim", "src-1", "t-1")
        with self.assertRaises(AttributeError):
            c.text = "changed"


class TestClaimLedger(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.db_path = Path(self.tmpdir) / "claims.db"
        self.ledger = ClaimLedger(self.db_path)

    def tearDown(self):
        self.ledger.close()

    def test_add_and_get(self):
        c = Claim("c1", "Wild mustangs in Montana", "src-1", "stallion")
        self.ledger.add_claim(c)
        got = self.ledger.get_claim("c1")
        self.assertEqual(got.text, c.text)
        self.assertEqual(got.status, ClaimStatus.UNVERIFIED)

    def test_get_missing_raises(self):
        with self.assertRaises(KeyError):
            self.ledger.get_claim("nonexistent")

    def test_verify(self):
        self.ledger.add_claim(Claim("c1", "Some fact", "src-1", "t-1"))
        verified = self.ledger.verify_claim("c1", "Confirmed by source")
        self.assertEqual(verified.status, ClaimStatus.VERIFIED)

    def test_dispute(self):
        self.ledger.add_claim(Claim("c1", "Some fact", "src-1", "t-1"))
        disputed = self.ledger.dispute_claim("c1", "Source unreliable")
        self.assertEqual(disputed.status, ClaimStatus.DISPUTED)

    def test_retract(self):
        self.ledger.add_claim(Claim("c1", "Some fact", "src-1", "t-1"))
        retracted = self.ledger.retract_claim("c1", "Withdrawn")
        self.assertEqual(retracted.status, ClaimStatus.RETRACTED)

    def test_cannot_verify_retracted(self):
        self.ledger.add_claim(Claim("c1", "Some fact", "src-1", "t-1"))
        self.ledger.retract_claim("c1", "Gone")
        with self.assertRaises(ValueError):
            self.ledger.verify_claim("c1", "Trying to verify")

    def test_cannot_dispute_retracted(self):
        self.ledger.add_claim(Claim("c1", "Some fact", "src-1", "t-1"))
        self.ledger.retract_claim("c1", "Gone")
        with self.assertRaises(ValueError):
            self.ledger.dispute_claim("c1", "Trying to dispute")

    def test_claims_for_topic(self):
        self.ledger.add_claim(Claim("c1", "Fact 1", "src-1", "stallion"))
        self.ledger.add_claim(Claim("c2", "Fact 2", "src-2", "stallion"))
        self.ledger.add_claim(Claim("c3", "Fact 3", "src-3", "other"))
        claims = self.ledger.claims_for_topic("stallion")
        self.assertEqual(len(claims), 2)

    def test_has_unresolved(self):
        self.ledger.add_claim(Claim("c1", "Fact 1", "src-1", "stallion"))
        self.assertTrue(self.ledger.has_unresolved("stallion"))
        self.ledger.verify_claim("c1", "ok")
        self.assertFalse(self.ledger.has_unresolved("stallion"))

    def test_all_verified(self):
        self.ledger.add_claim(Claim("c1", "Fact 1", "src-1", "stallion"))
        self.assertFalse(self.ledger.all_verified("stallion"))
        self.ledger.verify_claim("c1", "ok")
        self.assertTrue(self.ledger.all_verified("stallion"))

    def test_all_verified_ignores_retracted(self):
        self.ledger.add_claim(Claim("c1", "Fact 1", "src-1", "t-1"))
        self.ledger.add_claim(Claim("c2", "Fact 2", "src-2", "t-1"))
        self.ledger.verify_claim("c1", "ok")
        self.ledger.retract_claim("c2", "gone")
        self.assertTrue(self.ledger.all_verified("t-1"))

    def test_no_claims_all_verified(self):
        self.assertTrue(self.ledger.all_verified("empty-topic"))

    def test_fixture_flag(self):
        c = Claim("c1", "Fixture claim", "src-1", "t-1", is_fixture=True)
        self.ledger.add_claim(c)
        got = self.ledger.get_claim("c1")
        self.assertTrue(got.is_fixture)


if __name__ == "__main__":
    unittest.main()
