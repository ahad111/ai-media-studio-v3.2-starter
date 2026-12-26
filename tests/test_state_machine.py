"""Tests for production state machine — transitions, approvals, event sourcing."""
import unittest
from datetime import datetime, timezone, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from media_studio.db import (
    Base,
    Tenant,
    Channel,
    ProductionRun,
    Approval,
    Event,
    VALID_RUN_STATES,
    VALID_TRANSITIONS,
    new_id,
    create_tables,
)
from media_studio.state_machine import (
    transition,
    require_approval,
    approve,
    reject,
    get_run_events,
    TransitionError,
)


def _make_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    create_tables(engine)
    return sessionmaker(bind=engine)()


def _setup(session):
    t = Tenant(id=new_id(), name="test")
    session.add(t)
    session.flush()
    ch = Channel(tenant_id=t.id, id=new_id())
    session.add(ch)
    session.flush()
    run = ProductionRun(
        tenant_id=t.id, channel_id=ch.id,
        local_date="2026-12-26", state="DRAFT",
    )
    session.add(run)
    session.flush()
    return t, ch, run


class TestTransition(unittest.TestCase):
    def test_valid_draft_to_researching(self):
        s = _make_session()
        t, ch, run = _setup(s)
        evt = transition(s, run, "RESEARCHING", actor_id="owner-1")
        s.flush()
        self.assertEqual(run.state, "RESEARCHING")
        self.assertEqual(run.version, 2)
        self.assertEqual(evt.event_type, "state_changed")
        self.assertEqual(evt.payload["from"], "DRAFT")
        self.assertEqual(evt.payload["to"], "RESEARCHING")

    def test_invalid_draft_to_published(self):
        s = _make_session()
        t, ch, run = _setup(s)
        with self.assertRaises(TransitionError) as ctx:
            transition(s, run, "PUBLISHED")
        self.assertEqual(ctx.exception.code, "INVALID_TRANSITION")

    def test_published_is_terminal(self):
        s = _make_session()
        t, ch, run = _setup(s)
        for state in ("RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING", "APPROVED", "PUBLISHING", "PUBLISHED"):
            run.state = state
            if state == "PUBLISHED":
                break
            next_state = VALID_TRANSITIONS[state][0]
            transition(s, run, next_state)
        with self.assertRaises(TransitionError):
            transition(s, run, "DRAFT")

    def test_version_increments(self):
        s = _make_session()
        t, ch, run = _setup(s)
        self.assertEqual(run.version, 1)
        transition(s, run, "RESEARCHING")
        self.assertEqual(run.version, 2)
        transition(s, run, "SCRIPTING")
        self.assertEqual(run.version, 3)

    def test_full_happy_path(self):
        s = _make_session()
        t, ch, run = _setup(s)
        path = ["RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING", "APPROVED", "PUBLISHING", "PUBLISHED"]
        for state in path:
            transition(s, run, state)
        self.assertEqual(run.state, "PUBLISHED")
        self.assertEqual(run.version, 8)

    def test_reject_restart(self):
        s = _make_session()
        t, ch, run = _setup(s)
        transition(s, run, "RESEARCHING")
        transition(s, run, "REJECTED", reason="bad topic")
        self.assertEqual(run.state, "REJECTED")
        transition(s, run, "DRAFT")
        self.assertEqual(run.state, "DRAFT")

    def test_pause_resume(self):
        s = _make_session()
        t, ch, run = _setup(s)
        transition(s, run, "RESEARCHING")
        transition(s, run, "PAUSED")
        self.assertEqual(run.state, "PAUSED")
        transition(s, run, "RESEARCHING")
        self.assertEqual(run.state, "RESEARCHING")


class TestApproval(unittest.TestCase):
    def test_approve_and_check(self):
        s = _make_session()
        t, ch, run = _setup(s)
        approve(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        self.assertTrue(require_approval(s, run, "script", "h" * 64))

    def test_expired_approval(self):
        s = _make_session()
        t, ch, run = _setup(s)
        approve(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        s.flush()
        self.assertFalse(require_approval(s, run, "script", "h" * 64))

    def test_wrong_hash_no_approval(self):
        s = _make_session()
        t, ch, run = _setup(s)
        approve(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        self.assertFalse(require_approval(s, run, "script", "x" * 64))

    def test_reject_does_not_grant(self):
        s = _make_session()
        t, ch, run = _setup(s)
        reject(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            reason="not ready",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        self.assertFalse(require_approval(s, run, "script", "h" * 64))

    def test_wrong_scope_no_approval(self):
        s = _make_session()
        t, ch, run = _setup(s)
        approve(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        self.assertFalse(require_approval(s, run, "release", "h" * 64))


class TestEventSourcing(unittest.TestCase):
    def test_events_recorded(self):
        s = _make_session()
        t, ch, run = _setup(s)
        transition(s, run, "RESEARCHING")
        transition(s, run, "SCRIPTING")
        s.flush()
        events = get_run_events(s, run.id, run.tenant_id)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0].payload["to"], "RESEARCHING")
        self.assertEqual(events[1].payload["to"], "SCRIPTING")

    def test_approval_events(self):
        s = _make_session()
        t, ch, run = _setup(s)
        approve(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        events = get_run_events(s, run.id, run.tenant_id)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "approval_granted")

    def test_reject_events(self):
        s = _make_session()
        t, ch, run = _setup(s)
        reject(
            s, run,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            reason="bad",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()
        events = get_run_events(s, run.id, run.tenant_id)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_type, "approval_rejected")


class TestTenantIsolation(unittest.TestCase):
    def test_different_tenants_isolated(self):
        s = _make_session()
        t1 = Tenant(id=new_id(), name="t1")
        t2 = Tenant(id=new_id(), name="t2")
        s.add_all([t1, t2])
        s.flush()

        ch1 = Channel(tenant_id=t1.id, id=new_id())
        ch2 = Channel(tenant_id=t2.id, id=new_id())
        s.add_all([ch1, ch2])
        s.flush()

        run1 = ProductionRun(tenant_id=t1.id, channel_id=ch1.id, local_date="2026-12-26")
        run2 = ProductionRun(tenant_id=t2.id, channel_id=ch2.id, local_date="2026-12-26")
        s.add_all([run1, run2])
        s.flush()

        transition(s, run1, "RESEARCHING")
        s.flush()

        events_t1 = get_run_events(s, run1.id, t1.id)
        events_t2 = get_run_events(s, run2.id, t2.id)
        self.assertEqual(len(events_t1), 1)
        self.assertEqual(len(events_t2), 0)

    def test_cross_tenant_approval_fails(self):
        s = _make_session()
        t1 = Tenant(id=new_id(), name="t1")
        t2 = Tenant(id=new_id(), name="t2")
        s.add_all([t1, t2])
        s.flush()

        ch1 = Channel(tenant_id=t1.id, id=new_id())
        s.add(ch1)
        s.flush()

        run1 = ProductionRun(tenant_id=t1.id, channel_id=ch1.id, local_date="2026-12-26")
        s.add(run1)
        s.flush()

        approve(
            s, run1,
            actor_id="owner-1", scope="script",
            bound_hash="h" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=24),
        )
        s.flush()

        self.assertTrue(require_approval(s, run1, "script", "h" * 64))
        # Querying with wrong tenant should find nothing (tenant_id filter)
        fake_events = get_run_events(s, run1.id, t2.id)
        self.assertEqual(len(fake_events), 0)


if __name__ == "__main__":
    unittest.main()
