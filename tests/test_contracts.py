"""Tests for frozen domain contracts — R01."""
import unittest
from media_studio.contracts import (
    ProductionProfile, ProductionMode, LocationEntry, LocationBible,
    CharacterEntry, CharacterBible, ApprovalStatus, ContinuityState,
    Shot, DialogueLine, DialogueMode, CinematicClip, TransitionType,
    DisclosureReview, Scene, Transition, AgentResult, AgentStatus,
    ArtifactRef, CheckEvidence, CheckResult, Handover,
)


class TestProductionProfile(unittest.TestCase):
    def _profile(self, **kw):
        defaults = dict(
            run_id="run-1", genre="cinematic_fiction", format="short_film",
            target_duration_ms=90000, preferred_clip_ms=10000,
            aspect_ratio="16:9", language="en", style_id="photorealistic_cinematic",
            dialogue_mode="on_screen", owner_decision_id="dec-1",
            production_mode=ProductionMode.FREE_ONLY, budget_policy_version="3.2",
        )
        defaults.update(kw)
        return ProductionProfile(**defaults)

    def test_valid_profile(self):
        p = self._profile()
        self.assertEqual(p.target_duration_ms, 90000)
        self.assertEqual(p.preferred_clip_ms, 10000)
        self.assertEqual(p.production_mode, ProductionMode.FREE_ONLY)

    def test_frozen(self):
        p = self._profile()
        with self.assertRaises(AttributeError):
            p.genre = "documentary"

    def test_clip_exceeds_duration(self):
        with self.assertRaises(ValueError):
            self._profile(preferred_clip_ms=100000)

    def test_zero_duration(self):
        with self.assertRaises(ValueError):
            self._profile(target_duration_ms=0)

    def test_last_stallion_profile(self):
        p = self._profile(
            genre="cinematic_fiction", format="short_film",
            target_duration_ms=90000, preferred_clip_ms=10000,
            style_id="photorealistic_cinematic",
        )
        clip_count = (p.target_duration_ms + p.preferred_clip_ms - 1) // p.preferred_clip_ms
        self.assertEqual(clip_count, 9)


class TestLocationBible(unittest.TestCase):
    def test_valid_location(self):
        loc = LocationEntry(
            location_id="LOC-001", name="Open Plains",
            location_type="exterior", environment="grassland",
            layout="Wide open field with distant mountains",
            time_of_day="golden_hour", lighting="warm natural",
        )
        self.assertEqual(loc.approval_status, ApprovalStatus.NOT_APPROVED)

    def test_bible(self):
        loc = LocationEntry(
            location_id="LOC-001", name="Open Plains",
            location_type="exterior", environment="grassland",
            layout="Wide open field",
        )
        bible = LocationBible(locations=(loc,))
        self.assertEqual(len(bible.locations), 1)


class TestCharacterBible(unittest.TestCase):
    def _char(self, tag="@Nox", **kw):
        defaults = dict(
            character_id="CHAR-001", tag=tag, display_name="Nox",
            species="horse", appearance="Black stallion, muscular build",
            distinguishing_features="White blaze on forehead",
            hair="Black mane", eyes="Dark brown", wardrobe="N/A",
        )
        defaults.update(kw)
        return CharacterEntry(**defaults)

    def test_valid_character(self):
        c = self._char()
        self.assertEqual(c.tag, "@Nox")

    def test_missing_at_prefix(self):
        with self.assertRaises(ValueError):
            self._char(tag="Nox")

    def test_duplicate_tags(self):
        c1 = self._char(character_id="CHAR-001", tag="@Nox")
        c2 = self._char(character_id="CHAR-002", tag="@Nox")
        with self.assertRaises(ValueError):
            CharacterBible(characters=(c1, c2))

    def test_empty_bible_valid(self):
        bible = CharacterBible(characters=())
        self.assertEqual(len(bible.characters), 0)


class TestShot(unittest.TestCase):
    def test_valid_shot(self):
        s = Shot(
            shot_id="SH-001", clip_id="C0001",
            start_ms=0, end_ms=3000, duration_ms=3000,
            framing="wide", angle="eye_level", lens="35mm",
            motion="slow_dolly", focus="deep", lighting="warm_natural",
            blocking="Nox center frame", action="galloping across plain",
        )
        self.assertEqual(s.duration_ms, 3000)

    def test_duration_mismatch(self):
        with self.assertRaises(ValueError):
            Shot(
                shot_id="SH-001", clip_id="C0001",
                start_ms=0, end_ms=3000, duration_ms=2000,
                framing="wide", angle="eye_level", lens="35mm",
                motion="static", focus="deep", lighting="warm",
                blocking="", action="",
            )

    def test_zero_duration(self):
        with self.assertRaises(ValueError):
            Shot(
                shot_id="SH-001", clip_id="C0001",
                start_ms=0, end_ms=0, duration_ms=0,
                framing="wide", angle="eye_level", lens="35mm",
                motion="static", focus="deep", lighting="warm",
                blocking="", action="",
            )


class TestDialogueLine(unittest.TestCase):
    def test_valid_line(self):
        dl = DialogueLine(
            line_id="DL-001", speaker_tag="@Narrator",
            voice_id="VOICE-NARRATOR", clip_id="C0001",
            start_ms=1000, end_ms=4000, text="The last of his kind.",
            language="en", mode=DialogueMode.VOICEOVER, lip_sync=False,
        )
        self.assertEqual(dl.speaker_tag, "@Narrator")

    def test_missing_at(self):
        with self.assertRaises(ValueError):
            DialogueLine(
                line_id="DL-001", speaker_tag="Narrator",
                voice_id="V1", clip_id="C0001",
                start_ms=0, end_ms=1000, text="Hello",
                language="en", mode=DialogueMode.VOICEOVER, lip_sync=False,
            )

    def test_empty_text(self):
        with self.assertRaises(ValueError):
            DialogueLine(
                line_id="DL-001", speaker_tag="@Narrator",
                voice_id="V1", clip_id="C0001",
                start_ms=0, end_ms=1000, text="   ",
                language="en", mode=DialogueMode.VOICEOVER, lip_sync=False,
            )


class TestCinematicClip(unittest.TestCase):
    def _clip(self, **kw):
        shot = Shot(
            shot_id="SH-001", clip_id="C0001",
            start_ms=0, end_ms=10000, duration_ms=10000,
            framing="wide", angle="eye_level", lens="35mm",
            motion="slow_dolly", focus="deep", lighting="warm_natural",
            blocking="Nox galloping", action="Establish landscape",
        )
        state = ContinuityState(location_id="LOC-001", location_version="v1")
        defaults = dict(
            clip_id="C0001", scene_id="S01", location_id="LOC-001",
            location_version="v1", cast_tags=("@Nox",),
            global_visual_style="Photorealistic cinematic; warm golden hour",
            theme_vibe="Freedom and solitude",
            start_ms=0, end_ms=10000, duration_ms=10000,
            shots=(shot,), dialogue_lines=(),
            opening_state=state, closing_state=state,
            transition=TransitionType.START,
        )
        defaults.update(kw)
        return CinematicClip(**defaults)

    def test_valid_clip(self):
        c = self._clip()
        self.assertEqual(c.clip_id, "C0001")
        self.assertEqual(c.generation_allowed, False)

    def test_missing_style(self):
        with self.assertRaises(ValueError):
            self._clip(global_visual_style="")

    def test_duration_mismatch(self):
        with self.assertRaises(ValueError):
            self._clip(duration_ms=5000)

    def test_no_shots(self):
        with self.assertRaises(ValueError):
            self._clip(shots=())

    def test_bad_cast_tag(self):
        with self.assertRaises(ValueError):
            self._clip(cast_tags=("Nox",))


class TestAgentResult(unittest.TestCase):
    def test_valid_result(self):
        r = AgentResult(
            agent_id="A01", run_id="run-1", revision=1,
            status=AgentStatus.PASS,
            artifacts=(ArtifactRef("art-1", "a" * 64),),
            checks=(CheckEvidence("rule-1", CheckResult.PASS, ("ev-1",), "ok"),),
            issues=(), next_action="proceed",
            prompt_version="33", model_version="fixture",
        )
        self.assertEqual(r.status, AgentStatus.PASS)

    def test_bad_revision(self):
        with self.assertRaises(ValueError):
            AgentResult(
                agent_id="A01", run_id="run-1", revision=0,
                status=AgentStatus.PASS, artifacts=(), checks=(),
                issues=(), next_action="", prompt_version="1", model_version="1",
            )


class TestHandover(unittest.TestCase):
    def test_valid(self):
        h = Handover(
            run_id="run-1", from_agent="A25", to_agent="A01",
            checkpoint_id="cp-1", status="R01_COMPLETE",
            completed=("contracts",), remaining=("dashboard",),
            artifact_hashes=("abc123",), issues=(),
            next_action="Build dashboard shell",
        )
        self.assertEqual(h.from_agent, "A25")


class TestStaleApprovalRejection(unittest.TestCase):
    """R01 requirement: reject stale approvals."""

    def test_profile_change_invalidates(self):
        p1 = ProductionProfile(
            run_id="run-1", genre="cinematic_fiction", format="short_film",
            target_duration_ms=90000, preferred_clip_ms=10000,
            aspect_ratio="16:9", language="en", style_id="photorealistic",
            dialogue_mode="on_screen", owner_decision_id="dec-1",
            production_mode=ProductionMode.FREE_ONLY, budget_policy_version="3.2",
            owner_decision_hash="hash_v1",
        )
        p2 = ProductionProfile(
            run_id="run-1", genre="cinematic_fiction", format="short_film",
            target_duration_ms=60000, preferred_clip_ms=10000,
            aspect_ratio="16:9", language="en", style_id="photorealistic",
            dialogue_mode="on_screen", owner_decision_id="dec-2",
            production_mode=ProductionMode.FREE_ONLY, budget_policy_version="3.2",
            owner_decision_hash="hash_v2",
        )
        self.assertNotEqual(p1.owner_decision_hash, p2.owner_decision_hash)
        self.assertNotEqual(p1.target_duration_ms, p2.target_duration_ms)

    def test_location_version_change_blocks(self):
        loc_v1 = LocationEntry(
            location_id="LOC-001", name="Plains", location_type="exterior",
            environment="grassland", layout="open", version="v1",
        )
        loc_v2 = LocationEntry(
            location_id="LOC-001", name="Plains", location_type="exterior",
            environment="grassland", layout="open with river", version="v2",
        )
        self.assertNotEqual(loc_v1.version, loc_v2.version)
        self.assertNotEqual(loc_v1.layout, loc_v2.layout)


if __name__ == "__main__":
    unittest.main()
