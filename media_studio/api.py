"""Optional unauthenticated, localhost-only demo API. No live integration."""
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from media_studio.core import Studio, StudioError, DISCLAIMER

app=FastAPI(title="AI Media Studio MOCK",version="0.3.0",description=DISCLAIMER+"; localhost only.")

def store():
    return Studio(os.getenv("AMS_DB",".local/demo.sqlite3"))

@app.exception_handler(StudioError)
async def error_handler(request: Request, exc: StudioError):
    code=404 if exc.code=="NOT_FOUND" else 409 if exc.code in {"STALE_VERSION","INVALID_STATE","HASH_MISMATCH"} else 422
    return JSONResponse(status_code=code,content={"code":exc.code,"message":str(exc)})

class Batch(BaseModel):
    local_date: str

class Decision(BaseModel):
    expected_version: int=Field(ge=1)
    proposal_hash: str
    action: str
    topic_id: str|None=None
    custom_subject: str|None=None
    owner_angle: str|None=None
    target_duration_ms: int|None=None
    preferred_clip_ms: int|None=None

class Draft(BaseModel):
    expected_version: int=Field(ge=1)

@app.get("/health")
def health():
    return {"status":"mock_ready","release_enabled":False,"warning":DISCLAIMER}

@app.post("/api/v1/demo/topic-batches")
def batch(body: Batch):
    return store().create_batch(body.local_date)

@app.get("/api/v1/demo/runs")
def runs():
    return store().list_runs()

@app.get("/api/v1/demo/runs/{run_id}")
def run(run_id: str):
    return store().get(run_id)

@app.post("/api/v1/demo/runs/{run_id}/decision")
def decision(run_id: str, body: Decision):
    return store().decide(run_id,**body.model_dump())

@app.post("/api/v1/demo/runs/{run_id}/draft")
def draft(run_id: str, body: Draft):
    return store().draft(run_id,body.expected_version)

@app.get("/api/v1/demo/runs/{run_id}/events")
def events(run_id: str):
    return store().events(run_id)

@app.get("/api/v1/demo/runs/{run_id}/release-check")
def release_check(run_id: str):
    return store().check_release(run_id)
