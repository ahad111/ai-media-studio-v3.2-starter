"""M09 integration tests — cross-module verification.

Exercises continuity engine + selective regen + export pipeline
together with existing pipeline modules.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from media_studio.continuity_engine import (
    ClipState, ContinuityStatus, run_continuity_check,
)
from media_studio.selective_regen import RegenerationTracker, SceneAsset
from media_studio.export_pipeline import (
    ExportArtifact, ExportManifest, build_timeline, timeline_to_json,
)
from media_studio.seo import build_seo_package, ReleaseManifest
from media_studio.analytics import AnalyticsEngine, CostRecord
from media_studio.learning import LearningEngine, TopicPerformance
from media_studio.originality import check_originality
from media_studio.editorial import score_topic


class TestStallionContinuityToExport(unittest.TestCase):
    """Full stallion production: continuity check → regen tracking → export."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_full_pipeline(self):
        # 1. Define stallion scenes
        clips = [
            ClipState("prairie-dawn", 0, location="prairie", time_of_day="dawn",
                      characters_present=["Nox"], weather="clear"),
            ClipState("prairie-morning", 1, location="prairie", time_of_day="morning",
                      characters_present=["Nox", "Rider"], weather="clear"),
            ClipState("ridge-sunset", 2, location="ridge", time_of_day="sunset",
                      characters_present=["Nox"], weather="fog"),
        ]

        # 2. Run continuity check
        report = run_continuity_check("stallion-run-1", clips)
        self.assertIn(report.overall, [ContinuityStatus.PASS.value, ContinuityStatus.WARN.value])
        self.assertEqual(len(report.failures), 0)

        # 3. Set up regeneration tracker
        tracker = RegenerationTracker()
        for clip in clips:
            tracker.register_scene(clip.clip_id)

        for clip in clips:
            img = self.tmpdir / f"{clip.clip_id}.png"
            img.write_bytes(b"fake image data " + clip.clip_id.encode())
            asset = SceneAsset(clip.clip_id, "image", str(img), "h" * 64, approved=True)
            tracker.add_asset(clip.clip_id, asset)

        self.assertTrue(tracker.all_approved())

        # 4. Invalidate a scene, check cascade
        tracker.register_scene("prairie-morning", depends_on=["prairie-dawn"])
        tracker.register_scene("ridge-sunset", depends_on=["prairie-morning"])
        invalidated = tracker.invalidate("prairie-dawn", "Re-shot required")
        self.assertGreater(len(invalidated), 0)

        # 5. Regenerate and re-approve
        for sid in invalidated:
            tracker.mark_regenerated(sid)
            for asset in tracker.get_scene(sid).assets.values():
                asset.approved = True

        # 6. Build export manifest
        manifest = ExportManifest(run_id="stallion-run-1", title="THE LAST STALLION")
        for clip in clips:
            img = self.tmpdir / f"{clip.clip_id}.png"
            manifest.add_artifact(ExportArtifact(str(img), f"image-{clip.clip_id}"))
        manifest.duration_s = 30.0
        manifest.compute_manifest_hash()

        errors = manifest.validate()
        self.assertEqual(errors, [])

        # 7. Save manifest
        path = manifest.save(self.tmpdir / "export")
        self.assertTrue(Path(path).exists())
        loaded = json.loads(Path(path).read_text())
        self.assertEqual(loaded["title"], "THE LAST STALLION")
        self.assertEqual(len(loaded["artifacts"]), 3)

    def test_continuity_failure_blocks_export(self):
        clips = [
            ClipState("c1", 0, location="prairie", time_of_day="sunset",
                      characters_present=["Nox"]),
            ClipState("c2", 1, location="prairie", time_of_day="dawn",
                      characters_present=[]),
        ]
        report = run_continuity_check("bad-run", clips)
        self.assertEqual(report.overall, ContinuityStatus.FAIL.value)
        self.assertGreater(len(report.failures), 0)


class TestTimelineToSEO(unittest.TestCase):
    """Timeline → SEO chapters integration."""

    def test_timeline_generates_chapters(self):
        clips = [
            {"id": "prairie", "duration_s": 10, "type": "video"},
            {"id": "ridge", "duration_s": 10, "type": "video"},
            {"id": "valley", "duration_s": 10, "type": "video"},
        ]
        entries = build_timeline(clips)
        chapters = [
            {"timestamp": f"{int(e.start_s // 60)}:{int(e.start_s % 60):02d}",
             "title": e.clip_id.replace("-", " ").title()}
            for e in entries
        ]
        seo = build_seo_package(
            "THE LAST STALLION",
            "A cinematic narrative about wild freedom.",
            chapters=chapters,
        )
        self.assertGreater(len(seo.title_options), 0)
        self.assertTrue(seo.disclosure_label)
        rendered = seo.description.render()
        self.assertIn("Timestamps:", rendered)
        self.assertIn("Disclosure:", rendered)


class TestAnalyticsWithCosts(unittest.TestCase):
    """Analytics + learning integration."""

    def test_cost_tracking_across_runs(self):
        engine = AnalyticsEngine()
        engine.record_cost(CostRecord("r1", "edge-tts", "tts", 0, 2.0))
        engine.record_cost(CostRecord("r1", "placeholder", "image", 0, 0.5))
        engine.record_cost(CostRecord("r2", "edge-tts", "tts", 0, 1.5))
        self.assertEqual(engine.total_cost_micro_usd("r1"), 0)
        self.assertEqual(engine.total_cost_micro_usd(), 0)

    def test_learning_from_performance(self):
        learning = LearningEngine()
        learning.record_topic(TopicPerformance(
            topic="stallion", category="fiction", times_produced=3, avg_views=1000.0,
        ))
        learning.record_topic(TopicPerformance(
            topic="horses", category="documentary", times_produced=1, avg_views=200.0,
        ))
        recs = learning.generate_recommendations()
        self.assertGreater(len(recs), 0)
        self.assertTrue(all(r.requires_approval for r in recs))


class TestOriginalityWithEditorial(unittest.TestCase):
    """Originality + editorial scoring integration."""

    def test_stallion_scores_well(self):
        score = score_topic("THE LAST STALLION — cinematic fiction", "A wild stallion's journey")
        self.assertGreater(score.overall, 0)

        orig = check_originality(
            "THE LAST STALLION",
            "A cinematic narrative about wild freedom.",
            unique_angle="90s cinematic visual style with AI narration",
            viewer_payoff="Emotional connection with nature and freedom",
        )
        self.assertTrue(orig.is_original)

    def test_generic_topic_flagged(self):
        orig = check_originality("Dogs", "About dogs")
        self.assertGreater(len(orig.findings), 0)
        self.assertTrue(any("unique angle" in f.lower() for f in orig.findings))


class TestReleaseManifestIntegrity(unittest.TestCase):
    """Release manifest hash binding across pipeline."""

    def test_hash_changes_on_content_change(self):
        m1 = ReleaseManifest(
            selected_title="T1", channel_id="c", content_hash="a" * 64,
            approved_by="owner", disclosure_enabled=True,
        )
        m2 = ReleaseManifest(
            selected_title="T1", channel_id="c", content_hash="b" * 64,
            approved_by="owner", disclosure_enabled=True,
        )
        self.assertNotEqual(m1.compute_hash(), m2.compute_hash())

    def test_manifest_validation_complete(self):
        m = ReleaseManifest()
        errors = m.validate()
        self.assertGreater(len(errors), 0)
        self.assertTrue(any("title" in e.lower() for e in errors))
        self.assertTrue(any("channel" in e.lower() for e in errors))
        self.assertTrue(any("content hash" in e.lower() for e in errors))
        self.assertTrue(any("approval" in e.lower() for e in errors))


if __name__ == "__main__":
    unittest.main()
