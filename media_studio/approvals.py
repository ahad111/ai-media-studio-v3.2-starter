"""Approval workflow — revision-tracked approvals with binding hashes.

Each approval is immutable once recorded. Revisions create new records.
Stale approvals (hash mismatch) are automatically detected.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    STALE = "STALE"
    SUPERSEDED = "SUPERSEDED"


class ApprovalTarget(str, Enum):
    TOPIC = "TOPIC"
    SCRIPT = "SCRIPT"
    MEDIA = "MEDIA"
    RELEASE = "RELEASE"


@dataclass(frozen=True)
class ApprovalRecord:
    id: str
    run_id: str
    target: str
    target_id: str
    bound_hash: str
    status: str
    reviewer_id: str
    reviewer_role: str
    reason: str = ""
    revision: int = 1
    created_at: str = ""
    superseded_by: str = ""

    def is_valid_for(self, current_hash: str) -> bool:
        return (
            self.status == ApprovalStatus.APPROVED.value
            and self.bound_hash == current_hash
        )


class ApprovalStore:
    def __init__(self):
        self._records: dict[str, ApprovalRecord] = {}
        self._by_target: dict[str, list[str]] = {}

    def request_approval(
        self,
        run_id: str,
        target: str,
        target_id: str,
        content_hash: str,
        reviewer_id: str = "",
    ) -> ApprovalRecord:
        existing = self._latest_for_target(run_id, target, target_id)
        revision = (existing.revision + 1) if existing else 1

        rec = ApprovalRecord(
            id=str(uuid.uuid4()),
            run_id=run_id,
            target=target,
            target_id=target_id,
            bound_hash=content_hash,
            status=ApprovalStatus.PENDING.value,
            reviewer_id=reviewer_id,
            reviewer_role="",
            revision=revision,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._store(rec)

        if existing and existing.status == ApprovalStatus.PENDING.value:
            superseded = ApprovalRecord(
                id=existing.id,
                run_id=existing.run_id,
                target=existing.target,
                target_id=existing.target_id,
                bound_hash=existing.bound_hash,
                status=ApprovalStatus.SUPERSEDED.value,
                reviewer_id=existing.reviewer_id,
                reviewer_role=existing.reviewer_role,
                reason=existing.reason,
                revision=existing.revision,
                created_at=existing.created_at,
                superseded_by=rec.id,
            )
            self._records[superseded.id] = superseded

        return rec

    def approve(
        self,
        approval_id: str,
        reviewer_id: str,
        reviewer_role: str,
        reason: str = "",
    ) -> ApprovalRecord:
        rec = self._records.get(approval_id)
        if not rec:
            raise ValueError(f"Approval {approval_id} not found")
        if rec.status != ApprovalStatus.PENDING.value:
            raise ValueError(f"Cannot approve: status is {rec.status}")

        approved = ApprovalRecord(
            id=rec.id,
            run_id=rec.run_id,
            target=rec.target,
            target_id=rec.target_id,
            bound_hash=rec.bound_hash,
            status=ApprovalStatus.APPROVED.value,
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            reason=reason,
            revision=rec.revision,
            created_at=rec.created_at,
        )
        self._records[approved.id] = approved
        return approved

    def reject(
        self,
        approval_id: str,
        reviewer_id: str,
        reviewer_role: str,
        reason: str,
    ) -> ApprovalRecord:
        rec = self._records.get(approval_id)
        if not rec:
            raise ValueError(f"Approval {approval_id} not found")
        if rec.status != ApprovalStatus.PENDING.value:
            raise ValueError(f"Cannot reject: status is {rec.status}")
        if not reason:
            raise ValueError("Rejection requires a reason")

        rejected = ApprovalRecord(
            id=rec.id,
            run_id=rec.run_id,
            target=rec.target,
            target_id=rec.target_id,
            bound_hash=rec.bound_hash,
            status=ApprovalStatus.REJECTED.value,
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            reason=reason,
            revision=rec.revision,
            created_at=rec.created_at,
        )
        self._records[rejected.id] = rejected
        return rejected

    def check_staleness(self, approval_id: str, current_hash: str) -> bool:
        rec = self._records.get(approval_id)
        if not rec:
            return True
        return rec.bound_hash != current_hash

    def get(self, approval_id: str) -> ApprovalRecord | None:
        return self._records.get(approval_id)

    def history(self, run_id: str, target: str, target_id: str) -> list[ApprovalRecord]:
        key = f"{run_id}:{target}:{target_id}"
        ids = self._by_target.get(key, [])
        return [self._records[i] for i in ids if i in self._records]

    def pending_for_run(self, run_id: str) -> list[ApprovalRecord]:
        return [
            r for r in self._records.values()
            if r.run_id == run_id and r.status == ApprovalStatus.PENDING.value
        ]

    def _latest_for_target(
        self, run_id: str, target: str, target_id: str
    ) -> ApprovalRecord | None:
        h = self.history(run_id, target, target_id)
        return h[-1] if h else None

    def _store(self, rec: ApprovalRecord) -> None:
        self._records[rec.id] = rec
        key = f"{rec.run_id}:{rec.target}:{rec.target_id}"
        self._by_target.setdefault(key, []).append(rec.id)
