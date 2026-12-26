"""Task queue — async job processing.

In-process queue for local dev, Celery-compatible interface for production.
Handles media generation, TTS, export jobs with priority and retry.
"""
from __future__ import annotations

import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class TaskPriority(int, Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"
    CANCELLED = "CANCELLED"


@dataclass
class Task:
    id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    priority: int = TaskPriority.NORMAL.value
    status: str = TaskStatus.PENDING.value
    result: Any = None
    error: str = ""
    retries: int = 0
    max_retries: int = 3
    run_id: str = ""
    created_at: float = field(default_factory=time.time)
    started_at: float = 0
    completed_at: float = 0

    @property
    def duration_s(self) -> float:
        if self.completed_at and self.started_at:
            return self.completed_at - self.started_at
        return 0


class TaskQueue:
    def __init__(self):
        self._tasks: dict[str, Task] = {}
        self._pending: deque[str] = deque()
        self._handlers: dict[str, Callable] = {}

    def register_handler(self, name: str, handler: Callable) -> None:
        self._handlers[name] = handler

    def submit(self, name: str, args: dict[str, Any] | None = None,
               priority: int = TaskPriority.NORMAL.value,
               run_id: str = "") -> Task:
        task = Task(
            id=f"task-{uuid.uuid4().hex[:8]}",
            name=name,
            args=args or {},
            priority=priority,
            run_id=run_id,
        )
        self._tasks[task.id] = task
        self._pending.append(task.id)
        return task

    def process_next(self) -> Task | None:
        if not self._pending:
            return None

        sorted_ids = sorted(
            self._pending,
            key=lambda tid: self._tasks[tid].priority,
            reverse=True,
        )
        task_id = sorted_ids[0]
        self._pending.remove(task_id)

        task = self._tasks[task_id]
        task.status = TaskStatus.RUNNING.value
        task.started_at = time.time()

        handler = self._handlers.get(task.name)
        if not handler:
            task.status = TaskStatus.FAILED.value
            task.error = f"No handler for: {task.name}"
            task.completed_at = time.time()
            return task

        try:
            task.result = handler(**task.args)
            task.status = TaskStatus.COMPLETED.value
        except Exception as e:
            if task.retries < task.max_retries:
                task.retries += 1
                task.status = TaskStatus.RETRYING.value
                self._pending.append(task.id)
            else:
                task.status = TaskStatus.FAILED.value
                task.error = str(e)
        task.completed_at = time.time()
        return task

    def cancel(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        if not task or task.status != TaskStatus.PENDING.value:
            return False
        task.status = TaskStatus.CANCELLED.value
        if task_id in self._pending:
            self._pending.remove(task_id)
        return True

    def get(self, task_id: str) -> Task | None:
        return self._tasks.get(task_id)

    def pending_count(self) -> int:
        return len(self._pending)

    def for_run(self, run_id: str) -> list[Task]:
        return [t for t in self._tasks.values() if t.run_id == run_id]

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for t in self._tasks.values():
            counts[t.status] = counts.get(t.status, 0) + 1
        return counts
