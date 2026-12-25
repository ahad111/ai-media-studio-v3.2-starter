import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from media_studio.continuity import normalize_duration, split_timeline, validate_timeline, validate_character_dialogue, validate_boundary, duration_profile
from media_studio.core import Studio,StudioError

class CinematicPlanningTests(unittest.TestCase):
    def test_seconds_and_minutes(self):
        self.assertEqual(normalize_duration("1.5","minutes"),90000)
        self.assertEqual(normalize_duration("43","seconds"),43000)
    def test_invalid_duration(self):
        for n,u in [("nan","seconds"),("0","seconds"),("-1","minutes"),("1","hours"),("121","minutes")]:
            with self.assertRaises(ValueError): normalize_duration(n,u)
    def test_no_duration_default(self):
        with self.assertRaises(ValueError): duration_profile(None,None)
    def test_exact_clip_split(self):
        c=split_timeline(43000,10000)
        self.assertEqual([x["duration_ms"] for x in c],[10000,10000,10000,10000,3000])
        self.assertEqual(validate_timeline(c,43000),[])
    def test_invalid_gap(self):
        c=split_timeline(43000,10000); c[1]["start_ms"]+=1
        self.assertIn("GAP_OVERLAP_OR_DURATION",validate_timeline(c,43000))
    def test_wrong_target(self):
        self.assertIn("TARGET_DURATION_MISMATCH",validate_timeline(split_timeline(30000,10000),43000))
    def test_tag_voice_mismatch(self):
        line={"speaker_tag":"@Mira","voice_id":"voice-omar","text":"Hello","start_ms":2000,"end_ms":3000,"mode":"on_screen","lip_sync":True}
        self.assertIn("SPEAKER_VOICE_MISMATCH",validate_character_dialogue(line,["@Mira"],{"@Mira":"voice-mira"}, {"start_ms":0,"end_ms":10000}))
    def test_correct_dialogue_structure(self):
        line={"speaker_tag":"@Mira","voice_id":"voice-mira","text":"Hello","start_ms":2000,"end_ms":3000,"mode":"on_screen","lip_sync":True}
        self.assertEqual(validate_character_dialogue(line,["@Mira"],{"@Mira":"voice-mira"},{"start_ms":0,"end_ms":10000}),[])
    def test_boundary_missing_actual_frame(self):
        self.assertIn("MISSING_OR_MISMATCHED_ACTUAL_ANCHOR",validate_boundary({},{"transition":"continuous"}))
    def test_boundary_structural_state_mismatch(self):
        self.assertEqual(validate_boundary({"actual_closing_frame_sha256":"a"*64,"closing_state":{"prop":"keycard"}},{"transition":"continuous","opening_reference_sha256":"a"*64,"opening_state":{"prop":"missing"}}),["CONTINUITY_STATE_MISMATCH"])
    def test_deliberate_cut(self):
        self.assertEqual(validate_boundary({},{"transition":"location_change","transition_rationale":"New scene","transition_approved":True}),[])
        self.assertEqual(validate_boundary({},{"transition":"location_change"}),["UNAPPROVED_TRANSITION"])
    def test_intake_blocks_unspecified_duration(self):
        with TemporaryDirectory() as t:
            s=Studio(Path(t)/"demo.sqlite3"); r=s.create_batch("2026-12-24")
            with self.assertRaises(StudioError) as cm: s.decide(r["id"],1,r["proposal_hash"],"approve",topic_id="b1-t1")
            self.assertEqual(cm.exception.code,"DURATION_REQUIRED_OR_INVALID")
            self.assertEqual(s.get(r["id"])["state"],"WAIT_TOPIC")
    def test_intake_and_mock_bibles(self):
        with TemporaryDirectory() as t:
            s=Studio(Path(t)/"demo.sqlite3"); r=s.create_batch("2026-12-24")
            r=s.decide(r["id"],1,r["proposal_hash"],"approve",topic_id="b1-t1",target_duration_ms=43000,preferred_clip_ms=10000)
            r=s.draft(r["id"],2); payload=r["artifacts"]["payload"]
            self.assertEqual(payload["location_bible"]["status"],"NOT_APPROVED")
            self.assertEqual(payload["character_bible"]["status"],"NOT_APPROVED")
            self.assertEqual(validate_timeline(payload["storyboard"],43000),[])
            self.assertTrue(all(not c["generation_allowed"] for c in payload["storyboard"]))
            self.assertFalse(s.check_release(r["id"])["allowed"])
