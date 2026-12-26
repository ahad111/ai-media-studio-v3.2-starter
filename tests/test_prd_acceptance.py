"""PRD acceptance tests — maps to §16 acceptance criteria.

Verifies key FR and T requirements from MASTER_PRD_SRS.md.
Tests marked with their requirement IDs.
"""
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from media_studio.db import Base, ProductionRun
from media_studio.state_machine import transition, approve, reject, TransitionError
from media_studio.auth import AuthStore, Role, Permission, Identity
from media_studio.topics import create_batch, approve_topic, get_batch_topics
from media_studio.editorial import score_topic
from media_studio.originality import check_originality
from media_studio.claims import ClaimLedger, Claim, ClaimStatus
from media_studio.policy import create_default_registry
from media_studio.seo import build_seo_package, ReleaseManifest
from media_studio.budget import FixtureLedger, BudgetError
from media_studio.assets import AssetManifest, AssetType
from media_studio.continuity_engine import ClipState, run_continuity_check, ContinuityStatus
from media_studio.selective_regen import RegenerationTracker, SceneAsset
from media_studio.export_pipeline import ExportManifest, ExportArtifact, build_timeline
from media_studio.narration_sync import build_narration_plan
from media_studio.orchestrator import ProductionOrchestrator, PipelineStage
from media_studio.channel_manager import ChannelConfig, ChannelManager
from media_studio.audit_log import AuditLog
from media_studio.notifications import NotificationService, NotificationType
from media_studio.analytics import AnalyticsEngine, CostRecord
from media_studio.learning import LearningEngine, TopicPerformance
from media_studio.release_gate import run_release_gate
from integrations.youtube_adapter import YouTubeAdapter, YouTubeConfig, UploadIntent


def _make_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


class TestFR023_TopicGeneration(unittest.TestCase):
    """FR-023: Daily 5-topic suggestions."""
    def test_batch_creates_topics(self):
        session = _make_session()
        batch = create_batch(session, "t1", "ch-1", "2026-12-26", [
            {"title": f"Topic {i}", "description": f"Desc {i}"} for i in range(5)
        ])
        session.commit()
        topics = get_batch_topics(session, batch.id, "t1")
        self.assertEqual(len(topics), 5)


class TestFR024_TopicApproval(unittest.TestCase):
    """FR-024: Owner approval flow."""
    def test_approve_reject(self):
        session = _make_session()
        batch = create_batch(session, "t1", "ch-1", "2026-12-26", [
            {"title": "Good Topic", "description": "d"},
        ])
        session.commit()
        topics = get_batch_topics(session, batch.id, "t1")
        approved = approve_topic(session, topics[0].id, "t1")
        session.commit()
        self.assertEqual(approved.status, "APPROVED")


class TestFR025_EditorialScoring(unittest.TestCase):
    """FR-025: 5 evidence-linked recommendations."""
    def test_score_has_criteria(self):
        score = score_topic("THE LAST STALLION", "Wild stallion cinematic fiction")
        self.assertGreater(score.overall, 0)
        self.assertTrue(score.disclaimer)


class TestFR031_ContinuityCheck(unittest.TestCase):
    """FR-031: Scene-to-scene continuity verification."""
    def test_continuity_pass(self):
        clips = [
            ClipState("c1", 0, location="prairie", time_of_day="dawn", characters_present=["Nox"]),
            ClipState("c2", 1, location="prairie", time_of_day="morning", characters_present=["Nox"]),
        ]
        report = run_continuity_check("r1", clips)
        self.assertEqual(len(report.failures), 0)

    def test_continuity_fail_temporal(self):
        clips = [
            ClipState("c1", 0, location="prairie", time_of_day="sunset"),
            ClipState("c2", 1, location="prairie", time_of_day="dawn"),
        ]
        report = run_continuity_check("r1", clips)
        self.assertEqual(report.overall, ContinuityStatus.FAIL.value)


class TestFR033_SelectiveRegen(unittest.TestCase):
    """FR-033: Scene-level regeneration without full re-render."""
    def test_invalidation_cascade(self):
        tracker = RegenerationTracker()
        tracker.register_scene("s1")
        tracker.register_scene("s2", depends_on=["s1"])
        tracker.register_scene("s3", depends_on=["s2"])
        result = tracker.invalidate("s1", "changed")
        self.assertEqual(len(result), 3)


class TestFR043_ExportPipeline(unittest.TestCase):
    """FR-043: Export manifest with checksums."""
    def test_manifest_with_hash(self):
        tmpdir = Path(tempfile.mkdtemp())
        f = tmpdir / "video.mp4"
        f.write_bytes(b"fake video")
        m = ExportManifest(run_id="r1", title="Stallion")
        m.add_artifact(ExportArtifact(str(f), "video"))
        h = m.compute_manifest_hash()
        self.assertEqual(len(h), 64)
        self.assertEqual(m.validate(), [])


class TestFR047_StateMachine(unittest.TestCase):
    """FR-047: Production run state machine."""
    def test_valid_transitions(self):
        session = _make_session()
        run = ProductionRun(tenant_id="t1", channel_id="ch-1", local_date="2026-12-26")
        session.add(run)
        session.flush()
        for state in ["RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING"]:
            transition(session, run, state, actor_id="owner")
            session.flush()
        self.assertEqual(run.state, "REVIEWING")

    def test_invalid_transition(self):
        session = _make_session()
        run = ProductionRun(tenant_id="t1", channel_id="ch-1", local_date="2026-12-26")
        session.add(run)
        session.flush()
        with self.assertRaises(TransitionError):
            transition(session, run, "PUBLISHED", actor_id="owner")


class TestFR054_ReleaseGate(unittest.TestCase):
    """FR-054: Deterministic release gate."""
    def test_gate_blocks_missing_rights(self):
        result = run_release_gate(
            "r1", "ch-1",
            assets=[{"id": "a1"}],  # no license key
            voices=[{"id": "v1", "consent": True}],
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=True,
            approval_id="a1",
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertFalse(result.release_allowed)

    def test_gate_all_pass(self):
        result = run_release_gate(
            "r1", "ch-1",
            assets=[{"id": "a1", "license": "Apache-2.0"}],
            voices=[{"id": "v1", "consent": True}],
            disclosure_enabled=True,
            channel_ok=True,
            owner_approved=True,
            approval_id="a1",
            manifest_hash="h" * 64,
            expected_hash="h" * 64,
        )
        self.assertTrue(result.release_allowed)


class TestFR055_Budget(unittest.TestCase):
    """FR-055: Budget enforcement."""
    def test_zero_cap(self):
        tmpdir = Path(tempfile.mkdtemp())
        ledger = FixtureLedger(tmpdir / "b.db")
        ledger.configure("ch-1", 0, 0, 0)
        with self.assertRaises(BudgetError):
            ledger.reserve("ch-1", "j1", "r1", "2026-12-26", "h", 1)

    def test_free_ok(self):
        tmpdir = Path(tempfile.mkdtemp())
        ledger = FixtureLedger(tmpdir / "b.db")
        ledger.configure("ch-1", 100000, 500000, 50000)
        result = ledger.reserve("ch-1", "j1", "r1", "2026-12-26", "h", 0)
        self.assertEqual(result["amount"], 0)


class TestFR058_NarrationSync(unittest.TestCase):
    """FR-058: Voice narration alignment."""
    def test_plan_builds(self):
        clips = [{"clip_id": "c1", "dialogue_lines": [
            {"speaker_tag": "@narrator", "text": "Hello world", "start_ms": 0, "end_ms": 3000},
        ]}]
        plan = build_narration_plan("r1", clips, {"@narrator": "en-US-GuyNeural"})
        self.assertEqual(len(plan.segments), 1)
        self.assertEqual(plan.segments[0].voice_id, "en-US-GuyNeural")


class TestFR060_PolicyRegistry(unittest.TestCase):
    """FR-060: Policy freshness tracking."""
    def test_registry_fresh(self):
        registry = create_default_registry()
        self.assertFalse(registry.has_critical_stale())

    def test_disclosure_rule(self):
        registry = create_default_registry()
        rule = registry.get_rule("YT-001")
        self.assertEqual(rule.severity, "CRITICAL")


class TestFR063_Analytics(unittest.TestCase):
    """FR-063: Cost tracking."""
    def test_zero_cost(self):
        engine = AnalyticsEngine()
        engine.record_cost(CostRecord("r1", "edge-tts", "tts", 0))
        self.assertEqual(engine.total_cost_micro_usd("r1"), 0)


class TestFR065_AuditLog(unittest.TestCase):
    """FR-065: Immutable audit trail."""
    def test_chain_integrity(self):
        log = AuditLog()
        log.append("owner", "create", "run", "r1")
        log.append("owner", "approve", "run", "r1")
        self.assertTrue(log.verify_chain())


class TestT87_YouTubePrivate(unittest.TestCase):
    """T87: YouTube always starts private."""
    def test_always_private(self):
        intent = UploadIntent(video_path="v.mp4", title="T", channel_id="c",
                              content_hash="h" * 64, manifest_hash="m" * 64)
        self.assertEqual(intent.privacy_status, "private")

    def test_public_rejected(self):
        intent = UploadIntent(video_path="v.mp4", title="T", channel_id="c",
                              content_hash="h" * 64, manifest_hash="m" * 64,
                              privacy_status="public")
        self.assertTrue(any("private" in e.lower() for e in intent.validate()))


class TestT92_TenantIsolation(unittest.TestCase):
    """T92: Cross-tenant data isolated."""
    def test_isolation(self):
        session = _make_session()
        create_batch(session, "t1", "ch-1", "2026-12-26", [{"title": "A", "description": "d"}])
        create_batch(session, "t2", "ch-2", "2026-12-26", [{"title": "B", "description": "d"}])
        session.commit()
        from media_studio.topics import TopicBatch
        t1 = session.query(TopicBatch).filter(TopicBatch.tenant_id == "t1").all()
        t2 = session.query(TopicBatch).filter(TopicBatch.tenant_id == "t2").all()
        self.assertEqual(len(t1), 1)
        self.assertEqual(len(t2), 1)


class TestT99_ClaimLedger(unittest.TestCase):
    """T99: Claims must be verified before downstream use."""
    def test_unverified_blocks(self):
        tmpdir = Path(tempfile.mkdtemp())
        ledger = ClaimLedger(tmpdir / "c.db")
        ledger.add_claim(Claim("c1", "Some fact", "s1", "topic-1"))
        self.assertTrue(ledger.has_unresolved("topic-1"))
        ledger.verify_claim("c1", "Confirmed")
        self.assertFalse(ledger.has_unresolved("topic-1"))


class TestT109_DisclosureEnforcement(unittest.TestCase):
    """T109: AI disclosure always required."""
    def test_manifest_requires_disclosure(self):
        m = ReleaseManifest(selected_title="T", channel_id="c", content_hash="h",
                            approved_by="o", disclosure_enabled=False)
        self.assertTrue(any("disclosure" in e.lower() for e in m.validate()))


class TestT113_RoleCheck(unittest.TestCase):
    """T113: Role-based access control."""
    def test_editor_cannot_publish(self):
        identity = Identity(user_id="u", tenant_id="t", role=Role.EDITOR)
        self.assertFalse(identity.has_permission(Permission.PUBLISH))

    def test_owner_can_publish(self):
        identity = Identity(user_id="u", tenant_id="t", role=Role.OWNER)
        self.assertTrue(identity.has_permission(Permission.PUBLISH))


if __name__ == "__main__":
    unittest.main()
