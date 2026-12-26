"""Tests for production database models — using SQLite backend."""
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError

from media_studio.db import (
    Base,
    Tenant,
    Channel,
    ProductionRun,
    Artifact,
    Approval,
    Event,
    AgentJob,
    BudgetScope,
    VALID_RUN_STATES,
    VALID_TRANSITIONS,
    new_id,
    create_tables,
    get_session_factory,
)


def _make_engine():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    create_tables(engine)
    return engine


class TestModels(unittest.TestCase):
    def setUp(self):
        self.engine = _make_engine()
        self.Session = get_session_factory(self.engine)

    def _session(self):
        return self.Session()

    def _create_tenant(self, session, name="test-tenant"):
        t = Tenant(id=new_id(), name=name)
        session.add(t)
        session.flush()
        return t

    def _create_channel(self, session, tenant):
        ch = Channel(tenant_id=tenant.id, id=new_id(), paused=True)
        session.add(ch)
        session.flush()
        return ch

    def _create_run(self, session, tenant, channel, date="2026-12-26"):
        run = ProductionRun(
            tenant_id=tenant.id,
            channel_id=channel.id,
            local_date=date,
            state="DRAFT",
        )
        session.add(run)
        session.flush()
        return run


class TestTenant(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            s.commit()
            self.assertIsNotNone(t.id)
            self.assertEqual(t.name, "test-tenant")

    def test_created_at(self):
        with self._session() as s:
            t = self._create_tenant(s)
            s.commit()
            self.assertIsNotNone(t.created_at)


class TestChannel(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            s.commit()
            self.assertEqual(ch.tenant_id, t.id)
            self.assertTrue(ch.paused)

    def test_unique_youtube_channel(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch1 = Channel(tenant_id=t.id, id=new_id(), youtube_channel_id="UC123")
            ch2 = Channel(tenant_id=t.id, id=new_id(), youtube_channel_id="UC123")
            s.add_all([ch1, ch2])
            with self.assertRaises(IntegrityError):
                s.flush()

    def test_different_tenants_same_yt(self):
        with self._session() as s:
            t1 = self._create_tenant(s, "tenant-1")
            t2 = self._create_tenant(s, "tenant-2")
            ch1 = Channel(tenant_id=t1.id, id=new_id(), youtube_channel_id="UC123")
            ch2 = Channel(tenant_id=t2.id, id=new_id(), youtube_channel_id="UC123")
            s.add_all([ch1, ch2])
            s.flush()
            s.commit()


class TestProductionRun(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            s.commit()
            self.assertEqual(run.state, "DRAFT")
            self.assertEqual(run.version, 1)

    def test_unique_date_per_channel(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            self._create_run(s, t, ch, "2026-12-26")
            run2 = ProductionRun(
                tenant_id=t.id, channel_id=ch.id,
                local_date="2026-12-26", state="DRAFT",
            )
            s.add(run2)
            with self.assertRaises(IntegrityError):
                s.flush()

    def test_different_dates_ok(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            self._create_run(s, t, ch, "2026-12-26")
            self._create_run(s, t, ch, "2026-12-27")
            s.commit()


class TestArtifact(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            art = Artifact(
                tenant_id=t.id, run_id=run.id,
                kind="script", revision=1,
                object_key="scripts/ep1.json",
                sha256="a" * 64,
            )
            s.add(art)
            s.commit()
            self.assertEqual(art.kind, "script")

    def test_sha256_length_check(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            art = Artifact(
                tenant_id=t.id, run_id=run.id,
                kind="script", revision=1,
                object_key="scripts/ep1.json",
                sha256="tooshort",
            )
            s.add(art)
            with self.assertRaises(IntegrityError):
                s.flush()


class TestApproval(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            appr = Approval(
                tenant_id=t.id, run_id=run.id,
                actor_id=new_id(), scope="script",
                bound_hash="b" * 64, decision="APPROVE",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            )
            s.add(appr)
            s.commit()
            self.assertEqual(appr.decision, "APPROVE")

    def test_invalid_decision(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            appr = Approval(
                tenant_id=t.id, run_id=run.id,
                actor_id=new_id(), scope="script",
                bound_hash="b" * 64, decision="MAYBE",
                expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
            )
            s.add(appr)
            with self.assertRaises(IntegrityError):
                s.flush()


class TestEvent(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            evt = Event(
                tenant_id=t.id, run_id=run.id,
                event_type="state_changed",
                payload={"from": "DRAFT", "to": "RESEARCHING"},
            )
            s.add(evt)
            s.commit()
            self.assertIsNone(evt.delivered_at)

    def test_mark_delivered(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            evt = Event(
                tenant_id=t.id, run_id=run.id,
                event_type="test", payload={},
            )
            s.add(evt)
            s.flush()
            evt.delivered_at = datetime.now(timezone.utc)
            s.commit()
            self.assertIsNotNone(evt.delivered_at)


class TestAgentJob(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            ch = self._create_channel(s, t)
            run = self._create_run(s, t, ch)
            job = AgentJob(
                tenant_id=t.id, run_id=run.id,
                agent_id="A01", status="PENDING",
            )
            s.add(job)
            s.commit()
            self.assertEqual(job.status, "PENDING")


class TestBudgetScope(TestModels):
    def test_create(self):
        with self._session() as s:
            t = self._create_tenant(s)
            bs = BudgetScope(
                tenant_id=t.id,
                scope_kind="RUN",
                scope_key="run-1",
                period_key="2026-12",
                cap_microusd=0,
            )
            s.add(bs)
            s.commit()
            self.assertEqual(bs.cap_microusd, 0)
            self.assertFalse(bs.frozen)

    def test_unique_scope(self):
        with self._session() as s:
            t = self._create_tenant(s)
            bs1 = BudgetScope(
                tenant_id=t.id, id=new_id(),
                scope_kind="RUN", scope_key="run-1", period_key="2026-12",
            )
            bs2 = BudgetScope(
                tenant_id=t.id, id=new_id(),
                scope_kind="RUN", scope_key="run-1", period_key="2026-12",
            )
            s.add_all([bs1, bs2])
            with self.assertRaises(IntegrityError):
                s.flush()


class TestStateMachine(unittest.TestCase):
    def test_all_states_defined(self):
        for state in VALID_RUN_STATES:
            self.assertIn(state, VALID_TRANSITIONS)

    def test_published_is_terminal(self):
        self.assertEqual(len(VALID_TRANSITIONS["PUBLISHED"]), 0)

    def test_draft_starts_to_researching(self):
        self.assertIn("RESEARCHING", VALID_TRANSITIONS["DRAFT"])

    def test_no_self_loops(self):
        for state, targets in VALID_TRANSITIONS.items():
            self.assertNotIn(state, targets, f"{state} should not transition to itself")

    def test_rejected_can_restart(self):
        self.assertIn("DRAFT", VALID_TRANSITIONS["REJECTED"])

    def test_paused_can_resume(self):
        targets = VALID_TRANSITIONS["PAUSED"]
        self.assertIn("DRAFT", targets)

    def test_valid_transition_check(self):
        def can_transition(from_state, to_state):
            return to_state in VALID_TRANSITIONS.get(from_state, ())

        self.assertTrue(can_transition("DRAFT", "RESEARCHING"))
        self.assertFalse(can_transition("DRAFT", "PUBLISHED"))
        self.assertFalse(can_transition("PUBLISHED", "DRAFT"))


class TestDatabaseEngine(unittest.TestCase):
    def test_sqlite_memory(self):
        engine = _make_engine()
        self.assertIsNotNone(engine)

    def test_create_tables_idempotent(self):
        engine = _make_engine()
        create_tables(engine)
        create_tables(engine)

    def test_session_factory(self):
        engine = _make_engine()
        factory = get_session_factory(engine)
        with factory() as session:
            self.assertIsNotNone(session)


if __name__ == "__main__":
    unittest.main()
