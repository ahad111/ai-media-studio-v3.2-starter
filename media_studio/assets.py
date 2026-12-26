"""Asset pipeline — R07.
Structural asset manifest, versioning, scene-level replace with dependency
invalidation, voice slot reservation, continuity anchor chain.
No actual media generation or provider calls.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class AssetType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"
    AUDIO = "audio"
    VOICE = "voice"
    SUBTITLE = "subtitle"
    THUMBNAIL = "thumbnail"


class AssetStatus(str, Enum):
    RESERVED = "reserved"
    GENERATING = "generating"
    GENERATED = "generated"
    FAILED = "failed"
    REPLACED = "replaced"
    INVALIDATED = "invalidated"


@dataclass(frozen=True)
class AssetEntry:
    asset_id: str
    clip_id: str
    asset_type: AssetType
    version: int
    status: AssetStatus
    provider_id: str
    file_path: str
    content_hash: str
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    replaced_by: str = ""


class AssetManifest:
    """SQLite-backed asset manifest with versioning and dependency tracking."""

    def __init__(self, path: Path | str):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS assets(
                asset_id TEXT PRIMARY KEY,
                clip_id TEXT NOT NULL,
                asset_type TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL,
                provider_id TEXT NOT NULL DEFAULT '',
                file_path TEXT NOT NULL DEFAULT '',
                content_hash TEXT NOT NULL DEFAULT '',
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                replaced_by TEXT NOT NULL DEFAULT ''
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS voice_slots(
                slot_id TEXT PRIMARY KEY,
                clip_id TEXT NOT NULL,
                line_id TEXT NOT NULL,
                speaker_tag TEXT NOT NULL,
                voice_id TEXT NOT NULL,
                start_ms INTEGER NOT NULL,
                end_ms INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'reserved',
                asset_id TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )""")
            c.execute("""CREATE TABLE IF NOT EXISTS continuity_anchors(
                anchor_id TEXT PRIMARY KEY,
                clip_id TEXT NOT NULL,
                position TEXT NOT NULL,
                frame_sha256 TEXT NOT NULL DEFAULT '',
                state_json TEXT NOT NULL DEFAULT '{}',
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )""")
            c.execute("""CREATE INDEX IF NOT EXISTS idx_assets_clip
                ON assets(clip_id)""")
            c.execute("""CREATE INDEX IF NOT EXISTS idx_voice_clip
                ON voice_slots(clip_id)""")
            c.execute("""CREATE INDEX IF NOT EXISTS idx_anchor_clip
                ON continuity_anchors(clip_id)""")

    @contextmanager
    def _tx(self):
        conn = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.rollback()
                raise
            else:
                conn.commit()
        finally:
            conn.close()

    def _now(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    # --- Asset CRUD ---

    def reserve_asset(self, asset_id: str, clip_id: str,
                      asset_type: AssetType, provider_id: str = "") -> AssetEntry:
        if not asset_id or not clip_id:
            raise ValueError("asset_id and clip_id required")
        with self._tx() as c:
            existing = c.execute("SELECT * FROM assets WHERE asset_id=?",
                                 (asset_id,)).fetchone()
            if existing:
                return self._row_to_entry(existing)
            now = self._now()
            c.execute(
                "INSERT INTO assets VALUES(?,?,?,1,?,?,?,?,?,?,?)",
                (asset_id, clip_id, asset_type.value,
                 AssetStatus.RESERVED.value, provider_id, "", "", "{}",
                 now, ""),
            )
            return AssetEntry(
                asset_id=asset_id, clip_id=clip_id,
                asset_type=asset_type, version=1,
                status=AssetStatus.RESERVED, provider_id=provider_id,
                file_path="", content_hash="", created_at=now,
            )

    def complete_asset(self, asset_id: str, file_path: str,
                       content_hash: str, metadata: dict | None = None) -> AssetEntry:
        with self._tx() as c:
            row = c.execute("SELECT * FROM assets WHERE asset_id=?",
                            (asset_id,)).fetchone()
            if not row:
                raise ValueError(f"Unknown asset: {asset_id}")
            if row["status"] not in (AssetStatus.RESERVED.value,
                                     AssetStatus.GENERATING.value):
                raise ValueError(f"Cannot complete asset in status: {row['status']}")
            meta_json = json.dumps(metadata or {})
            c.execute(
                "UPDATE assets SET status=?, file_path=?, content_hash=?, metadata=? "
                "WHERE asset_id=?",
                (AssetStatus.GENERATED.value, file_path, content_hash,
                 meta_json, asset_id),
            )
            return self._row_to_entry(
                c.execute("SELECT * FROM assets WHERE asset_id=?",
                          (asset_id,)).fetchone()
            )

    def fail_asset(self, asset_id: str, reason: str = "") -> AssetEntry:
        with self._tx() as c:
            row = c.execute("SELECT * FROM assets WHERE asset_id=?",
                            (asset_id,)).fetchone()
            if not row:
                raise ValueError(f"Unknown asset: {asset_id}")
            meta = json.loads(row["metadata"])
            meta["failure_reason"] = reason
            c.execute(
                "UPDATE assets SET status=?, metadata=? WHERE asset_id=?",
                (AssetStatus.FAILED.value, json.dumps(meta), asset_id),
            )
            return self._row_to_entry(
                c.execute("SELECT * FROM assets WHERE asset_id=?",
                          (asset_id,)).fetchone()
            )

    def get_asset(self, asset_id: str) -> AssetEntry | None:
        with self._tx() as c:
            row = c.execute("SELECT * FROM assets WHERE asset_id=?",
                            (asset_id,)).fetchone()
            return self._row_to_entry(row) if row else None

    def clip_assets(self, clip_id: str) -> list[AssetEntry]:
        with self._tx() as c:
            rows = c.execute(
                "SELECT * FROM assets WHERE clip_id=? AND status != ?",
                (clip_id, AssetStatus.INVALIDATED.value),
            ).fetchall()
            return [self._row_to_entry(r) for r in rows]

    # --- Scene-level replace with dependency invalidation ---

    def replace_clip_assets(self, clip_id: str, reason: str = "") -> list[str]:
        """Invalidate all current assets for a clip. Returns invalidated IDs."""
        invalidated = []
        with self._tx() as c:
            rows = c.execute(
                "SELECT asset_id FROM assets WHERE clip_id=? AND status NOT IN (?,?)",
                (clip_id, AssetStatus.INVALIDATED.value, AssetStatus.REPLACED.value),
            ).fetchall()
            for row in rows:
                aid = row["asset_id"]
                meta = c.execute("SELECT metadata FROM assets WHERE asset_id=?",
                                 (aid,)).fetchone()
                m = json.loads(meta["metadata"])
                m["invalidation_reason"] = reason
                c.execute(
                    "UPDATE assets SET status=?, metadata=? WHERE asset_id=?",
                    (AssetStatus.INVALIDATED.value, json.dumps(m), aid),
                )
                invalidated.append(aid)
            c.execute(
                "UPDATE voice_slots SET status='invalidated' WHERE clip_id=?",
                (clip_id,),
            )
            c.execute(
                "DELETE FROM continuity_anchors WHERE clip_id=?",
                (clip_id,),
            )
        return invalidated

    def invalidate_downstream(self, from_clip_index: int,
                              clip_ids: list[str], reason: str = "") -> dict[str, list[str]]:
        """Invalidate assets for clip at index and all subsequent clips."""
        result = {}
        for cid in clip_ids[from_clip_index:]:
            invalidated = self.replace_clip_assets(cid, reason)
            if invalidated:
                result[cid] = invalidated
        return result

    # --- Voice slot reservation ---

    def reserve_voice_slot(self, slot_id: str, clip_id: str, line_id: str,
                           speaker_tag: str, voice_id: str,
                           start_ms: int, end_ms: int) -> dict:
        if end_ms <= start_ms:
            raise ValueError("end_ms must exceed start_ms")
        if not speaker_tag.startswith("@"):
            raise ValueError("speaker_tag must start with @")
        with self._tx() as c:
            existing = c.execute("SELECT * FROM voice_slots WHERE slot_id=?",
                                 (slot_id,)).fetchone()
            if existing:
                return dict(existing)
            now = self._now()
            c.execute(
                "INSERT INTO voice_slots VALUES(?,?,?,?,?,?,?,?,?,?)",
                (slot_id, clip_id, line_id, speaker_tag, voice_id,
                 start_ms, end_ms, "reserved", "", now),
            )
            return dict(c.execute("SELECT * FROM voice_slots WHERE slot_id=?",
                                  (slot_id,)).fetchone())

    def fill_voice_slot(self, slot_id: str, asset_id: str) -> dict:
        with self._tx() as c:
            row = c.execute("SELECT * FROM voice_slots WHERE slot_id=?",
                            (slot_id,)).fetchone()
            if not row:
                raise ValueError(f"Unknown voice slot: {slot_id}")
            if row["status"] != "reserved":
                raise ValueError(f"Voice slot not in reserved status: {row['status']}")
            c.execute(
                "UPDATE voice_slots SET status='filled', asset_id=? WHERE slot_id=?",
                (asset_id, slot_id),
            )
            return dict(c.execute("SELECT * FROM voice_slots WHERE slot_id=?",
                                  (slot_id,)).fetchone())

    def clip_voice_slots(self, clip_id: str) -> list[dict]:
        with self._tx() as c:
            rows = c.execute("SELECT * FROM voice_slots WHERE clip_id=?",
                             (clip_id,)).fetchall()
            return [dict(r) for r in rows]

    # --- Continuity anchor chain ---

    def set_anchor(self, anchor_id: str, clip_id: str, position: str,
                   frame_sha256: str = "", state_json: str = "{}") -> dict:
        if position not in ("opening", "closing"):
            raise ValueError("position must be 'opening' or 'closing'")
        with self._tx() as c:
            existing = c.execute("SELECT * FROM continuity_anchors WHERE anchor_id=?",
                                 (anchor_id,)).fetchone()
            if existing:
                c.execute(
                    "UPDATE continuity_anchors SET frame_sha256=?, state_json=?, "
                    "version=version+1 WHERE anchor_id=?",
                    (frame_sha256, state_json, anchor_id),
                )
            else:
                now = self._now()
                c.execute(
                    "INSERT INTO continuity_anchors VALUES(?,?,?,?,?,1,?)",
                    (anchor_id, clip_id, position, frame_sha256, state_json, now),
                )
            return dict(c.execute("SELECT * FROM continuity_anchors WHERE anchor_id=?",
                                  (anchor_id,)).fetchone())

    def get_anchor(self, anchor_id: str) -> dict | None:
        with self._tx() as c:
            row = c.execute("SELECT * FROM continuity_anchors WHERE anchor_id=?",
                            (anchor_id,)).fetchone()
            return dict(row) if row else None

    def clip_anchors(self, clip_id: str) -> list[dict]:
        with self._tx() as c:
            rows = c.execute("SELECT * FROM continuity_anchors WHERE clip_id=?",
                             (clip_id,)).fetchall()
            return [dict(r) for r in rows]

    def verify_chain(self, clip_ids: list[str]) -> list[str]:
        """Check that closing anchor of clip N matches opening anchor of clip N+1."""
        errors = []
        with self._tx() as c:
            for i in range(len(clip_ids) - 1):
                closing = c.execute(
                    "SELECT * FROM continuity_anchors WHERE clip_id=? AND position='closing'",
                    (clip_ids[i],),
                ).fetchone()
                opening = c.execute(
                    "SELECT * FROM continuity_anchors WHERE clip_id=? AND position='opening'",
                    (clip_ids[i + 1],),
                ).fetchone()
                if not closing:
                    errors.append(f"{clip_ids[i]}: MISSING_CLOSING_ANCHOR")
                    continue
                if not opening:
                    errors.append(f"{clip_ids[i + 1]}: MISSING_OPENING_ANCHOR")
                    continue
                if closing["frame_sha256"] and opening["frame_sha256"]:
                    if closing["frame_sha256"] != opening["frame_sha256"]:
                        errors.append(
                            f"{clip_ids[i]}→{clip_ids[i + 1]}: FRAME_HASH_MISMATCH"
                        )
        return errors

    # --- Summary ---

    def manifest_summary(self) -> dict[str, Any]:
        with self._tx() as c:
            total = c.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
            by_status = {}
            for row in c.execute(
                "SELECT status, COUNT(*) as cnt FROM assets GROUP BY status"
            ).fetchall():
                by_status[row["status"]] = row["cnt"]
            voice_total = c.execute("SELECT COUNT(*) FROM voice_slots").fetchone()[0]
            voice_filled = c.execute(
                "SELECT COUNT(*) FROM voice_slots WHERE status='filled'"
            ).fetchone()[0]
            anchor_total = c.execute(
                "SELECT COUNT(*) FROM continuity_anchors"
            ).fetchone()[0]
        return {
            "total_assets": total,
            "by_status": by_status,
            "voice_slots": {"total": voice_total, "filled": voice_filled},
            "continuity_anchors": anchor_total,
        }

    def close(self):
        pass

    def _row_to_entry(self, row: sqlite3.Row) -> AssetEntry:
        return AssetEntry(
            asset_id=row["asset_id"],
            clip_id=row["clip_id"],
            asset_type=AssetType(row["asset_type"]),
            version=row["version"],
            status=AssetStatus(row["status"]),
            provider_id=row["provider_id"],
            file_path=row["file_path"],
            content_hash=row["content_hash"],
            metadata=json.loads(row["metadata"]),
            created_at=row["created_at"],
            replaced_by=row["replaced_by"],
        )
