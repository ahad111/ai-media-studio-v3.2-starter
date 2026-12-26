# Session handover

## Session metadata
- Session ID: 2026-12-26-M01-M10-build-cont
- Date: 2026-12-26
- Milestone: M01–M10 full platform build
- Work packet: PostgreSQL wired, security expanded, demo pipeline verified
- Branch: main
- Commit: a1e7bc1 (PostgreSQL 17 wired: migrations, dotenv, demo verified)
- Previous commits this session: 71299d0, a1e7bc1

## Current state

### Test results
- **1109 tests total, 0 failures, 5 skipped**
- 387 new tests total across sessions (722→1109)
- 46 modules, 57 test files, 52 API routes

### Infrastructure
- **PostgreSQL 17.12** running as Windows service (direct install, no Docker)
- 14 tables via Alembic migrations (tenants, channels, production_runs, artifacts, approvals, events, agent_jobs, budget_scopes, audit_entries, notifications, pipeline_runs, channel_configs, thumbnails, alembic_version)
- Pilot tenant + stallion channel seeded
- psycopg3 3.3.11, python-dotenv installed
- .env with DATABASE_URL=postgresql://postgres:postgres@localhost/media_studio
- FFmpeg 9.1-full_build on PATH
- PyTorch 2.14.1+cu126, CUDA 12.6

### Modules built (all milestones):
- **M01**: Auth/RBAC, state machine, DB/ORM, API v2 (52 routes), dashboard (6 tabs), docker-compose, channel manager, audit log, notifications, task queue, config, Alembic migrations (2)
- **M02**: Topic batch engine, editorial scoring, approval workflow, n8n workflows (inactive)
- **M03a**: Claims ledger, originality engine, research sources
- **M03b**: Character bible, script engine, storyboard, location bible
- **M04**: edge-tts adapter, FLUX.1 adapter (blocked on RAM), placeholder image/video adapters, narration sync, provider routing
- **M05**: Continuity engine, selective regeneration, export pipeline, production orchestrator, vertical 9:16 variant, thumbnail generation
- **M06a**: Policy registry (8 rules, freshness tracking)
- **M06b**: Release gate (10-check deterministic), QA compliance
- **M07a**: SEO engine, release manifest, packaging
- **M07b**: YouTube adapter (mock, disabled, private-first)
- **M08**: Analytics engine, learning engine, cost tracking
- **M09**: 43 PRD acceptance tests, 34 security tests, 7 performance tests, 13 integration tests

### API running
- `python -m uvicorn media_studio.api_v2:app --host 127.0.0.1 --port 8000`
- Dashboard: http://127.0.0.1:8000/dashboard
- Swagger docs: http://127.0.0.1:8000/docs
- Backend: PostgreSQL (via DATABASE_URL in .env)
- Demo: `python scripts/demo_pipeline.py` (runs 8-stage pipeline)

## Blockers (hardware/admin only)
1. **32GB RAM upgrade** — all diffusion models (FLUX.1, SD, FramePack) crash with 3.4GB free RAM
2. **Docker Desktop** — needs WSL2 first: `wsl --install` from admin PowerShell + reboot, then Docker Desktop will work
3. **YouTube OAuth** — needs explicit owner authorization for real upload
4. **RLS policies** — PostgreSQL row-level security not yet configured (tenants share schema)

## What's remaining
1. **WSL2 install** → `wsl --install` (admin) + reboot → Docker Desktop → n8n, Valkey
2. **RLS policies** on PostgreSQL tables for tenant isolation
3. **32GB RAM upgrade** → FLUX.1 + FramePack real media generation
4. **YouTube OAuth setup** → real private upload
5. **Independent QA review** (Prompt 19)
6. **M10 pilot**: produce 1 real video, private upload

## Resume instructions
1. Read CLAUDE.md, this handover, tracking files
2. Run `python -m unittest discover -s tests -v` — expect 1109 total, 1104 pass, 5 skip
3. API: `python -m uvicorn media_studio.api_v2:app --host 127.0.0.1 --port 8000`
4. Demo: `python scripts/demo_pipeline.py`
5. PostgreSQL running: `psql -U postgres -d media_studio` (password: postgres)
6. FLUX.1 / diffusion models BLOCKED until 32GB RAM upgrade
7. Docker Desktop needs WSL2: `wsl --install` + reboot
8. Keep FREE_ONLY, $0 caps, no publishing
9. CAVEMAN MODE: full level active
10. MANDATORY: update tracking after each work block
11. MANDATORY: 95% context hold and handover
12. MANDATORY: blockers first
