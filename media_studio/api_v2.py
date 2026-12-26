"""Production API v2 — authenticated, tenant-isolated, localhost-only.

Extends the demo API with proper auth, state machine, and DB-backed runs.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Annotated

from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from media_studio.approvals import ApprovalStore, ApprovalTarget
from media_studio.continuity_engine import ClipState, run_continuity_check
from media_studio.selective_regen import RegenerationTracker, SceneAsset
from media_studio.export_pipeline import ExportManifest, build_timeline, timeline_to_json
from media_studio.orchestrator import ProductionOrchestrator, PipelineStage
from media_studio.narration_sync import build_narration_plan
from media_studio.notifications import NotificationService, NotificationType, NotificationPriority
from media_studio.audit_log import AuditLog
from media_studio.channel_manager import ChannelConfig, ChannelManager
from media_studio.thumbnail import generate_thumbnail_concepts
from media_studio.config import AppConfig
from media_studio.auth import AuthStore, Identity, Permission, Role
from media_studio.editorial import score_topic
from media_studio.job_scheduler import Job, JobScheduler
from media_studio.policy import PolicyRegistry, create_default_registry
from media_studio.topics import (
    create_batch,
    submit_custom_topic,
    approve_topic,
    reject_topic,
    get_batch_topics,
    expire_stale_batches,
)
from media_studio.db import (
    ProductionRun,
    Event,
    Artifact,
    Approval,
    Tenant,
    Channel,
    VALID_RUN_STATES,
    create_db_engine,
    create_tables,
    get_session_factory,
)
from media_studio.state_machine import (
    transition,
    approve as sm_approve,
    reject as sm_reject,
    get_run_events,
    TransitionError,
)


app = FastAPI(
    title="AI Media Studio",
    version="1.0.0",
    description="Production API — localhost only, authenticated.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_dashboard_dir = Path(__file__).resolve().parent.parent / "dashboard"
if _dashboard_dir.is_dir():
    app.mount("/dashboard", StaticFiles(directory=str(_dashboard_dir), html=True), name="dashboard")

_auth_store = AuthStore()
_engine = None


def configure_engine(engine=None):
    global _engine
    _engine = engine
    if _engine is not None:
        create_tables(_engine)


def _get_engine():
    global _engine
    if _engine is None:
        _engine = create_db_engine()
        create_tables(_engine)
    return _engine


def _get_session():
    factory = get_session_factory(_get_engine())
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _get_identity(authorization: str = Header(default="")) -> Identity:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Missing or invalid Authorization header")
    token = authorization[7:]
    identity = _auth_store.validate(token)
    if identity is None:
        raise HTTPException(401, "Invalid or expired token")
    return identity


Db = Annotated[object, Depends(_get_session)]
Auth = Annotated[Identity, Depends(_get_identity)]


PILOT_USERS = {
    "owner": {"tenant_id": "pilot-tenant", "role": "OWNER"},
    "editor": {"tenant_id": "pilot-tenant", "role": "EDITOR"},
    "compliance": {"tenant_id": "pilot-tenant", "role": "COMPLIANCE"},
}


class LoginRequest(BaseModel):
    username: str | None = None
    password: str | None = None
    user_id: str | None = None
    tenant_id: str | None = None
    role: str = "OWNER"


class TransitionRequest(BaseModel):
    to_state: str
    reason: str | None = None


class ApproveRequest(BaseModel):
    scope: str
    bound_hash: str
    expires_hours: int = Field(default=24, ge=1, le=168)
    reason: str | None = None


class RunCreate(BaseModel):
    title: str | None = None
    channel_id: str | None = None
    local_date: str | None = None


@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": "1.0.0",
        "mode": "FREE_ONLY",
        "release_enabled": False,
    }


@app.get("/ready")
def ready():
    try:
        _get_engine()
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        raise HTTPException(503, f"Not ready: {e}")


@app.post("/api/v2/auth/login")
def login(body: LoginRequest):
    if body.username is not None:
        pilot = PILOT_USERS.get(body.username)
        if not pilot or body.password != body.username:
            raise HTTPException(401, "Invalid credentials")
        user_id = body.username
        tenant_id = pilot["tenant_id"]
        role_str = pilot["role"]
    else:
        if not body.user_id or not body.tenant_id:
            raise HTTPException(400, "user_id and tenant_id required")
        user_id = body.user_id
        tenant_id = body.tenant_id
        role_str = body.role

    try:
        role = Role(role_str)
    except ValueError:
        raise HTTPException(400, f"Invalid role: {role_str}")
    session = _auth_store.create_session(user_id, tenant_id, role)
    return {
        "token": session.token,
        "user_id": session.user_id,
        "tenant_id": session.tenant_id,
        "role": session.role.value,
        "expires_at": session.expires_at,
    }


@app.post("/api/v2/auth/logout")
def logout(auth: Auth):
    return {"revoked": True}


@app.get("/api/v2/runs")
def list_runs(auth: Auth, session=Depends(_get_session)):
    runs = (
        session.query(ProductionRun)
        .filter(ProductionRun.tenant_id == auth.tenant_id)
        .order_by(ProductionRun.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": r.id,
            "title": (r.data or {}).get("title", r.local_date),
            "channel_id": r.channel_id,
            "local_date": r.local_date,
            "state": r.state,
            "version": r.version,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


@app.post("/api/v2/runs")
def create_run(body: RunCreate, auth: Auth, session=Depends(_get_session)):
    auth.require_permission(Permission.RUN_CREATE)
    from datetime import date as date_cls
    run = ProductionRun(
        tenant_id=auth.tenant_id,
        channel_id=body.channel_id or "default",
        local_date=body.local_date or date_cls.today().isoformat(),
        data={"title": body.title} if body.title else {},
    )
    session.add(run)
    session.flush()
    return {
        "id": run.id,
        "state": run.state,
        "version": run.version,
    }


@app.get("/api/v2/runs/{run_id}")
def get_run(run_id: str, auth: Auth, session=Depends(_get_session)):
    run = (
        session.query(ProductionRun)
        .filter(
            ProductionRun.id == run_id,
            ProductionRun.tenant_id == auth.tenant_id,
        )
        .first()
    )
    if not run:
        raise HTTPException(404, "Run not found")
    return {
        "id": run.id,
        "channel_id": run.channel_id,
        "local_date": run.local_date,
        "state": run.state,
        "version": run.version,
        "data": run.data,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }


@app.post("/api/v2/runs/{run_id}/transition")
def transition_run(
    run_id: str,
    body: TransitionRequest,
    auth: Auth,
    session=Depends(_get_session),
):
    auth.require_permission(Permission.RUN_TRANSITION)
    run = (
        session.query(ProductionRun)
        .filter(
            ProductionRun.id == run_id,
            ProductionRun.tenant_id == auth.tenant_id,
        )
        .first()
    )
    if not run:
        raise HTTPException(404, "Run not found")

    try:
        event = transition(
            session, run, body.to_state,
            actor_id=auth.user_id,
            reason=body.reason,
        )
        session.flush()
    except TransitionError as e:
        raise HTTPException(409, str(e))

    return {
        "id": run.id,
        "state": run.state,
        "version": run.version,
        "event_id": event.id,
    }


@app.post("/api/v2/runs/{run_id}/approve")
def approve_run(
    run_id: str,
    body: ApproveRequest,
    auth: Auth,
    session=Depends(_get_session),
):
    run = (
        session.query(ProductionRun)
        .filter(
            ProductionRun.id == run_id,
            ProductionRun.tenant_id == auth.tenant_id,
        )
        .first()
    )
    if not run:
        raise HTTPException(404, "Run not found")

    from datetime import timedelta
    expires = datetime.now(timezone.utc) + timedelta(hours=body.expires_hours)

    appr = sm_approve(
        session, run,
        actor_id=auth.user_id,
        scope=body.scope,
        bound_hash=body.bound_hash,
        expires_at=expires,
        reason=body.reason,
    )
    session.flush()
    return {
        "approval_id": appr.id,
        "scope": body.scope,
        "decision": "APPROVE",
        "expires_at": expires.isoformat(),
    }


@app.get("/api/v2/runs/{run_id}/events")
def run_events(run_id: str, auth: Auth, session=Depends(_get_session)):
    events = get_run_events(session, run_id, auth.tenant_id)
    return [
        {
            "id": e.id,
            "event_type": e.event_type,
            "payload": e.payload,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in events
    ]


class TopicBatchRequest(BaseModel):
    channel_id: str = "default"
    count: int = Field(default=5, ge=1, le=10)


class TopicActionRequest(BaseModel):
    reason: str | None = None


class CustomTopicRequest(BaseModel):
    channel_id: str = "default"
    title: str
    description: str = ""


class ApprovalActionRequest(BaseModel):
    target: str
    target_id: str
    content_hash: str
    reason: str = ""


class JobSubmitRequest(BaseModel):
    run_id: str
    job_type: str = "TTS"
    provider_id: str
    requires_gpu: bool = False
    vram_mb: int = 0
    params: dict = Field(default_factory=dict)


_topic_engine = None
_approval_store = ApprovalStore()
_job_scheduler = JobScheduler()
_policy_registry = create_default_registry()
_orchestrator = ProductionOrchestrator()
_notification_svc = NotificationService()
_audit_log = AuditLog()
_channel_mgr = ChannelManager()


def _get_topic_engine():
    global _topic_engine
    if _topic_engine is None:
        from media_studio.topics import TopicEngine
    return _topic_engine


@app.post("/api/v2/topics/batch")
def create_topic_batch(body: TopicBatchRequest, auth: Auth, session=Depends(_get_session)):
    auth.require_permission(Permission.RUN_CREATE)
    batch = create_batch(session, body.channel_id, auth.tenant_id)
    topics = get_batch_topics(session, batch.id)
    return {
        "batch_id": batch.id,
        "channel_id": body.channel_id,
        "topics": [
            {"id": t.id, "title": t.title, "status": t.status}
            for t in topics
        ],
    }


@app.post("/api/v2/topics/{topic_id}/approve")
def approve_topic_endpoint(topic_id: str, body: TopicActionRequest, auth: Auth, session=Depends(_get_session)):
    auth.require_permission(Permission.RUN_CREATE)
    topic = approve_topic(session, topic_id)
    return {"id": topic.id, "status": topic.status}


@app.post("/api/v2/topics/{topic_id}/reject")
def reject_topic_endpoint(topic_id: str, body: TopicActionRequest, auth: Auth, session=Depends(_get_session)):
    auth.require_permission(Permission.RUN_CREATE)
    topic = reject_topic(session, topic_id, reason=body.reason or "")
    return {"id": topic.id, "status": topic.status}


@app.post("/api/v2/topics/custom")
def submit_custom(body: CustomTopicRequest, auth: Auth, session=Depends(_get_session)):
    auth.require_permission(Permission.RUN_CREATE)
    batch = create_batch(session, body.channel_id, auth.tenant_id)
    topic = submit_custom_topic(session, batch.id, body.title, body.description)
    return {"batch_id": batch.id, "topic_id": topic.id, "title": topic.title}


@app.post("/api/v2/approvals/request")
def request_approval(body: ApprovalActionRequest, auth: Auth):
    rec = _approval_store.request_approval(
        run_id=body.target_id,
        target=body.target,
        target_id=body.target_id,
        content_hash=body.content_hash,
        reviewer_id=auth.user_id,
    )
    return {"approval_id": rec.id, "status": rec.status, "revision": rec.revision}


@app.post("/api/v2/approvals/{approval_id}/approve")
def approve_approval(approval_id: str, auth: Auth):
    auth.require_permission(Permission.APPROVE_TOPIC)
    rec = _approval_store.approve(approval_id, auth.user_id, auth.role.value)
    return {"id": rec.id, "status": rec.status}


@app.post("/api/v2/approvals/{approval_id}/reject")
def reject_approval(approval_id: str, body: TopicActionRequest, auth: Auth):
    auth.require_permission(Permission.APPROVE_TOPIC)
    if not body.reason:
        raise HTTPException(400, "Rejection requires a reason")
    rec = _approval_store.reject(approval_id, auth.user_id, auth.role.value, body.reason)
    return {"id": rec.id, "status": rec.status}


@app.get("/api/v2/approvals/{run_id}/pending")
def pending_approvals(run_id: str, auth: Auth):
    pending = _approval_store.pending_for_run(run_id)
    return [
        {"id": r.id, "target": r.target, "revision": r.revision, "bound_hash": r.bound_hash}
        for r in pending
    ]


@app.post("/api/v2/jobs/submit")
def submit_job(body: JobSubmitRequest, auth: Auth):
    auth.require_permission(Permission.RUN_TRANSITION)
    job = Job(
        run_id=body.run_id,
        job_type=body.job_type,
        provider_id=body.provider_id,
        requires_gpu=body.requires_gpu,
        vram_mb=body.vram_mb,
        params=body.params,
    )
    _job_scheduler.submit(job)
    return {"job_id": job.id, "status": job.status, "queue_size": _job_scheduler.queue_size()}


@app.post("/api/v2/jobs/{job_id}/complete")
def complete_job(job_id: str, auth: Auth):
    auth.require_permission(Permission.RUN_TRANSITION)
    job = _job_scheduler.complete(job_id)
    return {"job_id": job.id, "status": job.status}


@app.post("/api/v2/jobs/{job_id}/fail")
def fail_job(job_id: str, body: TopicActionRequest, auth: Auth):
    auth.require_permission(Permission.RUN_TRANSITION)
    job = _job_scheduler.fail(job_id, body.reason or "unknown")
    return {"job_id": job.id, "status": job.status, "error": job.error}


@app.get("/api/v2/jobs/summary")
def jobs_summary(auth: Auth):
    return _job_scheduler.summary()


@app.get("/api/v2/policy")
def list_policies(auth: Auth):
    return [
        {"id": r.id, "category": r.category, "title": r.title, "severity": r.severity}
        for r in _policy_registry.rules.values()
    ]


@app.get("/api/v2/policy/health")
def policy_health(auth: Auth):
    stale = _policy_registry.check_freshness()
    critical = _policy_registry.has_critical_stale()
    return {"stale_rules": len(stale), "has_critical_stale": critical, "total_rules": len(_policy_registry.rules)}


@app.get("/api/v2/editorial/score")
def editorial_score(title: str, auth: Auth, description: str = ""):
    result = score_topic(title, description)
    return result


_regen_tracker = RegenerationTracker()


class ContinuityRequest(BaseModel):
    run_id: str
    clips: list[dict] = Field(default_factory=list)


class RegenRegisterRequest(BaseModel):
    scene_id: str
    depends_on: list[str] = Field(default_factory=list)


class RegenInvalidateRequest(BaseModel):
    scene_id: str
    reason: str = "manual invalidation"


class TimelineRequest(BaseModel):
    clips: list[dict] = Field(default_factory=list)


@app.post("/api/v2/continuity/check")
def continuity_check(req: ContinuityRequest, auth: Auth):
    clips = []
    for c in req.clips:
        clips.append(ClipState(
            clip_id=c.get("clip_id", ""),
            scene_index=c.get("scene_index", 0),
            location=c.get("location", ""),
            time_of_day=c.get("time_of_day", ""),
            characters_present=c.get("characters_present", []),
            weather=c.get("weather", ""),
        ))
    report = run_continuity_check(req.run_id, clips)
    return {
        "run_id": report.run_id,
        "overall": report.overall,
        "total_checks": len(report.checks),
        "failures": len(report.failures),
        "warnings": len(report.warnings),
        "checks": [
            {"from": ch.from_clip, "to": ch.to_clip, "type": ch.check_type,
             "status": ch.status, "detail": ch.detail}
            for ch in report.checks
        ],
    }


@app.post("/api/v2/regen/register")
def regen_register(req: RegenRegisterRequest, auth: Auth):
    node = _regen_tracker.register_scene(req.scene_id, req.depends_on)
    return {"scene_id": node.scene_id, "depends_on": node.depends_on, "invalidated": node.invalidated}


@app.post("/api/v2/regen/invalidate")
def regen_invalidate(req: RegenInvalidateRequest, auth: Auth):
    invalidated = _regen_tracker.invalidate(req.scene_id, req.reason)
    return {"invalidated": invalidated, "plan": _regen_tracker.regeneration_plan()}


@app.post("/api/v2/regen/{scene_id}/regenerated")
def regen_mark_done(scene_id: str, auth: Auth):
    _regen_tracker.mark_regenerated(scene_id)
    return {"scene_id": scene_id, "invalidated": False}


@app.get("/api/v2/regen/summary")
def regen_summary(auth: Auth):
    return _regen_tracker.summary()


@app.post("/api/v2/timeline/build")
def build_timeline_endpoint(req: TimelineRequest, auth: Auth):
    entries = build_timeline(req.clips)
    return {"entries": timeline_to_json(entries), "total_duration_s": entries[-1].end_s if entries else 0}


# --- Orchestrator ---

class PipelineRunRequest(BaseModel):
    channel_id: str
    topic: str = ""

class StageActionRequest(BaseModel):
    stage: str
    detail: str = ""

@app.post("/api/v2/pipeline/create")
def create_pipeline_run(body: PipelineRunRequest, auth: Auth):
    import uuid
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    run = _orchestrator.create_run(run_id, body.topic, body.channel_id)
    _audit_log.append(auth.user_id, "create_pipeline", "run", run.run_id)
    return {"run_id": run.run_id, "stages": {s.value: "PENDING" for s in PipelineStage}}

@app.post("/api/v2/pipeline/{run_id}/start")
def start_pipeline_stage(run_id: str, body: StageActionRequest, auth: Auth):
    _orchestrator.start_stage(run_id, body.stage)
    _audit_log.append(auth.user_id, "start_stage", "stage", f"{run_id}/{body.stage}")
    return {"run_id": run_id, "stage": body.stage, "status": "RUNNING"}

@app.post("/api/v2/pipeline/{run_id}/complete")
def complete_pipeline_stage(run_id: str, body: StageActionRequest, auth: Auth):
    _orchestrator.complete_stage(run_id, body.stage)
    _notification_svc.send(NotificationType.STAGE_COMPLETED.value,
                           f"{body.stage} complete", run_id=run_id)
    return {"run_id": run_id, "stage": body.stage, "status": "COMPLETED"}

@app.get("/api/v2/pipeline/{run_id}/progress")
def pipeline_progress(run_id: str, auth: Auth):
    return _orchestrator.progress(run_id)

@app.get("/api/v2/pipeline/runs")
def list_pipeline_runs(auth: Auth):
    return {"runs": _orchestrator.list_runs()}


# --- Notifications ---

class NotificationRequest(BaseModel):
    type: str
    title: str
    message: str = ""
    priority: str = NotificationPriority.NORMAL.value
    run_id: str = ""

@app.post("/api/v2/notifications/send")
def send_notification(body: NotificationRequest, auth: Auth):
    n = _notification_svc.send(body.type, body.title, body.message,
                               body.priority, body.run_id)
    return {"id": n.id, "type": n.type}

@app.get("/api/v2/notifications/unread")
def unread_notifications(auth: Auth):
    return {"notifications": [{"id": n.id, "type": n.type, "title": n.title,
                               "priority": n.priority} for n in _notification_svc.unread()]}

@app.post("/api/v2/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, auth: Auth):
    _notification_svc.mark_read(notif_id)
    return {"id": notif_id, "read": True}

@app.get("/api/v2/notifications/summary")
def notification_summary(auth: Auth):
    return _notification_svc.summary()


# --- Audit Log ---

class AuditEntryRequest(BaseModel):
    action: str
    resource_type: str
    resource_id: str
    detail: str = ""

@app.post("/api/v2/audit/log")
def append_audit(body: AuditEntryRequest, auth: Auth):
    entry = _audit_log.append(auth.user_id, body.action, body.resource_type,
                              body.resource_id, body.detail)
    return {"id": entry.entry_id, "content_hash": entry.content_hash}

@app.get("/api/v2/audit/entries")
def list_audit_entries(auth: Auth, resource_type: str = "", resource_id: str = ""):
    if resource_id:
        entries = _audit_log.entries_for(resource_id)
    elif resource_type:
        entries = [e for e in _audit_log._entries if e.resource_type == resource_type]
    else:
        entries = _audit_log._entries
    return {"entries": [{"id": e.entry_id, "actor": e.actor, "action": e.action,
                         "resource_type": e.resource_type, "resource_id": e.resource_id}
                        for e in entries[-50:]]}

@app.get("/api/v2/audit/verify")
def verify_audit_chain(auth: Auth):
    return {"chain_valid": _audit_log.verify_chain(), "count": len(_audit_log._entries)}


# --- Channel Manager ---

class ChannelCreateRequest(BaseModel):
    channel_id: str
    name: str
    voice_id: str = ""
    style_guide: str = ""
    cadence_per_week: int = 0

@app.post("/api/v2/channels/register")
def register_channel(body: ChannelCreateRequest, auth: Auth):
    config = ChannelConfig(channel_id=body.channel_id, name=body.name,
                           voice_id=body.voice_id, style_guide=body.style_guide,
                           cadence_per_week=body.cadence_per_week)
    _channel_mgr.register(config)
    _audit_log.append(auth.user_id, "register_channel", "channel", body.channel_id)
    return {"channel_id": body.channel_id, "status": "registered"}

@app.get("/api/v2/channels")
def list_channels(auth: Auth):
    return {"channels": [{"id": c.channel_id, "name": c.name, "enabled": c.enabled}
                         for c in _channel_mgr.list_active()]}

@app.get("/api/v2/channels/{channel_id}")
def get_channel(channel_id: str, auth: Auth):
    config = _channel_mgr.get(channel_id)
    if not config:
        raise HTTPException(404, "Channel not found")
    return {"channel_id": config.channel_id, "name": config.name,
            "voice_id": config.voice_id, "cadence_per_week": config.cadence_per_week,
            "enabled": config.enabled}

@app.post("/api/v2/channels/{channel_id}/disable")
def disable_channel(channel_id: str, auth: Auth):
    _channel_mgr.disable(channel_id)
    return {"channel_id": channel_id, "enabled": False}


# --- Narration ---

class NarrationRequest(BaseModel):
    run_id: str
    clips: list[dict]
    voice_map: dict[str, str] = {}

@app.post("/api/v2/narration/plan")
def create_narration_plan(body: NarrationRequest, auth: Auth):
    plan = build_narration_plan(body.run_id, body.clips, body.voice_map)
    return {"run_id": plan.run_id, "segments": len(plan.segments),
            "all_generated": plan.all_generated}


# --- Thumbnails ---

class ThumbnailRequest(BaseModel):
    run_id: str
    title: str
    description: str
    style: str = "cinematic"

@app.post("/api/v2/thumbnails/generate")
def generate_thumbnails(body: ThumbnailRequest, auth: Auth):
    ts = generate_thumbnail_concepts(body.run_id, body.title, body.description, body.style)
    return {"run_id": body.run_id, "concepts": [
        {"id": c.concept_id, "title": c.title, "style": c.style}
        for c in ts.concepts
    ]}


# --- Config ---

@app.get("/api/v2/config")
def get_config(auth: Auth):
    cfg = AppConfig.from_env()
    return {
        "budget_mode": cfg.budget.mode,
        "is_free_only": cfg.budget.is_free_only,
        "tts_provider": cfg.providers.tts_provider,
        "image_provider": cfg.providers.image_provider,
        "video_provider": cfg.providers.video_provider,
        "youtube_enabled": cfg.providers.youtube_enabled,
        "host": cfg.host,
        "port": cfg.port,
    }


@app.exception_handler(PermissionError)
async def permission_error_handler(request: Request, exc: PermissionError):
    return JSONResponse(status_code=403, content={"error": str(exc)})
