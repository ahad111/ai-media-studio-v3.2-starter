"""Tests for task queue."""
import unittest

from media_studio.task_queue import (
    Task,
    TaskPriority,
    TaskQueue,
    TaskStatus,
)


class TestTaskQueue(unittest.TestCase):
    def setUp(self):
        self.q = TaskQueue()
        self.q.register_handler("echo", lambda text="": text)
        self.q.register_handler("fail", self._fail_handler)
        self._fail_count = 0

    def _fail_handler(self):
        self._fail_count += 1
        if self._fail_count <= 2:
            raise ValueError("transient")
        return "recovered"

    def test_submit_and_process(self):
        task = self.q.submit("echo", {"text": "hello"})
        self.assertEqual(task.status, "PENDING")
        result = self.q.process_next()
        self.assertEqual(result.status, "COMPLETED")
        self.assertEqual(result.result, "hello")

    def test_no_handler(self):
        self.q.submit("unknown")
        result = self.q.process_next()
        self.assertEqual(result.status, "FAILED")
        self.assertIn("No handler", result.error)

    def test_priority_ordering(self):
        self.q.submit("echo", {"text": "low"}, priority=TaskPriority.LOW.value)
        self.q.submit("echo", {"text": "high"}, priority=TaskPriority.HIGH.value)
        result = self.q.process_next()
        self.assertEqual(result.result, "high")

    def test_cancel(self):
        task = self.q.submit("echo")
        self.assertTrue(self.q.cancel(task.id))
        self.assertEqual(task.status, "CANCELLED")
        self.assertEqual(self.q.pending_count(), 0)

    def test_cancel_running_fails(self):
        task = self.q.submit("echo")
        task.status = TaskStatus.RUNNING.value
        self.assertFalse(self.q.cancel(task.id))

    def test_retry_on_failure(self):
        task = self.q.submit("fail")
        task.max_retries = 3
        r1 = self.q.process_next()
        self.assertEqual(r1.status, "RETRYING")
        self.assertEqual(r1.retries, 1)

    def test_retry_then_recover(self):
        task = self.q.submit("fail")
        task.max_retries = 3
        self.q.process_next()
        self.q.process_next()
        r3 = self.q.process_next()
        self.assertEqual(r3.status, "COMPLETED")
        self.assertEqual(r3.result, "recovered")

    def test_for_run(self):
        self.q.submit("echo", run_id="r1")
        self.q.submit("echo", run_id="r2")
        self.q.submit("echo", run_id="r1")
        self.assertEqual(len(self.q.for_run("r1")), 2)

    def test_summary(self):
        self.q.submit("echo")
        self.q.submit("echo")
        self.q.process_next()
        s = self.q.summary()
        self.assertEqual(s.get("COMPLETED", 0), 1)
        self.assertEqual(s.get("PENDING", 0), 1)

    def test_duration(self):
        self.q.submit("echo", {"text": "x"})
        result = self.q.process_next()
        self.assertGreaterEqual(result.duration_s, 0)

    def test_stallion_production_tasks(self):
        self.q.register_handler("tts", lambda text="", voice="": f"audio:{text[:10]}")
        self.q.register_handler("image", lambda prompt="": f"img:{prompt[:10]}")

        self.q.submit("tts", {"text": "Dawn breaks over the prairie.", "voice": "en-US-GuyNeural"},
                      priority=TaskPriority.HIGH.value, run_id="stallion-1")
        self.q.submit("image", {"prompt": "Open prairie at dawn, cinematic"},
                      priority=TaskPriority.NORMAL.value, run_id="stallion-1")
        self.q.submit("tts", {"text": "Nox lifts his head.", "voice": "en-US-GuyNeural"},
                      priority=TaskPriority.HIGH.value, run_id="stallion-1")

        results = []
        while self.q.pending_count() > 0:
            results.append(self.q.process_next())

        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.status == "COMPLETED" for r in results))
        stallion_tasks = self.q.for_run("stallion-1")
        self.assertEqual(len(stallion_tasks), 3)


if __name__ == "__main__":
    unittest.main()
