"""Performance tests — M09.3.

Verifies concurrent access, throughput, and resource limits.
"""
import time
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from media_studio.db import Base, ProductionRun
from media_studio.state_machine import transition
from media_studio.budget import FixtureLedger, BudgetError
from media_studio.job_scheduler import Job, JobScheduler, JobType
from media_studio.selective_regen import RegenerationTracker, SceneAsset
from media_studio.continuity_engine import ClipState, run_continuity_check
from media_studio.export_pipeline import ExportManifest, build_timeline


def _make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


class TestJobSchedulerPerformance(unittest.TestCase):
    def test_many_jobs(self):
        sched = JobScheduler(max_vram_mb=6144)
        for i in range(100):
            sched.submit(Job(
                run_id="perf-run", provider_id=f"provider-{i}",
                job_type=JobType.IMAGE, requires_gpu=False,
            ))
        self.assertEqual(sched.queue_size(), 100)
        s = sched.summary()
        self.assertEqual(s["queued"], 100)

    def test_gpu_serialization(self):
        sched = JobScheduler(max_vram_mb=6144)
        j1 = Job(run_id="r1", provider_id="p1", job_type=JobType.IMAGE, requires_gpu=True, vram_mb=3000)
        j2 = Job(run_id="r1", provider_id="p2", job_type=JobType.IMAGE, requires_gpu=True, vram_mb=3000)
        sched.submit(j1)
        sched.submit(j2)
        got = sched.next()
        self.assertIsNotNone(got)
        got2 = sched.next()
        self.assertIsNone(got2)
        sched.complete(got.id)
        got3 = sched.next()
        self.assertIsNotNone(got3)


class TestBudgetConcurrency(unittest.TestCase):
    def test_concurrent_reserves(self):
        tmpdir = Path(tempfile.mkdtemp())
        ledger = FixtureLedger(tmpdir / "budget.db")
        ledger.configure("ch-1", 100000, 500000, 50000)

        results = []
        def reserve(i):
            try:
                ledger.reserve("ch-1", f"job-{i}", "run-1", "2026-12-26", f"h{i}", 0)
                return "ok"
            except BudgetError as e:
                return str(e)

        with ThreadPoolExecutor(max_workers=4) as ex:
            futures = [ex.submit(reserve, i) for i in range(10)]
            results = [f.result() for f in futures]

        ok_count = sum(1 for r in results if r == "ok")
        self.assertEqual(ok_count, 10)


class TestRegenTrackerScale(unittest.TestCase):
    def test_many_scenes(self):
        tracker = RegenerationTracker()
        for i in range(50):
            deps = [f"scene-{i-1}"] if i > 0 else []
            tracker.register_scene(f"scene-{i}", depends_on=deps)
            tracker.add_asset(f"scene-{i}", SceneAsset(
                f"scene-{i}", "image", f"/out/{i}.png", "h" * 64, approved=True,
            ))
        invalidated = tracker.invalidate("scene-0", "changed")
        self.assertEqual(len(invalidated), 50)
        plan = tracker.regeneration_plan()
        self.assertEqual(len(plan), 50)


class TestContinuityScale(unittest.TestCase):
    def test_many_clips(self):
        clips = [
            ClipState(f"clip-{i}", i, location="prairie", time_of_day="morning")
            for i in range(30)
        ]
        report = run_continuity_check("scale-run", clips)
        self.assertEqual(len(report.checks), 29 * 4)
        self.assertEqual(report.overall, "PASS")


class TestTimelineScale(unittest.TestCase):
    def test_many_clips(self):
        clips = [{"id": f"c-{i}", "duration_s": 5} for i in range(100)]
        entries = build_timeline(clips)
        self.assertEqual(len(entries), 100)
        self.assertEqual(entries[-1].end_s, 500.0)


class TestStateMachineReplay(unittest.TestCase):
    def test_many_transitions(self):
        session = _make_session()
        run = ProductionRun(tenant_id="perf-t", channel_id="ch-perf", local_date="2026-12-26")
        session.add(run)
        session.flush()
        states = ["RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING"]
        for state in states:
            transition(session, run, state, actor_id="user")
            session.flush()
        self.assertEqual(run.state, "REVIEWING")
        self.assertEqual(run.version, 5)


if __name__ == "__main__":
    unittest.main()
