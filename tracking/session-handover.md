# Session handover

## Session metadata
- Session ID: 2026-12-26-M01-M09-build
- Date: 2026-12-26
- Milestone: M01–M09 multi-milestone build
- Work packet: Full platform code build — IN PROGRESS
- Branch: main
- Commit: d5f616b (M03b location bible + M06b release gate)
- Previous session commit: 1b3fa0c (P0 environment + M01 foundation)

## Current state

### Rapid backlog (prior session): ALL COMPLETE
- R00–R11: 351 tests, FIXTURE_ONLY outcome

### This session: M01–M09 code build
- **722 tests total, 0 failures, 5 skipped**
- 371 new tests added this session across 14 new test files
- 10 commits pushed to GitHub (ahad111/ai-media-studio-v3.2-starter)

### Modules built this session:

| Module | Milestone | Tests | File |
|--------|-----------|-------|------|
| Alembic migrations (8 tables) | M01 | - | alembic/ |
| API v2 upgrades (pilot login, titles, dashboard) | M01 | 6 new | media_studio/api_v2.py |
| Owner dashboard (dark theme) | M01 | - | dashboard/index.html |
| Topic batch engine | M02 | 17 | media_studio/topics.py |
| Editorial scoring (5-criteria) | M02 | 13 | media_studio/editorial.py |
| Originality engine | M03a | 14 | media_studio/originality.py |
| Character bible | M03b | 12 | media_studio/character_gen.py |
| Script engine (3-scene THE LAST STALLION) | M03b | 15 | media_studio/script_engine.py |
| Location bible (3 locations) | M03b | 18 | media_studio/location_bible.py |
| Policy registry (8 rules) | M06a | 20 | media_studio/policy.py |
| Release gate (10-check deterministic) | M06b | 29 | media_studio/release_gate.py |
| SEO engine + release manifest | M07a | 19 | media_studio/seo.py |
| YouTube adapter (mock, private-first) | M07b | 20 | integrations/youtube_adapter.py |
| Analytics engine | M08 | 14 | media_studio/analytics.py |
| Learning engine | M08 | 10 | media_studio/learning.py |
| Production E2E tests | M09 | 12 | tests/test_production_e2e.py |
| Security tests | M09 | 22 | tests/test_security.py |

### FLUX.1 Schnell status
- Downloaded: 19.7GB (all 23 files, 3 safetensors)
- **BLOCKED**: OOMs during pipeline loading — segfault exit 139
- Cause: 16GB RAM with only 4.6GB free, model needs ~24GB to deserialize
- Workaround needed: close apps to free RAM, or use smaller model (SD 1.5)

## Test execution
- Command: `python -m unittest discover -s tests -v`
- Result: 722 total, 717 passed, 5 skipped, 0 failed
- Skipped: 4 edge-tts network (TEST_NETWORK=1), 1 FLUX GPU (TEST_GPU=1)

## Blockers
1. **FLUX.1 image generation** — OOMs on 16GB RAM + 6GB VRAM (needs 24GB+ RAM or smaller model)
2. **Docker Desktop + WSL2** — not configured, blocks PostgreSQL setup
3. **FramePack video model** — not installed yet
4. **Real media generation** — blocked by #1 and #3

## Unresolved dependencies
1. Docker Desktop + WSL2 — requires user admin install + possible reboot
2. FLUX.1 image gen — downloaded but can't load on current RAM
3. FramePack — not installed
4. Kokoro TTS — BLOCKED on Python 3.15 (replaced by edge-tts)

## Architecture decisions added
- ADR-027: M01 Alembic migration framework with 8-table production schema
- ADR-028: M01 pilot login (username/password for local demo)
- ADR-029: M02 topic batch engine with editorial scoring
- ADR-030: M03b character + location bibles for THE LAST STALLION
- ADR-031: M03b script engine with cinematic shot direction and continuity
- ADR-032: M06a policy registry (5 YouTube + 3 platform rules)
- ADR-033: M06b 10-check deterministic release gate
- ADR-034: M07b YouTube adapter disabled by default, private-first
- ADR-035: FLUX.1 OOM — 16GB RAM insufficient, needs workaround

## Exact next task
1. **Fix FLUX.1 OOM** — either close apps to free 12GB RAM, or install SD 1.5 as lighter alternative
2. **FramePack video model** — install and benchmark
3. **Docker Desktop + WSL2** — user action needed for PostgreSQL
4. Continue M04 (voice/image/video production with real models)
5. Continue M05 (timeline assembly with real assets)
6. Full M09 acceptance against 118 PRD tests
7. M10 pilot preparation

## Resume instructions
1. Read CLAUDE.md, this handover, tracking files
2. Run `python -m unittest discover -s tests -v` — expect 722 total, 717 pass, 5 skip
3. Check RAM: if >12GB free, retry FLUX.1 load. Otherwise install SD 1.5
4. Docker Desktop install for PostgreSQL (requires admin)
5. Keep FREE_ONLY, $0 caps, no publishing
6. CAVEMAN MODE: full level active
7. MANDATORY: update tracking after each work block
8. MANDATORY: 95% context hold and handover
9. MANDATORY: blockers first
