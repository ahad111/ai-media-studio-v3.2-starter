"""Tests for channel manager."""
import unittest

from media_studio.channel_manager import ChannelConfig, ChannelManager


class TestChannelConfig(unittest.TestCase):
    def test_defaults(self):
        c = ChannelConfig("ch-1", name="Pilot")
        self.assertEqual(c.platform, "youtube")
        self.assertTrue(c.enabled)
        self.assertTrue(c.created_at)

    def test_hash(self):
        c = ChannelConfig("ch-1", name="Test")
        h = c.compute_hash()
        self.assertEqual(len(h), 64)


class TestChannelManager(unittest.TestCase):
    def setUp(self):
        self.mgr = ChannelManager()

    def test_register(self):
        c = self.mgr.register(ChannelConfig("ch-1", name="Pilot"))
        self.assertEqual(c.channel_id, "ch-1")

    def test_duplicate_raises(self):
        self.mgr.register(ChannelConfig("ch-1"))
        with self.assertRaises(ValueError):
            self.mgr.register(ChannelConfig("ch-1"))

    def test_get(self):
        self.mgr.register(ChannelConfig("ch-1", name="Pilot"))
        c = self.mgr.get("ch-1")
        self.assertEqual(c.name, "Pilot")

    def test_get_missing(self):
        self.assertIsNone(self.mgr.get("nope"))

    def test_update(self):
        self.mgr.register(ChannelConfig("ch-1", name="Old"))
        updated = self.mgr.update("ch-1", name="New")
        self.assertEqual(updated.name, "New")

    def test_update_missing_raises(self):
        with self.assertRaises(KeyError):
            self.mgr.update("nope", name="X")

    def test_disable(self):
        self.mgr.register(ChannelConfig("ch-1"))
        self.mgr.disable("ch-1")
        self.assertFalse(self.mgr.get("ch-1").enabled)

    def test_list_active(self):
        self.mgr.register(ChannelConfig("ch-1", enabled=True))
        self.mgr.register(ChannelConfig("ch-2", enabled=False))
        active = self.mgr.list_active()
        self.assertEqual(len(active), 1)

    def test_summary(self):
        self.mgr.register(ChannelConfig("ch-1"))
        self.mgr.register(ChannelConfig("ch-2"))
        s = self.mgr.summary()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["active"], 2)

    def test_stallion_channel(self):
        c = self.mgr.register(ChannelConfig(
            "ch-stallion", name="THE LAST STALLION",
            language="en", voice_id="en-US-GuyNeural",
            cadence_per_week=1,
        ))
        self.assertEqual(c.voice_id, "en-US-GuyNeural")
        self.assertEqual(c.cadence_per_week, 1)


if __name__ == "__main__":
    unittest.main()
