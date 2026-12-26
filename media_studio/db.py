"""Production database models — SQLAlchemy ORM for PostgreSQL.

Supports both PostgreSQL (production) and SQLite (testing/dev).
Tenant isolation via tenant_id column on all domain tables.
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)
from sqlalchemy.types import JSON, TypeDecorator


class Base(DeclarativeBase):
    pass


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    channels: Mapped[list["Channel"]] = relationship(back_populates="tenant")


class Channel(Base):
    __tablename__ = "channels"

    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    youtube_channel_id: Mapped[str | None] = mapped_column(Text)
    config: Mapped[dict] = mapped_column(JSON, default=dict)
    paused: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    tenant: Mapped["Tenant"] = relationship(back_populates="channels")
    runs: Mapped[list["ProductionRun"]] = relationship(back_populates="channel")

    __table_args__ = (
        UniqueConstraint("tenant_id", "youtube_channel_id", name="uq_channel_yt"),
    )


class ProductionRun(Base):
    __tablename__ = "production_runs"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    channel_id: Mapped[str] = mapped_column(String(36), nullable=False)
    local_date: Mapped[str] = mapped_column(String(10), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    thread_id: Mapped[str] = mapped_column(String(64), nullable=False, default=new_id)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    channel: Mapped["Channel"] = relationship(back_populates="runs")
    artifacts: Mapped[list["Artifact"]] = relationship(back_populates="run")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="run")
    events: Mapped[list["Event"]] = relationship(back_populates="run")

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "channel_id"],
            ["channels.tenant_id", "channels.id"],
        ),
        UniqueConstraint("tenant_id", "channel_id", "local_date", name="uq_run_date"),
        UniqueConstraint("tenant_id", "thread_id", name="uq_run_thread"),
    )


VALID_RUN_STATES = (
    "DRAFT", "RESEARCHING", "SCRIPTING", "PRODUCING",
    "REVIEWING", "APPROVED", "PUBLISHING", "PUBLISHED",
    "REJECTED", "PAUSED", "FAILED",
)

VALID_TRANSITIONS = {
    "DRAFT": ("RESEARCHING",),
    "RESEARCHING": ("SCRIPTING", "REJECTED", "PAUSED", "FAILED"),
    "SCRIPTING": ("PRODUCING", "REJECTED", "PAUSED", "FAILED"),
    "PRODUCING": ("REVIEWING", "PAUSED", "FAILED"),
    "REVIEWING": ("APPROVED", "REJECTED", "PRODUCING", "PAUSED"),
    "APPROVED": ("PUBLISHING", "PAUSED"),
    "PUBLISHING": ("PUBLISHED", "FAILED", "PAUSED"),
    "PUBLISHED": (),
    "REJECTED": ("DRAFT",),
    "PAUSED": ("DRAFT", "RESEARCHING", "SCRIPTING", "PRODUCING", "REVIEWING"),
    "FAILED": ("DRAFT",),
}


class Artifact(Base):
    __tablename__ = "artifacts"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("production_runs.id"), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    object_key: Mapped[str] = mapped_column(Text, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    run: Mapped["ProductionRun"] = relationship(back_populates="artifacts")

    __table_args__ = (
        CheckConstraint("length(sha256) = 64", name="ck_artifact_sha256_len"),
    )


class Approval(Base):
    __tablename__ = "approvals"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("production_runs.id"), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    bound_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(10), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    run: Mapped["ProductionRun"] = relationship(back_populates="approvals")

    __table_args__ = (
        CheckConstraint("decision IN ('APPROVE', 'REJECT')", name="ck_approval_decision"),
    )


class Event(Base):
    __tablename__ = "events"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("production_runs.id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    run: Mapped["ProductionRun"] = relationship(back_populates="events")


class AgentJob(Base):
    __tablename__ = "agent_jobs"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(String(36), ForeignKey("production_runs.id"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    input_hash: Mapped[str | None] = mapped_column(String(64))
    output_hash: Mapped[str | None] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BudgetScope(Base):
    __tablename__ = "budget_scopes"

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    scope_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(128), nullable=False)
    period_key: Mapped[str] = mapped_column(String(32), nullable=False)
    cap_microusd: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    held_microusd: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_microusd: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    frozen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "scope_kind", "scope_key", "period_key", name="uq_budget_scope"),
        CheckConstraint("cap_microusd >= 0", name="ck_budget_cap"),
        CheckConstraint("held_microusd >= 0", name="ck_budget_held"),
        CheckConstraint("actual_microusd >= 0", name="ck_budget_actual"),
    )


def get_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "sqlite:///.local/demo.sqlite3",
    )


def create_db_engine(url: str | None = None, echo: bool = False):
    db_url = url or get_database_url()
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(db_url, echo=echo, connect_args=connect_args)


def create_tables(engine):
    Base.metadata.create_all(engine)


def get_session_factory(engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine)
