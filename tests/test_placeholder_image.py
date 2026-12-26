"""Tests for placeholder image adapter."""
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from integrations.placeholder_image_adapter import (
    PlaceholderResult,
    generate_placeholder,
    generate_batch,
    _detect_scene,
    SCENE_PALETTES,
)


class TestSceneDetection(unittest.TestCase):
    def test_prairie(self):
        self.assertEqual(_detect_scene("horse on the prairie"), "prairie")

    def test_ridge(self):
        self.assertEqual(_detect_scene("overlooking from the ridge"), "ridge")

    def test_valley(self):
        self.assertEqual(_detect_scene("valley floor at dawn"), "valley")

    def test_sunset(self):
        self.assertEqual(_detect_scene("golden hour sky"), "sunset")

    def test_night(self):
        self.assertEqual(_detect_scene("dark starry sky"), "night")

    def test_default(self):
        self.assertEqual(_detect_scene("abstract shape"), "default")


class TestGeneratePlaceholder(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_creates_image(self):
        r = generate_placeholder("test image", output_dir=self.tmpdir)
        self.assertTrue(os.path.exists(r.path))
        self.assertTrue(r.is_placeholder)
        self.assertTrue(r.content_hash)

    def test_dimensions(self):
        r = generate_placeholder("test", width=640, height=480, output_dir=self.tmpdir)
        self.assertEqual(r.width, 640)
        self.assertEqual(r.height, 480)
        from PIL import Image
        img = Image.open(r.path)
        self.assertEqual(img.size, (640, 480))

    def test_scene_hint(self):
        r = generate_placeholder("generic", scene_hint="sunset", output_dir=self.tmpdir)
        self.assertTrue(os.path.exists(r.path))

    def test_different_hashes(self):
        r1 = generate_placeholder("scene one", output_dir=self.tmpdir)
        r2 = generate_placeholder("scene two", output_dir=self.tmpdir)
        self.assertNotEqual(r1.content_hash, r2.content_hash)

    def test_result_fields(self):
        r = generate_placeholder("prompt text", output_dir=self.tmpdir)
        self.assertTrue(r.id)
        self.assertEqual(r.prompt, "prompt text")
        self.assertTrue(r.created_at)

    def test_all_palettes(self):
        for scene in SCENE_PALETTES:
            r = generate_placeholder("test", scene_hint=scene, output_dir=self.tmpdir)
            self.assertTrue(os.path.exists(r.path))


class TestGenerateBatch(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_batch(self):
        prompts = [
            {"prompt": "prairie shot", "scene": "prairie"},
            {"prompt": "ridge overlook", "width": 512, "height": 512},
            {"prompt": "valley floor"},
        ]
        results = generate_batch(prompts, output_dir=self.tmpdir)
        self.assertEqual(len(results), 3)
        for r in results:
            self.assertTrue(os.path.exists(r.path))
            self.assertTrue(r.is_placeholder)

    def test_empty_batch(self):
        self.assertEqual(generate_batch([], output_dir=self.tmpdir), [])


class TestStallionScenes(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_stallion_establishing_shots(self):
        scenes = [
            {"prompt": "black stallion on open prairie at golden hour, cinematic wide shot", "scene": "prairie"},
            {"prompt": "silhouette on ridge overlook against twilight sky", "scene": "ridge"},
            {"prompt": "stallion running across valley floor at dawn", "scene": "valley"},
        ]
        results = generate_batch(scenes, output_dir=self.tmpdir)
        self.assertEqual(len(results), 3)
        for r in results:
            self.assertTrue(os.path.exists(r.path))
            self.assertEqual(r.width, 1920)
            self.assertEqual(r.height, 1080)


if __name__ == "__main__":
    unittest.main()
