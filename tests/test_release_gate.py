"""Tests for production release gate."""
import unittest

from media_studio.release_gate import (
    GateCheck,
    ReleaseGateResult,
    check_asset_rights,
    check_voice_consent,
    check_disclosure,
    check_advertiser_suitability,
    check_community_guidelines,
    check_channel_health,
    check_owner_approval,
    check_policy_freshness,
    check_content_hash,
    check_budget,
    run_release_gate,
)


class TestAssetRights(unittest.TestCase):
    def test_no_assets(self):
        self.assertTrue(check_asset_rights([]).passed)

    def test_all_licensed(self):
        assets = [{"id": "a1", "license": "Apache-2.0"}, {"id": "a2", "license": "MIT"}]
        self.assertTrue(check_asset_rights(assets).passed)

    def test_missing_license(self):
        assets = [{"id": "a1"}, {"id": "a2", "license": "MIT"}]
        result = check_asset_rights(assets)
        self.assertFalse(result.passed)
        self.assertIn("a1", result.detail)


class TestVoiceConsent(unittest.TestCase):
    def test_no_voices(self):
        self.assertTrue(check_voice_consent([]).passed)

    def test_synthetic_without_consent(self):
        voices = [{"id": "v1", "type": "synthetic", "consent_verified": False}]
        self.assertFalse(check_voice_consent(voices).passed)

    def test_synthetic_with_consent(self):
        voices = [{"id": "v1", "type": "synthetic", "consent_verified": True}]
        self.assertTrue(check_voice_consent(voices).passed)


class TestDisclosure(unittest.TestCase):
    def test_enabled(self):
        self.assertTrue(check_disclosure(True).passed)

    def test_disabled(self):
        result = check_disclosure(False)
        self.assertFalse(result.passed)
        self.assertIn("disclosure", result.detail.lower())


class TestAdvertiserSuitability(unittest.TestCase):
    def test_no_flags(self):
        self.assertTrue(check_advertiser_suitability(None).passed)

    def test_with_flags(self):
        self.assertFalse(check_advertiser_suitability(["violence"]).passed)


class TestCommunityGuidelines(unittest.TestCase):
    def test_no_violations(self):
        self.assertTrue(check_community_guidelines(None).passed)

    def test_with_violations(self):
        self.assertFalse(check_community_guidelines(["hate_speech"]).passed)


class TestChannelHealth(unittest.TestCase):
    def test_healthy(self):
        self.assertTrue(check_channel_health(True).passed)

    def test_unhealthy(self):
        result = check_channel_health(False, "Strike active")
        self.assertFalse(result.passed)
        self.assertIn("Strike", result.detail)


class TestOwnerApproval(unittest.TestCase):
    def test_approved(self):
        self.assertTrue(check_owner_approval(True, "appr-123").passed)

    def test_not_approved(self):
        self.assertFalse(check_owner_approval(False).passed)


class TestPolicyFreshness(unittest.TestCase):
    def test_fresh(self):
        self.assertTrue(check_policy_freshness(False).passed)

    def test_stale(self):
        self.assertFalse(check_policy_freshness(True).passed)


class TestContentHash(unittest.TestCase):
    def test_match(self):
        h = "a" * 64
        self.assertTrue(check_content_hash(h, h).passed)

    def test_mismatch(self):
        self.assertFalse(check_content_hash("a" * 64, "b" * 64).passed)

    def test_missing(self):
        self.assertFalse(check_content_hash("", "a" * 64).passed)


class TestBudget(unittest.TestCase):
    def test_within(self):
        self.assertTrue(check_budget(0, 0).passed)

    def test_over(self):
        self.assertFalse(check_budget(100, 50).passed)


class TestFullReleaseGate(unittest.TestCase):
    def test_all_pass(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=True,
            approval_id="appr-1",
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertTrue(result.release_allowed)
        self.assertEqual(len(result.blockers), 0)
        self.assertEqual(len(result.checks), 10)

    def test_blocked_no_disclosure(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=False,
            channel_ok=True,
            owner_approved=True,
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertFalse(result.release_allowed)
        self.assertTrue(any("disclosure" in b.lower() for b in result.blockers))

    def test_blocked_no_approval(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=False,
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertFalse(result.release_allowed)

    def test_blocked_hash_mismatch(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=True,
            manifest_hash="a" * 64,
            expected_hash="b" * 64,
        )
        self.assertFalse(result.release_allowed)
        self.assertTrue(any("mismatch" in b.lower() for b in result.blockers))

    def test_blocked_stale_policy(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=True,
            has_critical_stale_policy=True,
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertFalse(result.release_allowed)

    def test_multiple_blockers(self):
        result = run_release_gate(
            "run-1", "ch-1",
            disclosure_enabled=False,
            channel_ok=False,
            channel_reason="Strike",
            owner_approved=False,
        )
        self.assertFalse(result.release_allowed)
        self.assertGreaterEqual(len(result.blockers), 3)


if __name__ == "__main__":
    unittest.main()
