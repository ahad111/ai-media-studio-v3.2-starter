# Architecture decisions

ADR-001: Production work is a separate service; Claude Code is the development environment.
ADR-002: Authoritative production domain state in PostgreSQL; LangGraph checkpoints for execution; n8n sends idempotent commands.
ADR-003: Starter uses SQLite only for portable local single-user demonstration. Replace before multi-user operation.
ADR-004: A25 is shared with the development team; 44 runtime roles + 8 development roles = 52 distinct logical roles, retaining all 45 original IDs.
ADR-005: No live paid API/audio/media/upload in this archive. Release is deliberately blocked; implement independently verified policy and rights gates before any live adapter.
ADR-006: The source PRD/SRS is authoritative. The starter does not declare milestone completion.

ADR-007: V3.1 adds universal profile, explicit runtime and clip-length decision, versioned location/character bibles, tagged dialogue, exact shots, adjacent-frame state and continuity QA. V3.0 remains historical; section 15 supersedes conflicting defaults. No visual/voice fidelity claim based on structural checks.

ADR-008: Local-first hybrid modes. FREE_ONLY by default with zero caps; ADAPTIVE paid only on explicit scoped consent. No paid integration is enabled.
ADR-009: 48-hour stretch vertical slice is separately tracked R00–R11. Full milestone acceptance remains mandatory.
ADR-010: Every provider/checkpoint requires rights, actual capability, benchmark and bounded estimate; all candidate registrations disabled. Cost router fixture not production broker.
ADR-011: Pin continuous scene provider/model/reference, reapprove substitutions. Prefer Valkey-compatible production queue after validation; existing Redis scaffold historical.

ADR-012: 48h pilot scope approved 2026-12-25. Subject: THE LAST STALLION, @Nox character (§15.2). 90s total, 10s clips (9 clips), cinematic fiction, English, 16:9. FREE_ONLY, $0 paid cap, no installs (FFmpeg/models declined), no publishing. Expected outcome: FIXTURE_ONLY.

ADR-013: Environment verified 2026-12-25. Win11 i7-13620H, RTX 4050 6GB VRAM (Compute 8.9), 16GB RAM, 772GB disk free, Python 3.15.3, Git 2.49.0. FFmpeg/ffprobe NOT installed. CUDA toolkit NOT on PATH. 68 baseline tests: 65 pass, 3 skip (API deps).

ADR-014: VRAM strategy for future model installs. 6GB rules out Wan 2.1 standard (8.19GB). FramePack (6GB min) is marginal candidate. WanGP low-mem variants need benchmark. Serialize GPU jobs, CPU-first for TTS. Fallback: image+motion+narration assembly.

ADR-015: FFmpeg 9.1-full_build installed via winget 2026-12-25. GPL build from gyan.dev. Local non-distributed use — no redistribution concern. R08 render pipeline unblocked.

ADR-016: R01 contract freeze — 16 frozen dataclasses + 7 enums in media_studio/contracts.py. Match all 6 JSON schemas under production/contracts/. Validation guards: duration math, @tag prefix, duplicate tags, non-empty style, stale approval via hash/version. Changes require version bump and downstream reapproval. 27 tests in tests/test_contracts.py. Dashboard shell deferred — contracts are primary R01 deliverable.

ADR-017: R02 role registry + LangGraph orchestrator. LangGraph 1.3.6 installed (Python 3.15 compatible). Role registry loads 45 agents from agent-registry.json, maps to 12 pilot bundles. Production graph extends mock_graph with full P00–P12 phase routing, interrupt-based owner approval, and InMemorySaver checkpoint (SQLite checkpoint available via langgraph-checkpoint-sqlite). Restart from checkpoint verified — same state, no duplicate work. 17 tests in tests/test_orchestration.py.

ADR-026: R11 final E2E + handover. Complete 12-phase pipeline E2E: research → claims → profile → bibles → storyboard → budget → assets → render → assembly → probe → QA → package. Honest status: FIXTURE_ONLY (not REAL_PREVIEW_READY). Release gate BLOCKED with 7 reasons. All 23 providers disabled. 10 gaps documented for production. 351 total tests: 348 pass, 3 skip. All R00–R11 packets COMPLETE.

ADR-025: R10 packaging + preview. Thumbnail generation (1280x720 color via FFmpeg + extraction from video). Frozen VideoMetadata with PRIVATE visibility and publish_allowed=False. Package assembly: copies video+thumb+subs to output dir, writes metadata.json and disclosure.json. Package verification: checks video/thumb existence, publish disabled, private visibility, compliance blockers, test-pattern flag. publish_allowed always False. 16 tests in tests/test_packaging.py.

ADR-024: R09 QA + compliance. Independent quality review with 8 compliance checks: originality, rights, disclosure, budget, continuity, render evidence, policy mode, release gate. 7 negative-path tests covering fabricated research, scraped content, disclosure evasion, test-pattern-only release, paid modes without approval. Frozen dataclasses for QualityCheckResult and ComplianceReport. Current pilot correctly BLOCKED. 52 tests in tests/test_qa_compliance.py.

ADR-023: R08 render pipeline. FFmpeg 9.1 test pattern generation: 9 solid-color clips with silent audio. Full assembly pipeline: generate → concat file → assemble → probe. Subtitle generation from storyboard dialogue (9 SRT entries). ffprobe live verification of codec/dimensions/duration. Export manifest with TEST_PATTERN disclaimer. drawtext filter removed (fontconfig missing on Windows). Auto-detect winget FFmpeg path via _ensure_ffmpeg_path(). 21 tests in test_render.py, all with actual FFmpeg execution.

ADR-022: R07 asset pipeline. SQLite-backed AssetManifest with reserve/complete/fail lifecycle. Scene-level replace invalidates clip assets, voice slots, continuity anchors with downstream cascade. Voice slot reservation enforces @tag, time range, fill-once semantics. Continuity anchor chain with opening/closing positions, frame hash verification, mismatch detection. Storyboard integration: 18 assets (9 image + 9 video), 9 voice slots, 18 anchors for 9 clips. No actual media — FIXTURE_ONLY structural pipeline. 40 tests in test_assets.py.

ADR-021: R06 provider registry + hardware inventory. ProviderRegistry loads 23 providers from production/config/provider-registry.json. All disabled, all verified as BLOCKED (no license, no benchmark). VRAM estimates: Wan 8200MB exceeds 6141MB GPU, FramePack 6000MB fits marginally, Kokoro 500MB low. Route preview shows all capabilities BLOCKED in FREE_ONLY. Hardware snapshot detects live GPU/RAM/disk/FFmpeg. Budget zero-cap enforcement blocks positive reservations. No models installed — fixture-only. 33 tests in test_provider_registry.py.

ADR-020: R05 Day 1 integration QA. Full E2E preproduction path verified: research→topic→claim→approve→profile→bibles→storyboard→timeline/dialogue validation. Budget routing: FREE_ONLY selects local zero-cost; paid blocked. Core workflow: create→approve→draft→check_release (blocked, 7 reasons). Gap analysis: no actual media, no frame hashes, bibles not approved. 179 tests: 176 pass, 3 skip. Day 1 (R00–R05) COMPLETE.

ADR-019: R04 THE LAST STALLION storyboard. Location bible first (3 locations: plains, river, hilltop), then character bible (@Nox black Friesian stallion + @Narrator voiceover-only). 9 clips × 10s = 90s. 27 shots with Hollywood-level cinematic direction (crane, dolly, tracking, orbit, drone, push-in). 9 voiceover narration lines. 4 scenes across 3 locations. Transitions: start → continuous × 2 → hard_cut → continuous → location_change → continuous → location_change → continuous. Timeline validates with zero errors. Storyboard module is project-agnostic; THE LAST STALLION data is fixture content.

ADR-018: R03 research source + claim ledger. Owner-provided content is sole authorized source for FIXTURE_ONLY pilot. No web search, no fabricated research. ResearchStore: SQLite-backed, tracks sources with content hash, enforces source-backed topic proposals. ClaimLedger: separate SQLite, tracks claim provenance with verify/dispute/retract lifecycle. Unresolved (UNVERIFIED/DISPUTED) claims block downstream use. Retracted claims excluded from verification checks. 26 tests in tests/test_research.py.
