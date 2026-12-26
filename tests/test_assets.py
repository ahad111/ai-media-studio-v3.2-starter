"""Tests for R07: asset pipeline — manifest, voice slots, continuity anchors."""
import tempfile
import unittest
from pathlib import Path

from media_studio.assets import (
    AssetManifest, AssetType, AssetStatus, AssetEntry,
)
from media_studio.storyboard import build_storyboard


class TestAssetReservation(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")

    def test_reserve_asset(self):
        entry = self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        self.assertEqual(entry.status, AssetStatus.RESERVED)
        self.assertEqual(entry.clip_id, "C0001")
        self.assertEqual(entry.version, 1)

    def test_idempotent_reserve(self):
        e1 = self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        e2 = self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        self.assertEqual(e1.asset_id, e2.asset_id)

    def test_complete_asset(self):
        self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        entry = self.manifest.complete_asset("A001", "/path/img.png", "abc123hash")
        self.assertEqual(entry.status, AssetStatus.GENERATED)
        self.assertEqual(entry.file_path, "/path/img.png")
        self.assertEqual(entry.content_hash, "abc123hash")

    def test_fail_asset(self):
        self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        entry = self.manifest.fail_asset("A001", "provider_timeout")
        self.assertEqual(entry.status, AssetStatus.FAILED)
        self.assertEqual(entry.metadata["failure_reason"], "provider_timeout")

    def test_complete_unknown_raises(self):
        with self.assertRaises(ValueError):
            self.manifest.complete_asset("NOEXIST", "/p", "h")

    def test_complete_already_generated_raises(self):
        self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        self.manifest.complete_asset("A001", "/p", "h")
        with self.assertRaises(ValueError):
            self.manifest.complete_asset("A001", "/p2", "h2")

    def test_get_asset(self):
        self.manifest.reserve_asset("A001", "C0001", AssetType.VIDEO)
        entry = self.manifest.get_asset("A001")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.asset_type, AssetType.VIDEO)

    def test_get_unknown_returns_none(self):
        self.assertIsNone(self.manifest.get_asset("NOEXIST"))

    def test_clip_assets(self):
        self.manifest.reserve_asset("A001", "C0001", AssetType.IMAGE)
        self.manifest.reserve_asset("A002", "C0001", AssetType.VOICE)
        self.manifest.reserve_asset("A003", "C0002", AssetType.IMAGE)
        c1_assets = self.manifest.clip_assets("C0001")
        self.assertEqual(len(c1_assets), 2)

    def test_empty_id_raises(self):
        with self.assertRaises(ValueError):
            self.manifest.reserve_asset("", "C0001", AssetType.IMAGE)
        with self.assertRaises(ValueError):
            self.manifest.reserve_asset("A001", "", AssetType.IMAGE)


class TestSceneReplace(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")
        for i in range(1, 4):
            self.manifest.reserve_asset(f"A{i:03d}", f"C000{i}", AssetType.IMAGE)
            self.manifest.reserve_asset(f"V{i:03d}", f"C000{i}", AssetType.VOICE)

    def test_replace_invalidates_clip_assets(self):
        invalidated = self.manifest.replace_clip_assets("C0002", "scene rewrite")
        self.assertEqual(len(invalidated), 2)
        assets = self.manifest.clip_assets("C0002")
        self.assertEqual(len(assets), 0)

    def test_replace_does_not_affect_other_clips(self):
        self.manifest.replace_clip_assets("C0002")
        c1 = self.manifest.clip_assets("C0001")
        c3 = self.manifest.clip_assets("C0003")
        self.assertEqual(len(c1), 2)
        self.assertEqual(len(c3), 2)

    def test_invalidate_downstream(self):
        clip_ids = ["C0001", "C0002", "C0003"]
        result = self.manifest.invalidate_downstream(1, clip_ids, "upstream change")
        self.assertIn("C0002", result)
        self.assertIn("C0003", result)
        self.assertNotIn("C0001", result)
        c1 = self.manifest.clip_assets("C0001")
        self.assertEqual(len(c1), 2)

    def test_invalidate_from_start(self):
        clip_ids = ["C0001", "C0002", "C0003"]
        result = self.manifest.invalidate_downstream(0, clip_ids)
        self.assertEqual(len(result), 3)

    def test_replace_also_invalidates_voice_slots(self):
        self.manifest.reserve_voice_slot(
            "VS001", "C0002", "DL-001", "@Narrator", "VOICE-NARRATOR",
            10000, 18000,
        )
        self.manifest.replace_clip_assets("C0002")
        slots = self.manifest.clip_voice_slots("C0002")
        for s in slots:
            self.assertEqual(s["status"], "invalidated")

    def test_replace_clears_continuity_anchors(self):
        self.manifest.set_anchor("ANC-C2-O", "C0002", "opening")
        self.manifest.replace_clip_assets("C0002")
        anchors = self.manifest.clip_anchors("C0002")
        self.assertEqual(len(anchors), 0)


class TestVoiceSlots(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")

    def test_reserve_voice_slot(self):
        slot = self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "VOICE-NARRATOR",
            2000, 8000,
        )
        self.assertEqual(slot["status"], "reserved")
        self.assertEqual(slot["speaker_tag"], "@Narrator")

    def test_fill_voice_slot(self):
        self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "VOICE-NARRATOR",
            2000, 8000,
        )
        filled = self.manifest.fill_voice_slot("VS001", "AUDIO-001")
        self.assertEqual(filled["status"], "filled")
        self.assertEqual(filled["asset_id"], "AUDIO-001")

    def test_fill_nonreserved_raises(self):
        self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "VOICE-NARRATOR",
            2000, 8000,
        )
        self.manifest.fill_voice_slot("VS001", "A1")
        with self.assertRaises(ValueError):
            self.manifest.fill_voice_slot("VS001", "A2")

    def test_bad_time_range_raises(self):
        with self.assertRaises(ValueError):
            self.manifest.reserve_voice_slot(
                "VS001", "C0001", "DL-001", "@Narrator", "V1",
                8000, 2000,
            )

    def test_bad_speaker_tag_raises(self):
        with self.assertRaises(ValueError):
            self.manifest.reserve_voice_slot(
                "VS001", "C0001", "DL-001", "Narrator", "V1",
                2000, 8000,
            )

    def test_idempotent_reserve(self):
        s1 = self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "V1", 2000, 8000,
        )
        s2 = self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "V1", 2000, 8000,
        )
        self.assertEqual(s1["slot_id"], s2["slot_id"])

    def test_clip_voice_slots(self):
        self.manifest.reserve_voice_slot(
            "VS001", "C0001", "DL-001", "@Narrator", "V1", 2000, 8000,
        )
        self.manifest.reserve_voice_slot(
            "VS002", "C0001", "DL-002", "@Narrator", "V1", 11000, 18000,
        )
        slots = self.manifest.clip_voice_slots("C0001")
        self.assertEqual(len(slots), 2)


class TestContinuityAnchors(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")

    def test_set_opening_anchor(self):
        anchor = self.manifest.set_anchor("ANC-001", "C0001", "opening")
        self.assertEqual(anchor["position"], "opening")
        self.assertEqual(anchor["version"], 1)

    def test_set_closing_anchor(self):
        anchor = self.manifest.set_anchor("ANC-002", "C0001", "closing",
                                          frame_sha256="a" * 64)
        self.assertEqual(anchor["frame_sha256"], "a" * 64)

    def test_update_anchor_increments_version(self):
        self.manifest.set_anchor("ANC-001", "C0001", "opening")
        updated = self.manifest.set_anchor("ANC-001", "C0001", "opening",
                                           frame_sha256="b" * 64)
        self.assertEqual(updated["version"], 2)

    def test_invalid_position_raises(self):
        with self.assertRaises(ValueError):
            self.manifest.set_anchor("ANC-001", "C0001", "middle")

    def test_get_anchor(self):
        self.manifest.set_anchor("ANC-001", "C0001", "opening")
        a = self.manifest.get_anchor("ANC-001")
        self.assertIsNotNone(a)
        self.assertEqual(a["clip_id"], "C0001")

    def test_get_unknown_returns_none(self):
        self.assertIsNone(self.manifest.get_anchor("NOEXIST"))

    def test_verify_chain_empty_hashes_ok(self):
        self.manifest.set_anchor("ANC-C1-C", "C0001", "closing")
        self.manifest.set_anchor("ANC-C2-O", "C0002", "opening")
        errors = self.manifest.verify_chain(["C0001", "C0002"])
        self.assertEqual(errors, [])

    def test_verify_chain_matching_hashes(self):
        h = "a" * 64
        self.manifest.set_anchor("ANC-C1-C", "C0001", "closing", frame_sha256=h)
        self.manifest.set_anchor("ANC-C2-O", "C0002", "opening", frame_sha256=h)
        errors = self.manifest.verify_chain(["C0001", "C0002"])
        self.assertEqual(errors, [])

    def test_verify_chain_mismatched_hashes(self):
        self.manifest.set_anchor("ANC-C1-C", "C0001", "closing",
                                 frame_sha256="a" * 64)
        self.manifest.set_anchor("ANC-C2-O", "C0002", "opening",
                                 frame_sha256="b" * 64)
        errors = self.manifest.verify_chain(["C0001", "C0002"])
        self.assertEqual(len(errors), 1)
        self.assertIn("FRAME_HASH_MISMATCH", errors[0])

    def test_verify_chain_missing_closing(self):
        self.manifest.set_anchor("ANC-C2-O", "C0002", "opening")
        errors = self.manifest.verify_chain(["C0001", "C0002"])
        self.assertEqual(len(errors), 1)
        self.assertIn("MISSING_CLOSING", errors[0])

    def test_verify_chain_missing_opening(self):
        self.manifest.set_anchor("ANC-C1-C", "C0001", "closing")
        errors = self.manifest.verify_chain(["C0001", "C0002"])
        self.assertEqual(len(errors), 1)
        self.assertIn("MISSING_OPENING", errors[0])


class TestManifestSummary(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")

    def test_empty_summary(self):
        s = self.manifest.manifest_summary()
        self.assertEqual(s["total_assets"], 0)
        self.assertEqual(s["voice_slots"]["total"], 0)
        self.assertEqual(s["continuity_anchors"], 0)

    def test_summary_counts(self):
        self.manifest.reserve_asset("A1", "C0001", AssetType.IMAGE)
        self.manifest.reserve_asset("A2", "C0001", AssetType.VOICE)
        self.manifest.complete_asset("A2", "/p", "h")
        self.manifest.reserve_voice_slot(
            "VS1", "C0001", "DL1", "@Narrator", "V1", 1000, 5000,
        )
        self.manifest.set_anchor("ANC1", "C0001", "opening")
        s = self.manifest.manifest_summary()
        self.assertEqual(s["total_assets"], 2)
        self.assertEqual(s["by_status"]["reserved"], 1)
        self.assertEqual(s["by_status"]["generated"], 1)
        self.assertEqual(s["voice_slots"]["total"], 1)
        self.assertEqual(s["continuity_anchors"], 1)


class TestStoryboardAssetReservation(unittest.TestCase):
    """Reserve assets for all 9 THE LAST STALLION clips."""

    def setUp(self):
        self.td = tempfile.mkdtemp()
        self.manifest = AssetManifest(Path(self.td) / "assets.db")
        self.clips = build_storyboard()

    def test_reserve_all_clip_assets(self):
        for clip in self.clips:
            self.manifest.reserve_asset(
                f"IMG-{clip.clip_id}", clip.clip_id, AssetType.IMAGE,
            )
            self.manifest.reserve_asset(
                f"VID-{clip.clip_id}", clip.clip_id, AssetType.VIDEO,
            )
        s = self.manifest.manifest_summary()
        self.assertEqual(s["total_assets"], 18)

    def test_reserve_all_voice_slots(self):
        for clip in self.clips:
            for dl in clip.dialogue_lines:
                self.manifest.reserve_voice_slot(
                    f"VS-{dl.line_id}", clip.clip_id, dl.line_id,
                    dl.speaker_tag, dl.voice_id, dl.start_ms, dl.end_ms,
                )
        s = self.manifest.manifest_summary()
        self.assertEqual(s["voice_slots"]["total"], 9)

    def test_anchor_chain_for_storyboard(self):
        for clip in self.clips:
            self.manifest.set_anchor(
                f"ANC-{clip.clip_id}-O", clip.clip_id, "opening",
            )
            self.manifest.set_anchor(
                f"ANC-{clip.clip_id}-C", clip.clip_id, "closing",
            )
        clip_ids = [c.clip_id for c in self.clips]
        errors = self.manifest.verify_chain(clip_ids)
        self.assertEqual(errors, [])

    def test_scene_replace_invalidates_downstream(self):
        for clip in self.clips:
            self.manifest.reserve_asset(
                f"IMG-{clip.clip_id}", clip.clip_id, AssetType.IMAGE,
            )
        clip_ids = [c.clip_id for c in self.clips]
        result = self.manifest.invalidate_downstream(3, clip_ids, "script change")
        self.assertEqual(len(result), 6)
        c1 = self.manifest.clip_assets(self.clips[0].clip_id)
        self.assertEqual(len(c1), 1)


if __name__ == "__main__":
    unittest.main()
