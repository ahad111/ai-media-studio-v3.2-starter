# Session Handover — AI Media Studio V3.2

## Session metadata
- Session ID: 2026-12-26-M01-M10-build-final
- Date: 2026-12-26
- Milestone: M01–M10 full platform build
- Work packet: PostgreSQL wired, RLS, security expanded, YouTube tests, demo pipeline
- Branch: main
- Latest commit: d65acaa (YouTube adapter tests: 22 tests, full upload/publish flow)
- All commits this session: 71299d0, a1e7bc1, d6495c5, 7d99f6f, d65acaa
- GitHub: https://github.com/ahad111/ai-media-studio-v3.2-starter

---

## Platform Summary

**AI Media Studio** is an autonomous YouTube production platform. It takes a topic → researches → scripts → generates media → assembles video → QA → exports → uploads (private-first).

**THE LAST STALLION** — pilot production topic: 90s cinematic fiction, wild stallion journey.

---

## Current State (what EXISTS and WORKS)

### Numbers
- **1138 tests**, 0 failures, 5 skipped (network/GPU gated)
- **47 Python modules** in `media_studio/`
- **6 integration adapters** in `integrations/`
- **61 test files** in `tests/`
- **52 API routes** on FastAPI (localhost:8000)
- **14 PostgreSQL tables** with 3 Alembic migrations
- **RLS tenant isolation** on 7 domain tables
- **Dashboard** with 6 tabs (dark theme)

### Infrastructure installed
- PostgreSQL 17.12 — running as Windows service, database `media_studio` created
- Python 3.15.3, PyTorch 2.14.1+cu126, CUDA 12.6
- FFmpeg 9.1-full_build on PATH
- psycopg3 3.3.11, python-dotenv, edge-tts 7.4.3
- FLUX.1 Schnell 19.68GB downloaded (but crashes on 16GB RAM)
- `.env` with `DATABASE_URL=postgresql://postgres:postgres@localhost/media_studio`

### Milestones built (code exists and tests pass)

| Milestone | Scope | Key modules |
|-----------|-------|-------------|
| **M01** | Foundation | db.py, auth.py, state_machine.py, api_v2.py (52 routes), dashboard/, channel_manager.py, audit_log.py, notifications.py, task_queue.py, config.py, budget.py |
| **M02** | Topics/Editorial | topics.py, editorial.py, approvals.py |
| **M03a** | Claims/Research | claims.py, originality.py, research.py, experiments.py |
| **M03b** | Creative | character_gen.py, script_engine.py, storyboard.py, location_bible.py |
| **M04** | Media adapters | edge_tts_adapter.py, flux_image_adapter.py, placeholder_image_adapter.py, placeholder_video_adapter.py, narration_sync.py, routing.py, provider_registry.py |
| **M05** | Editing/Assembly | continuity_engine.py, selective_regen.py, export_pipeline.py, orchestrator.py, vertical_variant.py, thumbnail.py, render.py |
| **M06a** | Policy | policy.py (8 rules, freshness tracking) |
| **M06b** | QA/Release | qa_compliance.py, release_gate.py (10-check deterministic) |
| **M07a** | SEO/Packaging | seo.py, packaging.py |
| **M07b** | YouTube | youtube_adapter.py (mock, disabled, private-first, publish gate) |
| **M08** | Analytics | analytics.py, learning.py |
| **M09** | Testing | 1138 tests: PRD acceptance (43), security (34), YouTube (22), RLS (7), performance (7), integration (13+), E2E (4+) |

### Key architectural decisions
- **FREE_ONLY mode** — $0 paid API budget enforced at routing/budget/config level
- **Private-first YouTube** — all uploads start `privacyStatus=private`, publish requires 3-gate approval
- **Placeholder adapters** — PIL-based images, FFmpeg zoompan videos work without AI models
- **Tenant isolation** — RLS policies on PostgreSQL, `tenant_id` on all domain tables
- **Localhost-only API** — bound to 127.0.0.1, no public exposure
- **Immutable audit log** — hash-chained entries with tamper detection

---

## BLOCKERS (3 items — all external, not code)

### 1. RAM Upgrade: 16GB → 32GB (~$50-80)
- **What**: System has 15.7GB total, ~3.4GB free when loaded
- **Impact**: ALL diffusion models crash (FLUX.1 Schnell, Stable Diffusion, FramePack)
- **Resolution**: Buy and install 32GB RAM (DDR5 laptop SO-DIMM)
- **GPU is fine**: RTX 4050 6GB VRAM sufficient for FLUX.1 Schnell
- **Workaround active**: Placeholder adapters (PIL images, FFmpeg videos) handle all structural testing
- **After upgrade**: Change `AMS_IMAGE_PROVIDER=flux-schnell` in `.env`, models already downloaded

### 2. WSL2 + Docker Desktop (admin terminal action)
- **What**: Docker Desktop installed via winget but needs WSL2 backend
- **Resolution**:
  1. Open PowerShell as Admin
  2. Run `wsl --install`
  3. Reboot PC
  4. Docker Desktop will auto-start and work
- **Impact**: Blocks n8n workflow runner, Valkey (Redis) cache
- **Note**: PostgreSQL already runs directly (no Docker needed)

### 3. YouTube OAuth (owner authorization)
- **What**: YouTube Data API v3 requires OAuth2 consent + channel verification
- **Resolution**: Owner runs OAuth consent flow in browser, adapter stores token in vault
- **Impact**: Blocks real private upload to YouTube
- **Mock adapter complete**: 22 tests cover full upload/publish flow

---

## What's Remaining (after blockers resolved)

### Immediate (no blocker)
- [ ] Independent QA review (Prompt 19 from cookbook) — 1 session
- [ ] More test coverage expansion (edge cases)
- [ ] Dashboard polish

### After RAM upgrade
- [ ] Enable FLUX.1 Schnell real image generation
- [ ] Enable FramePack real video generation (if 6GB VRAM sufficient)
- [ ] Generate real STALLION media assets
- [ ] Real continuity checks with actual frames

### After WSL2 + Docker
- [ ] Activate n8n workflows (daily topics, production pipeline)
- [ ] Spin up Valkey cache
- [ ] docker-compose full stack

### After YouTube OAuth
- [ ] Real private upload test
- [ ] Processing verification
- [ ] M10 pilot: produce 1 real video, private upload

### M10 Pilot (final milestone — needs ALL blockers resolved)
- [ ] Produce 1 complete THE LAST STALLION video with real AI media
- [ ] Private upload to authorized YouTube channel
- [ ] All compliance gates passed with real evidence
- [ ] Owner explicit acceptance

---

## How to Resume

### Step 1: Read project instructions
```
Read: CLAUDE.md
Read: tracking/session-handover.md (this file)
Read: tracking/implementation-status.json
Read: tracking/backlog.json
Read: docs/MASTER_PRD_SRS.md
```

### Step 2: Verify environment
```bash
cd E:\Projects\ai-media-studio-v3.2-starter
git status                                    # should be clean on main
python -m unittest discover -s tests -v       # expect 1138 tests, 0 fail, 5 skip
```

### Step 3: Start API
```bash
python -m uvicorn media_studio.api_v2:app --host 127.0.0.1 --port 8000
# Dashboard: http://127.0.0.1:8000/dashboard
# API docs:  http://127.0.0.1:8000/docs
```

### Step 4: Run demo pipeline
```bash
python scripts/demo_pipeline.py
# Runs 8-stage pipeline: TOPIC → RESEARCH → SCRIPT → MEDIA → ASSEMBLY → QA → EXPORT → UPLOAD
```

### Step 5: Check PostgreSQL
```bash
# PostgreSQL 17 running as Windows service
psql -U postgres -d media_studio   # password: postgres
# 14 tables, RLS on 7 tenant-scoped tables
```

### Step 6: Check blockers
```bash
# RAM: check free memory — need 32GB total for FLUX.1
# Docker: docker version — if fails, need wsl --install + reboot
# YouTube: mock only until OAuth authorized
```

---

## Mandatory Rules (carry forward EVERY session)

1. **TRACKING**: Update all tracking files after each work block
2. **95% CONTEXT**: Hold and create handover at 95% context consumption
3. **BLOCKERS FIRST**: Check/resolve blockers before moving to next packet
4. **FREE_ONLY**: $0 paid API budget — no paid API calls without explicit owner approval
5. **NO PUBLIC PUBLISH**: Private preview only until explicit owner authorization
6. **EVIDENCE REQUIRED**: No feature marked complete without test execution evidence
7. **LOCALHOST ONLY**: API bound to 127.0.0.1, no public exposure
8. **NO FABRICATION**: No fabricated research, experiments, testimonials, or engagement
9. **CAVEMAN MODE**: Full level active (terse responses, fragments OK, code/security normal)

---

## File structure (key paths)
```
media_studio/           # 47 modules — core platform
integrations/           # 6 adapters — TTS, image, video, YouTube
tests/                  # 61 test files — 1138 tests
dashboard/              # Owner dashboard (HTML/JS)
alembic/                # 3 migrations (schema + RLS)
orchestration/n8n/      # Workflow definitions (inactive)
production/config/      # Provider registry, policy registry
scripts/                # setup_db.py, demo_pipeline.py
tracking/               # implementation-status.json, session-handover.md, backlog.json
docs/                   # PRD/SRS, V3.1/V3.2 extensions, prompt cookbook
.env                    # Local config (DATABASE_URL, providers)
.env.example            # Template with all variables
```
