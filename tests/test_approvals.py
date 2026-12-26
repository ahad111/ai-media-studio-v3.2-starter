"""Tests for approval workflow."""
import unittest

from media_studio.approvals import (
    ApprovalRecord,
    ApprovalStatus,
    ApprovalStore,
    ApprovalTarget,
)


class TestApprovalRecord(unittest.TestCase):
    def test_frozen(self):
        rec = ApprovalRecord(
            id="1", run_id="r1", target="TOPIC", target_id="t1",
            bound_hash="h" * 64, status="APPROVED", reviewer_id="u1",
            reviewer_role="OWNER",
        )
        with self.assertRaises(AttributeError):
            rec.status = "REJECTED"

    def test_valid_for_matching_hash(self):
        rec = ApprovalRecord(
            id="1", run_id="r1", target="TOPIC", target_id="t1",
            bound_hash="h" * 64, status="APPROVED", reviewer_id="u1",
            reviewer_role="OWNER",
        )
        self.assertTrue(rec.is_valid_for("h" * 64))

    def test_invalid_for_mismatched_hash(self):
        rec = ApprovalRecord(
            id="1", run_id="r1", target="TOPIC", target_id="t1",
            bound_hash="h" * 64, status="APPROVED", reviewer_id="u1",
            reviewer_role="OWNER",
        )
        self.assertFalse(rec.is_valid_for("x" * 64))

    def test_pending_not_valid(self):
        rec = ApprovalRecord(
            id="1", run_id="r1", target="TOPIC", target_id="t1",
            bound_hash="h" * 64, status="PENDING", reviewer_id="",
            reviewer_role="",
        )
        self.assertFalse(rec.is_valid_for("h" * 64))


class TestApprovalStore(unittest.TestCase):
    def setUp(self):
        self.store = ApprovalStore()

    def test_request_creates_pending(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.assertEqual(rec.status, ApprovalStatus.PENDING.value)
        self.assertEqual(rec.revision, 1)

    def test_approve(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        approved = self.store.approve(rec.id, "owner1", "OWNER", "looks good")
        self.assertEqual(approved.status, ApprovalStatus.APPROVED.value)
        self.assertEqual(approved.reviewer_id, "owner1")
        self.assertEqual(approved.reason, "looks good")

    def test_reject_requires_reason(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        with self.assertRaises(ValueError):
            self.store.reject(rec.id, "owner1", "OWNER", "")

    def test_reject(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        rejected = self.store.reject(rec.id, "owner1", "OWNER", "not relevant")
        self.assertEqual(rejected.status, ApprovalStatus.REJECTED.value)

    def test_cannot_approve_twice(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.store.approve(rec.id, "o1", "OWNER")
        with self.assertRaises(ValueError):
            self.store.approve(rec.id, "o1", "OWNER")

    def test_cannot_reject_approved(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.store.approve(rec.id, "o1", "OWNER")
        with self.assertRaises(ValueError):
            self.store.reject(rec.id, "o1", "OWNER", "oops")

    def test_staleness_detection(self):
        rec = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.store.approve(rec.id, "o1", "OWNER")
        self.assertFalse(self.store.check_staleness(rec.id, "h" * 64))
        self.assertTrue(self.store.check_staleness(rec.id, "x" * 64))

    def test_staleness_missing_id(self):
        self.assertTrue(self.store.check_staleness("nope", "h" * 64))

    def test_revision_tracking(self):
        r1 = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.assertEqual(r1.revision, 1)
        r2 = self.store.request_approval("r1", "TOPIC", "t1", "x" * 64)
        self.assertEqual(r2.revision, 2)
        old = self.store.get(r1.id)
        self.assertEqual(old.status, ApprovalStatus.SUPERSEDED.value)

    def test_history(self):
        r1 = self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        r2 = self.store.request_approval("r1", "TOPIC", "t1", "x" * 64)
        history = self.store.history("r1", "TOPIC", "t1")
        self.assertEqual(len(history), 2)

    def test_pending_for_run(self):
        self.store.request_approval("r1", "TOPIC", "t1", "h" * 64)
        self.store.request_approval("r1", "SCRIPT", "s1", "h" * 64)
        rec3 = self.store.request_approval("r2", "TOPIC", "t2", "h" * 64)
        self.store.approve(rec3.id, "o1", "OWNER")
        pending = self.store.pending_for_run("r1")
        self.assertEqual(len(pending), 2)

    def test_get_missing(self):
        self.assertIsNone(self.store.get("nope"))

    def test_approve_missing_raises(self):
        with self.assertRaises(ValueError):
            self.store.approve("nope", "o1", "OWNER")

    def test_reject_missing_raises(self):
        with self.assertRaises(ValueError):
            self.store.reject("nope", "o1", "OWNER", "reason")

    def test_all_target_types(self):
        for t in ApprovalTarget:
            rec = self.store.request_approval("r1", t.value, f"id-{t.value}", "h" * 64)
            self.assertEqual(rec.target, t.value)


if __name__ == "__main__":
    unittest.main()
