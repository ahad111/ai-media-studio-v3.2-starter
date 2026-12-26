"""Tests for production orchestrator."""
import unittest

from media_studio.orchestrator import (
    PipelineRun,
    PipelineStage,
    ProductionOrchestrator,
    StageStatus,
)


class TestOrchestrator(unittest.TestCase):
    def setUp(self):
        self.orch = ProductionOrchestrator()

    def test_create_run(self):
        run = self.orch.create_run("r1", "THE LAST STALLION", "ch-1")
        self.assertEqual(run.topic, "THE LAST STALLION")
        self.assertEqual(len(run.stages), 8)
        self.assertEqual(run.overall_status, StageStatus.RUNNING.value)

    def test_duplicate_run_raises(self):
        self.orch.create_run("r1", "Topic")
        with self.assertRaises(ValueError):
            self.orch.create_run("r1", "Topic 2")

    def test_start_stage(self):
        self.orch.create_run("r1", "Topic")
        result = self.orch.start_stage("r1", PipelineStage.TOPIC.value)
        self.assertEqual(result.status, StageStatus.RUNNING.value)
        self.assertTrue(result.started_at)

    def test_complete_stage(self):
        self.orch.create_run("r1", "Topic")
        self.orch.start_stage("r1", PipelineStage.TOPIC.value)
        result = self.orch.complete_stage("r1", PipelineStage.TOPIC.value,
                                          artifacts=["topic.json"])
        self.assertEqual(result.status, StageStatus.COMPLETED.value)
        self.assertEqual(result.artifacts, ["topic.json"])

    def test_fail_stage(self):
        self.orch.create_run("r1", "Topic")
        self.orch.start_stage("r1", PipelineStage.RESEARCH.value)
        result = self.orch.fail_stage("r1", PipelineStage.RESEARCH.value,
                                      ["Source unavailable"])
        self.assertEqual(result.status, StageStatus.FAILED.value)
        run = self.orch.get_run("r1")
        self.assertEqual(run.overall_status, StageStatus.FAILED.value)

    def test_block_stage(self):
        self.orch.create_run("r1", "Topic")
        result = self.orch.block_stage("r1", PipelineStage.MEDIA.value,
                                       ["FLUX.1 OOM"])
        self.assertEqual(result.status, StageStatus.BLOCKED.value)

    def test_complete_stage_already_done_raises(self):
        self.orch.create_run("r1", "Topic")
        self.orch.complete_stage("r1", PipelineStage.TOPIC.value)
        with self.assertRaises(ValueError):
            self.orch.start_stage("r1", PipelineStage.TOPIC.value)

    def test_progress(self):
        self.orch.create_run("r1", "Topic")
        self.orch.complete_stage("r1", PipelineStage.TOPIC.value)
        self.orch.complete_stage("r1", PipelineStage.RESEARCH.value)
        prog = self.orch.progress("r1")
        self.assertEqual(prog["completed_stages"], 2)
        self.assertEqual(prog["total_stages"], 8)
        self.assertEqual(prog["pct"], 25)

    def test_complete_run(self):
        self.orch.create_run("r1", "Topic")
        for stage in PipelineStage:
            self.orch.complete_stage("r1", stage.value)
        run = self.orch.complete_run("r1")
        self.assertEqual(run.overall_status, StageStatus.COMPLETED.value)

    def test_complete_run_incomplete_raises(self):
        self.orch.create_run("r1", "Topic")
        self.orch.complete_stage("r1", PipelineStage.TOPIC.value)
        with self.assertRaises(ValueError):
            self.orch.complete_run("r1")

    def test_list_runs(self):
        self.orch.create_run("r1", "Topic A")
        self.orch.create_run("r2", "Topic B")
        runs = self.orch.list_runs()
        self.assertEqual(len(runs), 2)

    def test_get_missing_raises(self):
        with self.assertRaises(KeyError):
            self.orch.get_run("nope")

    def test_stallion_pipeline(self):
        self.orch.create_run("stallion", "THE LAST STALLION", "ch-pilot")
        self.orch.start_stage("stallion", PipelineStage.TOPIC.value)
        self.orch.complete_stage("stallion", PipelineStage.TOPIC.value,
                                 metadata={"title": "THE LAST STALLION"})
        self.orch.start_stage("stallion", PipelineStage.RESEARCH.value)
        self.orch.complete_stage("stallion", PipelineStage.RESEARCH.value,
                                 artifacts=["research.json"])
        self.orch.start_stage("stallion", PipelineStage.SCRIPT.value)
        self.orch.complete_stage("stallion", PipelineStage.SCRIPT.value,
                                 artifacts=["script.json"])
        self.orch.block_stage("stallion", PipelineStage.MEDIA.value,
                              ["FLUX.1 OOM — 32GB RAM needed"])
        prog = self.orch.progress("stallion")
        self.assertEqual(prog["completed_stages"], 3)
        self.assertEqual(prog["stages"]["MEDIA"], StageStatus.BLOCKED.value)


if __name__ == "__main__":
    unittest.main()
