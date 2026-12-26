"""Tests for experiment framework."""
import unittest

from media_studio.experiments import (
    Experiment,
    ExperimentRegistry,
    ExperimentStatus,
)


class TestExperiment(unittest.TestCase):
    def test_defaults(self):
        e = Experiment()
        self.assertEqual(e.status, ExperimentStatus.PROPOSED.value)
        self.assertTrue(e.id)

    def test_validate_missing_title(self):
        e = Experiment(hypothesis="h", methodology="m")
        errors = e.validate()
        self.assertIn("No experiment title", errors)

    def test_validate_missing_hypothesis(self):
        e = Experiment(title="t", methodology="m")
        errors = e.validate()
        self.assertIn("No hypothesis defined", errors)

    def test_validate_missing_methodology(self):
        e = Experiment(title="t", hypothesis="h")
        errors = e.validate()
        self.assertIn("No methodology defined", errors)

    def test_validate_ok(self):
        e = Experiment(title="t", hypothesis="h", methodology="m")
        self.assertEqual(e.validate(), [])

    def test_complete(self):
        e = Experiment(title="t", hypothesis="h", methodology="m")
        e.complete("results look good", ["small sample"])
        self.assertEqual(e.status, ExperimentStatus.COMPLETED.value)
        self.assertEqual(e.observed_results, "results look good")
        self.assertEqual(e.limitations, ["small sample"])
        self.assertTrue(e.evidence_hash)
        self.assertTrue(e.completed_at)

    def test_complete_empty_results_raises(self):
        e = Experiment(title="t", hypothesis="h", methodology="m")
        with self.assertRaises(ValueError):
            e.complete("")

    def test_fail(self):
        e = Experiment(title="t", hypothesis="h", methodology="m")
        e.fail("GPU OOM")
        self.assertEqual(e.status, ExperimentStatus.FAILED.value)
        self.assertIn("GPU OOM", e.observed_results)

    def test_retract(self):
        e = Experiment(title="t", hypothesis="h", methodology="m")
        e.retract("bad methodology")
        self.assertEqual(e.status, ExperimentStatus.RETRACTED.value)
        self.assertIn("bad methodology", e.observed_results)

    def test_evidence_hash_deterministic(self):
        e1 = Experiment(id="x", title="t", hypothesis="h", methodology="m")
        e2 = Experiment(id="x", title="t", hypothesis="h", methodology="m")
        e1.complete("same result")
        e2.complete("same result")
        self.assertEqual(e1.evidence_hash, e2.evidence_hash)


class TestExperimentRegistry(unittest.TestCase):
    def _make(self, **kw):
        defaults = {"title": "t", "hypothesis": "h", "methodology": "m"}
        defaults.update(kw)
        return Experiment(**defaults)

    def test_register_and_get(self):
        reg = ExperimentRegistry()
        e = self._make()
        reg.register(e)
        self.assertIs(reg.get(e.id), e)

    def test_register_invalid_raises(self):
        reg = ExperimentRegistry()
        with self.assertRaises(ValueError):
            reg.register(Experiment())

    def test_list_by_status(self):
        reg = ExperimentRegistry()
        e1 = self._make()
        e2 = self._make()
        reg.register(e1)
        reg.register(e2)
        e1.complete("done")
        proposed = reg.list_by_status(ExperimentStatus.PROPOSED.value)
        completed = reg.list_by_status(ExperimentStatus.COMPLETED.value)
        self.assertEqual(len(proposed), 1)
        self.assertEqual(len(completed), 1)

    def test_list_by_run(self):
        reg = ExperimentRegistry()
        e1 = self._make(run_id="run-1")
        e2 = self._make(run_id="run-2")
        reg.register(e1)
        reg.register(e2)
        self.assertEqual(len(reg.list_by_run("run-1")), 1)

    def test_has_unresolved(self):
        reg = ExperimentRegistry()
        e = self._make(run_id="run-1")
        reg.register(e)
        self.assertTrue(reg.has_unresolved("run-1"))
        e.complete("done")
        self.assertFalse(reg.has_unresolved("run-1"))

    def test_summary(self):
        reg = ExperimentRegistry()
        e1 = self._make()
        e2 = self._make()
        reg.register(e1)
        reg.register(e2)
        e1.complete("done")
        s = reg.summary()
        self.assertEqual(s["total"], 2)
        self.assertEqual(s["by_status"][ExperimentStatus.COMPLETED.value], 1)
        self.assertEqual(s["by_status"][ExperimentStatus.PROPOSED.value], 1)

    def test_get_missing(self):
        reg = ExperimentRegistry()
        self.assertIsNone(reg.get("nope"))


if __name__ == "__main__":
    unittest.main()
