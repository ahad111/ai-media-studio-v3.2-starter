"""Job scheduler — serialize GPU work, track VRAM, manage job queues.

Ensures only one GPU job runs at a time on constrained hardware.
No actual dispatch — routes through fixture/mock layers.
"""
from __future__ import annotations

import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class JobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class JobType(str, Enum):
    TTS = "TTS"
    IMAGE = "IMAGE"
    VIDEO = "VIDEO"
    RENDER = "RENDER"


@dataclass
class Job:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    run_id: str = ""
    job_type: str = JobType.TTS.value
    provider_id: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    status: str = JobStatus.QUEUED.value
    requires_gpu: bool = False
    vram_mb: int = 0
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    started_at: str = ""
    completed_at: str = ""
    result: dict[str, Any] = field(default_factory=dict)
    error: str = ""
    artifact_path: str = ""


class JobScheduler:
    def __init__(self, max_vram_mb: int = 6144):
        self.max_vram_mb = max_vram_mb
        self._jobs: dict[str, Job] = {}
        self._queue: deque[str] = deque()
        self._running: str | None = None
        self._vram_used: int = 0

    def submit(self, job: Job) -> Job:
        if not job.run_id:
            raise ValueError("Job must have a run_id")
        if not job.provider_id:
            raise ValueError("Job must have a provider_id")
        if job.requires_gpu and job.vram_mb > self.max_vram_mb:
            raise ValueError(
                f"Job needs {job.vram_mb}MB VRAM but max is {self.max_vram_mb}MB"
            )
        self._jobs[job.id] = job
        self._queue.append(job.id)
        return job

    def next(self) -> Job | None:
        while self._queue:
            if self._running is not None:
                return None
            job_id = self._queue[0]
            job = self._jobs.get(job_id)
            if not job or job.status == JobStatus.CANCELLED.value:
                self._queue.popleft()
                continue
            if job.requires_gpu and (self._vram_used + job.vram_mb) > self.max_vram_mb:
                return None
            self._queue.popleft()
            job.status = JobStatus.RUNNING.value
            job.started_at = datetime.now(timezone.utc).isoformat()
            self._running = job.id
            if job.requires_gpu:
                self._vram_used += job.vram_mb
            return job
        return None

    def complete(self, job_id: str, result: dict[str, Any] | None = None, artifact_path: str = "") -> Job:
        job = self._jobs.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
        if job.status != JobStatus.RUNNING.value:
            raise ValueError(f"Job {job_id} not running (status={job.status})")
        job.status = JobStatus.COMPLETED.value
        job.completed_at = datetime.now(timezone.utc).isoformat()
        job.result = result or {}
        job.artifact_path = artifact_path
        self._release(job)
        return job

    def fail(self, job_id: str, error: str) -> Job:
        job = self._jobs.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
        if job.status != JobStatus.RUNNING.value:
            raise ValueError(f"Job {job_id} not running")
        job.status = JobStatus.FAILED.value
        job.completed_at = datetime.now(timezone.utc).isoformat()
        job.error = error
        self._release(job)
        return job

    def cancel(self, job_id: str) -> Job:
        job = self._jobs.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
        if job.status not in (JobStatus.QUEUED.value, JobStatus.RUNNING.value):
            raise ValueError(f"Cannot cancel job in status {job.status}")
        was_running = job.status == JobStatus.RUNNING.value
        job.status = JobStatus.CANCELLED.value
        job.completed_at = datetime.now(timezone.utc).isoformat()
        if was_running:
            self._release(job)
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def queue_size(self) -> int:
        return len(self._queue)

    def vram_available(self) -> int:
        return self.max_vram_mb - self._vram_used

    def jobs_for_run(self, run_id: str) -> list[Job]:
        return [j for j in self._jobs.values() if j.run_id == run_id]

    def summary(self) -> dict[str, Any]:
        by_status: dict[str, int] = {}
        for j in self._jobs.values():
            by_status[j.status] = by_status.get(j.status, 0) + 1
        return {
            "total": len(self._jobs),
            "queued": len(self._queue),
            "running": self._running,
            "vram_used_mb": self._vram_used,
            "vram_max_mb": self.max_vram_mb,
            "by_status": by_status,
        }

    def _release(self, job: Job) -> None:
        if self._running == job.id:
            self._running = None
        if job.requires_gpu:
            self._vram_used = max(0, self._vram_used - job.vram_mb)
