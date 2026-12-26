"""Claim ledger — R03.
Tracks factual claims with provenance. Disputed/unverified claims block downstream use.
No fabricated claims or research results.
"""
from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path


class ClaimStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    DISPUTED = "DISPUTED"
    RETRACTED = "RETRACTED"


@dataclass(frozen=True)
class Claim:
    claim_id: str
    text: str
    source_id: str
    topic_id: str
    status: ClaimStatus = ClaimStatus.UNVERIFIED
    verification_note: str = ""
    is_fixture: bool = False

    def __post_init__(self):
        if not self.text.strip():
            raise ValueError("Claim text must not be empty")


class ClaimLedger:
    """SQLite-backed claim provenance ledger."""

    def __init__(self, db_path: Path):
        self._db = sqlite3.connect(str(db_path))
        self._db.execute("PRAGMA journal_mode=WAL")
        self._init_tables()

    def _init_tables(self):
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS claims (
                claim_id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                source_id TEXT NOT NULL,
                topic_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'UNVERIFIED',
                verification_note TEXT DEFAULT '',
                is_fixture INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        self._db.commit()

    def add_claim(self, claim: Claim) -> Claim:
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "INSERT INTO claims (claim_id, text, source_id, topic_id, status, "
            "verification_note, is_fixture, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (claim.claim_id, claim.text, claim.source_id, claim.topic_id,
             claim.status.value, claim.verification_note,
             1 if claim.is_fixture else 0, now, now),
        )
        self._db.commit()
        return claim

    def get_claim(self, claim_id: str) -> Claim:
        row = self._db.execute(
            "SELECT claim_id, text, source_id, topic_id, status, "
            "verification_note, is_fixture FROM claims WHERE claim_id = ?",
            (claim_id,),
        ).fetchone()
        if not row:
            raise KeyError(f"Claim not found: {claim_id}")
        return Claim(
            claim_id=row[0], text=row[1], source_id=row[2],
            topic_id=row[3], status=ClaimStatus(row[4]),
            verification_note=row[5], is_fixture=bool(row[6]),
        )

    def verify_claim(self, claim_id: str, note: str) -> Claim:
        claim = self.get_claim(claim_id)
        if claim.status == ClaimStatus.RETRACTED:
            raise ValueError("Cannot verify a retracted claim")
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "UPDATE claims SET status = ?, verification_note = ?, updated_at = ? "
            "WHERE claim_id = ?",
            (ClaimStatus.VERIFIED.value, note, now, claim_id),
        )
        self._db.commit()
        return self.get_claim(claim_id)

    def dispute_claim(self, claim_id: str, note: str) -> Claim:
        claim = self.get_claim(claim_id)
        if claim.status == ClaimStatus.RETRACTED:
            raise ValueError("Cannot dispute a retracted claim")
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "UPDATE claims SET status = ?, verification_note = ?, updated_at = ? "
            "WHERE claim_id = ?",
            (ClaimStatus.DISPUTED.value, note, now, claim_id),
        )
        self._db.commit()
        return self.get_claim(claim_id)

    def retract_claim(self, claim_id: str, note: str) -> Claim:
        now = datetime.now(timezone.utc).isoformat()
        self._db.execute(
            "UPDATE claims SET status = ?, verification_note = ?, updated_at = ? "
            "WHERE claim_id = ?",
            (ClaimStatus.RETRACTED.value, note, now, claim_id),
        )
        self._db.commit()
        return self.get_claim(claim_id)

    def claims_for_topic(self, topic_id: str) -> list[Claim]:
        rows = self._db.execute(
            "SELECT claim_id FROM claims WHERE topic_id = ? ORDER BY created_at",
            (topic_id,),
        ).fetchall()
        return [self.get_claim(r[0]) for r in rows]

    def has_unresolved(self, topic_id: str) -> bool:
        """True if topic has DISPUTED or UNVERIFIED claims — blocks downstream."""
        row = self._db.execute(
            "SELECT COUNT(*) FROM claims WHERE topic_id = ? AND status IN (?, ?)",
            (topic_id, ClaimStatus.UNVERIFIED.value, ClaimStatus.DISPUTED.value),
        ).fetchone()
        return row[0] > 0

    def all_verified(self, topic_id: str) -> bool:
        """True only if all claims for topic are VERIFIED (retracted excluded)."""
        rows = self._db.execute(
            "SELECT status FROM claims WHERE topic_id = ? AND status != ?",
            (topic_id, ClaimStatus.RETRACTED.value),
        ).fetchall()
        if not rows:
            return True
        return all(r[0] == ClaimStatus.VERIFIED.value for r in rows)

    def close(self):
        self._db.close()
