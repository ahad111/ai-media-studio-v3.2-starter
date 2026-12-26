# Session handover

## Session metadata
- Session ID: 2026-12-26-P0-environment
- Date: 2026-12-26
- Milestone: P0
- Work packet: P0 Environment Setup — IN PROGRESS
- Branch: main
- Commit: d38ba93 (Complete V3.2 48-hour pilot R00-R11)
- Changed files (uncommitted): integrations/edge_tts_adapter.py (NEW), integrations/flux_image_adapter.py (NEW), tests/test_edge_tts.py (NEW), tests/test_flux_image.py (NEW), tests/test_provider_registry.py (MODIFIED), production/config/provider-registry.json (MODIFIED), media_studio/provider_registry.py (MODIFIED), tracking/* (MODIFIED), output/ (generated artifacts)

## Current state
- M00 baseline review: COMPLETE (R00)
- R01 contracts freeze: COMPLETE — 16 frozen dataclasses, 7 enums, 27 tests
- R02 role registry + LangGraph: COMPLETE — 45→12 bundle mapping, production graph, checkpoint restart, 17 tests
- R03 research + claims: COMPLETE — research store, claim ledger, topic approval flow, 26 tests
- R04 storyboard: COMPLETE — 3 locations, 2 characters (@Nox, @Narrator), 9 clips, 27 shots, 9 dialogue lines, 4 scenes, 90s, 29 tests
- R05 Day 1 QA: COMPLETE — 12 E2E integration tests, full preproduction path validated, gap analysis documented
- R06 provider registry: COMPLETE — 23 providers loaded, hardware inventory, VRAM checks, route preview, 33 tests
- R07 asset pipeline: COMPLETE — asset manifest, scene replace, voice slots, continuity anchors, 40 tests
- R08 render pipeline: COMPLETE — FFmpeg test patterns, assembly, subtitles, probe, export manifest, 21 tests
- R09 QA + compliance: COMPLETE — originality, rights, disclosure, budget, continuity, render evidence, policy, release gate, 52 tests
- R10 packaging + preview: COMPLETE — thumbnail, metadata, package assembly, verification, 16 tests
- R11 final E2E + handover: COMPLETE — 12-phase pipeline, honest status, gap analysis, 10 tests
- Owner scope approved: THE LAST STALLION, 90s, 10s clips (9 clips), cinematic fiction, English, 16:9
- Mode: FREE_ONLY, $0 paid cap, no publishing
- FFmpeg: 9.1-full_build installed (R08 unblocked)
- LangGraph: 1.3.6 installed
- Expected outcome: FIXTURE_ONLY
- Day 1 (R00–R05): COMPLETE
- Day 2: R06, R07, R08, R09, R10, R11 ALL COMPLETE
- **ALL R00–R11 PACKETS COMPLETE** — FIXTURE_ONLY outcome

## Environment (verified 2026-12-25)
- OS: Windows 11 Home 10.0.26200
- CPU: 13th Gen Intel i7-13620H
- GPU: NVIDIA RTX 4050 Laptop, 6141 MiB VRAM, Compute 8.9, Driver 610.78
- RAM: 15.7 GB total
- Disk: E: 771.6 GB free
- Python: 3.15.3 (note: very new, may cause library compat issues)
- Git: 2.49.0
- FFmpeg/ffprobe: 9.1-full_build (installed via winget 2026-12-25, GPL build)
- CUDA toolkit: NOT on PATH (driver supports 8.9)

## Test execution
- Command: `python -m unittest discover -s tests -v`
- Result: 388 total, 383 passed, 5 skipped, 0 failed
- R01: 27 contract tests (test_contracts.py)
- R02: 17 orchestration tests (test_orchestration.py)
- R03: 26 research/claims tests (test_research.py)
- R04: 29 storyboard tests (test_storyboard.py)
- R05: 12 integration tests (test_integration_day1.py)
- R06: 34 provider registry tests (test_provider_registry.py) — updated for edge-tts READY
- R07: 40 asset pipeline tests (test_assets.py)
- R08: 21 render pipeline tests (test_render.py) — actual FFmpeg execution
- R09: 52 QA + compliance tests (test_qa_compliance.py) — 7 negative-path tests
- R10: 16 packaging tests (test_packaging.py) — actual FFmpeg thumbnail + package assembly
- R11: 10 final E2E tests (test_e2e_final.py) — 12-phase pipeline, honest status, gap analysis
- P0-TTS: 21 edge-tts tests (test_edge_tts.py) — 17 unit + 4 network (skipped by default)
- P0-IMG: 16 FLUX.1 tests (test_flux_image.py) — 15 unit + 1 GPU (skipped by default)
- P0-API: 3 API tests (test_api.py) — now pass (FastAPI installed)
- Skipped: 4 edge-tts network (TEST_NETWORK=1), 1 FLUX GPU (TEST_GPU=1)
- All 118 production acceptance tests: NOT_RUN

## Architecture decisions added
- ADR-012: Pilot scope (THE LAST STALLION, 90s, fixture-only)
- ADR-013: Environment snapshot
- ADR-014: VRAM strategy for future model installs
- ADR-015: FFmpeg 9.1 installed via winget
- ADR-016: R01 contract freeze — 16 dataclasses, 7 enums, 27 tests
- ADR-017: R02 role registry + LangGraph production graph, 17 tests
- ADR-018: R03 research source + claim ledger, 26 tests
- ADR-019: R04 THE LAST STALLION storyboard — 3 locs, 2 chars, 9 clips, 27 shots, 29 tests
- ADR-020: R05 Day 1 QA — full E2E path verified, gap analysis, 12 tests
- ADR-021: R06 provider registry + hardware inventory, 33 tests
- ADR-022: R07 asset pipeline — manifest, scene replace, voice slots, anchors, 40 tests
- ADR-023: R08 render pipeline — FFmpeg test patterns, assembly, probe, subtitles, 21 tests
- ADR-024: R09 QA + compliance — 8 checks, 7 negative paths, frozen dataclasses, 52 tests
- ADR-025: R10 packaging — thumbnail, metadata, package assembly, verification, 16 tests
- ADR-026: R11 final E2E — 12-phase pipeline, honest status FIXTURE_ONLY, 10 tests

## Implemented vs tested vs delivered
- Implemented: starter v0.3.0 + R01–R11 ALL COMPLETE (core, continuity, routing, budget, API stub, mock graph, frozen contracts, role registry, production graph, research store, claim ledger, storyboard engine, Day 1 E2E integration, hardware inventory, provider registry, asset pipeline, render pipeline, QA + compliance, packaging + preview, final E2E + handover)
- Tested: 348 local fixture tests pass (27 contract + 17 orchestration + 26 research + 29 storyboard + 12 integration + 33 provider + 40 assets + 21 render + 52 QA + 16 packaging + 10 final E2E)
- Delivered: NONE — no milestone delivered

## Unresolved dependencies
1. ~~FFmpeg not installed~~ — RESOLVED: 9.1-full_build installed
2. ~~No AI models installed~~ — PARTIALLY RESOLVED: edge-tts working, FLUX.1 downloading
3. ~~CUDA toolkit not on PATH~~ — RESOLVED: PyTorch 2.14.1+cu126 uses bundled CUDA 12.6
4. ~~Python 3.15.3 untested~~ — RESOLVED: torch, diffusers, transformers all work on 3.15
5. ~~API deps missing~~ — RESOLVED: FastAPI 0.168.5, Uvicorn 0.58.0 installed
6. Kokoro TTS BLOCKED on Python 3.15 (requires <3.13) — replaced by edge-tts
7. SDXL-Turbo OOM on 6GB VRAM — FLUX.1 with CPU offload is primary image model
8. Docker Desktop + WSL2 not configured yet
9. FramePack not installed yet
10. torchaudio no wheels for Python 3.15 on cu126 — not critical

## Defects
- None found in existing code
- test-evidence.json had incorrect Python version (3.12.16 → corrected to 3.15.3)
- test-evidence.json showed 0 skipped when 3 were actually skipped → corrected

## Blockers
- FLUX.1 download still running (~78% at last check) — blocks GPU benchmark
- Docker Desktop + WSL2 not configured — blocks PostgreSQL setup (M01)
- FramePack not installed — blocks video generation
- Video generation with 6GB VRAM unproven — FramePack marginal, Wan2.1 too large

## P0 environment progress
- [x] PyTorch 2.14.1+cu126 installed (CUDA 12.6, Python 3.15.3)
- [x] FastAPI 0.168.5, SQLAlchemy 2.1.10, Alembic 1.20.1, Uvicorn 0.58.0
- [x] edge-tts 7.4.3 adapter built + tested (21 tests, 1.74s/sentence, replaces Kokoro)
- [x] FLUX.1 Schnell adapter built + tested (16 unit tests pass)
- [x] diffusers 0.43.0, transformers 5.27.1, accelerate 1.16.0
- [x] HuggingFace authenticated, FLUX.1 Schnell access granted
- [x] Provider registry updated (24 providers, edge-tts READY)
- [ ] FLUX.1 Schnell model download (~12GB) — IN PROGRESS (~78%)
- [ ] FLUX.1 GPU benchmark on RTX 4050
- [ ] FramePack video model installation
- [ ] Docker Desktop + WSL2 setup
- [ ] SBOM/lockfile generation
- [ ] Git commit of P0 results

## Exact next task
**FLUX.1 download completing.** Once done: test GPU generation, benchmark, update provider registry with benchmark. Then Docker Desktop + WSL2. Then FramePack. Then commit P0 and move to M01.

## Rapid backlog status
| Packet | Status | Notes |
|---|---|---|
| R00 | COMPLETE | Scope approved, env verified, tests pass |
| R01 | COMPLETE | 16 frozen dataclasses, 7 enums, 27 tests pass |
| R02 | COMPLETE | 45→12 bundle mapping, LangGraph graph, checkpoint restart, 17 tests |
| R03 | COMPLETE | Research store + claim ledger + topic approval, 26 tests |
| R04 | COMPLETE | 3 locs, 2 chars, 9 clips, 27 shots, 90s timeline, 29 tests |
| R05 | COMPLETE | Day 1 QA — 12 E2E tests, full preproduction path, gap analysis |
| R06 | COMPLETE | Provider registry, hardware inventory, VRAM checks, 33 tests |
| R07 | COMPLETE | Asset manifest, scene replace, voice slots, anchors, 40 tests |
| R08 | COMPLETE | FFmpeg test patterns, assembly, subtitles, probe, 21 tests |
| R09 | COMPLETE | 8 compliance checks, 7 negative paths, 52 tests |
| R10 | COMPLETE | Thumbnail, metadata, package assembly, 16 tests |
| R11 | COMPLETE | 12-phase E2E pipeline, honest status, gap analysis, 10 tests |

## Resume instructions
1. Read CLAUDE.md, this handover, tracking files
2. Run `python -m unittest discover -s tests -v` to verify baseline (expect 388 total, 383 pass, 5 skip)
3. Check FLUX.1 download — if complete, run `TEST_GPU=1 python -m unittest tests.test_flux_image.TestFluxImageAdapter.test_submit_real -v`
4. After FLUX.1 benchmark: update provider registry with timing, enable flux-schnell
5. Install Docker Desktop for Windows → WSL2 → `docker compose --profile infra up -d`
6. FramePack installation and benchmark
7. Commit P0, move to M01 (PostgreSQL schema + migrations)
8. Keep FREE_ONLY, $0 caps, no publishing
9. Owner approved: install all free models, PostgreSQL + Docker, $0 budget
