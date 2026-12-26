"""Tests for narration sync."""
import unittest

from media_studio.narration_sync import (
    NarrationPlan,
    NarrationSegment,
    build_narration_plan,
)


class TestNarrationSegment(unittest.TestCase):
    def test_duration(self):
        seg = NarrationSegment("c1", 0, "Hello", "@narrator", "en-US-GuyNeural", 0, 5000)
        self.assertEqual(seg.duration_ms, 5000)


class TestNarrationPlan(unittest.TestCase):
    def setUp(self):
        self.plan = NarrationPlan(run_id="test-run")

    def test_add_segment(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Hello world", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        self.assertEqual(len(self.plan.segments), 1)
        self.assertEqual(self.plan.total_duration_ms, 3000)

    def test_pending_segments(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Line 1", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        self.plan.add_segment(NarrationSegment(
            "c2", 0, "Line 2", "@narrator", "en-US-GuyNeural", 3000, 6000,
        ))
        self.assertEqual(len(self.plan.pending_segments()), 2)

    def test_mark_generated(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Line 1", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        self.plan.mark_generated("c1", 0, "/out/c1_0.mp3", "h" * 64)
        self.assertTrue(self.plan.segments[0].generated)
        self.assertEqual(self.plan.segments[0].audio_path, "/out/c1_0.mp3")

    def test_mark_missing_raises(self):
        with self.assertRaises(ValueError):
            self.plan.mark_generated("nope", 99, "/x", "h")

    def test_all_generated(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Line", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        self.assertFalse(self.plan.all_generated())
        self.plan.mark_generated("c1", 0, "/out/x.mp3", "h" * 64)
        self.assertTrue(self.plan.all_generated())

    def test_tts_requests(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Hello", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        reqs = self.plan.to_tts_requests()
        self.assertEqual(len(reqs), 1)
        self.assertEqual(reqs[0]["text"], "Hello")
        self.assertEqual(reqs[0]["voice_id"], "en-US-GuyNeural")

    def test_generated_excluded_from_requests(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Line 1", "@narrator", "en-US-GuyNeural", 0, 3000, generated=True,
        ))
        self.plan.add_segment(NarrationSegment(
            "c2", 0, "Line 2", "@narrator", "en-US-GuyNeural", 3000, 6000,
        ))
        self.assertEqual(len(self.plan.to_tts_requests()), 1)

    def test_hash_deterministic(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Hello", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        h1 = self.plan.compute_hash()
        h2 = self.plan.compute_hash()
        self.assertEqual(h1, h2)
        self.assertEqual(len(h1), 64)

    def test_summary(self):
        self.plan.add_segment(NarrationSegment(
            "c1", 0, "Line 1", "@narrator", "en-US-GuyNeural", 0, 3000,
        ))
        self.plan.add_segment(NarrationSegment(
            "c2", 0, "Line 2", "@narrator", "en-US-GuyNeural", 3000, 6000,
        ))
        self.plan.mark_generated("c1", 0, "/x.mp3", "h" * 64)
        s = self.plan.summary()
        self.assertEqual(s["total_segments"], 2)
        self.assertEqual(s["generated"], 1)
        self.assertEqual(s["pending"], 1)
        self.assertEqual(s["total_duration_ms"], 6000)


class TestBuildNarrationPlan(unittest.TestCase):
    def test_stallion_plan(self):
        clips = [
            {
                "clip_id": "prairie-dawn",
                "dialogue_lines": [
                    {"speaker_tag": "@narrator", "text": "In the golden dawn, Nox stood alone.", "start_ms": 0, "end_ms": 4000},
                ],
            },
            {
                "clip_id": "ridge-sunset",
                "dialogue_lines": [
                    {"speaker_tag": "@narrator", "text": "He watched the sun descend behind the ridge.", "start_ms": 10000, "end_ms": 15000},
                ],
            },
        ]
        plan = build_narration_plan(
            "stallion-run",
            clips,
            voice_map={"@narrator": "en-US-GuyNeural"},
        )
        self.assertEqual(len(plan.segments), 2)
        self.assertEqual(plan.total_duration_ms, 15000)
        self.assertEqual(plan.segments[0].voice_id, "en-US-GuyNeural")

    def test_default_voice(self):
        clips = [{"clip_id": "c1", "dialogue_lines": [
            {"text": "Hello", "start_ms": 0, "end_ms": 2000},
        ]}]
        plan = build_narration_plan("r1", clips)
        self.assertEqual(plan.segments[0].voice_id, "en-US-GuyNeural")

    def test_empty_clips(self):
        plan = build_narration_plan("r1", [])
        self.assertEqual(len(plan.segments), 0)

    def test_custom_voice_map(self):
        clips = [{"clip_id": "c1", "dialogue_lines": [
            {"speaker_tag": "@rider", "text": "Whoa!", "start_ms": 0, "end_ms": 1000},
        ]}]
        plan = build_narration_plan("r1", clips, voice_map={"@rider": "en-US-DavisNeural"})
        self.assertEqual(plan.segments[0].voice_id, "en-US-DavisNeural")


if __name__ == "__main__":
    unittest.main()
