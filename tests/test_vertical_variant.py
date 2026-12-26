"""Tests for vertical 9:16 variant generation."""
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.vertical_variant import (
    VerticalVariant,
    create_vertical_variant,
    plan_vertical_crops,
    VERTICAL_WIDTH,
    VERTICAL_HEIGHT,
)


class TestVerticalVariant(unittest.TestCase):
    def test_missing_source(self):
        tmpdir = Path(tempfile.mkdtemp())
        v = create_vertical_variant("/nonexistent.mp4", tmpdir)
        self.assertFalse(v.success)
        self.assertIn("not found", v.error)

    def test_source_hash(self):
        tmpdir = Path(tempfile.mkdtemp())
        f = tmpdir / "test.mp4"
        f.write_bytes(b"fake video")
        v = VerticalVariant(source_path=str(f))
        h = v.compute_source_hash()
        self.assertEqual(len(h), 64)

    def test_ffmpeg_variant(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("FFmpeg not installed")
        tmpdir = Path(tempfile.mkdtemp())
        source = tmpdir / "source.mp4"
        # Create minimal valid video with FFmpeg
        import subprocess
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i",
            "color=c=blue:s=1920x1080:d=1",
            "-c:v", "libx264", "-t", "1", str(source),
        ], capture_output=True, timeout=30)
        if not source.exists():
            self.skipTest("Could not create test video")

        outdir = tmpdir / "vertical"
        v = create_vertical_variant(str(source), outdir)
        self.assertTrue(v.success, v.error)
        self.assertTrue(Path(v.output_path).exists())
        self.assertEqual(len(v.output_hash), 64)


class TestCropPlanning(unittest.TestCase):
    def test_center_crop(self):
        crops = plan_vertical_crops([{"id": "s1", "subject_x": 0.5}])
        self.assertEqual(crops[0]["strategy"], "center")

    def test_offset_crop(self):
        crops = plan_vertical_crops([{"id": "s1", "subject_x": 0.1}])
        self.assertEqual(crops[0]["strategy"], "offset")

    def test_multiple_scenes(self):
        scenes = [
            {"id": "s1", "subject_x": 0.5},
            {"id": "s2", "subject_x": 0.8},
            {"id": "s3", "subject_x": 0.3},
        ]
        crops = plan_vertical_crops(scenes)
        self.assertEqual(len(crops), 3)
        self.assertEqual(crops[0]["strategy"], "center")
        self.assertEqual(crops[1]["strategy"], "offset")
        self.assertEqual(crops[2]["strategy"], "center")

    def test_default_center(self):
        crops = plan_vertical_crops([{"id": "s1"}])
        self.assertEqual(crops[0]["crop_center_x"], 0.5)
        self.assertEqual(crops[0]["strategy"], "center")


if __name__ == "__main__":
    unittest.main()
