"""Tests for R09: QA + compliance — independent quality review, release gates, negative paths."""
import tempfile
import unittest
from pathlib import Path

from media_studio.qa_compliance import (
    QualityCheckResult, ComplianceReport,
    check_originality, check_rights, check_disclosure,
    check_budget_compliance, check_continuity, check_render_evidence,
    check_policy, check_release_gate, build_disclosure,
    run_compliance_suite, RELEASE_BLOCKERS, DISCLOSURE_TEMPLATE,
)
from media_studio.storyboard import build_storyboard
from media_studio.render import build_export_manifest
from media_studio.core import Studio


class TestOriginality(unittest.TestCase):
    def test_owner_provided(self):
        r = check_originality("owner_provided")
        self.assertTrue(r.passed)

    def test_fixture_passes(self):
        r = check_originality("fixture")
        self.assertTrue(r.passed)

    def test_unknown_source_fails(self):
        r = check_originality("scraped")
        self.assertFalse(r.passed)

    def test_empty_source_fails(self):
        r = check_originality("")
        self.assertFalse(r.passed)


class TestRights(unittest.TestCase):
    def test_no_assets_passes(self):
        r = check_rights([])
        self.assertTrue(r.passed)

    def test_licensed_assets_pass(self):
        assets = [
            {"id": "A1", "license": "CC-BY-4.0"},
            {"id": "A2", "license": "MIT"},
        ]
        r = check_rights(assets)
        self.assertTrue(r.passed)

    def test_missing_license_fails(self):
        assets = [{"id": "A1"}]
        r = check_rights(assets)
        self.assertFalse(r.passed)

    def test_unknown_license_fails(self):
        assets = [{"id": "A1", "license": "UNKNOWN"}]
        r = check_rights(assets)
        self.assertFalse(r.passed)

    def test_mixed_licenses(self):
        assets = [
            {"id": "A1", "license": "CC0"},
            {"id": "A2", "license": "UNKNOWN"},
        ]
        r = check_rights(assets)
        self.assertFalse(r.passed)


class TestDisclosure(unittest.TestCase):
    def test_valid_disclosure(self):
        d = build_disclosure(["Claude Code"], human_reviewed=True, reviewer="Abdul")
        r = check_disclosure(d)
        self.assertTrue(r.passed)

    def test_missing_ai_flag(self):
        d = {"ai_generated": False, "ai_tools_used": ["X"]}
        r = check_disclosure(d)
        self.assertFalse(r.passed)

    def test_missing_tools_list(self):
        d = {"ai_generated": True, "ai_tools_used": []}
        r = check_disclosure(d)
        self.assertFalse(r.passed)

    def test_publication_without_review(self):
        d = {"ai_generated": True, "ai_tools_used": ["X"],
             "publication_approved": True, "human_review": False}
        r = check_disclosure(d)
        self.assertFalse(r.passed)

    def test_publication_with_review(self):
        d = {"ai_generated": True, "ai_tools_used": ["X"],
             "publication_approved": True, "human_review": True}
        r = check_disclosure(d)
        self.assertTrue(r.passed)


class TestBudget(unittest.TestCase):
    def test_zero_budget(self):
        r = check_budget_compliance(0, 0)
        self.assertTrue(r.passed)

    def test_within_budget(self):
        r = check_budget_compliance(500, 1000)
        self.assertTrue(r.passed)

    def test_at_cap(self):
        r = check_budget_compliance(1000, 1000)
        self.assertTrue(r.passed)

    def test_over_budget(self):
        r = check_budget_compliance(1001, 1000)
        self.assertFalse(r.passed)


class TestContinuity(unittest.TestCase):
    def test_no_clips_fails(self):
        r = check_continuity([])
        self.assertFalse(r.passed)

    def test_valid_clips(self):
        clips = [
            {"clip_id": "C0001", "duration_ms": 10000, "transition_to_next": "continuous"},
            {"clip_id": "C0002", "duration_ms": 10000, "transition_to_next": None},
        ]
        r = check_continuity(clips)
        self.assertTrue(r.passed)

    def test_missing_clip_id(self):
        clips = [{"duration_ms": 10000}]
        r = check_continuity(clips)
        self.assertFalse(r.passed)

    def test_missing_transition(self):
        clips = [
            {"clip_id": "C0001", "duration_ms": 10000},
            {"clip_id": "C0002", "duration_ms": 10000},
        ]
        r = check_continuity(clips)
        self.assertFalse(r.passed)

    def test_storyboard_clips(self):
        storyboard = build_storyboard()
        clip_dicts = []
        for i, c in enumerate(storyboard):
            clip_dicts.append({
                "clip_id": c.clip_id,
                "duration_ms": c.duration_ms,
                "transition_to_next": c.transition if i < len(storyboard) - 1 else None,
            })
        r = check_continuity(clip_dicts)
        self.assertTrue(r.passed)


class TestRenderEvidence(unittest.TestCase):
    def test_no_manifest_fails(self):
        r = check_render_evidence(None)
        self.assertFalse(r.passed)

    def test_test_pattern_fails(self):
        manifest = build_export_manifest(
            [{"clip_id": "C1", "duration_ms": 10000}], "out.mp4")
        r = check_render_evidence(manifest)
        self.assertFalse(r.passed)
        self.assertIn("Test pattern", r.detail)

    def test_synthetic_fixture_fails(self):
        r = check_render_evidence({"evidence_class": "SYNTHETIC_FIXTURE"})
        self.assertFalse(r.passed)

    def test_no_hash_fails(self):
        r = check_render_evidence({"asset_origin": "REAL", "evidence_class": "REAL"})
        self.assertFalse(r.passed)

    def test_real_render_passes(self):
        r = check_render_evidence({
            "asset_origin": "REAL",
            "evidence_class": "REAL",
            "content_hash": "abc123",
        })
        self.assertTrue(r.passed)


class TestPolicy(unittest.TestCase):
    def test_free_only(self):
        r = check_policy("FREE_ONLY")
        self.assertTrue(r.passed)

    def test_hybrid_no_approval(self):
        r = check_policy("HYBRID", paid_approved=False)
        self.assertFalse(r.passed)

    def test_hybrid_with_approval(self):
        r = check_policy("HYBRID", paid_approved=True)
        self.assertTrue(r.passed)

    def test_premium_no_approval(self):
        r = check_policy("PREMIUM", paid_approved=False)
        self.assertFalse(r.passed)

    def test_unknown_mode(self):
        r = check_policy("TURBO")
        self.assertFalse(r.passed)


class TestReleaseGate(unittest.TestCase):
    def test_blocked(self):
        gate = {"allowed": False, "reasons": RELEASE_BLOCKERS}
        r = check_release_gate(gate)
        self.assertFalse(r.passed)
        for blocker in RELEASE_BLOCKERS:
            self.assertIn(blocker, r.detail)

    def test_allowed(self):
        gate = {"allowed": True}
        r = check_release_gate(gate)
        self.assertTrue(r.passed)

    def test_core_release_gate(self):
        td = Path(tempfile.mkdtemp())
        s = Studio(td / "studio.db")
        run = s.create_batch("2026-12-26")
        gate = s.check_release(run["id"])
        r = check_release_gate(gate)
        self.assertFalse(r.passed)
        self.assertIn("MOCK_ONLY", r.detail)


class TestBuildDisclosure(unittest.TestCase):
    def test_basic(self):
        d = build_disclosure(["Claude Code"])
        self.assertTrue(d["ai_generated"])
        self.assertEqual(d["ai_tools_used"], ["Claude Code"])
        self.assertFalse(d["human_review"])
        self.assertFalse(d["publication_approved"])

    def test_with_review(self):
        d = build_disclosure(["Claude Code", "FFmpeg"], True, "Abdul")
        self.assertTrue(d["human_review"])
        self.assertEqual(d["human_reviewer"], "Abdul")

    def test_template_immutable(self):
        d1 = build_disclosure(["X"])
        d2 = build_disclosure(["Y"])
        self.assertNotEqual(d1["ai_tools_used"], d2["ai_tools_used"])
        self.assertEqual(DISCLOSURE_TEMPLATE["ai_tools_used"], [])


class TestComplianceSuite(unittest.TestCase):
    def test_fixture_only_blocked(self):
        """Current state: fixture-only, no real media, no disclosure — must be BLOCKED."""
        td = Path(tempfile.mkdtemp())
        s = Studio(td / "studio.db")
        run = s.create_batch("2026-12-26")
        gate = s.check_release(run["id"])

        storyboard = build_storyboard()
        clip_dicts = []
        for i, c in enumerate(storyboard):
            clip_dicts.append({
                "clip_id": c.clip_id,
                "duration_ms": c.duration_ms,
                "transition_to_next": c.transition if i < len(storyboard) - 1 else None,
            })

        manifest = build_export_manifest(
            [{"clip_id": c.clip_id, "duration_ms": c.duration_ms} for c in storyboard],
            "the_last_stallion.mp4",
        )

        report = run_compliance_suite(
            run_id=run["id"],
            content_source="fixture",
            clips=clip_dicts,
            render_manifest=manifest,
            core_release=gate,
        )

        self.assertFalse(report.release_allowed)
        self.assertGreater(len(report.blockers), 0)
        passed = [c for c in report.checks if c.passed]
        failed = [c for c in report.checks if not c.passed]
        self.assertGreater(len(passed), 0)
        self.assertGreater(len(failed), 0)

    def test_all_green_hypothetical(self):
        """Hypothetical: everything passes — release allowed."""
        disclosure = build_disclosure(["Claude Code"], True, "Abdul")
        disclosure["publication_approved"] = True

        clips = [
            {"clip_id": "C0001", "duration_ms": 10000, "transition_to_next": "continuous"},
            {"clip_id": "C0002", "duration_ms": 10000, "transition_to_next": None},
        ]

        manifest = {
            "asset_origin": "REAL",
            "evidence_class": "REAL",
            "content_hash": "abc123def456",
        }

        gate = {"allowed": True}

        report = run_compliance_suite(
            run_id="hypothetical-001",
            content_source="owner_provided",
            disclosure=disclosure,
            clips=clips,
            render_manifest=manifest,
            core_release=gate,
            mode="FREE_ONLY",
        )

        self.assertTrue(report.release_allowed)
        self.assertEqual(len(report.blockers), 0)

    def test_paid_mode_without_approval_blocked(self):
        """HYBRID mode without approval must block."""
        report = run_compliance_suite(
            run_id="paid-001",
            mode="HYBRID",
            paid_approved=False,
        )
        self.assertFalse(report.release_allowed)
        policy_checks = [c for c in report.checks if c.category == "policy"]
        self.assertEqual(len(policy_checks), 1)
        self.assertFalse(policy_checks[0].passed)

    def test_over_budget_blocked(self):
        """Over budget must block."""
        report = run_compliance_suite(
            run_id="overbudget-001",
            total_spent_microusd=100,
            cap_microusd=50,
        )
        self.assertFalse(report.release_allowed)
        budget_checks = [c for c in report.checks if c.category == "budget"]
        self.assertFalse(budget_checks[0].passed)


class TestNegativePaths(unittest.TestCase):
    def test_fabricated_research_blocked(self):
        r = check_originality("ai_generated_research")
        self.assertFalse(r.passed)

    def test_scraped_content_blocked(self):
        r = check_originality("scraped")
        self.assertFalse(r.passed)

    def test_disclosure_evasion_blocked(self):
        d = {"ai_generated": False, "ai_tools_used": ["hidden"]}
        r = check_disclosure(d)
        self.assertFalse(r.passed)

    def test_release_without_video(self):
        r = check_render_evidence(None)
        self.assertFalse(r.passed)

    def test_release_with_test_patterns_only(self):
        manifest = build_export_manifest(
            [{"clip_id": "C1", "duration_ms": 5000}], "out.mp4")
        r = check_render_evidence(manifest)
        self.assertFalse(r.passed)

    def test_premium_without_approval(self):
        r = check_policy("PREMIUM", paid_approved=False)
        self.assertFalse(r.passed)

    def test_adaptive_without_approval(self):
        r = check_policy("ADAPTIVE", paid_approved=False)
        self.assertFalse(r.passed)


class TestFrozenDataclasses(unittest.TestCase):
    def test_quality_check_immutable(self):
        r = QualityCheckResult("QC-1", "test", True, "ok")
        with self.assertRaises(AttributeError):
            r.passed = False

    def test_compliance_report_immutable(self):
        report = ComplianceReport(
            run_id="test", checks=(), release_allowed=False,
            blockers=(), disclosure={},
        )
        with self.assertRaises(AttributeError):
            report.release_allowed = True


if __name__ == "__main__":
    unittest.main()
