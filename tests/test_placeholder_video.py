"""Tests for placeholder video adapter."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from integrations.placeholder_video_adapter import (
    VideoResult,
    generate_from_image,
    generate_test_pattern,
    _ffmpeg_available,
)
from integrations.placeholder_image_adapter import generate_placeholder


def _has_ffmpeg():
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=5)
        return r.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


@unittest.skipUnless(_has_ffmpeg(), "FFmpeg not installed")
class TestGenerateTestPattern(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_creates_video(self):
        r = generate_test_pattern(
            duration_s=2, width=640, height=480, fps=24,
            label="TEST", output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(r.path))
        self.assertTrue(r.is_placeholder)
        self.assertTrue(r.content_hash)
        self.assertEqual(r.width, 640)
        self.assertEqual(r.height, 480)

    def test_short_duration(self):
        r = generate_test_pattern(
            duration_s=1, width=320, height=240,
            output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(r.path))
        self.assertGreater(os.path.getsize(r.path), 0)

    def test_different_durations_different_hashes(self):
        r1 = generate_test_pattern(
            duration_s=1, width=320, height=240,
            label="A", output_dir=self.tmpdir,
        )
        r2 = generate_test_pattern(
            duration_s=2, width=320, height=240,
            label="B", output_dir=self.tmpdir,
        )
        self.assertNotEqual(r1.content_hash, r2.content_hash)


@unittest.skipUnless(_has_ffmpeg(), "FFmpeg not installed")
class TestGenerateFromImage(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        self.img = generate_placeholder(
            "test prairie scene", width=640, height=480,
            output_dir=self.tmpdir,
        )

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_zoom_in(self):
        r = generate_from_image(
            self.img.path, duration_s=2, width=640, height=480,
            effect="zoom_in", output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(r.path))
        self.assertEqual(r.source_image, self.img.path)

    def test_pan_right(self):
        r = generate_from_image(
            self.img.path, duration_s=2, width=640, height=480,
            effect="pan_right", output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(r.path))

    def test_static(self):
        r = generate_from_image(
            self.img.path, duration_s=2, width=640, height=480,
            effect="static", output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(r.path))

    def test_missing_image_raises(self):
        with self.assertRaises(FileNotFoundError):
            generate_from_image(
                "/nonexistent/image.png", duration_s=2,
                output_dir=self.tmpdir,
            )

    def test_result_fields(self):
        r = generate_from_image(
            self.img.path, duration_s=2, width=640, height=480,
            prompt="stallion on prairie", output_dir=self.tmpdir,
        )
        self.assertTrue(r.id)
        self.assertEqual(r.prompt, "stallion on prairie")
        self.assertTrue(r.created_at)
        self.assertTrue(r.is_placeholder)


@unittest.skipUnless(_has_ffmpeg(), "FFmpeg not installed")
class TestStallionVideo(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_stallion_scene_video(self):
        img = generate_placeholder(
            "black stallion on open prairie, golden hour",
            scene_hint="prairie", width=640, height=480,
            output_dir=self.tmpdir,
        )
        vid = generate_from_image(
            img.path, duration_s=3, width=640, height=480,
            effect="zoom_in", prompt="stallion establishing shot",
            output_dir=self.tmpdir,
        )
        self.assertTrue(os.path.exists(vid.path))
        self.assertGreater(os.path.getsize(vid.path), 0)
        self.assertEqual(vid.duration_s, 3.0)


if __name__ == "__main__":
    unittest.main()
