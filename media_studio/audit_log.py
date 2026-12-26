"""Audit log — immutable record of all production actions.

Every state change, approval, rejection, and system event gets logged.
Entries are append-only with content hashes for tamper detection.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class AuditEntry:
    entry_id: str
    timestamp: str
    actor: str
    action: str
    resource_type: str
    resource_id: str
    detail: str = ""
    prev_hash: str = ""

    @property
    def content_hash(self) -> str:
        payload = f"{self.entry_id}:{self.timestamp}:{self.actor}:{self.action}:{self.resource_id}:{self.prev_hash}"
        return hashlib.sha256(payload.encode()).hexdigest()


class AuditLog:
    def __init__(self):
        self._entries: list[AuditEntry] = []

    def append(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        detail: str = "",
    ) -> AuditEntry:
        prev_hash = self._entries[-1].content_hash if self._entries else ""
        entry = AuditEntry(
            entry_id=f"AUD-{len(self._entries)+1:06d}",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
            prev_hash=prev_hash,
        )
        self._entries.append(entry)
        return entry

    def entries_for(self, resource_id: str) -> list[AuditEntry]:
        return [e for e in self._entries if e.resource_id == resource_id]

    def entries_by_actor(self, actor: str) -> list[AuditEntry]:
        return [e for e in self._entries if e.actor == actor]

    def verify_chain(self) -> bool:
        for i, entry in enumerate(self._entries):
            expected_prev = self._entries[i - 1].content_hash if i > 0 else ""
            if entry.prev_hash != expected_prev:
                return False
        return True

    def last_n(self, n: int) -> list[AuditEntry]:
        return self._entries[-n:] if n > 0 else []

    @property
    def size(self) -> int:
        return len(self._entries)

    def to_json(self) -> list[dict[str, Any]]:
        return [
            {
                "id": e.entry_id, "ts": e.timestamp, "actor": e.actor,
                "action": e.action, "type": e.resource_type,
                "resource": e.resource_id, "detail": e.detail,
                "hash": e.content_hash,
            }
            for e in self._entries
        ]
