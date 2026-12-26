"""YouTube adapter tests — mock only, adapter disabled by default.

Tests: disabled state, private-first upload, publish gate, idempotency,
validation, cancel, state transitions, security constraints.
"""
import unittest

from integrations.youtube_adapter import (
    YouTubeAdapter,
    YouTubeConfig,
    YouTubeError,
    UploadIntent,
    UploadState,
    PublishGate,
)


class TestYouTubeDisabledByDefault(unittest.TestCase):

    def test_disabled_by_default(self):
        adapter = YouTubeAdapter()
        self.assertFalse(adapter.enabled)

    def test_disabled_blocks_upload(self):
        adapter = YouTubeAdapter()
        intent = UploadIntent(
            video_path="/tmp/v.mp4", title="T",
            content_hash="a" * 64, manifest_hash="b" * 64,
            channel_id="ch-1",
        )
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


class TestYouTubeUpload(unittest.TestCase):

    def setUp(self):
        self.adapter = YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-1"))

    def _valid_intent(self, **overrides):
        defaults = dict(
            video_path="/tmp/stallion.mp4",
            title="THE LAST STALLION",
            content_hash="a" * 64,
            manifest_hash="b" * 64,
            channel_id="ch-1",
            disclosure_label=True,
            privacy_status="private",
        )
        defaults.update(overrides)
        return UploadIntent(**defaults)

    def test_upload_starts_private(self):
        intent = self._valid_intent()
        result = self.adapter.create_upload(intent)
        self.assertEqual(result.privacy_status, "private")

    def test_non_private_rejected(self):
        intent = self._valid_intent(privacy_status="public")
        with self.assertRaises(YouTubeError) as ctx:
            self.adapter.create_upload(intent)
        self.assertIn("private", str(ctx.exception))

    def test_missing_title_rejected(self):
        intent = self._valid_intent(title="")
        with self.assertRaises(YouTubeError):
            self.adapter.create_upload(intent)

    def test_missing_disclosure_rejected(self):
        intent = self._valid_intent(disclosure_label=False)
        with self.assertRaises(YouTubeError):
            self.adapter.create_upload(intent)

    def test_missing_content_hash_rejected(self):
        intent = self._valid_intent(content_hash="")
        with self.assertRaises(YouTubeError):
            self.adapter.create_upload(intent)

    def test_missing_manifest_hash_rejected(self):
        intent = self._valid_intent(manifest_hash="")
        with self.assertRaises(YouTubeError):
            self.adapter.create_upload(intent)

    def test_missing_channel_rejected(self):
        intent = self._valid_intent(channel_id="")
        with self.assertRaises(YouTubeError):
            self.adapter.create_upload(intent)

    def test_upload_state_transition(self):
        intent = self._valid_intent()
        result = self.adapter.create_upload(intent)
        self.assertEqual(result.state, UploadState.UPLOADING.value)

        polled = self.adapter.poll_upload(result.id)
        self.assertEqual(polled.state, UploadState.PROCESSING.value)
        self.assertTrue(polled.video_id.startswith("mock-"))

        polled2 = self.adapter.poll_upload(result.id)
        self.assertEqual(polled2.state, UploadState.PRIVATE.value)

    def test_idempotent_upload(self):
        intent = self._valid_intent()
        r1 = self.adapter.create_upload(intent)
        r2 = self.adapter.create_upload(intent)
        self.assertEqual(r1.id, r2.id)

    def test_idempotency_conflict(self):
        intent = self._valid_intent()
        self.adapter.create_upload(intent)
        conflict = self._valid_intent(content_hash="c" * 64)
        conflict.id = intent.id
        with self.assertRaises(YouTubeError) as ctx:
            self.adapter.create_upload(conflict)
        self.assertIn("IDEMPOTENCY_CONFLICT", str(ctx.exception))


class TestYouTubeCancel(unittest.TestCase):

    def setUp(self):
        self.adapter = YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-1"))

    def _upload(self):
        intent = UploadIntent(
            video_path="/tmp/v.mp4", title="T",
            content_hash="a" * 64, manifest_hash="b" * 64,
            channel_id="ch-1",
        )
        return self.adapter.create_upload(intent)

    def test_cancel_uploading(self):
        result = self._upload()
        cancelled = self.adapter.cancel_upload(result.id)
        self.assertEqual(cancelled.state, UploadState.CANCELLED.value)

    def test_cancel_nonexistent(self):
        with self.assertRaises(YouTubeError):
            self.adapter.cancel_upload("fake-id")


class TestPublishGate(unittest.TestCase):

    def setUp(self):
        self.adapter = YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-1"))

    def _get_to_private(self):
        intent = UploadIntent(
            video_path="/tmp/v.mp4", title="THE LAST STALLION",
            content_hash="a" * 64, manifest_hash="b" * 64,
            channel_id="ch-1",
        )
        result = self.adapter.create_upload(intent)
        self.adapter.poll_upload(result.id)  # → PROCESSING
        self.adapter.poll_upload(result.id)  # → PRIVATE
        return result

    def test_publish_requires_private_state(self):
        intent = UploadIntent(
            video_path="/tmp/v.mp4", title="T",
            content_hash="a" * 64, manifest_hash="b" * 64,
            channel_id="ch-1",
        )
        result = self.adapter.create_upload(intent)
        with self.assertRaises(YouTubeError) as ctx:
            self.adapter.request_publish(result.id)
        self.assertIn("PRIVATE", str(ctx.exception))

    def test_publish_gate_blocks_without_approval(self):
        result = self._get_to_private()
        gate = self.adapter.request_publish(result.id)
        can, blockers = gate.can_publish()
        self.assertFalse(can)
        self.assertTrue(len(blockers) > 0)

    def test_publish_gate_passes_with_all_checks(self):
        result = self._get_to_private()
        gate = self.adapter.request_publish(result.id)
        gate = self.adapter.approve_publish(
            result.id, approval_id="apr-1", compliance_passed=True
        )
        can, blockers = gate.can_publish()
        self.assertTrue(can)
        self.assertEqual(len(blockers), 0)

    def test_publish_nonexistent_upload(self):
        with self.assertRaises(YouTubeError):
            self.adapter.request_publish("fake")

    def test_no_publish_gate_for_unapproved(self):
        with self.assertRaises(YouTubeError):
            self.adapter.approve_publish("fake", "apr-1")


class TestStallionUpload(unittest.TestCase):

    def test_full_stallion_upload_flow(self):
        adapter = YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-stallion"))
        intent = UploadIntent(
            video_path="/tmp/the_last_stallion_v1.mp4",
            title="THE LAST STALLION | 90s Cinematic Fiction",
            description="A wild stallion's journey. AI-generated content.",
            tags=["fiction", "cinematic", "stallion", "AI"],
            content_hash="d" * 64,
            manifest_hash="e" * 64,
            channel_id="ch-stallion",
            disclosure_label=True,
        )

        uploaded = adapter.create_upload(intent)
        self.assertEqual(uploaded.state, "UPLOADING")
        self.assertEqual(uploaded.privacy_status, "private")

        adapter.poll_upload(uploaded.id)  # → PROCESSING
        processed = adapter.poll_upload(uploaded.id)  # → PRIVATE
        self.assertEqual(processed.state, "PRIVATE")
        self.assertIsNotNone(processed.video_id)

        gate = adapter.request_publish(uploaded.id)
        can, blockers = gate.can_publish()
        self.assertFalse(can, "Should block without owner approval")

        gate = adapter.approve_publish(
            uploaded.id, approval_id="owner-apr-1", compliance_passed=True
        )
        can, blockers = gate.can_publish()
        self.assertTrue(can)


if __name__ == "__main__":
    unittest.main()
