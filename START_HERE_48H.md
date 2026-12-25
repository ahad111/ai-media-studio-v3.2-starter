# Start here — V3.2 48-hour pilot

**This is a development starter, not a functioning automatic movie studio.** All live providers and public publication are disabled. The pilot is a stretch target of 24 focused work hours across two calendar days. Install/download times, license review and actual rendering can force BLOCKED status.

## 1. Before beginning

- Verify repository root, Git, Python 3.12+, Claude Code, local disk, FFmpeg/ffprobe and actual GPU/driver/VRAM. Do not automatically install models/custom nodes; review license, version, checksum and security first.
- Choose one owned topic, approved total duration (suggest 60–120 seconds), preferred clip length, language, genre and an original contribution (e.g., owned QA demonstration). Request real owner approval. Keep default FREE_ONLY, all paid caps zero, no live media/API access without explicit authorization.
- From root: `git init` then `python -m unittest discover -s tests -v`, `python -m media_studio demo`. The existing demo is synthetic, not real research or video.
- Read README, CLAUDE.md, docs/MASTER_PRD_SRS.md §16, tracking/rapid-backlog.json and existing statuses. Run Claude Code from root. Paste the prompt below.

## 2. First Claude Code prompt (copy verbatim)

> Act as the lead architect A25 for AI Media Studio V3.2. Read CLAUDE.md, docs/MASTER_PRD_SRS.md (including §15 and §16), tracking/rapid-backlog.json, requirements.json, acceptance-tests.json, implementation-status.json, session-handover.md, production/agent-registry.json, config/provider-registry.json and cost-policy.example.json. Inspect actual git and code, run existing tests; report passed/failed/skipped with logs. Perform R00 first: verify available runtime, hardware, disk, FFmpeg/ffprobe, selected tool licenses and official access. Do not download unapproved models or use credentials. Propose a concrete original 60–120-second demo and ask owner for exact subject, runtime/clip duration, genre, language, aspect ratio, original contribution, license/access, and approval. Default FREE_ONLY with zero paid cap, localhost only and public release disabled. Give a dependency-based 24 focused hour plan over 48 elapsed hours. Assign existing eight development agent roles separate paths/worktrees, freeze contracts, reconcile changes and test before merging. Retain all 45 canonical agent IDs (44 runtime and A25 shared) and all FR/NFR; only implement the minimum actual vertical slice. Do not mark milestone or live production tests passed from mock tests. Stop at owner scope approval. If actual media generation prerequisites fail, report BLOCKED and offer approved local image/recording/narration path; never fabricate a rendered artifact or evidence. Update the session handover with actual results.

## 3. Execution after owner approval

Use PROMPT_COOKBOOK prompts 34–40 plus applicable original prompts 01–32. Work through R01–R11, never bypass dependency gates. Core critical path: approved profile → sources and original angle → script → locations/characters → shot and narration plan → local media and editing → independent QA → preview. All current policy/rights/disclosure gates remain mandatory. Only separately authorized private upload if official API conditions met; otherwise leave disabled. Do not attempt public publishing.

## 4. End-of-timebox decision

- **REAL_PREVIEW_READY** only with actual playable file, exact approved runtime, actual media/voice/evidence, consent/rights, independent quality verification and smoke tests.
- **FIXTURE_ONLY** if prototype only; preserve fixtures and logs, not a delivered video.
- **BLOCKED** if a mandatory prerequisite or gate is missing; report exact next action and responsible party.

Record test commands and exit codes, real artifact hashes, approval IDs, blocked tests, costs/quotes (including zero), commits and next task. Never reset real milestone status on the basis of this timebox. Full platform and public release remain later gates.
