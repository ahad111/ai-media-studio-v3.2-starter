"""Tests for edge-tts adapter."""
import os
import tempfile
import unittest
from pathlib import Path

from integrations.edge_tts_adapter import (
    EdgeTTSAdapter,
    TTSRequest,
    TTSResult,
    SUPPORTED_VOICES,
    DEFAULT_NARRATOR_VOICE,
)


class TestTTSRequest(unittest.TestCase):
    def test_frozen(self):
        r = TTSRequest(text="hello")
        with self.assertRaises(AttributeError):
            r.text = "changed"

    def test_defaults(self):
        r = TTSRequest(text="hello")
        self.assertEqual(r.voice_id, "en-US-GuyNeural")
        self.assertEqual(r.language, "en")
        self.assertEqual(r.rate, "+0%")

    def test_custom_voice(self):
        r = TTSRequest(text="hello", voice_id="en-GB-RyanNeural")
        self.assertEqual(r.voice_id, "en-GB-RyanNeural")


class TestTTSResult(unittest.TestCase):
    def test_frozen(self):
        r = TTSResult(
            job_id="j1", artifact_path="/tmp/x.mp3", voice_id="v",
            text_hash="h", duration_estimate_ms=1000,
            file_size_bytes=100, elapsed_seconds=0.5,
        )
        with self.assertRaises(AttributeError):
            r.status = "failed"

    def test_default_status(self):
        r = TTSResult(
            job_id="j1", artifact_path="/tmp/x.mp3", voice_id="v",
            text_hash="h", duration_estimate_ms=1000,
            file_size_bytes=100, elapsed_seconds=0.5,
        )
        self.assertEqual(r.status, "completed")


class TestSupportedVoices(unittest.TestCase):
    def test_has_voices(self):
        self.assertGreaterEqual(len(SUPPORTED_VOICES), 4)

    def test_default_voice_exists(self):
        self.assertIn(DEFAULT_NARRATOR_VOICE, SUPPORTED_VOICES)

    def test_voice_metadata(self):
        for voice_id, meta in SUPPORTED_VOICES.items():
            self.assertIn("language", meta)
            self.assertIn("gender", meta)


class TestEdgeTTSAdapter(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.mkdtemp()
        self.adapter = EdgeTTSAdapter(output_dir=self._tmpdir)

    def test_capabilities(self):
        caps = self.adapter.capabilities()
        self.assertTrue(caps["enabled"])
        self.assertEqual(caps["mode"], "free_online")
        self.assertEqual(caps["cost_per_request_microusd"], 0)
        self.assertIn(DEFAULT_NARRATOR_VOICE, caps["voices"])

    def test_estimate(self):
        est = self.adapter.estimate({"text": "one two three four five"})
        self.assertTrue(est["available"])
        self.assertEqual(est["maximum_cost"], 0)
        self.assertGreater(est["estimated_duration_ms"], 0)

    def test_estimate_empty(self):
        est = self.adapter.estimate({"text": ""})
        self.assertTrue(est["available"])
        self.assertEqual(est["estimated_duration_ms"], 0)

    def test_submit_unsupported_voice(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"text": "hello", "voice_id": "xx-FAKE-Voice"})

    def test_submit_empty_text(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"text": "", "voice_id": DEFAULT_NARRATOR_VOICE})

    def test_submit_text_too_long(self):
        with self.assertRaises(ValueError):
            self.adapter.submit({"text": "x" * 5001, "voice_id": DEFAULT_NARRATOR_VOICE})

    def test_poll_unknown_job(self):
        with self.assertRaises(RuntimeError):
            self.adapter.poll("nonexistent")

    def test_fetch_unknown_job(self):
        with self.assertRaises(RuntimeError):
            self.adapter.fetch_artifact("nonexistent")

    def test_cancel(self):
        result = self.adapter.cancel("any-id")
        self.assertIn("cannot cancel", result["status"])

    @unittest.skipUnless(
        os.environ.get("TEST_NETWORK", "0") == "1",
        "Network test: set TEST_NETWORK=1 to run",
    )
    def test_submit_real(self):
        result = self.adapter.submit({
            "text": "The last stallion stands against the crimson sky.",
            "voice_id": DEFAULT_NARRATOR_VOICE,
        })
        self.assertEqual(result["status"], "completed")
        self.assertTrue(Path(result["artifact_path"]).exists())
        self.assertGreater(result["file_size_bytes"], 0)

    @unittest.skipUnless(
        os.environ.get("TEST_NETWORK", "0") == "1",
        "Network test: set TEST_NETWORK=1 to run",
    )
    def test_idempotency(self):
        key = "idem-test-001"
        r1 = self.adapter.submit({"text": "Hello world"}, idempotency_key=key)
        r2 = self.adapter.submit({"text": "Hello world"}, idempotency_key=key)
        self.assertEqual(r1["job_id"], r2["job_id"])

    @unittest.skipUnless(
        os.environ.get("TEST_NETWORK", "0") == "1",
        "Network test: set TEST_NETWORK=1 to run",
    )
    def test_poll_after_submit(self):
        result = self.adapter.submit({"text": "Quick test"})
        poll = self.adapter.poll(result["job_id"])
        self.assertEqual(poll["status"], "completed")

    @unittest.skipUnless(
        os.environ.get("TEST_NETWORK", "0") == "1",
        "Network test: set TEST_NETWORK=1 to run",
    )
    def test_fetch_after_submit(self):
        result = self.adapter.submit({"text": "Fetch test"})
        artifact = self.adapter.fetch_artifact(result["job_id"])
        self.assertIn("artifact_path", artifact)
        self.assertGreater(artifact["file_size_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
