"""Tests for YouTube adapter — mock/disabled, private-first upload."""
import unittest

from integrations.youtube_adapter import (
    YouTubeAdapter,
    YouTubeConfig,
    YouTubeError,
    UploadIntent,
    UploadState,
    PublishGate,
)


class TestDisabledAdapter(unittest.TestCase):
    def test_disabled_by_default(self):
        adapter = YouTubeAdapter()
        self.assertFalse(adapter.enabled)

    def test_disabled_blocks_upload(self):
        adapter = YouTubeAdapter()
        intent = UploadIntent(video_path="v.mp4", title="T", channel_id="c",
                              content_hash="h", manifest_hash="m")
        with self.assertRaises(YouTubeError) as ctx:
            adapter.create_upload(intent)
        self.assertIn("DISABLED", str(ctx.exception))

    def test_disabled_blocks_poll(self):
        adapter = YouTubeAdapter()
        with self.assertRaises(YouTubeError):
            adapter.poll_upload("x")

    def test_disabled_blocks_publish(self):
        adapter = YouTubeAdapter()
        with self.assertRaises(YouTubeError):
            adapter.request_publish("x")


def _enabled_adapter():
    return YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-1"))


class TestUploadIntent(unittest.TestCase):
    def test_valid(self):
        intent = UploadIntent(
            video_path="video.mp4", title="Title", channel_id="ch",
            content_hash="h" * 64, manifest_hash="m" * 64,
        )
        errors = intent.validate()
        self.assertEqual(len(errors), 0)

    def test_invalid_public(self):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h", manifest_hash="m",
            privacy_status="public",
        )
        errors = intent.validate()
        self.assertTrue(any("private" in e.lower() for e in errors))

    def test_invalid_no_disclosure(self):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h", manifest_hash="m",
            disclosure_label=False,
        )
        errors = intent.validate()
        self.assertTrue(any("disclosure" in e.lower() for e in errors))

    def test_invalid_no_hash(self):
        intent = UploadIntent(video_path="v.mp4", title="T", channel_id="c")
        errors = intent.validate()
        self.assertTrue(any("content hash" in e.lower() for e in errors))


class TestUploadFlow(unittest.TestCase):
    def _make_intent(self):
        return UploadIntent(
            video_path="video.mp4", title="The Last Stallion",
            channel_id="ch-test", content_hash="h" * 64, manifest_hash="m" * 64,
        )

    def test_create_upload(self):
        adapter = _enabled_adapter()
        intent = adapter.create_upload(self._make_intent())
        self.assertEqual(intent.state, UploadState.UPLOADING.value)

    def test_idempotent_create(self):
        adapter = _enabled_adapter()
        i = self._make_intent()
        r1 = adapter.create_upload(i)
        r2 = adapter.create_upload(i)
        self.assertEqual(r1.id, r2.id)

    def test_poll_processing(self):
        adapter = _enabled_adapter()
        intent = adapter.create_upload(self._make_intent())
        polled = adapter.poll_upload(intent.id)
        self.assertEqual(polled.state, UploadState.PROCESSING.value)
        self.assertIsNotNone(polled.video_id)

    def test_poll_private(self):
        adapter = _enabled_adapter()
        intent = adapter.create_upload(self._make_intent())
        adapter.poll_upload(intent.id)
        polled = adapter.poll_upload(intent.id)
        self.assertEqual(polled.state, UploadState.PRIVATE.value)

    def test_cancel(self):
        adapter = _enabled_adapter()
        intent = adapter.create_upload(self._make_intent())
        cancelled = adapter.cancel_upload(intent.id)
        self.assertEqual(cancelled.state, UploadState.CANCELLED.value)

    def test_cancel_nonexistent(self):
        adapter = _enabled_adapter()
        with self.assertRaises(YouTubeError):
            adapter.cancel_upload("nonexistent")


class TestPublishGate(unittest.TestCase):
    def _upload_to_private(self, adapter):
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="ch",
            content_hash="h" * 64, manifest_hash="m" * 64,
        )
        adapter.create_upload(intent)
        adapter.poll_upload(intent.id)  # → PROCESSING
        adapter.poll_upload(intent.id)  # → PRIVATE
        return intent

    def test_request_publish(self):
        adapter = _enabled_adapter()
        intent = self._upload_to_private(adapter)
        gate = adapter.request_publish(intent.id)
        self.assertEqual(gate.video_id, intent.video_id)
        self.assertFalse(gate.owner_approved)

    def test_cannot_publish_without_approval(self):
        adapter = _enabled_adapter()
        intent = self._upload_to_private(adapter)
        adapter.request_publish(intent.id)
        with self.assertRaises(YouTubeError) as ctx:
            adapter.execute_publish(intent.id)
        self.assertIn("blocked", str(ctx.exception).lower())

    def test_full_publish_flow(self):
        adapter = _enabled_adapter()
        intent = self._upload_to_private(adapter)
        adapter.request_publish(intent.id)
        adapter.approve_publish(intent.id, "approval-123", compliance_passed=True)
        result = adapter.execute_publish(intent.id)
        self.assertEqual(result.state, UploadState.PUBLIC.value)

    def test_publish_gate_validation(self):
        gate = PublishGate()
        can, blockers = gate.can_publish()
        self.assertFalse(can)
        self.assertGreater(len(blockers), 0)

    def test_cannot_publish_from_non_private(self):
        adapter = _enabled_adapter()
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="ch",
            content_hash="h" * 64, manifest_hash="m" * 64,
        )
        adapter.create_upload(intent)
        with self.assertRaises(YouTubeError) as ctx:
            adapter.request_publish(intent.id)
        self.assertIn("PRIVATE", str(ctx.exception))


class TestVerifyRemote(unittest.TestCase):
    def test_verify(self):
        adapter = _enabled_adapter()
        result = adapter.verify_remote_state("mock-123")
        self.assertEqual(result["privacy"], "private")
        self.assertTrue(result["disclosure_label"])
        self.assertTrue(result["mock"])


if __name__ == "__main__":
    unittest.main()
