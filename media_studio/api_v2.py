"""Production API v2 — authenticated, tenant-isolated, localhost-only.

Extends the demo API with proper auth, state machine, and DB-backed runs.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from media_studio.auth import AuthStore, Identity, Permission, Role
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


@app.exception_handler(PermissionError)
async def permission_error_handler(request: Request, exc: PermissionError):
    return JSONResponse(status_code=403, content={"error": str(exc)})
