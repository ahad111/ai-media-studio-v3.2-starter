"""Tests for FLUX.1 Schnell image adapter."""
import os
import tempfile
import unittest
from pathlib import Path

from integrations.flux_image_adapter import (
    FluxImageAdapter,
    ImageRequest,
    ImageResult,
    MODEL_ID,
    LICENSE,
)


class TestImageRequest(unittest.TestCase):
    def test_frozen(self):
        r = ImageRequest(prompt="a horse")
        with self.assertRaises(AttributeError):
            r.prompt = "changed"

    def test_defaults(self):
        r = ImageRequest(prompt="test")
        self.assertEqual(r.width, 1024)
        self.assertEqual(r.height, 576)
        self.assertEqual(r.num_inference_steps, 4)
        self.assertEqual(r.guidance_scale, 0.0)
        self.assertIsNone(r.seed)

    def test_custom(self):
        r = ImageRequest(prompt="test", width=768, height=768, seed=42)
        self.assertEqual(r.width, 768)
        self.assertEqual(r.seed, 42)


class TestImageResult(unittest.TestCase):
    def test_frozen(self):
        r = ImageResult(
            job_id="j1", artifact_path="/tmp/x.png", prompt_hash="h",
            width=1024, height=576, model_id="m", seed_used=None,
            file_size_bytes=100, elapsed_seconds=1.0, peak_vram_mb=4000.0,
        )
        with self.assertRaises(AttributeError):
            r.status = "failed"

    def test_default_status(self):
        r = ImageResult(
            job_id="j1", artifact_path="/tmp/x.png", prompt_hash="h",
            width=1024, height=576, model_id="m", seed_used=None,
            file_size_bytes=100, elapsed_seconds=1.0, peak_vram_mb=4000.0,
        )
        self.assertEqual(r.status, "completed")


class TestFluxImageAdapter(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self.adapter = FluxImageAdapter(output_dir=self._tmpdir)

    def test_capabilities(self):
        caps = self.adapter.capabilities()
        self.assertEqual(caps["provider"], "flux-schnell")
        self.assertEqual(caps["capability"], "image_generation")
        self.assertEqual(caps["license"], "Apache-2.0")
        self.assertEqual(caps["cost_per_request_microusd"], 0)

    def test_estimate(self):
        est = self.adapter.estimate({"prompt": "a horse"})
        self.assertTrue(est["available"])
        self.assertEqual(est["maximum_cost"], 0)
        self.assertEqual(est["model_id"], MODEL_ID)

    def test_submit_empty_prompt(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"prompt": ""})

    def test_submit_too_small(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"prompt": "test", "width": 32, "height": 32})

    def test_submit_too_large(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"prompt": "test", "width": 4096, "height": 4096})

    def test_poll_unknown(self):
        with self.assertRaises(RuntimeError):
            self.adapter.poll("nonexistent")

    def test_fetch_unknown(self):
        with self.assertRaises(RuntimeError):
            self.adapter.fetch_artifact("nonexistent")

    def test_cancel(self):
        result = self.adapter.cancel("any-id")
        self.assertIn("cannot cancel", result["status"])

    def test_model_id(self):
        self.assertEqual(MODEL_ID, "black-forest-labs/FLUX.1-schnell")

    def test_license(self):
        self.assertEqual(LICENSE, "Apache-2.0")

    @unittest.skipUnless(
        os.environ.get("TEST_GPU", "0") == "1",
        "GPU test: set TEST_GPU=1 to run (downloads ~12GB model)",
    )
    def test_submit_real(self):
        result = self.adapter.submit({
            "prompt": "A black horse on golden plains at sunset, cinematic",
            "width": 512,
            "height": 512,
            "num_inference_steps": 2,
        })
        self.assertEqual(result["status"], "completed")
        self.assertTrue(Path(result["artifact_path"]).exists())
        self.assertGreater(result["file_size_bytes"], 0)
        self.assertGreater(result["peak_vram_mb"], 0)


if __name__ == "__main__":
    unittest.main()
