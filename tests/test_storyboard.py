"""Tests for R04: storyboard, bibles, script for THE LAST STALLION."""
import unittest

from media_studio.storyboard import (
    build_production_profile, build_location_bible, build_character_bible,
    build_storyboard, validate_storyboard, LAST_STALLION_STORYBOARD,
)
from media_studio.contracts import (
    ProductionMode, ApprovalStatus, TransitionType, DialogueMode,
)


class TestLocationBible(unittest.TestCase):
    def test_three_locations(self):
        bible = build_location_bible()
        self.assertEqual(len(bible.locations), 3)

    def test_location_ids_unique(self):
        bible = build_location_bible()
        ids = [loc.location_id for loc in bible.locations]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_locations_have_required_fields(self):
        bible = build_location_bible()
        for loc in bible.locations:
            self.assertTrue(loc.name)
            self.assertTrue(loc.location_type)
            self.assertTrue(loc.environment)
            self.assertTrue(loc.layout)
            self.assertTrue(loc.time_of_day)
            self.assertTrue(loc.lighting)

    def test_location_defined_before_characters(self):
        bible = build_location_bible()
        self.assertEqual(bible.version, "v1")
        self.assertEqual(bible.approval_status, ApprovalStatus.NOT_APPROVED)


class TestCharacterBible(unittest.TestCase):
    def test_two_characters(self):
        bible = build_character_bible()
        self.assertEqual(len(bible.characters), 2)

    def test_nox_identity(self):
        bible = build_character_bible()
        nox = [c for c in bible.characters if c.tag == "@Nox"][0]
        self.assertEqual(nox.species, "horse")
        self.assertEqual(nox.display_name, "Nox")
        self.assertIn("black", nox.appearance.lower())
        self.assertIn("white", nox.distinguishing_features.lower())

    def test_narrator_offscreen(self):
        bible = build_character_bible()
        narrator = [c for c in bible.characters if c.tag == "@Narrator"][0]
        self.assertIn("voiceover", narrator.appearance.lower())

    def test_no_duplicate_tags(self):
        bible = build_character_bible()
        tags = [c.tag for c in bible.characters]
        self.assertEqual(len(tags), len(set(tags)))

    def test_all_tags_start_with_at(self):
        bible = build_character_bible()
        for c in bible.characters:
            self.assertTrue(c.tag.startswith("@"))


class TestStoryboard(unittest.TestCase):
    def setUp(self):
        self.clips = build_storyboard()

    def test_nine_clips(self):
        self.assertEqual(len(self.clips), 9)

    def test_total_duration_90s(self):
        total = sum(c.duration_ms for c in self.clips)
        self.assertEqual(total, 90000)

    def test_each_clip_10s(self):
        for clip in self.clips:
            self.assertEqual(clip.duration_ms, 10000)

    def test_timeline_contiguous(self):
        for i, clip in enumerate(self.clips):
            self.assertEqual(clip.start_ms, i * 10000)
            self.assertEqual(clip.end_ms, (i + 1) * 10000)

    def test_validation_passes(self):
        errors = validate_storyboard(self.clips, 90000)
        self.assertEqual(errors, [])

    def test_all_clips_have_global_style(self):
        for clip in self.clips:
            self.assertTrue(clip.global_visual_style)

    def test_all_clips_have_shots(self):
        for clip in self.clips:
            self.assertTrue(len(clip.shots) >= 1)

    def test_shot_durations_cover_clip(self):
        for clip in self.clips:
            shot_total = sum(s.duration_ms for s in clip.shots)
            self.assertEqual(shot_total, clip.duration_ms,
                             f"{clip.clip_id}: shots {shot_total} != clip {clip.duration_ms}")

    def test_all_clips_have_dialogue(self):
        for clip in self.clips:
            self.assertTrue(len(clip.dialogue_lines) >= 1,
                            f"{clip.clip_id}: no dialogue")

    def test_dialogue_within_clip_bounds(self):
        for clip in self.clips:
            for dl in clip.dialogue_lines:
                self.assertGreaterEqual(dl.start_ms, clip.start_ms,
                                        f"{dl.line_id}: starts before clip")
                self.assertLessEqual(dl.end_ms, clip.end_ms,
                                     f"{dl.line_id}: ends after clip")

    def test_all_dialogue_is_voiceover(self):
        for clip in self.clips:
            for dl in clip.dialogue_lines:
                self.assertEqual(dl.mode, DialogueMode.VOICEOVER)
                self.assertFalse(dl.lip_sync)

    def test_narrator_is_speaker(self):
        for clip in self.clips:
            for dl in clip.dialogue_lines:
                self.assertEqual(dl.speaker_tag, "@Narrator")

    def test_cast_tags_valid(self):
        for clip in self.clips:
            for tag in clip.cast_tags:
                self.assertTrue(tag.startswith("@"))

    def test_locations_match_bible(self):
        bible = build_location_bible()
        loc_ids = {loc.location_id for loc in bible.locations}
        for clip in self.clips:
            self.assertIn(clip.location_id, loc_ids,
                          f"{clip.clip_id}: unknown location {clip.location_id}")

    def test_first_clip_starts_at_zero(self):
        self.assertEqual(self.clips[0].start_ms, 0)
        self.assertEqual(self.clips[0].transition, TransitionType.START)

    def test_transitions_defined(self):
        for clip in self.clips:
            self.assertIsNotNone(clip.transition)

    def test_four_scenes(self):
        scenes = {c.scene_id for c in self.clips}
        self.assertEqual(len(scenes), 4)

    def test_continuity_states_present(self):
        for clip in self.clips:
            self.assertIsNotNone(clip.opening_state)
            self.assertIsNotNone(clip.closing_state)


class TestProductionProfile(unittest.TestCase):
    def test_last_stallion_profile(self):
        p = build_production_profile(
            run_id="run-stallion", owner_decision_id="dec-001",
        )
        self.assertEqual(p.target_duration_ms, 90000)
        self.assertEqual(p.preferred_clip_ms, 10000)
        self.assertEqual(p.production_mode, ProductionMode.FREE_ONLY)
        self.assertEqual(p.genre, "cinematic_fiction")

    def test_custom_profile(self):
        p = build_production_profile(
            run_id="run-custom", owner_decision_id="dec-002",
            genre="documentary", target_duration_ms=60000,
            preferred_clip_ms=15000,
        )
        self.assertEqual(p.genre, "documentary")
        self.assertEqual(p.target_duration_ms, 60000)


if __name__ == "__main__":
    unittest.main()
