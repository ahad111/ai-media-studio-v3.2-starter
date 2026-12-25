"""Single-user local demo: explicit synthetic fixtures, transactional approvals, durable artifacts."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, date, timezone
from pathlib import Path
from typing import Any
from media_studio.continuity import DURATION_QUESTION, duration_profile, split_timeline

DISCLAIMER = "MOCK FIXTURE — NOT RESEARCHED, NOT FOR PUBLICATION"
TOPICS = [
    "How to compare AI testing agents fairly",
    "Understanding API test reliability",
    "What makes a software automation framework maintainable?",
    "Designing an experiment to evaluate AI coding assistants",
    "How cloud services support business software",
]

class StudioError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()

def text_field(value: str, label: str, max_len: int = 300) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > max_len:
        raise StudioError("INVALID_INPUT", f"{label} must have 1–{max_len} characters")
    return value.strip()

class Studio:
    def __init__(self, db_path: str | Path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS runs (
              id TEXT PRIMARY KEY, local_date TEXT NOT NULL UNIQUE,
              state TEXT NOT NULL, version INTEGER NOT NULL,
              data TEXT NOT NULL, created_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS events (
              seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL REFERENCES runs(id),
              kind TEXT NOT NULL, at TEXT NOT NULL, details TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS decisions (
              run_id TEXT NOT NULL REFERENCES runs(id), revision INTEGER NOT NULL,
              action TEXT NOT NULL, request_hash TEXT NOT NULL, at TEXT NOT NULL,
              PRIMARY KEY(run_id, revision))""")

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    @staticmethod
    def _view(r: sqlite3.Row) -> dict:
        return {"id": r["id"], "local_date": r["local_date"], "state": r["state"],
                "version": r["version"], "created_at": r["created_at"], **json.loads(r["data"])}

    @staticmethod
    def _row(c, run_id):
        r = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if not r:
            raise StudioError("NOT_FOUND", "Unknown run")
        return r

    @staticmethod
    def _event(c, run_id, kind, details):
        c.execute("INSERT INTO events(run_id,kind,at,details) VALUES(?,?,?,?)",
                  (run_id,kind,now(),canonical(details)))

    @staticmethod
    def _require(r, expected_version, states):
        if r["version"] != expected_version:
            raise StudioError("STALE_VERSION", "Reload the run before making a decision")
        if r["state"] not in states:
            raise StudioError("INVALID_STATE", "Action is not allowed in this state")

    def _update(self, c, row, state, data, kind, details):
        new_version = row["version"] + 1
        c.execute("UPDATE runs SET state=?,version=?,data=? WHERE id=? AND version=?",
                  (state,new_version,canonical(data),row["id"],row["version"]))
        self._event(c,row["id"],kind,details)
        return self._view(self._row(c,row["id"]))

    @staticmethod
    def _proposals(batch: int) -> list[dict]:
        if batch == 1:
            titles = TOPICS
        else:
            titles = [f"Alternative mock angle {batch}: {title}" for title in reversed(TOPICS)]
        return [{"id": f"b{batch}-t{i}", "title": t, "source_status": "NOT_RESEARCHED",
                 "rpm": None, "score": None, "fixture": True} for i,t in enumerate(titles,1)]

    def create_batch(self, local_date: str) -> dict:
        try:
            parsed = date.fromisoformat(local_date)
            if parsed.isoformat() != local_date:
                raise ValueError
        except (TypeError, ValueError):
            raise StudioError("INVALID_INPUT", "Use YYYY-MM-DD") from None
        with self.tx() as c:
            r = c.execute("SELECT * FROM runs WHERE local_date=?", (local_date,)).fetchone()
            if r:
                return self._view(r)
            rid = str(uuid.uuid4())
            topics = self._proposals(1)
            data = {"mode":"MOCK","disclaimer":DISCLAIMER,"batch_number":1,
                    "proposals":topics,"proposal_hash":digest(topics),
                    "approval":None,"artifacts":None,"release_allowed":False,"duration_question":DURATION_QUESTION}
            c.execute("INSERT INTO runs VALUES(?,?,?,?,?,?)",
                      (rid,local_date,"WAIT_TOPIC",1,canonical(data),now()))
            self._event(c,rid,"TOPICS_CREATED",{"fixture":True})
            return self._view(self._row(c,rid))

    def get(self, run_id: str) -> dict:
        with self.tx() as c:
            return self._view(self._row(c,run_id))

    def list_runs(self) -> list[dict]:
        with self.tx() as c:
            return [self._view(r) for r in c.execute("SELECT * FROM runs ORDER BY created_at DESC")]

    def events(self, run_id: str) -> list[dict]:
        with self.tx() as c:
            self._row(c,run_id)
            return [{"seq":r["seq"],"kind":r["kind"],"at":r["at"],"details":json.loads(r["details"])}
                    for r in c.execute("SELECT * FROM events WHERE run_id=? ORDER BY seq",(run_id,))]

    def decide(self, run_id: str, expected_version: int, proposal_hash: str,
               action: str, topic_id: str | None = None, custom_subject: str | None = None,
               owner_angle: str | None = None, *, target_duration_ms: int | None = None, preferred_clip_ms: int | None = None, actor: str = "LOCAL_DEMO_USER_UNVERIFIED") -> dict:
        if action not in {"approve","reject_all","cancel"}:
            raise StudioError("INVALID_INPUT","Unknown decision")
        if owner_angle is not None:
            owner_angle = text_field(owner_angle,"owner_angle",1000)
        if action == "approve":
            if (topic_id is None) == (custom_subject is None):
                raise StudioError("INVALID_INPUT","Select exactly one topic ID or custom subject")
            if custom_subject is not None:
                custom_subject = text_field(custom_subject,"custom_subject")
        elif any(v is not None for v in (topic_id,custom_subject,owner_angle)):
            raise StudioError("INVALID_INPUT","Reject/cancel cannot include approval inputs")
        profile=None
        if action=="approve":
            try: profile=duration_profile(target_duration_ms,preferred_clip_ms)
            except ValueError as e: raise StudioError("DURATION_REQUIRED_OR_INVALID",str(e)) from None
        elif target_duration_ms is not None or preferred_clip_ms is not None:
            raise StudioError("INVALID_INPUT","Durations belong to approval only")
        request = {"profile":profile,"action":action,"proposal_hash":proposal_hash,"topic_id":topic_id,
                   "custom_subject":custom_subject,"owner_angle":owner_angle,"actor":actor}
        request_hash = digest(request)
        with self.tx() as c:
            r = self._row(c,run_id)
            prior = c.execute("SELECT request_hash FROM decisions WHERE run_id=? AND revision=?",
                              (run_id,expected_version)).fetchone()
            if prior:
                if prior["request_hash"] == request_hash:
                    return self._view(r)
                raise StudioError("STALE_VERSION","A different decision exists for this revision")
            self._require(r,expected_version,{"WAIT_TOPIC"})
            data=json.loads(r["data"])
            if proposal_hash != data["proposal_hash"] or proposal_hash != digest(data["proposals"]):
                raise StudioError("HASH_MISMATCH","Topic proposal revision changed")
            c.execute("INSERT INTO decisions VALUES(?,?,?,?,?)",(run_id,expected_version,action,request_hash,now()))
            if action == "cancel":
                return self._update(c,r,"CANCELLED",data,"CANCELLED",{})
            if action == "reject_all":
                batch=data["batch_number"]+1
                data.update(batch_number=batch,proposals=self._proposals(batch))
                data["proposal_hash"]=digest(data["proposals"])
                return self._update(c,r,"WAIT_TOPIC",data,"TOPICS_REJECTED",{"batch":batch})
            if custom_subject is not None:
                chosen=custom_subject
            else:
                found=next((x for x in data["proposals"] if x["id"]==topic_id),None)
                if not found:
                    raise StudioError("INVALID_INPUT","Topic is not in the approved proposal batch")
                chosen=found["title"]
            # Local demo actor is not authenticated. Do not claim actual verified identity.
            data["approval"]={"selected_subject":chosen,"owner_angle":owner_angle,
                              "owner_input_recorded":owner_angle is not None,"production_profile":profile,
                              "decision_revision":expected_version,"proposal_hash":proposal_hash,
                              "actor":actor,"at":now()}
            return self._update(c,r,"TOPIC_APPROVED",data,"TOPIC_APPROVED",{"request_hash":request_hash})

    def draft(self, run_id: str, expected_version: int) -> dict:
        with self.tx() as c:
            r=self._row(c,run_id)
            data=json.loads(r["data"])
            if r["state"]=="WAIT_REVIEW" and expected_version==r["version"]-1 and data.get("artifacts"):
                return self._view(r)
            self._require(r,expected_version,{"TOPIC_APPROVED"})
            subject=data["approval"]["selected_subject"]
            profile=data["approval"].get("production_profile")
            if not profile: raise StudioError("DURATION_REQUIRED_OR_INVALID",DURATION_QUESTION)
            clips=split_timeline(profile["target_duration_ms"],profile["preferred_clip_ms"])
            # Intentionally not a researched script. Output planning placeholders, never evidence.
            payload={
                "disclaimer":DISCLAIMER,"subject":subject,
                "research_plan":{"question":f"What can viewers learn about {subject}?",
                    "claims":[],"sources":[],"status":"NOT_EXECUTED",
                    "next":"Collect verified sources and actual evidence before drafting factual claims."},
                "original_value_plan":{"status":"NEEDS_REVIEW","proposal":"Design a real comparison or original explanation.",
                    "owner_angle":data["approval"]["owner_angle"]},
                "script_outline":["Opening question (placeholder)","Context (requires evidence)",
                    "Original analysis or demonstration (not executed)","Takeaway (not yet verified)"],
                "production_profile":profile,
                "location_bible":{"status":"NOT_APPROVED","locations":[{"id":"LOC-001","name":"Proposed logical educational setting","reference_assets":[]}],"note":"Draft placeholder only; define and approve before generation."},
                "character_bible":{"status":"NOT_APPROVED","characters":[],"note":"Decide if characters/narrator required; no character reference generated."},
                "storyboard":[{**c,"scene_id":"S01","location_id":"LOC-001",
                    "cast_tags":[],"dialogue":[],"global_style":"UNAPPROVED_PLACEHOLDER",
                    "generation_allowed":False,"boundary_frame_status":"NOT_GENERATED",
                    "theme_vibe":"Pending editorial direction",
                    "shots":[{"duration_ms":c["duration_ms"],"camera":"TBD after approved shot plan","action":"Placeholder","lighting":"TBD"}],
                    "asset_origin":"NOT_GENERATED","disclosure_review":"UNKNOWN"} for c in clips],
                "continuity_status":"NOT_VALIDATED",
                "quality":{"originality":"UNKNOWN","policy":"UNKNOWN","rights":"UNKNOWN",
                    "research":"NOT_EXECUTED","release_allowed":False}}
            data["artifacts"]={"payload":payload,"sha256":digest(payload)}
            return self._update(c,r,"WAIT_REVIEW",data,"MOCK_DRAFT_CREATED",{"sha256":data["artifacts"]["sha256"]})

    def check_release(self, run_id: str) -> dict:
        self.get(run_id)
        # The starter deliberately has no release transport or override switch.
        return {"run_id":run_id,"allowed":False,"status":"BLOCKED","reasons":[
            "MOCK_ONLY","NO_INDEPENDENT_POLICY_CHECK","NO_RIGHTS_EVIDENCE",
            "NO_RENDERED_VIDEO","NO_CONTINUITY_EVIDENCE","NO_AUTHENTICATED_RELEASE_APPROVAL","NO_YOUTUBE_INTEGRATION"]}
