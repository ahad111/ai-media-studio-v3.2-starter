"""Production E2E test — exercises full pipeline through all modules.

Tests the complete flow: topic → editorial → originality → script →
state machine → approval → SEO → release manifest → YouTube upload.
All mocked — no real API calls, no real media generation.
"""
import unittest
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from media_studio.db import Base, ProductionRun
from media_studio.state_machine import transition, approve, reject, get_run_events, TransitionError
from media_studio.auth import AuthStore, Role, Permission
from media_studio.topics import TopicBatch, TopicSuggestion, create_batch, approve_topic, get_batch_topics
from media_studio.editorial import score_topic, compare_topics
from media_studio.originality import check_originality, compute_content_hash
from media_studio.policy import create_default_registry
from media_studio.seo import build_seo_package, ReleaseManifest
from media_studio.analytics import AnalyticsEngine, MetricSnapshot, CostRecord
from media_studio.learning import LearningEngine, TopicPerformance
from integrations.youtube_adapter import YouTubeAdapter, YouTubeConfig, UploadIntent, UploadState


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


class TestFullProductionPipeline(unittest.TestCase):
    """Happy path: topic → approval → production → private upload → analytics."""

    def setUp(self):
        self.session = _make_session()
        self.tenant_id = "pilot-tenant"
        self.user_id = "owner"

    def test_complete_pipeline(self):
        # 1. Create topic batch
        suggestions = [
            {"title": "The Last Stallion", "description": "Cinematic narrative about a wild stallion",
             "editorial_score": 85, "evidence": {"sources": ["field research", "equine studies"]}},
            {"title": "AI in Healthcare", "description": "How AI transforms medicine", "editorial_score": 72},
        ]
        batch = create_batch(self.session, self.tenant_id, "ch-1", "2026-12-26", suggestions)
        self.session.commit()
        self.assertIsNotNone(batch.id)

        # 2. Score topics editorially
        topics = get_batch_topics(self.session, batch.id, self.tenant_id)
        self.assertEqual(len(topics), 2)
        scored = compare_topics([
            {"title": t.title, "description": t.description, "evidence": t.evidence}
            for t in topics
        ])
        self.assertGreater(scored[0]["overall_score"], 0)

        # 3. Approve best topic
        best = topics[0]
        approved = approve_topic(self.session, best.id, self.tenant_id)
        self.session.commit()
        self.assertIsNotNone(approved)
        self.assertEqual(approved.status, "APPROVED")

        # 4. Check originality
        orig = check_originality(
            best.title, best.description,
            unique_angle="Cinematic 90s visual style",
            viewer_payoff="Emotional connection with nature",
        )
        self.assertTrue(orig.is_original)

        # 5. Create production run
        run = ProductionRun(
            tenant_id=self.tenant_id,
            channel_id="ch-1",
            local_date="2026-12-26",
            data={"title": best.title, "topic_id": best.id},
        )
        self.session.add(run)
        self.session.flush()
        self.assertEqual(run.state, "DRAFT")

        # 6. Walk state machine
        for state in ["RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING"]:
            event = transition(self.session, run, state, actor_id=self.user_id)
            self.session.flush()
        self.assertEqual(run.state, "REVIEWING")
        self.assertEqual(run.version, 5)

        # 7. Check policy compliance
        registry = create_default_registry()
        self.assertFalse(registry.has_critical_stale())
        disclosure = registry.get_rule("YT-001")
        self.assertIsNotNone(disclosure)

        # 8. Approve for publishing
        content_hash = compute_content_hash("video-content-bytes")
        expires = datetime.now(timezone.utc) + timedelta(hours=24)
        appr = approve(
            self.session, run,
            actor_id=self.user_id,
            scope="release",
            bound_hash=content_hash,
            expires_at=expires,
        )
        self.session.flush()
        event = transition(self.session, run, "APPROVED", actor_id=self.user_id)
        self.session.flush()
        self.assertEqual(run.state, "APPROVED")

        # 9. Build SEO package
        seo = build_seo_package(
            best.title,
            "A cinematic narrative about a wild stallion.",
            sources=["Field research", "Equine biology studies"],
            chapters=[{"timestamp": "0:00", "title": "Opening"}, {"timestamp": "2:00", "title": "Journey"}],
            video_hash=content_hash,
        )
        self.assertGreater(len(seo.title_options), 0)
        self.assertTrue(seo.disclosure_label)

        # 10. Build release manifest
        manifest = ReleaseManifest(
            selected_title=seo.title_options[0].text,
            channel_id="ch-1",
            content_hash=content_hash,
            approved_by=self.user_id,
            disclosure_enabled=True,
        )
        errors = manifest.validate()
        self.assertEqual(len(errors), 0)
        manifest.compute_hash()
        self.assertTrue(len(manifest.manifest_hash) == 64)

        # 11. YouTube private upload (mock)
        adapter = YouTubeAdapter(YouTubeConfig(enabled=True, channel_id="ch-1"))
        intent = UploadIntent(
            video_path="output/the-last-stallion.mp4",
            title=manifest.selected_title,
            channel_id="ch-1",
            content_hash=content_hash,
            manifest_hash=manifest.manifest_hash,
        )
        adapter.create_upload(intent)
        adapter.poll_upload(intent.id)  # → PROCESSING
        adapter.poll_upload(intent.id)  # → PRIVATE
        self.assertEqual(intent.state, UploadState.PRIVATE.value)

        # 12. Transition to PUBLISHING
        event = transition(self.session, run, "PUBLISHING", actor_id=self.user_id)
        self.session.flush()

        # 13. Record analytics
        analytics = AnalyticsEngine()
        analytics.record_cost(CostRecord(
            run_id=run.id, provider="edge-tts", operation="tts", amount_micro_usd=0,
        ))
        analytics.record_cost(CostRecord(
            run_id=run.id, provider="flux-schnell", operation="image", amount_micro_usd=0,
        ))
        self.assertEqual(analytics.total_cost_micro_usd(run.id), 0)

        # 14. Verify events
        events = get_run_events(self.session, run.id, self.tenant_id)
        self.assertGreater(len(events), 0)

        # 15. Learning engine
        learning = LearningEngine()
        learning.record_topic(TopicPerformance(topic="Stallion", times_produced=1))
        summary = learning.summary()
        self.assertEqual(summary["topics_tracked"], 1)


class TestRejectionFlow(unittest.TestCase):
    """Negative path: topic rejected, run rejected at review."""

    def test_rejection_pipeline(self):
        session = _make_session()
        tenant = "t-rej"

        # Create and reject topic
        batch = create_batch(session, tenant, "ch-1", "2026-12-26", [
            {"title": "Bad Topic", "description": "No value"},
        ])
        session.commit()
        topics = get_batch_topics(session, batch.id, tenant)

        orig = check_originality(topics[0].title, topics[0].description)
        self.assertTrue(any("unique angle" in f.lower() for f in orig.findings))

        # Create run, advance to REVIEWING, then REJECT
        run = ProductionRun(tenant_id=tenant, channel_id="ch-1", local_date="2026-12-26")
        session.add(run)
        session.flush()
        for state in ["RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING"]:
            transition(session, run, state, actor_id="owner")
            session.flush()

        expires = datetime.now(timezone.utc) + timedelta(hours=24)
        reject(session, run, actor_id="compliance", scope="quality",
               bound_hash="r" * 64, reason="Generic content", expires_at=expires)
        session.flush()
        event = transition(session, run, "REJECTED", actor_id="compliance")
        session.flush()
        self.assertEqual(run.state, "REJECTED")


class TestAuthorizationGates(unittest.TestCase):
    """Tests that authorization checks are enforced at every gate."""

    def test_youtube_disabled_blocks_all(self):
        adapter = YouTubeAdapter()  # disabled by default
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h", manifest_hash="m",
        )
        with self.assertRaises(Exception) as ctx:
            adapter.create_upload(intent)
        self.assertIn("DISABLED", str(ctx.exception))

    def test_manifest_requires_disclosure(self):
        m = ReleaseManifest(
            selected_title="T", channel_id="c", content_hash="h",
            approved_by="o", disclosure_enabled=False,
        )
        errors = m.validate()
        self.assertTrue(any("disclosure" in e.lower() for e in errors))

    def test_manifest_requires_approval(self):
        m = ReleaseManifest(
            selected_title="T", channel_id="c", content_hash="h",
            disclosure_enabled=True,
        )
        errors = m.validate()
        self.assertTrue(any("approval" in e.lower() for e in errors))

    def test_publish_gate_blocks_without_compliance(self):
        adapter = YouTubeAdapter(YouTubeConfig(enabled=True))
        intent = UploadIntent(
            video_path="v.mp4", title="T", channel_id="c",
            content_hash="h" * 64, manifest_hash="m" * 64,
        )
        adapter.create_upload(intent)
        adapter.poll_upload(intent.id)
        adapter.poll_upload(intent.id)
        gate = adapter.request_publish(intent.id)
        gate.owner_approved = True
        gate.remote_verified = True
        # compliance NOT passed
        can, blockers = gate.can_publish()
        self.assertFalse(can)
        self.assertTrue(any("compliance" in b.lower() for b in blockers))


class TestPolicyEnforcement(unittest.TestCase):
    def test_all_critical_policies_fresh(self):
        registry = create_default_registry()
        stale = registry.check_freshness()
        self.assertEqual(len(stale), 0)
        self.assertFalse(registry.has_critical_stale())

    def test_disclosure_policy_exists(self):
        registry = create_default_registry()
        rule = registry.get_rule("YT-001")
        self.assertIsNotNone(rule)
        self.assertEqual(rule.severity, "CRITICAL")

    def test_budget_policy_exists(self):
        registry = create_default_registry()
        rule = registry.get_rule("AMS-001")
        self.assertIsNotNone(rule)
        self.assertIn("budget", rule.description.lower())


class TestTenantIsolation(unittest.TestCase):
    """Verifies tenant isolation across the pipeline."""

    def test_topics_isolated(self):
        session = _make_session()
        create_batch(session, "t1", "ch-1", "2026-12-26", [{"title": "T1 Topic", "description": "d"}])
        create_batch(session, "t2", "ch-2", "2026-12-26", [{"title": "T2 Topic", "description": "d"}])
        session.commit()

        t1_batches = session.query(TopicBatch).filter(TopicBatch.tenant_id == "t1").all()
        t2_batches = session.query(TopicBatch).filter(TopicBatch.tenant_id == "t2").all()
        self.assertEqual(len(t1_batches), 1)
        self.assertEqual(len(t2_batches), 1)

    def test_runs_isolated(self):
        session = _make_session()
        r1 = ProductionRun(tenant_id="t1", channel_id="ch-1", local_date="2026-12-26")
        r2 = ProductionRun(tenant_id="t2", channel_id="ch-2", local_date="2026-12-26")
        session.add_all([r1, r2])
        session.flush()

        t1_runs = session.query(ProductionRun).filter(ProductionRun.tenant_id == "t1").all()
        self.assertEqual(len(t1_runs), 1)


class TestFreeOnlyBudget(unittest.TestCase):
    """Verifies $0 budget enforcement throughout pipeline."""

    def test_all_costs_zero(self):
        analytics = AnalyticsEngine()
        analytics.record_cost(CostRecord(run_id="r1", provider="edge-tts", operation="tts", amount_micro_usd=0))
        analytics.record_cost(CostRecord(run_id="r1", provider="flux", operation="img", amount_micro_usd=0))
        self.assertEqual(analytics.total_cost_micro_usd("r1"), 0)


class TestExtendedPipelineE2E(unittest.TestCase):
    """Extended E2E covering new modules: orchestrator, audit, notifications, thumbnails."""

    def test_stallion_orchestrated_pipeline(self):
        from media_studio.orchestrator import ProductionOrchestrator
        from media_studio.audit_log import AuditLog
        from media_studio.notifications import NotificationService, NotificationType
        from media_studio.channel_manager import ChannelConfig, ChannelManager
        from media_studio.continuity_engine import ClipState, run_continuity_check
        from media_studio.narration_sync import build_narration_plan
        from media_studio.selective_regen import RegenerationTracker
        from media_studio.export_pipeline import ExportManifest, ExportArtifact, build_timeline
        from media_studio.thumbnail import generate_thumbnail_concepts
        from media_studio.release_gate import run_release_gate
        import tempfile
        from pathlib import Path

        tmpdir = Path(tempfile.mkdtemp())
        orch = ProductionOrchestrator()
        audit = AuditLog()
        notif = NotificationService()
        ch_mgr = ChannelManager()

        ch_mgr.register(ChannelConfig("ch-stallion", "Stallion", voice_id="en-US-GuyNeural"))
        run = orch.create_run("e2e-stallion", "THE LAST STALLION", "ch-stallion")
        audit.append("owner", "create_run", "pipeline", "e2e-stallion")

        for stage in ["TOPIC", "RESEARCH", "SCRIPT", "MEDIA", "ASSEMBLY", "QA", "EXPORT", "UPLOAD"]:
            orch.start_stage("e2e-stallion", stage)
            orch.complete_stage("e2e-stallion", stage)
            notif.send(NotificationType.STAGE_COMPLETED.value, f"{stage} done",
                       run_id="e2e-stallion")

        self.assertEqual(orch.progress("e2e-stallion")["pct"], 100)
        self.assertEqual(notif.count, 8)
        self.assertTrue(audit.verify_chain())

    def test_thumbnail_in_pipeline(self):
        from media_studio.thumbnail import generate_thumbnail_concepts, generate_placeholder_thumbnail
        import tempfile
        from pathlib import Path

        try:
            from PIL import Image
        except ImportError:
            self.skipTest("PIL not installed")

        tmpdir = Path(tempfile.mkdtemp())
        ts = generate_thumbnail_concepts("e2e-1", "THE LAST STALLION",
                                         "Wild stallion journey", "90s cinematic")
        self.assertEqual(len(ts.concepts), 3)
        for c in ts.concepts:
            generate_placeholder_thumbnail(c, tmpdir)
            self.assertTrue(Path(c.file_path).exists())
        ts.select(ts.concepts[0].concept_id)
        self.assertIsNotNone(ts.selected_concept)

    def test_narration_to_timeline(self):
        from media_studio.narration_sync import build_narration_plan
        from media_studio.export_pipeline import build_timeline

        clips = [
            {"clip_id": "c1", "dialogue_lines": [
                {"speaker_tag": "@narrator", "text": "Dawn breaks.", "start_ms": 0, "end_ms": 3000}
            ]},
            {"clip_id": "c2", "dialogue_lines": [
                {"speaker_tag": "@narrator", "text": "Nox runs free.", "start_ms": 0, "end_ms": 4000}
            ]},
        ]
        plan = build_narration_plan("r1", clips, {"@narrator": "en-US-GuyNeural"})
        self.assertEqual(len(plan.segments), 2)

        timeline = build_timeline([
            {"id": "c1", "duration_s": 10, "type": "video"},
            {"id": "c2", "duration_s": 10, "type": "video"},
        ])
        self.assertEqual(timeline[-1].end_s, 20.0)

    def test_selective_regen_in_pipeline(self):
        from media_studio.selective_regen import RegenerationTracker

        tracker = RegenerationTracker()
        tracker.register_scene("s1")
        tracker.register_scene("s2", depends_on=["s1"])
        tracker.register_scene("s3", depends_on=["s2"])
        invalidated = tracker.invalidate("s1", "owner requested change")
        self.assertEqual(len(invalidated), 3)
        plan = tracker.regeneration_plan()
        self.assertGreater(len(plan), 0)


if __name__ == "__main__":
    unittest.main()
