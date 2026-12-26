"""Tests for job scheduler."""
import unittest

from media_studio.job_scheduler import (
    Job,
    JobScheduler,
    JobStatus,
    JobType,
)


class TestJob(unittest.TestCase):
    def test_defaults(self):
        j = Job(run_id="r1", provider_id="p1")
        self.assertEqual(j.status, JobStatus.QUEUED.value)
        self.assertTrue(j.id)
        self.assertFalse(j.requires_gpu)

    def test_gpu_job(self):
        j = Job(run_id="r1", provider_id="flux", requires_gpu=True, vram_mb=5500)
        self.assertTrue(j.requires_gpu)
        self.assertEqual(j.vram_mb, 5500)


class TestJobScheduler(unittest.TestCase):
    def setUp(self):
        self.sched = JobScheduler(max_vram_mb=6144)

    def _job(self, **kw):
        defaults = {"run_id": "r1", "provider_id": "p1"}
        defaults.update(kw)
        return Job(**defaults)

    def test_submit_and_next(self):
        j = self._job()
        self.sched.submit(j)
        got = self.sched.next()
        self.assertEqual(got.id, j.id)
        self.assertEqual(got.status, JobStatus.RUNNING.value)

    def test_submit_no_run_id_raises(self):
        with self.assertRaises(ValueError):
            self.sched.submit(Job(provider_id="p1"))

    def test_submit_no_provider_raises(self):
        with self.assertRaises(ValueError):
            self.sched.submit(Job(run_id="r1"))

    def test_vram_too_large_raises(self):
        j = self._job(requires_gpu=True, vram_mb=99999)
        with self.assertRaises(ValueError):
            self.sched.submit(j)

    def test_serialize_gpu_jobs(self):
        j1 = self._job(requires_gpu=True, vram_mb=5000)
        j2 = self._job(requires_gpu=True, vram_mb=5000, provider_id="p2")
        self.sched.submit(j1)
        self.sched.submit(j2)
        got1 = self.sched.next()
        self.assertIsNotNone(got1)
        got2 = self.sched.next()
        self.assertIsNone(got2)

    def test_complete_frees_slot(self):
        j1 = self._job(requires_gpu=True, vram_mb=5000)
        j2 = self._job(requires_gpu=True, vram_mb=5000, provider_id="p2")
        self.sched.submit(j1)
        self.sched.submit(j2)
        self.sched.next()
        self.sched.complete(j1.id, {"output": "done"})
        got2 = self.sched.next()
        self.assertIsNotNone(got2)

    def test_complete_stores_result(self):
        j = self._job()
        self.sched.submit(j)
        self.sched.next()
        self.sched.complete(j.id, {"frames": 30}, artifact_path="/out/vid.mp4")
        self.assertEqual(j.status, JobStatus.COMPLETED.value)
        self.assertEqual(j.result["frames"], 30)
        self.assertEqual(j.artifact_path, "/out/vid.mp4")

    def test_fail_records_error(self):
        j = self._job()
        self.sched.submit(j)
        self.sched.next()
        self.sched.fail(j.id, "OOM")
        self.assertEqual(j.status, JobStatus.FAILED.value)
        self.assertEqual(j.error, "OOM")

    def test_cancel_queued(self):
        j = self._job()
        self.sched.submit(j)
        self.sched.cancel(j.id)
        self.assertEqual(j.status, JobStatus.CANCELLED.value)

    def test_cancel_running(self):
        j = self._job(requires_gpu=True, vram_mb=4000)
        self.sched.submit(j)
        self.sched.next()
        self.sched.cancel(j.id)
        self.assertEqual(j.status, JobStatus.CANCELLED.value)
        self.assertEqual(self.sched.vram_available(), 6144)

    def test_cannot_cancel_completed(self):
        j = self._job()
        self.sched.submit(j)
        self.sched.next()
        self.sched.complete(j.id)
        with self.assertRaises(ValueError):
            self.sched.cancel(j.id)

    def test_vram_tracking(self):
        j = self._job(requires_gpu=True, vram_mb=4000)
        self.sched.submit(j)
        self.assertEqual(self.sched.vram_available(), 6144)
        self.sched.next()
        self.assertEqual(self.sched.vram_available(), 2144)
        self.sched.complete(j.id)
        self.assertEqual(self.sched.vram_available(), 6144)

    def test_queue_size(self):
        self.sched.submit(self._job())
        self.sched.submit(self._job(provider_id="p2"))
        self.assertEqual(self.sched.queue_size(), 2)
        self.sched.next()
        self.assertEqual(self.sched.queue_size(), 1)

    def test_jobs_for_run(self):
        self.sched.submit(self._job(run_id="r1"))
        self.sched.submit(self._job(run_id="r2", provider_id="p2"))
        self.assertEqual(len(self.sched.jobs_for_run("r1")), 1)
        self.assertEqual(len(self.sched.jobs_for_run("r2")), 1)

    def test_summary(self):
        self.sched.submit(self._job())
        self.sched.submit(self._job(provider_id="p2"))
        self.sched.next()
        s = self.sched.summary()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["queued"], 1)
        self.assertIsNotNone(s["running"])

    def test_get_missing(self):
        self.assertIsNone(self.sched.get("nope"))

    def test_complete_missing_raises(self):
        with self.assertRaises(ValueError):
            self.sched.complete("nope")

    def test_non_gpu_jobs_concurrent(self):
        j1 = self._job(requires_gpu=False)
        self.sched.submit(j1)
        got = self.sched.next()
        self.assertIsNotNone(got)
        self.sched.complete(j1.id)
        j2 = self._job(requires_gpu=False, provider_id="p2")
        self.sched.submit(j2)
        got2 = self.sched.next()
        self.assertIsNotNone(got2)

    def test_cancelled_skipped_in_queue(self):
        j1 = self._job()
        j2 = self._job(provider_id="p2")
        self.sched.submit(j1)
        self.sched.submit(j2)
        self.sched.cancel(j1.id)
        got = self.sched.next()
        self.assertEqual(got.id, j2.id)


if __name__ == "__main__":
    unittest.main()
