"""SDXL Turbo adapter tests.

GPU tests gated behind TEST_GPU=1 environment variable.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from integrations.sdxl_turbo_adapter import (
    SDXLTurboAdapter,
    SDXLTurboConfig,
    ImageResult,
    check_requirements,
)

GPU = os.environ.get("TEST_GPU") == "1"


class TestSDXLTurboConfig(unittest.TestCase):

    def test_default_config(self):
        cfg = SDXLTurboConfig()
        self.assertEqual(cfg.model_id, "stabilityai/sdxl-turbo")
        self.assertEqual(cfg.num_steps, 4)
        self.assertEqual(cfg.guidance_scale, 0.0)
        self.assertEqual(cfg.width, 512)
        self.assertEqual(cfg.height, 512)
        self.assertEqual(cfg.device, "cuda")

    def test_config_frozen(self):
        cfg = SDXLTurboConfig()
        with self.assertRaises(AttributeError):
            cfg.model_id = "other"

    def test_custom_config(self):
        cfg = SDXLTurboConfig(num_steps=1, width=256, height=256)
        self.assertEqual(cfg.num_steps, 1)
        self.assertEqual(cfg.width, 256)


class TestImageResult(unittest.TestCase):

    def test_result_fields(self):
        r = ImageResult(
            path="/tmp/img.png", width=512, height=512,
            content_hash="a" * 64, provider_id="sdxl-turbo",
            prompt="test", generation_time=1.5,
        )
        self.assertEqual(r.provider_id, "sdxl-turbo")
        self.assertEqual(r.width, 512)
        self.assertGreater(r.generation_time, 0)


class TestSDXLTurboAdapter(unittest.TestCase):

    def test_provider_id(self):
        adapter = SDXLTurboAdapter()
        self.assertEqual(adapter.provider_id, "sdxl-turbo")

    def test_model_name(self):
        adapter = SDXLTurboAdapter()
        self.assertEqual(adapter.model_name, "stabilityai/sdxl-turbo")

    def test_not_loaded_initially(self):
        adapter = SDXLTurboAdapter()
        self.assertFalse(adapter._loaded)

    def test_unload_when_not_loaded(self):
        adapter = SDXLTurboAdapter()
        adapter.unload()
        self.assertFalse(adapter._loaded)


class TestCheckRequirements(unittest.TestCase):

    def test_returns_dict(self):
        result = check_requirements()
        self.assertIsInstance(result, dict)
        self.assertIn("model", result)
        self.assertEqual(result["model"], "sdxl-turbo")
        self.assertIn("can_run", result)
        self.assertIn("issues", result)

    def test_has_vram_info(self):
        result = check_requirements()
        if result["can_run"]:
            self.assertIn("vram_mb", result)
            self.assertGreater(result["vram_mb"], 0)


@unittest.skipUnless(GPU, "GPU tests require TEST_GPU=1")
class TestSDXLTurboGeneration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.adapter = SDXLTurboAdapter()
        loaded = cls.adapter.load()
        if not loaded:
            raise unittest.SkipTest("SDXL Turbo model could not be loaded")

    @classmethod
    def tearDownClass(cls):
        cls.adapter.unload()

    def test_generate_image(self):
        result = self.adapter.generate(
            "A wild stallion on a prairie, cinematic", seed=42
        )
        self.assertIsInstance(result, ImageResult)
        self.assertEqual(result.width, 512)
        self.assertEqual(result.height, 512)
        self.assertTrue(os.path.exists(result.path))
        self.assertGreater(len(result.content_hash), 0)

    def test_deterministic_with_seed(self):
        r1 = self.adapter.generate("stallion running", seed=123)
        r2 = self.adapter.generate("stallion running", seed=123)
        self.assertEqual(r1.content_hash, r2.content_hash)

    def test_different_prompts_different_output(self):
        r1 = self.adapter.generate("a horse", seed=1)
        r2 = self.adapter.generate("a cat", seed=1)
        self.assertNotEqual(r1.content_hash, r2.content_hash)

    def test_generation_time_recorded(self):
        result = self.adapter.generate("test image", seed=99)
        self.assertGreater(result.generation_time, 0)

    def test_metadata_includes_model(self):
        result = self.adapter.generate("test", seed=1)
        self.assertIn("model", result.metadata)
        self.assertEqual(result.metadata["model"], "stabilityai/sdxl-turbo")


class TestStallionImageGeneration(unittest.TestCase):

    def test_stallion_prompts_defined(self):
        prompts = [
            "A wild stallion galloping across an open prairie at golden hour, cinematic, 90s film grain, dramatic lighting",
            "Close-up of a stallion's face, wind in mane, determination in eyes, cinematic portrait, golden hour",
            "Wide shot of a lone stallion on a ridge overlooking a vast valley, sunset, cinematic composition",
        ]
        for p in prompts:
            self.assertGreater(len(p), 20)
            self.assertIn("stallion", p.lower())


if __name__ == "__main__":
    unittest.main()
