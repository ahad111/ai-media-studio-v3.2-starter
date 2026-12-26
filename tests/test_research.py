"""Tests for R03: research source, topic approval, claim ledger."""
import tempfile
import unittest
from pathlib import Path

from media_studio.research import (
    ResearchSource, ResearchStore, SourceType,
    TopicProposal, TopicStatus,
)
from media_studio.claims import Claim, ClaimLedger, ClaimStatus


class TestResearchSource(unittest.TestCase):
    def test_valid_source(self):
        s = ResearchSource(
            source_id="SRC-001", source_type=SourceType.OWNER_PROVIDED,
            title="THE LAST STALLION concept", provider="owner",
            content="Original fiction about Nox, a wild stallion.",
        )
        self.assertTrue(len(s.content_hash) == 64)
        self.assertFalse(s.is_fixture)

    def test_empty_content_rejected(self):
        with self.assertRaises(ValueError):
            ResearchSource(
                source_id="SRC-002", source_type=SourceType.OWNER_PROVIDED,
                title="Empty", provider="owner", content="   ",
            )

    def test_fixture_source(self):
        s = ResearchSource(
            source_id="SRC-003", source_type=SourceType.FIXTURE,
            title="Fixture", provider="system",
            content="Fixture research data", is_fixture=True,
        )
        self.assertTrue(s.is_fixture)

    def test_content_hash_deterministic(self):
        s1 = ResearchSource(
            source_id="SRC-A", source_type=SourceType.OWNER_PROVIDED,
            title="Test", provider="owner", content="Same content",
        )
        s2 = ResearchSource(
            source_id="SRC-B", source_type=SourceType.OWNER_PROVIDED,
            title="Test2", provider="owner", content="Same content",
        )
        self.assertEqual(s1.content_hash, s2.content_hash)


class TestResearchStore(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.store = ResearchStore(Path(self.td) / "research.db")
        self.source = ResearchSource(
            source_id="SRC-001", source_type=SourceType.OWNER_PROVIDED,
            title="THE LAST STALLION concept",
            content="Nox is a wild black stallion, last of his kind on the open plains.",
            provider="owner",
        )
        self.store.add_source(self.source)

    def tearDown(self):
        self.store.close()

    def test_add_and_get_source(self):
        s = self.store.get_source("SRC-001")
        self.assertEqual(s.title, "THE LAST STALLION concept")
        self.assertEqual(s.source_type, SourceType.OWNER_PROVIDED)

    def test_missing_source_raises(self):
        with self.assertRaises(KeyError):
            self.store.get_source("NONEXISTENT")

    def test_propose_topic(self):
        proposal = TopicProposal(
            topic_id="TOP-001",
            title="THE LAST STALLION",
            angle="90s cinematic fiction about Nox, a wild stallion",
            source_ids=("SRC-001",),
            genre="cinematic_fiction",
            originality_statement="Original fiction, no real events",
        )
        self.store.propose_topic(proposal)
        t = self.store.get_topic("TOP-001")
        self.assertEqual(t.status, TopicStatus.PROPOSED)
        self.assertIn("SRC-001", t.source_ids)

    def test_propose_with_missing_source_raises(self):
        proposal = TopicProposal(
            topic_id="TOP-002", title="Bad", angle="missing source",
            source_ids=("NONEXISTENT",),
        )
        with self.assertRaises(KeyError):
            self.store.propose_topic(proposal)

    def test_approve_topic(self):
        proposal = TopicProposal(
            topic_id="TOP-001", title="THE LAST STALLION",
            angle="cinematic fiction", source_ids=("SRC-001",),
        )
        self.store.propose_topic(proposal)
        approved = self.store.approve_topic("TOP-001", "dec-001")
        self.assertEqual(approved.status, TopicStatus.APPROVED)
        self.assertEqual(approved.owner_decision_id, "dec-001")

    def test_reject_topic(self):
        proposal = TopicProposal(
            topic_id="TOP-001", title="Test", angle="test",
            source_ids=("SRC-001",),
        )
        self.store.propose_topic(proposal)
        rejected = self.store.reject_topic("TOP-001", "Not suitable")
        self.assertEqual(rejected.status, TopicStatus.REJECTED)
        self.assertEqual(rejected.rejection_reason, "Not suitable")

    def test_double_reject_raises(self):
        proposal = TopicProposal(
            topic_id="TOP-001", title="Test", angle="test",
            source_ids=("SRC-001",),
        )
        self.store.propose_topic(proposal)
        self.store.reject_topic("TOP-001", "No")
        with self.assertRaises(ValueError):
            self.store.reject_topic("TOP-001", "Again")

    def test_cannot_approve_rejected(self):
        proposal = TopicProposal(
            topic_id="TOP-001", title="Test", angle="test",
            source_ids=("SRC-001",),
        )
        self.store.propose_topic(proposal)
        self.store.reject_topic("TOP-001", "No")
        with self.assertRaises(ValueError):
            self.store.approve_topic("TOP-001", "dec-001")

    def test_list_topics_by_status(self):
        for i in range(3):
            self.store.propose_topic(TopicProposal(
                topic_id=f"TOP-{i}", title=f"Topic {i}",
                angle="test", source_ids=("SRC-001",),
            ))
        self.store.approve_topic("TOP-0", "dec-1")
        proposed = self.store.list_topics(TopicStatus.PROPOSED)
        approved = self.store.list_topics(TopicStatus.APPROVED)
        self.assertEqual(len(proposed), 2)
        self.assertEqual(len(approved), 1)


class TestClaimLedger(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.ledger = ClaimLedger(Path(self.td) / "claims.db")

    def tearDown(self):
        self.ledger.close()

    def test_add_and_get_claim(self):
        c = Claim(claim_id="CLM-001", text="Nox is a wild stallion",
                  source_id="SRC-001", topic_id="TOP-001")
        self.ledger.add_claim(c)
        got = self.ledger.get_claim("CLM-001")
        self.assertEqual(got.text, "Nox is a wild stallion")
        self.assertEqual(got.status, ClaimStatus.UNVERIFIED)

    def test_empty_claim_text_rejected(self):
        with self.assertRaises(ValueError):
            Claim(claim_id="CLM-002", text="  ",
                  source_id="SRC-001", topic_id="TOP-001")

    def test_verify_claim(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Fiction claim",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        verified = self.ledger.verify_claim("CLM-001", "Owner confirmed original fiction")
        self.assertEqual(verified.status, ClaimStatus.VERIFIED)

    def test_dispute_claim(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Disputed fact",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        disputed = self.ledger.dispute_claim("CLM-001", "Contradicts source")
        self.assertEqual(disputed.status, ClaimStatus.DISPUTED)

    def test_retract_claim(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Wrong claim",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        retracted = self.ledger.retract_claim("CLM-001", "Withdrawn")
        self.assertEqual(retracted.status, ClaimStatus.RETRACTED)

    def test_cannot_verify_retracted(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Retracted",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.retract_claim("CLM-001", "Gone")
        with self.assertRaises(ValueError):
            self.ledger.verify_claim("CLM-001", "Try to verify")

    def test_cannot_dispute_retracted(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Retracted",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.retract_claim("CLM-001", "Gone")
        with self.assertRaises(ValueError):
            self.ledger.dispute_claim("CLM-001", "Dispute")

    def test_has_unresolved_blocks(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Unverified claim",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.assertTrue(self.ledger.has_unresolved("TOP-001"))
        self.assertFalse(self.ledger.all_verified("TOP-001"))

    def test_disputed_blocks(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Disputed",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.dispute_claim("CLM-001", "Problem")
        self.assertTrue(self.ledger.has_unresolved("TOP-001"))

    def test_all_verified_passes(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Fact A",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.add_claim(Claim(
            claim_id="CLM-002", text="Fact B",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.verify_claim("CLM-001", "OK")
        self.ledger.verify_claim("CLM-002", "OK")
        self.assertTrue(self.ledger.all_verified("TOP-001"))
        self.assertFalse(self.ledger.has_unresolved("TOP-001"))

    def test_retracted_excluded_from_verification(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-001", text="Good",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.add_claim(Claim(
            claim_id="CLM-002", text="Bad",
            source_id="SRC-001", topic_id="TOP-001",
        ))
        self.ledger.verify_claim("CLM-001", "OK")
        self.ledger.retract_claim("CLM-002", "Removed")
        self.assertTrue(self.ledger.all_verified("TOP-001"))

    def test_claims_for_topic(self):
        for i in range(3):
            self.ledger.add_claim(Claim(
                claim_id=f"CLM-{i}", text=f"Claim {i}",
                source_id="SRC-001", topic_id="TOP-001",
            ))
        self.ledger.add_claim(Claim(
            claim_id="CLM-OTHER", text="Other topic",
            source_id="SRC-001", topic_id="TOP-002",
        ))
        claims = self.ledger.claims_for_topic("TOP-001")
        self.assertEqual(len(claims), 3)

    def test_fixture_claim_marked(self):
        self.ledger.add_claim(Claim(
            claim_id="CLM-F", text="Fixture claim",
            source_id="SRC-001", topic_id="TOP-001",
            is_fixture=True,
        ))
        got = self.ledger.get_claim("CLM-F")
        self.assertTrue(got.is_fixture)


if __name__ == "__main__":
    unittest.main()
