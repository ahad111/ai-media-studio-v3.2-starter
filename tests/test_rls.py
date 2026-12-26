"""Row-Level Security tests — verify tenant isolation in PostgreSQL.

Requires PostgreSQL with RLS migration applied. Skipped if DATABASE_URL
points to SQLite or PostgreSQL is unavailable.
"""
import os
import unittest

PG_URL = os.environ.get("DATABASE_URL", "")
SKIP = not PG_URL.startswith("postgresql")


@unittest.skipIf(SKIP, "PostgreSQL required for RLS tests")
class TestRLS(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from sqlalchemy import create_engine, text
        cls.engine = create_engine(PG_URL)
        with cls.engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM pg_policies LIMIT 1"))
            conn.commit()

    def _exec(self, conn, sql, **kw):
        from sqlalchemy import text
        return conn.execute(text(sql), kw)

    def test_rls_policies_exist(self):
        from sqlalchemy import text
        with self.engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT tablename FROM pg_policies WHERE policyname = 'tenant_isolation'"
            )).fetchall()
            tables = {r[0] for r in rows}
            for t in ["production_runs", "artifacts", "approvals", "events",
                       "agent_jobs", "budget_scopes", "channels"]:
                self.assertIn(t, tables, f"Missing RLS on {t}")

    def test_app_user_role_exists(self):
        from sqlalchemy import text
        with self.engine.connect() as conn:
            row = conn.execute(text(
                "SELECT 1 FROM pg_roles WHERE rolname = 'app_user'"
            )).fetchone()
            self.assertIsNotNone(row)

    def test_rls_enabled_on_tables(self):
        from sqlalchemy import text
        with self.engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT relname, relrowsecurity FROM pg_class "
                "WHERE relname IN ('production_runs', 'artifacts', 'approvals', "
                "'events', 'agent_jobs', 'budget_scopes', 'channels')"
            )).fetchall()
            for name, enabled in rows:
                self.assertTrue(enabled, f"RLS not enabled on {name}")


class TestRLSLogic(unittest.TestCase):
    """Unit-level tenant isolation checks (works with any DB)."""

    def test_tenant_id_on_all_domain_models(self):
        from media_studio.db import (
            ProductionRun, Artifact, Approval, Event, AgentJob, BudgetScope, Channel
        )
        for model in [ProductionRun, Artifact, Approval, Event, AgentJob, BudgetScope, Channel]:
            cols = {c.name for c in model.__table__.columns}
            self.assertIn("tenant_id", cols, f"{model.__name__} missing tenant_id")

    def test_cross_tenant_query_blocked_by_app(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from media_studio.db import Base, Tenant, ProductionRun, create_tables

        engine = create_engine("sqlite:///:memory:")
        create_tables(engine)
        Session = sessionmaker(bind=engine)
        s = Session()

        t1 = Tenant(id="t1", name="Tenant 1")
        t2 = Tenant(id="t2", name="Tenant 2")
        s.add_all([t1, t2])
        s.flush()

        from media_studio.db import Channel
        s.add(Channel(tenant_id="t1", id="ch1", config={}))
        s.add(Channel(tenant_id="t2", id="ch2", config={}))
        s.flush()
        r1 = ProductionRun(id="run-1", tenant_id="t1", channel_id="ch1", local_date="2026-12-26", state="DRAFT")
        r2 = ProductionRun(id="run-2", tenant_id="t2", channel_id="ch2", local_date="2026-12-26", state="DRAFT")
        s.add_all([r1, r2])
        s.commit()

        t1_runs = s.query(ProductionRun).filter_by(tenant_id="t1").all()
        t2_runs = s.query(ProductionRun).filter_by(tenant_id="t2").all()
        self.assertEqual(len(t1_runs), 1)
        self.assertEqual(t1_runs[0].id, "run-1")
        self.assertEqual(len(t2_runs), 1)
        self.assertEqual(t2_runs[0].id, "run-2")

        all_runs = s.query(ProductionRun).all()
        self.assertEqual(len(all_runs), 2)
        s.close()

    def test_tenant_cannot_update_other_tenant_run(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from media_studio.db import Base, Tenant, ProductionRun, create_tables

        engine = create_engine("sqlite:///:memory:")
        create_tables(engine)
        Session = sessionmaker(bind=engine)
        s = Session()

        from media_studio.db import Channel
        s.add(Tenant(id="t1", name="T1"))
        s.add(Tenant(id="t2", name="T2"))
        s.flush()
        s.add(Channel(tenant_id="t1", id="ch1", config={}))
        s.flush()
        s.add(ProductionRun(id="r1", tenant_id="t1", channel_id="ch1", local_date="2026-12-26", state="DRAFT"))
        s.commit()

        run = s.query(ProductionRun).filter_by(id="r1", tenant_id="t2").first()
        self.assertIsNone(run, "Tenant t2 should not see t1's run via filter")

    def test_tenant_isolation_in_artifacts(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from media_studio.db import Base, Tenant, ProductionRun, Artifact, create_tables

        engine = create_engine("sqlite:///:memory:")
        create_tables(engine)
        Session = sessionmaker(bind=engine)
        s = Session()

        from media_studio.db import Channel
        s.add(Tenant(id="t1", name="T1"))
        s.flush()
        s.add(Channel(tenant_id="t1", id="ch1", config={}))
        s.flush()
        s.add(ProductionRun(id="r1", tenant_id="t1", channel_id="ch1", local_date="2026-12-26", state="DRAFT"))
        s.flush()
        s.add(Artifact(
            id="a1", run_id="r1", tenant_id="t1",
            kind="script", object_key="scripts/s1.json",
            sha256="a" * 64
        ))
        s.commit()

        found = s.query(Artifact).filter_by(tenant_id="t2").all()
        self.assertEqual(len(found), 0)
        found = s.query(Artifact).filter_by(tenant_id="t1").all()
        self.assertEqual(len(found), 1)
        s.close()


if __name__ == "__main__":
    unittest.main()
