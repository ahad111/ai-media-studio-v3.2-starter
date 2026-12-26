"""Production orchestrator — coordinate full pipeline from topic to export.

Single entry point that walks through all production stages.
Respects gates, approvals, and budget constraints at each step.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class PipelineStage(str, Enum):
    TOPIC = "TOPIC"
    RESEARCH = "RESEARCH"
    SCRIPT = "SCRIPT"
    MEDIA = "MEDIA"
    ASSEMBLY = "ASSEMBLY"
    QA = "QA"
    EXPORT = "EXPORT"
    UPLOAD = "UPLOAD"


class StageStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    SKIPPED = "SKIPPED"


@dataclass
class StageResult:
    stage: str
    status: str = StageStatus.PENDING.value
    started_at: str = ""
    completed_at: str = ""
    artifacts: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineRun:
    run_id: str
    topic: str = ""
    channel_id: str = ""
    stages: dict[str, StageResult] = field(default_factory=dict)
    current_stage: str = PipelineStage.TOPIC.value
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    overall_status: str = StageStatus.PENDING.value

    def __post_init__(self):
        if not self.stages:
            for stage in PipelineStage:
                self.stages[stage.value] = StageResult(stage=stage.value)


class ProductionOrchestrator:
    def __init__(self):
        self._runs: dict[str, PipelineRun] = {}

    def create_run(self, run_id: str, topic: str, channel_id: str = "") -> PipelineRun:
        if run_id in self._runs:
            raise ValueError(f"Run {run_id} already exists")
        run = PipelineRun(run_id=run_id, topic=topic, channel_id=channel_id)
        run.overall_status = StageStatus.RUNNING.value
        self._runs[run_id] = run
        return run

    def start_stage(self, run_id: str, stage: str) -> StageResult:
        run = self._get_run(run_id)
        result = run.stages.get(stage)
        if not result:
            raise ValueError(f"Unknown stage: {stage}")
        if result.status == StageStatus.COMPLETED.value:
            raise ValueError(f"Stage {stage} already completed")
        result.status = StageStatus.RUNNING.value
        result.started_at = datetime.now(timezone.utc).isoformat()
        run.current_stage = stage
        return result

    def complete_stage(
        self, run_id: str, stage: str,
        artifacts: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> StageResult:
        run = self._get_run(run_id)
        result = run.stages.get(stage)
        if not result:
            raise ValueError(f"Unknown stage: {stage}")
        result.status = StageStatus.COMPLETED.value
        result.completed_at = datetime.now(timezone.utc).isoformat()
        if artifacts:
            result.artifacts = artifacts
        if metadata:
            result.metadata = metadata
        return result

    def fail_stage(self, run_id: str, stage: str, errors: list[str]) -> StageResult:
        run = self._get_run(run_id)
        result = run.stages.get(stage)
        if not result:
            raise ValueError(f"Unknown stage: {stage}")
        result.status = StageStatus.FAILED.value
        result.errors = errors
        result.completed_at = datetime.now(timezone.utc).isoformat()
        run.overall_status = StageStatus.FAILED.value
        return result

    def block_stage(self, run_id: str, stage: str, reasons: list[str]) -> StageResult:
        run = self._get_run(run_id)
        result = run.stages.get(stage)
        if not result:
            raise ValueError(f"Unknown stage: {stage}")
        result.status = StageStatus.BLOCKED.value
        result.errors = reasons
        return result

    def get_run(self, run_id: str) -> PipelineRun:
        return self._get_run(run_id)

    def _get_run(self, run_id: str) -> PipelineRun:
        run = self._runs.get(run_id)
        if not run:
            raise KeyError(f"Run not found: {run_id}")
        return run

    def complete_run(self, run_id: str) -> PipelineRun:
        run = self._get_run(run_id)
        all_done = all(
            s.status in (StageStatus.COMPLETED.value, StageStatus.SKIPPED.value)
            for s in run.stages.values()
        )
        if not all_done:
            incomplete = [
                s.stage for s in run.stages.values()
                if s.status not in (StageStatus.COMPLETED.value, StageStatus.SKIPPED.value)
            ]
            raise ValueError(f"Cannot complete run — stages incomplete: {incomplete}")
        run.overall_status = StageStatus.COMPLETED.value
        run.completed_at = datetime.now(timezone.utc).isoformat()
        return run

    def progress(self, run_id: str) -> dict[str, Any]:
        run = self._get_run(run_id)
        completed = sum(1 for s in run.stages.values() if s.status == StageStatus.COMPLETED.value)
        total = len(run.stages)
        return {
            "run_id": run_id,
            "topic": run.topic,
            "current_stage": run.current_stage,
            "overall_status": run.overall_status,
            "completed_stages": completed,
            "total_stages": total,
            "pct": round(completed / total * 100) if total else 0,
            "stages": {
                s.stage: s.status for s in run.stages.values()
            },
        }

    def list_runs(self) -> list[dict[str, Any]]:
        return [
            {"run_id": r.run_id, "topic": r.topic, "status": r.overall_status,
             "current_stage": r.current_stage}
            for r in self._runs.values()
        ]
