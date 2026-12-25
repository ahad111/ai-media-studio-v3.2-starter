import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from media_studio.core import Studio, StudioError, digest

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"db.sqlite3"
        self.s=Studio(self.path)
        self.r=self.s.create_batch("2026-12-24")

    def decide(self, **kwargs):
        base={"run_id":self.r["id"],"expected_version":self.r["version"],"proposal_hash":self.r["proposal_hash"],"action":"approve","topic_id":self.r["proposals"][0]["id"]}
        base.update({"target_duration_ms":43000,"preferred_clip_ms":10000} if kwargs.get("action","approve")=="approve" else {})
        base.update(kwargs)
        return self.s.decide(**base)

    def test_five_fixtures_not_research(self):
        self.assertEqual(len(self.r["proposals"]),5)
        self.assertTrue(all(x["fixture"] and x["score"] is None and x["rpm"] is None for x in self.r["proposals"]))
        self.assertEqual(self.r["state"],"WAIT_TOPIC")

    def test_duplicate_daily_batch(self):
        self.assertEqual(self.r["id"],self.s.create_batch("2026-12-24")["id"])
        self.assertEqual(len(self.s.events(self.r["id"])),1)

    def test_concurrent_batch(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids=list(pool.map(lambda _:self.s.create_batch("2026-12-25")["id"],range(8)))
        self.assertEqual(len(set(ids)),1)

    def test_approval_required(self):
        with self.assertRaisesRegex(StudioError,"not allowed"):
            self.s.draft(self.r["id"],1)

    def test_wrong_proposal_hash(self):
        with self.assertRaises(StudioError) as cm: self.decide(proposal_hash="bad")
        self.assertEqual(cm.exception.code,"HASH_MISMATCH")

    def test_stale_version(self):
        with self.assertRaises(StudioError) as cm: self.decide(expected_version=2)
        self.assertEqual(cm.exception.code,"STALE_VERSION")

    def test_unknown_topic_rollback(self):
        with self.assertRaises(StudioError): self.decide(topic_id="missing")
        self.assertEqual(self.s.get(self.r["id"])["state"],"WAIT_TOPIC")
        self.assertEqual(self.decide()["state"],"TOPIC_APPROVED")

    def test_reject_all_changes_hash(self):
        r=self.decide(action="reject_all",topic_id=None)
        self.assertEqual(r["batch_number"],2)
        self.assertNotEqual(r["proposal_hash"],self.r["proposal_hash"])
        with self.assertRaises(StudioError): self.decide()

    def test_duplicate_approval_no_duplicate_event(self):
        a=self.decide(); b=self.decide()
        self.assertEqual(a,b)
        self.assertEqual(len(self.s.events(self.r["id"])),2)

    def test_custom_subject_and_human_input(self):
        r=self.decide(topic_id=None,custom_subject="My subject",owner_angle="My actual direction")
        self.assertEqual(r["approval"]["selected_subject"],"My subject")
        self.assertTrue(r["approval"]["owner_input_recorded"])

    def test_missing_owner_input_not_fabricated(self):
        r=self.decide()
        self.assertIsNone(r["approval"]["owner_angle"])
        self.assertFalse(r["approval"]["owner_input_recorded"])

    def test_invalid_two_subjects(self):
        with self.assertRaises(StudioError): self.decide(custom_subject="Another subject")

    def test_cancel_blocks_draft(self):
        r=self.decide(action="cancel",topic_id=None)
        self.assertEqual(r["state"],"CANCELLED")
        with self.assertRaises(StudioError): self.s.draft(r["id"],r["version"])

    def test_restart_resume(self):
        approved=self.decide()
        resumed=Studio(self.path)
        self.assertEqual(resumed.get(approved["id"]),approved)
        r=resumed.draft(approved["id"],approved["version"])
        self.assertEqual(r["state"],"WAIT_REVIEW")
        self.assertEqual(r["artifacts"]["sha256"],digest(r["artifacts"]["payload"]))

    def test_fixture_draft_not_real_evidence_and_repeat(self):
        approved=self.decide()
        r=self.s.draft(approved["id"],approved["version"])
        self.assertEqual(r["artifacts"]["payload"]["research_plan"]["status"],"NOT_EXECUTED")
        self.assertEqual(r["artifacts"]["payload"]["research_plan"]["claims"],[])
        self.assertEqual(self.s.draft(approved["id"],approved["version"]),r)
        self.assertEqual(len(self.s.events(self.r["id"])),3)

    def test_release_hard_blocked(self):
        r=self.decide()
        r=self.s.draft(r["id"],r["version"])
        gate=self.s.check_release(r["id"])
        self.assertFalse(gate["allowed"])
        self.assertIn("NO_YOUTUBE_INTEGRATION",gate["reasons"])

    def test_invalid_date(self):
        with self.assertRaises(StudioError): self.s.create_batch("2026-99-99")

if __name__=="__main__":
    unittest.main()
