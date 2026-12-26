"""Notification service — alerts for pipeline events.

Dispatches notifications to owner for approvals, completions, failures.
Currently mock — integrates with n8n webhooks when deployed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class NotificationType(str, Enum):
    APPROVAL_NEEDED = "APPROVAL_NEEDED"
    STAGE_COMPLETED = "STAGE_COMPLETED"
    STAGE_FAILED = "STAGE_FAILED"
    RUN_COMPLETED = "RUN_COMPLETED"
    BUDGET_WARNING = "BUDGET_WARNING"
    POLICY_STALE = "POLICY_STALE"
    BLOCKER = "BLOCKER"


class NotificationPriority(str, Enum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"
    URGENT = "URGENT"


@dataclass
class Notification:
    id: str
    type: str
    priority: str = NotificationPriority.NORMAL.value
    title: str = ""
    message: str = ""
    run_id: str = ""
    channel_id: str = ""
    action_url: str = ""
    read: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class NotificationService:
    def __init__(self):
        self._notifications: list[Notification] = []
        self._counter = 0

    def send(
        self,
        type: str,
        title: str,
        message: str = "",
        priority: str = NotificationPriority.NORMAL.value,
        run_id: str = "",
        channel_id: str = "",
        action_url: str = "",
    ) -> Notification:
        self._counter += 1
        notif = Notification(
            id=f"NOTIF-{self._counter:06d}",
            type=type,
            priority=priority,
            title=title,
            message=message,
            run_id=run_id,
            channel_id=channel_id,
            action_url=action_url,
        )
        self._notifications.append(notif)
        return notif

    def mark_read(self, notif_id: str) -> None:
        for n in self._notifications:
            if n.id == notif_id:
                n.read = True
                return
        raise KeyError(f"Notification not found: {notif_id}")

    def unread(self) -> list[Notification]:
        return [n for n in self._notifications if not n.read]

    def for_run(self, run_id: str) -> list[Notification]:
        return [n for n in self._notifications if n.run_id == run_id]

    def urgent(self) -> list[Notification]:
        return [n for n in self._notifications
                if n.priority in (NotificationPriority.HIGH.value, NotificationPriority.URGENT.value)
                and not n.read]

    @property
    def count(self) -> int:
        return len(self._notifications)

    def summary(self) -> dict[str, Any]:
        return {
            "total": self.count,
            "unread": len(self.unread()),
            "urgent": len(self.urgent()),
        }
