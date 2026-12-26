"""Tests for selective regeneration."""
import unittest

from media_studio.selective_regen import (
    DependencyNode,
    RegenerationTracker,
    SceneAsset,
)


class TestRegenerationTracker(unittest.TestCase):
    def setUp(self):
        self.tracker = RegenerationTracker()

    def test_register_scene(self):
        node = self.tracker.register_scene("s1")
        self.assertFalse(node.invalidated)
        self.assertEqual(node.scene_id, "s1")

    def test_add_asset(self):
        self.tracker.register_scene("s1")
        asset = SceneAsset("s1", "image", "/out/s1.png", "h" * 64)
        self.tracker.add_asset("s1", asset)
        node = self.tracker.get_scene("s1")
        self.assertIn("image", node.assets)

    def test_add_asset_unregistered_raises(self):
        asset = SceneAsset("s1", "image", "/out/s1.png", "h" * 64)
        with self.assertRaises(ValueError):
            self.tracker.add_asset("nope", asset)

    def test_invalidate_scene(self):
        self.tracker.register_scene("s1")
        self.tracker.add_asset("s1", SceneAsset("s1", "image", "/p", "h" * 64, approved=True))
        result = self.tracker.invalidate("s1", "script changed")
        self.assertIn("s1", result)
        node = self.tracker.get_scene("s1")
        self.assertTrue(node.invalidated)
        self.assertFalse(node.assets["image"].approved)

    def test_invalidate_cascades(self):
        self.tracker.register_scene("s1")
        self.tracker.register_scene("s2", depends_on=["s1"])
        self.tracker.register_scene("s3", depends_on=["s2"])
        result = self.tracker.invalidate("s1", "changed")
        self.assertEqual(len(result), 3)
        self.assertTrue(self.tracker.get_scene("s3").invalidated)

    def test_invalidate_no_cycle(self):
        self.tracker.register_scene("s1", depends_on=["s2"])
        self.tracker.register_scene("s2", depends_on=["s1"])
        result = self.tracker.invalidate("s1", "changed")
        self.assertEqual(len(result), 2)

    def test_regeneration_plan(self):
        self.tracker.register_scene("s1")
        self.tracker.register_scene("s2")
        self.tracker.invalidate("s1", "changed")
        plan = self.tracker.regeneration_plan()
        self.assertEqual(plan, ["s1"])

    def test_mark_regenerated(self):
        self.tracker.register_scene("s1")
        self.tracker.invalidate("s1", "changed")
        self.tracker.mark_regenerated("s1")
        self.assertFalse(self.tracker.get_scene("s1").invalidated)

    def test_all_approved(self):
        self.tracker.register_scene("s1")
        self.tracker.add_asset("s1", SceneAsset("s1", "image", "/p", "h" * 64, approved=True))
        self.assertTrue(self.tracker.all_approved())

    def test_not_all_approved(self):
        self.tracker.register_scene("s1")
        self.tracker.add_asset("s1", SceneAsset("s1", "image", "/p", "h" * 64, approved=False))
        self.assertFalse(self.tracker.all_approved())

    def test_unapproved_scenes(self):
        self.tracker.register_scene("s1")
        self.tracker.register_scene("s2")
        self.tracker.add_asset("s1", SceneAsset("s1", "image", "/p", "h" * 64, approved=True))
        self.tracker.add_asset("s2", SceneAsset("s2", "image", "/p", "h" * 64, approved=False))
        self.assertEqual(self.tracker.unapproved_scenes(), ["s2"])

    def test_summary(self):
        self.tracker.register_scene("s1")
        self.tracker.register_scene("s2")
        self.tracker.invalidate("s1", "changed")
        s = self.tracker.summary()
        self.assertEqual(s["total_scenes"], 2)
        self.assertEqual(s["invalidated"], 1)

    def test_stallion_scenes(self):
        self.tracker.register_scene("prairie")
        self.tracker.register_scene("ridge", depends_on=["prairie"])
        self.tracker.register_scene("valley", depends_on=["ridge"])
        for sid in ["prairie", "ridge", "valley"]:
            self.tracker.add_asset(sid, SceneAsset(sid, "image", f"/out/{sid}.png", "h" * 64, approved=True))
            self.tracker.add_asset(sid, SceneAsset(sid, "video", f"/out/{sid}.mp4", "h" * 64, approved=True))
        self.assertTrue(self.tracker.all_approved())
        result = self.tracker.invalidate("prairie", "re-shot")
        self.assertEqual(len(result), 3)
        self.assertFalse(self.tracker.all_approved())

    def test_get_missing(self):
        self.assertIsNone(self.tracker.get_scene("nope"))


if __name__ == "__main__":
    unittest.main()
