"""Production run state machine — transactional state transitions with event sourcing."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from media_studio.db import (
    ProductionRun,
    Event,
    Approval,
    VALID_TRANSITIONS,
    new_id,
)


class TransitionError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def transition(
    session: Session,
    run: ProductionRun,
    to_state: str,
    *,
    actor_id: str | None = None,
    reason: str | None = None,
) -> Event:
    from_state = run.state
    allowed = VALID_TRANSITIONS.get(from_state, ())

    if to_state not in allowed:
        raise TransitionError(
            "INVALID_TRANSITION",
            f"Cannot transition from {from_state} to {to_state}. "
            f"Allowed: {allowed}",
        )

    run.state = to_state
    run.version += 1
    run.updated_at = datetime.now(timezone.utc)

    event = Event(
        tenant_id=run.tenant_id,
        run_id=run.id,
        event_type="state_changed",
        payload={
            "from": from_state,
            "to": to_state,
            "version": run.version,
            "actor_id": actor_id,
            "reason": reason,
        },
    )
    session.add(event)
    return event


def require_approval(
    session: Session,
    run: ProductionRun,
    scope: str,
    bound_hash: str,
) -> bool:
    now = datetime.now(timezone.utc)
    approval = (
        session.query(Approval)
        .filter(
            Approval.run_id == run.id,
            Approval.tenant_id == run.tenant_id,
            Approval.scope == scope,
            Approval.bound_hash == bound_hash,
            Approval.decision == "APPROVE",
            Approval.expires_at > now,
        )
        .first()
    )
    return approval is not None


def approve(
    session: Session,
    run: ProductionRun,
    *,
    actor_id: str,
    scope: str,
    bound_hash: str,
    expires_at: datetime,
    reason: str | None = None,
) -> Approval:
    appr = Approval(
        tenant_id=run.tenant_id,
        run_id=run.id,
        actor_id=actor_id,
        scope=scope,
        bound_hash=bound_hash,
        decision="APPROVE",
        reason=reason,
        expires_at=expires_at,
    )
    session.add(appr)

    event = Event(
        tenant_id=run.tenant_id,
        run_id=run.id,
        event_type="approval_granted",
        payload={
            "scope": scope,
            "bound_hash": bound_hash,
            "actor_id": actor_id,
            "expires_at": expires_at.isoformat(),
        },
    )
    session.add(event)
    return appr


def reject(
    session: Session,
    run: ProductionRun,
    *,
    actor_id: str,
    scope: str,
    bound_hash: str,
    reason: str,
    expires_at: datetime,
) -> Approval:
    appr = Approval(
        tenant_id=run.tenant_id,
        run_id=run.id,
        actor_id=actor_id,
        scope=scope,
        bound_hash=bound_hash,
        decision="REJECT",
        reason=reason,
        expires_at=expires_at,
    )
    session.add(appr)

    event = Event(
        tenant_id=run.tenant_id,
        run_id=run.id,
        event_type="approval_rejected",
        payload={
            "scope": scope,
            "bound_hash": bound_hash,
            "actor_id": actor_id,
            "reason": reason,
        },
    )
    session.add(event)
    return appr


def get_run_events(session: Session, run_id: str, tenant_id: str) -> list[Event]:
    return (
        session.query(Event)
        .filter(Event.run_id == run_id, Event.tenant_id == tenant_id)
        .order_by(Event.created_at)
        .all()
    )
