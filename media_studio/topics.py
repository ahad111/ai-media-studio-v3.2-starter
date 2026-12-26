"""Topic batch engine — daily topic suggestions with editorial scoring.

Generates 5 topic suggestions per batch, supports custom submissions,
handles per-channel/date idempotency, and topic expiry.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any

from sqlalchemy import Column, DateTime, Integer, String, Text, Boolean, ForeignKey
from sqlalchemy.orm import Session, Mapped, mapped_column

from media_studio.db import Base, new_id, JSON


class TopicStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    CUSTOM = "CUSTOM"


class TopicBatch(Base):
    __tablename__ = "topic_batches"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    channel_id: Mapped[str] = mapped_column(String(36), nullable=False)
    batch_date: Mapped[str] = mapped_column(String(10), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="PENDING")


class TopicSuggestion(Base):
    __tablename__ = "topic_suggestions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("topic_batches.id"), nullable=False)
    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    editorial_score: Mapped[int] = mapped_column(Integer, default=50)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="PENDING")
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)


DISCLAIMER = "EDITORIAL ESTIMATE — NOT YOUTUBE PERFORMANCE PREDICTION"


def _hash_batch_key(tenant_id: str, channel_id: str, batch_date: str) -> str:
    return hashlib.sha256(f"{tenant_id}:{channel_id}:{batch_date}".encode()).hexdigest()[:16]


def create_batch(
    session: Session,
    tenant_id: str,
    channel_id: str,
    batch_date: str,
    suggestions: list[dict[str, Any]],
    expiry_hours: int = 48,
) -> TopicBatch:
    existing = (
        session.query(TopicBatch)
        .filter(
            TopicBatch.tenant_id == tenant_id,
            TopicBatch.channel_id == channel_id,
            TopicBatch.batch_date == batch_date,
        )
        .first()
    )
    if existing:
        return existing

    now = datetime.now(timezone.utc)
    batch = TopicBatch(
        tenant_id=tenant_id,
        channel_id=channel_id,
        batch_date=batch_date,
        expires_at=now + timedelta(hours=expiry_hours),
    )
    session.add(batch)
    session.flush()

    for s in suggestions[:5]:
        topic = TopicSuggestion(
            batch_id=batch.id,
            tenant_id=tenant_id,
            title=s["title"],
            description=s.get("description", ""),
            editorial_score=s.get("editorial_score", 50),
            evidence=s.get("evidence", {}),
        )
        session.add(topic)

    session.flush()
    return batch


def submit_custom_topic(
    session: Session,
    batch_id: str,
    tenant_id: str,
    title: str,
    description: str = "",
) -> TopicSuggestion:
    topic = TopicSuggestion(
        batch_id=batch_id,
        tenant_id=tenant_id,
        title=title,
        description=description,
        editorial_score=0,
        is_custom=True,
        status="CUSTOM",
    )
    session.add(topic)
    session.flush()
    return topic


def approve_topic(
    session: Session,
    topic_id: str,
    tenant_id: str,
) -> TopicSuggestion | None:
    topic = (
        session.query(TopicSuggestion)
        .filter(
            TopicSuggestion.id == topic_id,
            TopicSuggestion.tenant_id == tenant_id,
        )
        .first()
    )
    if not topic:
        return None

    batch = (
        session.query(TopicBatch)
        .filter(TopicBatch.id == topic.batch_id)
        .first()
    )
    exp = batch.expires_at if batch else None
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp is not None and exp < datetime.now(timezone.utc):
        topic.status = TopicStatus.EXPIRED.value
        session.flush()
        return None

    topic.status = TopicStatus.APPROVED.value
    session.flush()
    return topic


def reject_topic(
    session: Session,
    topic_id: str,
    tenant_id: str,
) -> TopicSuggestion | None:
    topic = (
        session.query(TopicSuggestion)
        .filter(
            TopicSuggestion.id == topic_id,
            TopicSuggestion.tenant_id == tenant_id,
        )
        .first()
    )
    if not topic:
        return None
    topic.status = TopicStatus.REJECTED.value
    session.flush()
    return topic


def get_batch_topics(
    session: Session,
    batch_id: str,
    tenant_id: str,
) -> list[TopicSuggestion]:
    return (
        session.query(TopicSuggestion)
        .filter(
            TopicSuggestion.batch_id == batch_id,
            TopicSuggestion.tenant_id == tenant_id,
        )
        .order_by(TopicSuggestion.editorial_score.desc())
        .all()
    )


def expire_stale_batches(session: Session) -> int:
    now = datetime.now(timezone.utc)
    stale = (
        session.query(TopicBatch)
        .filter(
            TopicBatch.expires_at < now,
            TopicBatch.status == "PENDING",
        )
        .all()
    )
    count = 0
    for batch in stale:
        batch.status = "EXPIRED"
        topics = (
            session.query(TopicSuggestion)
            .filter(
                TopicSuggestion.batch_id == batch.id,
                TopicSuggestion.status == "PENDING",
            )
            .all()
        )
        for t in topics:
            t.status = TopicStatus.EXPIRED.value
        count += 1
    session.flush()
    return count
