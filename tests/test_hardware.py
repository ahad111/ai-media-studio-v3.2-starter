"""Tests for hardware inventory."""
import unittest

from media_studio.hardware import (
    GpuInfo,
    HardwareSnapshot,
    check_vram_fit,
    take_snapshot,
)


class TestGpuInfo(unittest.TestCase):
    def test_frozen(self):
        g = GpuInfo("RTX 4050", 6144, "8.9", "565.0")
        with self.assertRaises(AttributeError):
            g.name = "other"


class TestCheckVramFit(unittest.TestCase):
    def test_no_gpu(self):
        r = check_vram_fit(None, 4000)
        self.assertFalse(r["fits"])
        self.assertEqual(r["reason"], "NO_GPU")

    def test_insufficient(self):
        g = GpuInfo("RTX 4050", 6144, "8.9", "565.0")
        r = check_vram_fit(g, 8000)
        self.assertFalse(r["fits"])
        self.assertEqual(r["reason"], "INSUFFICIENT_VRAM")

    def test_sufficient(self):
        g = GpuInfo("RTX 4050", 6144, "8.9", "565.0")
        r = check_vram_fit(g, 4000)
        self.assertTrue(r["fits"])
        self.assertEqual(r["headroom_mb"], 2144)

    def test_exact_fit(self):
        g = GpuInfo("RTX 4050", 6144, "8.9", "565.0")
        r = check_vram_fit(g, 6144)
        self.assertTrue(r["fits"])
        self.assertEqual(r["headroom_mb"], 0)


class TestTakeSnapshot(unittest.TestCase):
    def test_snapshot_fields(self):
        snap = take_snapshot(".")
        self.assertTrue(snap.os)
        self.assertTrue(snap.python_version)
        self.assertGreater(snap.ram_total_mb, 0)
        self.assertGreater(snap.disk_free_mb, 0)

    def test_snapshot_disk_path(self):
        snap = take_snapshot(".")
        self.assertTrue(snap.disk_path)


if __name__ == "__main__":
    unittest.main()
