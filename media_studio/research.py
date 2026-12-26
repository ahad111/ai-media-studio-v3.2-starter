"""Research source and topic approval — R03.
Fixture-only: no actual web search or external API.
Owner-provided content is the sole authorized research source for the pilot.
No fabricated trends, statistics, or research results.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class SourceType(str, Enum):
    OWNER_PROVIDED = "OWNER_PROVIDED"
    FIXTURE = "FIXTURE"
    WEB_SEARCH = "WEB_SEARCH"
    MANUAL_CITATION = "MANUAL_CITATION"


class TopicStatus(str, Enum):
    PROPOSED = "PROPOSED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVISION = "NEEDS_REVISION"


class VerificationStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    DISPUTED = "DISPUTED"
    RETRACTED = "RETRACTED"


@dataclass(frozen=True)
class ResearchSource:
    source_id: str
    source_type: SourceType
    title: str
    content: str
    provider: str
    url: str = ""
    retrieved_at: str = ""
    content_hash: str = ""
    license_status: str = "UNKNOWN"
    is_fixture: bool = False

    def __post_init__(self):
        if not self.content.strip():
            raise ValueError("Research source content must not be empty")
        if not self.content_hash:
            h = hashlib.sha256(self.content.encode()).hexdigest()
            object.__setattr__(self, "content_hash", h)


@dataclass(frozen=True)
class TopicProposal:
    topic_id: str
    title: str
    angle: str
    source_ids: tuple[str, ...]
    genre: str = ""
    target_audience: str = ""
    originality_statement: str = ""
    status: TopicStatus = TopicStatus.PROPOSED
    owner_decision_id: str = ""
    rejection_reason: str = ""


class ResearchStore:
    """SQLite-backed research source and topic store."""

    def __init__(self, db_path: Path):
        self._db = sqlite3.connect(str(db_path))
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA foreign_keys=ON")
        self._init_tables()

    def _init_tables(self):
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS sources (
                source_id TEXT PRIMARY KEY,
                source_type TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                provider TEXT NOT NULL,
                url TEXT DEFAULT '',
                retrieved_at TEXT DEFAULT '',
                license_status TEXT DEFAULT 'UNKNOWN',
                is_fixture INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS topics (
                topic_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                angle TEXT NOT NULL,
                genre TEXT DEFAULT '',
                target_audience TEXT DEFAULT '',
                originality_statement TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'PROPOSED',
                owner_decision_id TEXT DEFAULT '',
                rejection_reason TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS topic_sources (
                topic_id TEXT NOT NULL REFERENCES topics(topic_id),
                source_id TEXT NOT NULL REFERENCES sources(source_id),
                PRIMARY KEY (topic_id, source_id)
            );
        """)
        self._db.commit()

    def add_source(self, source: ResearchSource) -> ResearchSource:
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "INSERT INTO sources (source_id, source_type, title, content, content_hash, "
            "provider, url, retrieved_at, license_status, is_fixture, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (source.source_id, source.source_type.value, source.title,
             source.content, source.content_hash, source.provider,
             source.url, source.retrieved_at or now, source.license_status,
             1 if source.is_fixture else 0, now),
        )
        self._db.commit()
        return source

    def get_source(self, source_id: str) -> ResearchSource:
        row = self._db.execute(
            "SELECT source_id, source_type, title, content, content_hash, "
            "provider, url, retrieved_at, license_status, is_fixture "
            "FROM sources WHERE source_id = ?", (source_id,)
        ).fetchone()
        if not row:
            raise KeyError(f"Source not found: {source_id}")
        return ResearchSource(
            source_id=row[0], source_type=SourceType(row[1]),
            title=row[2], content=row[3], content_hash=row[4],
            provider=row[5], url=row[6], retrieved_at=row[7],
            license_status=row[8], is_fixture=bool(row[9]),
        )

    def propose_topic(self, proposal: TopicProposal) -> TopicProposal:
        now = datetime.now(timezone.utc).isoformat()
        for sid in proposal.source_ids:
            self.get_source(sid)
        self._db.execute(
            "INSERT INTO topics (topic_id, title, angle, genre, target_audience, "
            "originality_statement, status, owner_decision_id, rejection_reason, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (proposal.topic_id, proposal.title, proposal.angle,
             proposal.genre, proposal.target_audience,
             proposal.originality_statement, proposal.status.value,
             proposal.owner_decision_id, proposal.rejection_reason,
             now, now),
        )
        for sid in proposal.source_ids:
            self._db.execute(
                "INSERT INTO topic_sources (topic_id, source_id) VALUES (?, ?)",
                (proposal.topic_id, sid),
            )
        self._db.commit()
        return proposal

    def approve_topic(self, topic_id: str, owner_decision_id: str) -> TopicProposal:
        topic = self.get_topic(topic_id)
        if topic.status not in (TopicStatus.PROPOSED, TopicStatus.NEEDS_REVISION):
            raise ValueError(f"Cannot approve topic in status {topic.status}")
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "UPDATE topics SET status = ?, owner_decision_id = ?, updated_at = ? "
            "WHERE topic_id = ?",
            (TopicStatus.APPROVED.value, owner_decision_id, now, topic_id),
        )
        self._db.commit()
        return self.get_topic(topic_id)

    def reject_topic(self, topic_id: str, reason: str) -> TopicProposal:
        topic = self.get_topic(topic_id)
        if topic.status == TopicStatus.REJECTED:
            raise ValueError("Topic already rejected")
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "UPDATE topics SET status = ?, rejection_reason = ?, updated_at = ? "
            "WHERE topic_id = ?",
            (TopicStatus.REJECTED.value, reason, now, topic_id),
        )
        self._db.commit()
        return self.get_topic(topic_id)

    def get_topic(self, topic_id: str) -> TopicProposal:
        row = self._db.execute(
            "SELECT topic_id, title, angle, genre, target_audience, "
            "originality_statement, status, owner_decision_id, rejection_reason "
            "FROM topics WHERE topic_id = ?", (topic_id,)
        ).fetchone()
        if not row:
            raise KeyError(f"Topic not found: {topic_id}")
        source_ids = tuple(
            r[0] for r in self._db.execute(
                "SELECT source_id FROM topic_sources WHERE topic_id = ?",
                (topic_id,),
            ).fetchall()
        )
        return TopicProposal(
            topic_id=row[0], title=row[1], angle=row[2],
            genre=row[3], target_audience=row[4],
            originality_statement=row[5], status=TopicStatus(row[6]),
            owner_decision_id=row[7], rejection_reason=row[8],
            source_ids=source_ids,
        )

    def list_topics(self, status: TopicStatus | None = None) -> list[TopicProposal]:
        if status:
            rows = self._db.execute(
                "SELECT topic_id FROM topics WHERE status = ? ORDER BY created_at",
                (status.value,),
            ).fetchall()
        else:
            rows = self._db.execute(
                "SELECT topic_id FROM topics ORDER BY created_at"
            ).fetchall()
        return [self.get_topic(r[0]) for r in rows]

    def close(self):
        self._db.close()
