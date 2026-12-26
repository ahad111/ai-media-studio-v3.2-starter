"""Tests for R06: hardware inventory, provider registry, route preview."""
import unittest
from datetime import datetime, timezone, timedelta

from media_studio.hardware import (
    GpuInfo, HardwareSnapshot, check_vram_fit, take_snapshot,
)
from media_studio.provider_registry import (
    ProviderRegistry, ProviderEntry, CAPABILITY_VRAM_ESTIMATES,
)
from media_studio.routing import Mode
from media_studio.budget import FixtureLedger


MOCK_GPU = GpuInfo(
    name="NVIDIA RTX 4050 Laptop",
    vram_mb=6141,
    compute_capability="8.9",
    driver_version="610.78",
)

MOCK_HW = HardwareSnapshot(
    os="Windows 11",
    cpu="i7-13620H",
    ram_total_mb=16000,
    disk_free_mb=790000,
    disk_path="E:\\",
    gpu=MOCK_GPU,
    python_version="3.15.3",
    ffmpeg_available=True,
    ffmpeg_version="ffmpeg version 9.1-full_build",
)


class TestVramFit(unittest.TestCase):
    def test_fits(self):
        result = check_vram_fit(MOCK_GPU, 4000)
        self.assertTrue(result["fits"])
        self.assertEqual(result["headroom_mb"], 2141)

    def test_too_large(self):
        result = check_vram_fit(MOCK_GPU, 8200)
        self.assertFalse(result["fits"])
        self.assertEqual(result["reason"], "INSUFFICIENT_VRAM")

    def test_no_gpu(self):
        result = check_vram_fit(None, 4000)
        self.assertFalse(result["fits"])
        self.assertEqual(result["reason"], "NO_GPU")

    def test_exact_fit(self):
        result = check_vram_fit(MOCK_GPU, 6141)
        self.assertTrue(result["fits"])
        self.assertEqual(result["headroom_mb"], 0)


class TestHardwareSnapshot(unittest.TestCase):
    def test_take_snapshot_runs(self):
        snap = take_snapshot(".")
        self.assertTrue(snap.os)
        self.assertTrue(snap.python_version)
        self.assertGreater(snap.disk_free_mb, 0)

    def test_mock_snapshot_fields(self):
        self.assertEqual(MOCK_HW.gpu.vram_mb, 6141)
        self.assertTrue(MOCK_HW.ffmpeg_available)
        self.assertIn("9.1", MOCK_HW.ffmpeg_version)


class TestProviderRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = ProviderRegistry()

    def test_loads_all_providers(self):
        self.assertGreaterEqual(len(self.reg.providers), 23)

    def test_starter_providers_disabled(self):
        for pid, entry in self.reg.providers.items():
            if pid in ("edge-tts",):
                continue
            self.assertFalse(entry.enabled, f"{pid} should be disabled")

    def test_default_mode_free_only(self):
        self.assertEqual(self.reg.default_mode, "FREE_ONLY")

    def test_live_dispatch_disabled(self):
        self.assertFalse(self.reg.live_dispatch_enabled)

    def test_get_known_provider(self):
        entry = self.reg.get("kokoro")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.name, "Kokoro 82M")
        self.assertEqual(entry.capability, "tts")

    def test_get_unknown_provider(self):
        self.assertIsNone(self.reg.get("nonexistent"))

    def test_by_capability_video(self):
        video = self.reg.by_capability("video")
        ids = [p.id for p in video]
        self.assertIn("wan", ids)
        self.assertIn("framepack", ids)
        self.assertIn("veo", ids)

    def test_by_capability_tts(self):
        tts = self.reg.by_capability("tts")
        ids = [p.id for p in tts]
        self.assertIn("kokoro", ids)
        self.assertIn("elevenlabs", ids)
        self.assertIn("edge-tts", ids)

    def test_local_providers(self):
        local = self.reg.local_providers()
        for p in local:
            self.assertEqual(p.mode, "local")
        ids = [p.id for p in local]
        self.assertIn("sdxl", ids)
        self.assertNotIn("veo", ids)

    def test_paid_providers(self):
        paid = self.reg.paid_providers()
        for p in paid:
            self.assertEqual(p.mode, "paid_api")
        ids = [p.id for p in paid]
        self.assertIn("veo", ids)
        self.assertNotIn("sdxl", ids)


class TestProviderVerification(unittest.TestCase):
    def setUp(self):
        self.reg = ProviderRegistry()

    def test_starter_blocked_no_license(self):
        for pid in self.reg.providers:
            if pid in ("edge-tts",):
                continue
            result = self.reg.verify_provider(pid, MOCK_HW)
            self.assertEqual(result["status"], "BLOCKED", f"{pid} should be BLOCKED")
            self.assertIn("DISABLED", result["blockers"])

    def test_wan_vram_blocked(self):
        result = self.reg.verify_provider("wan", MOCK_HW)
        blockers = result["blockers"]
        self.assertTrue(
            any("VRAM" in b for b in blockers),
            f"Wan should be VRAM-blocked on 6GB: {blockers}",
        )

    def test_framepack_vram_marginal(self):
        result = self.reg.verify_provider("framepack", MOCK_HW)
        vram = result.get("vram_check", {})
        self.assertTrue(vram.get("fits", False),
                        "FramePack 6GB should fit in 6141MB VRAM")

    def test_kokoro_low_vram(self):
        result = self.reg.verify_provider("kokoro", MOCK_HW)
        vram = result.get("vram_check", {})
        if vram:
            self.assertTrue(vram["fits"])

    def test_paid_api_requires_approval(self):
        result = self.reg.verify_provider("veo", MOCK_HW)
        self.assertIn("PAID_REQUIRES_APPROVAL", result["blockers"])

    def test_edge_tts_ready(self):
        result = self.reg.verify_provider("edge-tts", MOCK_HW)
        self.assertEqual(result["status"], "READY")
        self.assertEqual(len(result["blockers"]), 0)

    def test_unknown_provider(self):
        result = self.reg.verify_provider("nonexistent")
        self.assertEqual(result["status"], "UNKNOWN_PROVIDER")


class TestRouteCandidates(unittest.TestCase):
    def setUp(self):
        self.reg = ProviderRegistry()

    def test_to_candidates_count(self):
        candidates = self.reg.to_candidates(hw=MOCK_HW)
        self.assertGreaterEqual(len(candidates), 23)

    def test_starter_candidates_disabled(self):
        candidates = self.reg.to_candidates()
        enabled = [c for c in candidates if c.enabled_fixture]
        enabled_ids = [c.provider_id for c in enabled]
        for c in candidates:
            if c.provider_id in ("edge-tts",):
                self.assertTrue(c.enabled_fixture)
            else:
                self.assertFalse(c.enabled_fixture)


class TestRoutePreview(unittest.TestCase):
    def setUp(self):
        self.reg = ProviderRegistry()

    def test_all_blocked_free_mode(self):
        for cap in ("image", "video", "tts", "llm"):
            preview = self.reg.route_preview(cap, MOCK_HW, Mode.FREE)
            self.assertEqual(preview["status"], "BLOCKED",
                             f"{cap} should be BLOCKED in FREE mode with all disabled")
            self.assertIsNone(preview["would_select"])
            self.assertFalse(preview["live_dispatch"])

    def test_no_candidates_for_unknown(self):
        preview = self.reg.route_preview("quantum_compute", MOCK_HW)
        self.assertEqual(preview["status"], "NO_CANDIDATES")

    def test_preview_has_rejection_reasons(self):
        preview = self.reg.route_preview("image", MOCK_HW, Mode.FREE)
        self.assertTrue(len(preview["all_rejected"]) > 0)
        for pid, reason in preview["all_rejected"].items():
            self.assertIn(reason, (
                "UNVERIFIED_OR_DISABLED", "CAPABILITY", "FREE_ONLY",
                "QUOTE_UNKNOWN_OR_EXPIRED", "VRAM", "NO_PAID_APPROVAL",
            ))

    def test_evidence_class_is_fixture(self):
        preview = self.reg.route_preview("image", MOCK_HW)
        self.assertEqual(preview["evidence_class"], "SYNTHETIC_FIXTURE")


class TestBudgetIntegration(unittest.TestCase):
    def test_zero_cap_enforced(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as td:
            ledger = FixtureLedger(Path(td) / "budget.db")
            ledger.configure("stallion-run", day_cap=0, month_cap=0, run_cap=0)
            from media_studio.budget import BudgetError
            with self.assertRaises(BudgetError) as ctx:
                ledger.reserve(
                    "stallion-run", "job-1", "run-1", "2026-12-26",
                    "hash123", 100, paid_authorized=True,
                )
            self.assertIn("CAP_EXCEEDED", str(ctx.exception))


class TestVramEstimates(unittest.TestCase):
    def test_all_registry_providers_have_estimate(self):
        reg = ProviderRegistry()
        for pid in reg.providers:
            self.assertIn(pid, CAPABILITY_VRAM_ESTIMATES,
                          f"Missing VRAM estimate for {pid}")

    def test_wan_exceeds_6gb(self):
        self.assertGreater(CAPABILITY_VRAM_ESTIMATES["wan"], 6141)

    def test_framepack_at_6gb(self):
        self.assertLessEqual(CAPABILITY_VRAM_ESTIMATES["framepack"], 6141)

    def test_kokoro_low(self):
        self.assertLess(CAPABILITY_VRAM_ESTIMATES["kokoro"], 1000)


if __name__ == "__main__":
    unittest.main()
