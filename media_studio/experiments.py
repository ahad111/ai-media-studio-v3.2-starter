"""Experiment framework — hypothesis, methodology, observed results.

Tracks experiments with actual observed outcomes.
No fabricated experiment evidence or fake results.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class ExperimentStatus(str, Enum):
    PROPOSED = "PROPOSED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRACTED = "RETRACTED"


@dataclass
class Experiment:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    title: str = ""
    hypothesis: str = ""
    methodology: str = ""
    variables: dict[str, str] = field(default_factory=dict)
    status: str = ExperimentStatus.PROPOSED.value
    observed_results: str = ""
    limitations: list[str] = field(default_factory=list)
    evidence_hash: str = ""
    run_id: str = ""
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    completed_at: str = ""

    def validate(self) -> list[str]:
        errors = []
        if not self.title:
            errors.append("No experiment title")
        if not self.hypothesis:
            errors.append("No hypothesis defined")
        if not self.methodology:
            errors.append("No methodology defined")
        return errors

    def complete(self, results: str, limitations: list[str] | None = None) -> None:
        if not results:
            raise ValueError("Cannot complete experiment without observed results")
        self.observed_results = results
        self.limitations = limitations or []
        self.status = ExperimentStatus.COMPLETED.value
        self.completed_at = datetime.now(timezone.utc).isoformat()
        payload = f"{self.id}:{self.title}:{results}"
        self.evidence_hash = hashlib.sha256(payload.encode()).hexdigest()

    def fail(self, reason: str) -> None:
        self.observed_results = f"FAILED: {reason}"
        self.status = ExperimentStatus.FAILED.value
        self.completed_at = datetime.now(timezone.utc).isoformat()

    def retract(self, reason: str) -> None:
        self.observed_results = f"RETRACTED: {reason}"
        self.status = ExperimentStatus.RETRACTED.value


class ExperimentRegistry:
    def __init__(self):
        self._experiments: dict[str, Experiment] = {}

    def register(self, exp: Experiment) -> Experiment:
        errors = exp.validate()
        if errors:
            raise ValueError(f"Invalid experiment: {'; '.join(errors)}")
        self._experiments[exp.id] = exp
        return exp

    def get(self, exp_id: str) -> Experiment | None:
        return self._experiments.get(exp_id)

    def list_by_status(self, status: str) -> list[Experiment]:
        return [e for e in self._experiments.values() if e.status == status]

    def list_by_run(self, run_id: str) -> list[Experiment]:
        return [e for e in self._experiments.values() if e.run_id == run_id]

    def has_unresolved(self, run_id: str) -> bool:
        return any(
            e.status in (ExperimentStatus.PROPOSED.value, ExperimentStatus.RUNNING.value)
            for e in self._experiments.values()
            if e.run_id == run_id
        )

    def summary(self) -> dict[str, Any]:
        by_status: dict[str, int] = {}
        for e in self._experiments.values():
            by_status[e.status] = by_status.get(e.status, 0) + 1
        return {
            "total": len(self._experiments),
            "by_status": by_status,
        }
