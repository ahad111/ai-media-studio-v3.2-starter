# AI Media Studio V3.2 — Claude Code Prompt Cookbook
**Version 0.3.0 | Starter repository companion**

Use these prompts sequentially. They assume the supplied ZIP has been extracted and Claude Code is running in its repository root. You do not need to paste the entire Word specification into chat: the Markdown conversion and original DOCX are under docs/. Claude Code reads CLAUDE.md and can use the custom development agents and skills in .claude/. The 45 canonical roles (44 runtime plus A25 development alias) are contract definitions, not already deployed agents.

## Before starting
- Install Claude Code using https://code.claude.com/docs/en/quickstart; Python 3.12+, Git; optional Docker and Node.js for future phases.
- Extract ZIP, open folder, run `git init`, then `python -m unittest discover -s tests -v` and `python -m media_studio demo`.
- Run `claude` in repository root. Copy the prompts below one at a time. Review actual output, not self-reported progress. The short CLI demo uses fixture topics; all real media, research and publishing remain disabled.
- If you have only installed Python, skip optional API dependencies; API tests will be skipped, not counted as passed.
- Never put an API key into a prompt. Real provider use, spend, live account actions or uploads require explicit owner approval.
- Do not skip mandatory security, QA, compliance or evidence gates. Even if creative review is skipped, final authorization and legal/policy validation remain mandatory.

## Prompt 01 — M00 initialization (paste this first)
```text
Act as Lead Software Architect and Implementation Coordinator for AI Media Studio V3.1.

Read CLAUDE.md, docs/MASTER_PRD_SRS.md, tracking/backlog.json, tracking/requirements.json, tracking/acceptance-tests.json, tracking/implementation-status.json, tracking/decision-log.md, tracking/session-handover.md and tracking/test-evidence.json. Inspect actual repository files and git status. The original Word baseline is in docs/. Treat it as authoritative; note mismatches in the conversion or starter.

Use the eight development roles in .claude/agents as appropriate. A25 overlaps with the development architect, so preserve all 45 canonical IDs without duplicating responsibility. The current runnable prototype is single-user mock mode, not production implementation. Verify the existing tests and demo, report actual commands, exit codes and any skipped tests.

Read section 15 (V3.1 universal production and cinematic continuity) and docs/V3.1_CINEMATIC_CONTINUITY_EXTENSION.md. Include FR-023–FR-046 and T51–T86 in gap analysis; preserve original requirements. Perform M00 gap analysis. Identify requirements, scope, missing decisions, dependencies, provider access, license and consent constraints, YouTube policies, API capabilities, security, budget, data retention, environment limitations, and implementation risks. Verify current official docs when needed. Create a dependency-ordered M01 task breakdown with IDs, inputs/outputs, file ownership, tests and acceptance criteria. Propose ADRs for ambiguous decisions and list questions for owner.

Do not implement production features or start paid integrations or external publication. Update tracking with factual status, not invented delivery. Produce M00 review package for my approval and stop before M01 implementation.
```

Expected: architecture review, gap register, M01 scope, test plan, owner questions, current state. M00 stays awaiting approval.

## Prompt 02 — Approve M00 and authorize M01
Use only after reviewing M00. Edit the bracketed details.
```text
I approve the M00 architecture baseline, subject to these decisions: [list approved decisions and unresolved items]. Record this approval with date and scope. Start M01 only, using local mocks; do not enable live providers or uploads. Load the approved backlog, choose the first dependency-ready task, present a bounded plan and acceptance tests. Implement only approved M01 tasks. For each task run tests, record evidence, request independent QA/security review, and update tracking. Stop at the M01 acceptance gate for my review.
```

## Prompt 03 — Development session resume (use every new session)
```text
Resume AI Media Studio development as Lead Architect. Read CLAUDE.md and current tracking, including last handover and test evidence. Reconcile git status/log, changed files, actual code and task dependencies with reported progress. Identify current milestone, implemented versus tested versus delivered, blockers, and next dependency-ready task. Do not assume a claimed PASS without logs. Continue only the approved scope, with mock providers and no live paid/public actions. Write a new handover before ending.
```

## Prompt 04 — Build foundation (M01)
```text
Implement the approved M01 foundation as a vertical slice. Delegate backend, frontend, security/QA and DevOps tasks by file ownership. Build production domain schemas and migration plan for PostgreSQL + tenant isolation, auth/roles, run state, immutable artifacts and versioned approvals, transactional outbox and budget reservation interfaces. Add health endpoints, minimal owner dashboard, Docker/dev configuration and tests. Preserve the runnable mock prototype until migration is verified. Do not expose unauthenticated endpoints beyond localhost. Test tenant isolation, wrong-channel identity, stale approval, concurrency and replay; include failure/recovery evidence. Report M01 acceptance results and stop for approval.
```

## Prompt 05 — Daily research & owner topic approval (M02)
```text
Begin M02 only after M01 delivery is verified. Ask explicitly for total seconds/minutes, preferred clip duration, genre/style, language, aspect ratio and owner profile approval before production. Implement daily topic batch, per-channel/date idempotency, five evidence-linked editorial recommendations, custom subject, reject/recommend alternatives, topic expiry and explicit approval revision. Use permitted research sources and separate estimated editorial potential from official YouTube data; never invent competitor RPM, demand or analytics. Create dashboard inbox and inactive n8n schedule/notification workflow with authenticated approval links. Implement restart-safe approval waits and tests for duplicate schedule, wrong channel, stale/expired approval, rejection and retry. Keep external research adapters off until authorized. Show one mock run and evidence before moving on.
```

## Prompt 06 — Research, experiments, authentic value and claims (M03a)
```text
Implement independent research and authenticity planning after topic approval. Use A06, A07, A28, A33, A36–A38, A42, with scoped tools. Define claims ledger, source provenance, original angle, viewer payoff, experiment hypothesis and methodology, actual observed results/logs and limitations. Include genuine owner perspective if supplied, otherwise record none. No fabricated testing, expert persona or human-authorship record. Build own-content similarity checks and explicit uncertain/blocked outcomes. Test absent sources, repeated narrative, fake experiment evidence, sensitive claims, and owner revision. Return structured evidence and no global uniqueness guarantee.
```

## Prompt 07 — Script, creative direction and storyboard (M03b)
```text
Implement A08–A11, A39, A41, A43, A44 workflows using approved evidence and original value brief. Define and approve named location bible first, then character bible and stable @tags/voice assignments, then shot plan. Create scene schema with narration/dialogue speaker tags, exact scene/shot timings, GLOBAL VISUAL STYLE, location, mood, framing, movement, lighting, character consistency, asset origin, captions, sound cues and disclosure flags. Use 10-second cinematic clips where appropriate; vary duration with narrative. Natural structure and meaningful payoff, not repetitive boilerplate. Script approval must bind artifact hash; revision invalidates downstream checks. Test missing claims, continuity, timing gaps, rejected script, and selective scene regeneration. Mock outputs must say not researched/not generated.
```

## Prompt 08 — Media provider selection spike (before M04)
```text
Prepare a capability and pricing spike for LLM, image, cinematic video, narration and licensed/authorized audio services. Verify current official provider docs, API access, region, limits, commercial usage terms, consent/rights, output formats, cost estimates and cancellation/retry behaviors. No purchases, account changes or key access. Propose one affordable approved provider per required capability; record alternatives only for evaluation and do not silently switch models. Implement disabled adapters, typed contract tests and a cost reservation specification before enabling any paid job. Request owner decision on provider, budget and usage rights.
```

## Prompt 09 — Voice and visual production (M04)
```text
After provider selection and budget approval, implement A12–A14, A31, A40 media workflows. Create capability/estimate/submit/poll/cancel/fetch adapters, immutable asset manifest and commercial license/consent evidence. Require atomic worst-case cost reservation and idempotency key, bounded retries, event deduplication and validated output. Support original narration, pronunciation, natural cadence, authorized visual prompts and scene continuity. Do not use protected external music, unconsented voices, fabricated media or unapproved services; omit unavailable audio or block required output. Run all mock contract tests first. Real generation is a separate explicitly authorized small test, not routine CI.
```

## Prompt 10 — Media editing and validation (M05)
```text
Carry actual closing-frame anchors and opening state into continuous next clips; use intentional cuts with state continuity and independent review. Build editable timeline assembler, FFmpeg/FFprobe integration, original authorized assets, narration synchronization, subtitles, transitions, motion graphics and final export. Use only existing authorized material; no custom-code music generation or protected media reconstruction. Save immutable master video, captions, audio and timeline with checksums, plus optional 9:16 variants. Support selective scene replacement and dependent re-render without overwriting stable assets. Test corrupt media, gaps, mismatched duration, audio clipping, caption drift, missing rights and restart recovery. Verify actual playback on a small synthetic/owned fixture; do not claim cinematic production is finished until reviewed.
```

## Prompt 11 — YouTube policy intelligence (M06a)
```text
Implement A26 and rules registry. Fetch current official YouTube policies and developer terms from production/config/policy-registry.json and verified official URLs. Record query date, effective date, normalized source/hash, source status, version and diff. Map changes to affected rules, videos, assets and workflows. No current successful retrieval or signed manual review = blocked. Critical/unknown change pauses affected release; reviewer approves tested rule version; no auto-delete or auto-appeal. Implement source failures, stale timestamps, policy change after approval and pending schedule reconciliation tests. Do not claim YouTube officially endorsed any internal score.
```

## Prompt 12 — Authenticity, originality, advertiser and QA gates (M06b)
```text
Implement independent A16/A17/A27–A35/A45 reviews and deterministic release checks. Require actual evidence for original value, claim accuracy, reuse and repetition across own channel, asset commercial rights, voice consent, synthetic disclosure, advertiser suitability, community rules, truthful metadata, verified channel health and owner approval. Use prototype only as fixture; never count fabricated scores or unverified PASS. Internal thresholds may be calibrated (readiness 95 and authenticity 90 proposed), but critical failure blocks regardless of score. Add negative tests for high score with missing rights, generic AI templates, licensed but low-value reused content, realistic reconstruction lacking label, fake human activity and approval bypass. No public release implementation yet.
```

## Prompt 13 — SEO and thumbnail workflow (M07a)
```text
Implement A18/A19 packaging with up to 5 accurate title options, 3 original thumb concepts, description with sources/disclosures, relevant tags, chapters derived from real timeline, pinned comment/community draft and optional shorts. No misleading thumbnails, unsupported claims, keyword stuffing or fake engagement. Match metadata to exact final video hash. Owner selection binds title, thumbnail, descriptions, captions, channel, disclosure, audience assessment and schedule in immutable release manifest. Test edited metadata invalidates prior authorization and failed checks block release.
```

## Prompt 14 — YouTube private-first integration (M07b)
```text
Implement the disabled-by-default YouTube adapter with current official Data API docs, OAuth scope, correct channel verification, vault-held token, resumable private-first upload, idempotent intent, processing and metadata verification, realistic AI disclosure/audience/paid promotion fields where applicable, and Studio-only manual checks. Always explicitly set privacyStatus=private; never assume omitted privacy is safe. Public schedule requires deterministic final gate plus exact authenticated owner approval. Detect ambiguous success and reconcile before any retry; verify remote state. Test via mocks (wrong account, stale approval, timeout, missing labels, API quota, metadata merge, revocation). No actual YouTube call until authorized in separate prompt.
```

## Prompt 15 — Explicit live private upload test (only after M07 gate)
```text
Prepare a controlled private-only upload test plan for [owner-approved channel] with [specific owned test artifact] and [explicit cost cap]. Verify exact channel, OAuth scopes, provider quota, rights, policy freshness, synthetic disclosure, audience and consent; review API request and remote privacy. Stop and present the manifest and permission scope to me before making any live call. If I explicitly approve this specific private upload, execute once with resumable idempotency, verify privacy and processing, record redacted evidence, and stop. Never make public or schedule the video. No reupload on uncertainty; reconcile first.
```

## Prompt 16 — Analytics and continuous learning (M08)
```text
Implement A21–A24/A34 analytics and learning from authorized owner reports only. Verify current API metric availability, source, date, permissions, derived metrics rules and data retention. Record views, watch time, retention, subscribers, revenue where available; unknown stays unknown. Keep estimates separate from official metrics. Use 24h, 48h, 7d, 30d snapshots with lag and report-scope caveats. Draft genuine replies and recommendations for owner approval. Prohibit fake views, comments and subscribers. Implement source expiry, deletion, revoked authorization and memory retrieval isolation tests.
```

## Prompt 17 — Integration, security and full E2E (M09)
```text
Run the full milestone verification against the baseline FR/NFR and 86 acceptance tests. Independently delegate QA and security review. Test normal end-to-end mocked production, rejects, partial regeneration, restart, stale rule, hash tamper, role/tenant attacks, invalid webhook, API timeout and reconciliation, cost races, emergency pause, data retention, backups, and accessibility. Run automated suites and manual checks where appropriate. Record actual executed command, status, commit, environment and evidence. Distinguish mock, real sandbox, manual, skipped and not run. Fix severity-critical findings and rerun regression; no milestone delivery if any non-skippable gate fails.
```

## Prompt 18 — Pilot release (M10)
```text
Prepare one-channel pilot only after M09 acceptance. Verify account identity, authorized providers, per-video/daily/monthly budget, policy freshness, rights, brand, actual reviewer coverage and privacy. Propose 5–10 distinctive pilot topics with research plan, not generic mass-produced videos. Start with one genuine value-driven video; approve topic, script and final bundle. Show private upload test results and current risks. Public release is a separate exact-bundle approval; no auto schedule or paid spend beyond authorized limits. Define measurement windows and incident/emergency pause procedure. Increment cadence only after quality and owner review.
```

## Prompt 19 — Independent QA gate (repeat after each task/milestone)
```text
Act as QA Engineer independently of implementation. Read requirement and acceptance IDs, inspect actual changes and test data. List required cases and run the relevant tests. Verify negative/error paths and evidence rather than trusting developer PASS. For each case record ID, command, environment, actual result, expected result, status, evidence file and defect. Identify NOT_RUN or SKIPPED explicitly. Do not mark milestone delivered. Send review to Lead Architect with PASS/FAIL/BLOCKED and specific reasons.
```

## Prompt 20 — Fix defects without uncontrolled scope changes
```text
Resolve defect [ID] affecting [requirement/test]. Reproduce the failure first, document actual root cause, propose smallest correction, add regression test, implement, rerun relevant suite and record results. Do not loosen acceptance criteria, change unrelated code, suppress failing tests, bypass evidence or alter approved scope silently. If architecture change is necessary, prepare ADR and request approval. Return to independent QA.
```

## Prompt 21 — Accept milestone and proceed
```text
Review milestone [ID]. Show deliverables versus requirements, actual test evidence, unresolved issues and independent QA/security recommendations. Reconcile git state. If all mandatory criteria pass, ask me for explicit acceptance. After I approve, mark DELIVERED with evidence, commit and date; update status/backlog and select next milestone, but do not start it until its scope is approved. If any mandatory gate fails, keep BLOCKED/REWORK.
```

## Prompt 22 — End session / handover
```text
Prepare durable session handover now. Update tracking/session-handover.md, implementation-status.json, backlog.json, test-evidence.json and decision-log.md if changed. Include session ID/date, milestone, task, requirement/test IDs, branch/commit (or no commit), changed files, implemented/tested/delivered distinctions, actual test commands/results/evidence, skipped cases, pending tasks, blockers, risks, owner questions and the exact first next action. Verify file paths, git status and artifact hashes. No secrets, no invented results. Stop after summary.
```

## Prompt 23 — Production policy incident / emergency stop
```text
Investigate [policy change/rights claim/restriction/ambiguous upload] affecting [channel/run]. Pause new paid jobs and publication within authorized scope. Preserve immutable evidence and determine actual remote state using permitted integrations or manual Studio review. Distinguish known from unknown; reconcile pending schedules, notify owner with affected video hashes and recommended remediation. Do not auto-delete, appeal, make public or override policy. Restore only after independent checks, updated rules and explicit owner authorization.
```

## Prompt 24 — Add a new niche, channel or provider later
```text
Assess new requirement [details] against approved baseline. Do not implement immediately. Analyze tenant/channel isolation, audience/value fit, repetition across channels, sensitive claims, provider licenses/access, budget, policy and scope impact. Propose ADR, updated requirement IDs, migrations, agent skills, acceptance cases and rollout/rollback. Present changes and ask for approval. Preserve existing delivered features and avoid copying content across channels.
```

## Quick workflow reference
1. Prompt 01 first. Owner reviews M00.
2. Prompt 02 + 04 to begin M01. Prompt 03 on each new session.
3. Work sequentially through M02–M10 using prompts 05–18.
4. After each task: Prompt 19; if failure Prompt 20; after milestone Prompt 21; end session Prompt 22.
5. Incident: Prompt 23. Change request: Prompt 24.
6. Production release always requires verified evidence and exact owner authorization. Never treat a prompt as the only security control.

## Minimal manual verification commands
```text
python -m unittest discover -s tests -v
python -m media_studio demo
python -m media_studio list
git status --short
```

All full production acceptance cases remain unexecuted until the actual feature exists. Use the existing test IDs rather than relabeling starter fixtures as production passes. Claude Code and production API usage are separate services; actual access and costs require validation before enabling them.


## V3.1 dedicated prompts — use with original milestone sequence

### Prompt 25 — Universal video profile and genre routing (M01/M02)
```text
Implement FR-023/024/036–038. Read the V3.1 extension and approved profile contract. For each new video ask “How long should the finished video be (seconds or minutes), and what clip length do you prefer?” Confirm genre, format, style, language, aspect ratio, voice/dialogue, target channel and budget. Normalize exact duration, check provider constraints, bind owner approval to versioned profile. Build genre-specific declarative routes and dynamic agent/skill registry, required evidence and N/A reasons. No default runtime or silent profile substitution. All compliance checks remain mandatory. Test T51–54 and T76–78. Record actual tests, mock versus live.
```

### Prompt 26 — Location bible first (M03)
```text
Implement FR-025. Identify every named location/logical environment from script and research. Define LOC IDs, layout, entrances, camera axis, landmarks, props, time, era, visual theme, weather/light, approved establishing and reference views, rights and version hash. Review before any clip generation. Use actual screen state for tutorials or logical locations for diagrams, with explicit N/A where appropriate. Preserve geography and layout through scene changes; intentional changes require transition reason. Test T55–56. Do not fabricate actual location footage or approval.
```

### Prompt 27 — Character bible and 8K portrait reference guide (M03)
```text
Implement FR-026/027/040. Use production/prompts/8K_AI_REALISM_PORTRAIT_GUIDE.md verbatim for realistic human character references. Create character heading with unique immutable @CharacterTag, approved face/body, age/species, features, hair/eyes, full wardrobe/accessories, pose, expressions, motion/scale, voice_id, accent, language and rights. Generate the eight required framing views with identical master prompt and identity; append framing only, plus full-body and wardrobe supplement. Adapt anime, other visual styles, fictional animals and age-appropriate characters using matching model sheets; do not force incompatible beauty realism. Store versioned references, consent and approval hash scoped to channel/series. No unconsented voice/identity cloning. Test T57–60 and T80. Stop before paid generation until approved.
```

### Prompt 28 — Hollywood-level shot plan and exact tagged dialogue (M03/M05)
```text
Implement FR-028–030. Build one canonical clip/shot/dialogue schema. Every prompt includes GLOBAL VISUAL STYLE, named location ID/version, cast headings with @CharacterTag, theme/vibe, exact start/end/duration, detailed camera angles, lenses, moves, lighting, blocking, eyeline/axis, focus, action, continuity and transition. Use multiple motivated shots where appropriate; 10-second clips only when owner chooses and provider supports it. Dialogue only at approved time, speaker tag and authorized voice_id, exact words, language, emotion, on-screen/off-screen/voiceover, lip-sync and captions. No dialogue for silent clips. Synchronize storyboard, script, prompts and audio. Validate full timeline, last partial clip, no unintended gaps/overlaps, T61–66. No generated-media claims from planning fixtures.
```

### Prompt 29 — Actual frame continuity and scene regeneration (M04/M05/M06)
```text
Implement FR-031–033/043. Resolve approved location and character reference versions before generation. Use provider-supported reference conditioning; capture actual final usable frame/hash plus closing character pose/gaze, wardrobe, props, location, light, time and direction. Carry into next continuous clip as opening anchor; explicit hard cut/time jump/location change must reconcile persistent state instead. Review actual media with independent continuity QA including voice, speaker, lip-sync, captions and boundary evidence. Drift → targeted regenerate, preserve unrelated assets, invalidate dependent checks and reapprove. Verify provider capability, cost, retries and rights. Block when unsupported. Run T67–71, T73–75 and T83; structural checks are not visual verification.
```

### Prompt 30 — Multilingual, episodic movies, aspect ratios and long runtime (M03–M09)
```text
Implement FR-039–044. Add series/season/episode/chapter/scene/clip/shot hierarchy with independent profile approvals, story/character/location memory and timeline. Chunk long runtime, checkpoint jobs, reserve budgets and assemble exact duration including credits. Translate approved dialogue preserving @tags and consented locale voice mapping; align localized captions and meaning, re-time with approval. Support 16:9, 9:16, 1:1 and cinematic exports with intentional framing and subtitle/title safe areas, validated streams, timelines, caption and evidence artifacts. No claim of provider support until tested. Run T72, T79–84. Advanced long-format/series support requires independent delivery gate.
```

### Prompt 31 — Real demonstrations and multi-channel operation (M03/M08/M09)
```text
Implement FR-045/046. For tutorials and reviews perform only authorized real demonstrations, capture actual screen recording, versioned fixtures, logs, timestamps, outcomes and limitations; redact secrets and never claim mock evidence is real. Scope all production, brands, memory, references, budgets, OAuth, schedules and analytics to tenant/channel/series; verify correct channel before upload; explicitly authorize any shared assets. Avoid duplicate content-farm workflows. Run T85–86 plus existing wrong-channel, retention, originality and upload checks; no live provider or public upload without explicit permission.
```

### Prompt 32 — Universal studio release acceptance
```text
Review original FR/NFR and new FR-023–046, baseline T01–T86, and actual capability-specific test evidence. Verify mandatory duration, location and character reference approvals, exact speaker and voice mapping, shot timing, actual frame/state continuity, profile routing, language variants, scene regeneration, format export, real demonstrations, film/series checkpointing and multi-channel isolation. Record NOT_RUN/BLOCKED for missing media or untested integrations. No production milestone or advanced format advertised as delivered without independent QA/security/compliance and owner acceptance. Public release requires exact manifest authorization.
```

Use Prompts 25–32 alongside the relevant original milestones, not as a replacement for the original 24 prompts. The historical V3.1 baseline contained 86 specifications and 33 tests; V3.2 supersedes the counts (118 specifications and 68 starter tests).

### Prompt 33 — V3.2 initialization and 48-hour scope
```text
Read §§1–16, tracking/rapid-backlog.json, provider registry, prior acceptance and actual tests. Run baseline tests; report actual environment and GPU/disk/FFmpeg availability; verify candidate source/license/model version. Propose one local-first original 60–120s demo, ask exact duration/clip/genre/language, set zero paid caps; request M00 scope approval, no automatic public or paid use. R00 only.
```

### Prompt 34 — Freeze contracts and parallel work packets
```text
Assign existing eight development agents non-overlapping files or worktrees. Freeze profile/revision/result/quote/state/asset/event contracts before dependent work. Define task ID, inputs, outputs, dependencies, FR/test IDs, owner, branches, evidence, blocker; lead integrates after QA/security review. Map pilot bundles without changing canonical 45 IDs. R01–R05.
```

### Prompt 35 — Provider and license registry
```text
Implement FR-048–052/066 with per-version code/weights/custom node/asset terms, source snapshot, review/expiry, SBOM, checksum, security and benchmark. Verify actual VRAM/RAM/disk/CUDA; no unreviewed model downloads, unknown capabilities disabled. Run T89–95,T116–117. Record local and paid candidates separately.
```

### Prompt 36 — Free-first route and price/quality escalation
```text
Implement FR-047/053–056 with FREE_ONLY default, HYBRID, PREMIUM, ADAPTIVE, pinned sequence, measured capabilities/quality; route preview excludes unknown rights/cost. Explicit consent binds revision/provider/quote max and expiry. Zero cap blocks every paid call. Implement deterministic broker, not prompt-only control. Test T87–103; starter routing is fixture only.
```

### Prompt 37 — Durable reservations and reconciliation
```text
Implement FR-055–057/NFR-013 with transactional account/channel/day/month/project/run/scene caps integer micro-USD, durable intent, idempotency, rate limits, actual settlement, uncertain outcome held, overrun freeze and separate consent. Verify concurrent DB tests and failure/restart T100–106,T111. Do not dispatch real paid jobs for unit tests.
```

### Prompt 38 — Actual local media benchmark and one provider
```text
Implement FR-050–052/058–062 using one verified local route and actual measured sample; record exact model/version/config, elapsed time, peak memory, rights and raw artifact. If infeasible, propose original screen recording, images + motion, manual voice, or ask scope change; no fake video. Run R06–R08; real fixture separation and exact duration.
```

### Prompt 39 — Independent quality and compliance
```text
Run FR-060–061 and original mandatory gates: actual dialogue, speaker, voice, lip-sync where applicable, references, frame state, evidence/rights/disclosure, current official policy; unknown means review/block. Re-render only changed scene/dependencies; preserve original files. Run T109–114, relevant T01–86.
```

### Prompt 40 — Day 2 exit, private preview and handover
```text
Execute R09–R11 and §16 DoD; record actual rendered file/ffprobe, rights, source ledger, metadata, tests, defects, logs, cap/consent. Public release disabled. Optional private upload requires separately authorized correct channel and official API audit/quota prerequisites, otherwise leave disabled. Report BLOCKED if no actual render. Full M00–M10 not delivered by pilot. End with git and evidence handover.
```

### Prompt 41 — Model upgrades and cost-quality optimization
```text
Compare identical authorized original benchmark on free and optional paid model after bounded consent. Measure quality, time, retries, actual cost; record UNKNOWN not guessed score; validate sequence continuity and rerun regression before enable. Pin versions/checksums, rollback on failure. Run T116–117; no paid subscription assumptions.
```

V3.2 quick path: prompts 33–40 alongside relevant 01–32; do not skip original mandatory safeguards. Prompt 41 follows actual benchmark. The 118 acceptance specifications remain NOT_RUN; 68 starter tests are local only.
