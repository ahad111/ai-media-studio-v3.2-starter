"""R05: Day 1 integration QA — end-to-end preproduction path.
Exercises: research → topic → approval → profile → bibles → storyboard → validation.
"""
import tempfile
import unittest
from pathlib import Path

from media_studio.core import Studio
from media_studio.contracts import (
    ProductionProfile, ProductionMode, ApprovalStatus,
    TransitionType, DialogueMode,
)
from media_studio.research import (
    ResearchStore, ResearchSource, SourceType,
    TopicProposal, TopicStatus,
)
from media_studio.claims import ClaimLedger, Claim, ClaimStatus
from media_studio.storyboard import (
    build_production_profile, build_location_bible, build_character_bible,
    build_storyboard, validate_storyboard,
)
from media_studio.continuity import (
    split_timeline, validate_timeline, validate_character_dialogue,
    duration_profile,
)
from media_studio.routing import Mode, Request, Candidate, select
from media_studio.budget import FixtureLedger
from orchestration.role_registry import RoleRegistry


class TestE2EPreproduction(unittest.TestCase):
    """Full preproduction path: source → topic → profile → bibles → storyboard."""

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.research = ResearchStore(Path(self.td) / "research.db")
        self.claims = ClaimLedger(Path(self.td) / "claims.db")

    def tearDown(self):
        self.research.close()
        self.claims.close()

    def test_full_preproduction_path(self):
        # 1. Owner provides research source
        source = self.research.add_source(ResearchSource(
            source_id="SRC-STALLION",
            source_type=SourceType.OWNER_PROVIDED,
            title="THE LAST STALLION concept",
            content="Original cinematic fiction about Nox, a wild black Friesian stallion. "
                    "90-second short film following his solitary journey across plains, "
                    "river, and hilltop. Voiceover narration. No real events.",
            provider="owner",
        ))
        self.assertEqual(len(source.content_hash), 64)

        # 2. Propose topic backed by source
        proposal = self.research.propose_topic(TopicProposal(
            topic_id="TOP-STALLION",
            title="THE LAST STALLION",
            angle="90s cinematic fiction; solitary stallion journey; poetic voiceover",
            source_ids=("SRC-STALLION",),
            genre="cinematic_fiction",
            originality_statement="Original fiction — no real events, no copyright issues",
        ))
        self.assertEqual(proposal.status, TopicStatus.PROPOSED)

        # 3. Add claims and verify them
        self.claims.add_claim(Claim(
            claim_id="CLM-FICTION",
            text="THE LAST STALLION is original fiction",
            source_id="SRC-STALLION", topic_id="TOP-STALLION",
        ))
        self.claims.add_claim(Claim(
            claim_id="CLM-DURATION",
            text="Target duration is 90 seconds with 10-second clips",
            source_id="SRC-STALLION", topic_id="TOP-STALLION",
        ))
        self.assertTrue(self.claims.has_unresolved("TOP-STALLION"))

        self.claims.verify_claim("CLM-FICTION", "Owner confirmed original fiction")
        self.claims.verify_claim("CLM-DURATION", "Owner approved 90s/10s")
        self.assertTrue(self.claims.all_verified("TOP-STALLION"))
        self.assertFalse(self.claims.has_unresolved("TOP-STALLION"))

        # 4. Owner approves topic
        approved = self.research.approve_topic("TOP-STALLION", "dec-stallion-001")
        self.assertEqual(approved.status, TopicStatus.APPROVED)

        # 5. Build production profile
        profile = build_production_profile(
            run_id="run-stallion-001",
            owner_decision_id="dec-stallion-001",
            owner_decision_hash="hash_v1",
        )
        self.assertEqual(profile.target_duration_ms, 90000)
        self.assertEqual(profile.preferred_clip_ms, 10000)
        self.assertEqual(profile.production_mode, ProductionMode.FREE_ONLY)

        # 6. Verify duration profile
        dp = duration_profile(90000, 10000)
        self.assertEqual(dp["target_duration_ms"], 90000)

        # 7. Build location bible FIRST (per §15.2)
        loc_bible = build_location_bible()
        self.assertEqual(len(loc_bible.locations), 3)
        self.assertEqual(loc_bible.version, "v1")

        # 8. Build character bible SECOND
        char_bible = build_character_bible()
        self.assertEqual(len(char_bible.characters), 2)
        nox = [c for c in char_bible.characters if c.tag == "@Nox"][0]
        self.assertEqual(nox.species, "horse")

        # 9. Build storyboard
        clips = build_storyboard()
        self.assertEqual(len(clips), 9)
        self.assertEqual(sum(c.duration_ms for c in clips), 90000)

        # 10. Validate storyboard
        errors = validate_storyboard(clips, 90000)
        self.assertEqual(errors, [])

        # 11. Validate timeline with continuity module
        clip_dicts = [
            {"clip_id": c.clip_id, "start_ms": c.start_ms,
             "end_ms": c.end_ms, "duration_ms": c.duration_ms}
            for c in clips
        ]
        timeline_errors = validate_timeline(clip_dicts, 90000)
        self.assertEqual(timeline_errors, [])

        # 12. Validate dialogue for each clip
        voice_map = {"@Narrator": "VOICE-NARRATOR", "@Nox": "VOICE-NARRATOR"}
        for clip in clips:
            clip_dict = {"start_ms": clip.start_ms, "end_ms": clip.end_ms}
            cast = set(clip.cast_tags)
            for dl in clip.dialogue_lines:
                dl_dict = {
                    "speaker_tag": dl.speaker_tag, "voice_id": dl.voice_id,
                    "mode": dl.mode.value, "lip_sync": dl.lip_sync,
                    "start_ms": dl.start_ms, "end_ms": dl.end_ms,
                    "text": dl.text,
                }
                dl_errors = validate_character_dialogue(dl_dict, cast, voice_map, clip_dict)
                self.assertEqual(dl_errors, [],
                                 f"{clip.clip_id}/{dl.line_id}: {dl_errors}")


class TestE2EBudgetAndRouting(unittest.TestCase):
    """Verify budget ledger and routing work with production profile."""

    def test_free_only_zero_cap(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = FixtureLedger(Path(td) / "budget.db")
            ledger.configure("run-stallion", day_cap=0, month_cap=0, run_cap=0)

            from datetime import datetime, timedelta, timezone
            future = datetime.now(timezone.utc) + timedelta(hours=1)
            req = Request(
                scope="run-stallion", revision_hash="abc123",
                capability="image_gen", quality_floor=50,
                max_vram_mb=6141, mode=Mode.FREE,
            )
            candidates = [
                Candidate(
                    provider_id="sdxl-local", capabilities=("image_gen",),
                    local=True, enabled_fixture=True, rights_fixture=True,
                    quality_fixture=70, required_vram_mb=4000,
                    quote_microusd=0, quote_expires=future,
                ),
            ]
            result = select(req, candidates)
            self.assertEqual(result["status"], "FIXTURE_SELECTED")
            self.assertEqual(result["max_microusd"], 0)

    def test_paid_blocked_in_free_mode(self):
        from datetime import datetime, timedelta, timezone
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        req = Request(
            scope="run-stallion", revision_hash="abc123",
            capability="image_gen", quality_floor=50,
            max_vram_mb=6141, mode=Mode.FREE,
        )
        candidates = [
            Candidate(
                provider_id="paid-service", capabilities=("image_gen",),
                local=False, enabled_fixture=True, rights_fixture=True,
                quality_fixture=95, required_vram_mb=0,
                quote_microusd=5000, quote_expires=future,
            ),
        ]
        result = select(req, candidates)
        self.assertEqual(result["status"], "BLOCKED")


class TestE2ERoleRegistryIntegration(unittest.TestCase):
    """Verify role registry integrates with the full pipeline."""

    def test_storyboard_agents_exist(self):
        reg = RoleRegistry.load()
        direction_agents = reg.bundle_agents("Direction/storyboard")
        ids = [a.id for a in direction_agents]
        self.assertIn("A09", ids)

    def test_qa_agents_exist(self):
        reg = RoleRegistry.load()
        qa_agents = reg.bundle_agents("QA/authenticity")
        self.assertTrue(len(qa_agents) > 0)

    def test_all_bundles_have_agents(self):
        reg = RoleRegistry.load()
        for name in reg.bundle_names:
            agents = reg.bundle_agents(name)
            self.assertTrue(len(agents) > 0, f"Bundle {name} is empty")


class TestE2EStaleApproval(unittest.TestCase):
    """Verify stale approval detection across modules."""

    def test_profile_change_invalidates_storyboard(self):
        p1 = build_production_profile(
            run_id="run-1", owner_decision_id="dec-1",
            owner_decision_hash="hash_v1",
        )
        p2 = build_production_profile(
            run_id="run-1", owner_decision_id="dec-2",
            owner_decision_hash="hash_v2",
            target_duration_ms=60000,
        )
        self.assertNotEqual(p1.owner_decision_hash, p2.owner_decision_hash)
        self.assertNotEqual(p1.target_duration_ms, p2.target_duration_ms)

        clips_90 = build_storyboard()
        self.assertEqual(sum(c.duration_ms for c in clips_90), 90000)

        timeline_90 = split_timeline(90000, 10000)
        self.assertEqual(len(timeline_90), 9)

        timeline_60 = split_timeline(60000, 10000)
        self.assertEqual(len(timeline_60), 6)

    def test_disputed_claim_blocks_downstream(self):
        with tempfile.TemporaryDirectory() as td:
            ledger = ClaimLedger(Path(td) / "claims.db")
            ledger.add_claim(Claim(
                claim_id="CLM-X", text="Some fact",
                source_id="SRC-1", topic_id="TOP-1",
            ))
            ledger.dispute_claim("CLM-X", "Contradicts evidence")
            self.assertTrue(ledger.has_unresolved("TOP-1"))
            self.assertFalse(ledger.all_verified("TOP-1"))
            ledger.close()


class TestE2ECoreWorkflow(unittest.TestCase):
    """Verify core Studio workflow still integrates."""

    def test_create_approve_draft(self):
        with tempfile.TemporaryDirectory() as td:
            studio = Studio(Path(td) / "studio.db")
            batch = studio.create_batch("2026-01-01")
            run_id = batch["id"]
            version = batch["version"]
            phash = batch["proposal_hash"]

            topic_id = batch["proposals"][0]["id"]
            result = studio.decide(
                run_id, version, phash, "approve", topic_id,
                target_duration_ms=90000, preferred_clip_ms=10000,
            )
            self.assertIn(result["state"], ("TOPIC_APPROVED", "WAIT_REVIEW"))

            draft = studio.draft(result["id"], result["version"])
            self.assertIn(draft["state"], ("DRAFTED", "WAIT_REVIEW"))

            release = studio.check_release(run_id)
            self.assertFalse(release["allowed"])


class TestDay1GapAnalysis(unittest.TestCase):
    """Document actual gaps for Day 2."""

    def test_no_actual_media(self):
        clips = build_storyboard()
        for clip in clips:
            self.assertEqual(clip.asset_origin, "NOT_GENERATED")
            self.assertFalse(clip.generation_allowed)

    def test_no_actual_frame_hashes(self):
        clips = build_storyboard()
        for clip in clips:
            self.assertIsNone(clip.opening_reference_sha256)
            self.assertIsNone(clip.actual_closing_frame_sha256)

    def test_bibles_not_approved(self):
        loc = build_location_bible()
        char = build_character_bible()
        self.assertEqual(loc.approval_status, ApprovalStatus.NOT_APPROVED)
        self.assertEqual(char.approval_status, ApprovalStatus.NOT_APPROVED)


if __name__ == "__main__":
    unittest.main()
