# AI Media Studio — standing repository instructions

Read docs/MASTER_PRD_SRS.md (the original Word baseline is also included). Read tracking/implementation-status.json, tracking/backlog.json, tracking/session-handover.md and tracking/test-evidence.json before changes. Use git status and inspect actual code.

## Architecture
Claude Code builds the platform; production runtime will use LangGraph, PostgreSQL, n8n, scoped adapters and deterministic gates. The starter is a local single-user mock prototype using SQLite and explicit synthetic fixtures; it is NOT production-ready. A25 overlaps with the eight development roles: do not duplicate. Preserve all 45 canonical IDs (44 production + A25 development). Keep roles logical, not 45 separate paid deployments.

## Workflow
- First ask owner to approve M00 architecture/gap plan. Then work on one dependency-ready milestone.
- Coordinate specialist agents using project definitions; invoke relevant skills, not every agent on every task.
- Plan requirement IDs and acceptance tests; implement bounded vertical slice; run actual tests; have QA/security independently review; capture command, exit code, artifact path, commit, date and defects.
- Never report tests as passed unless run. Mark only actual implemented code as implemented. Milestones are not DELIVERED until independent validation and owner acceptance.
- Update tracking and handover before finishing sessions. Preserve existing work and never overwrite unrelated files.
- Mock external providers by default. No API spend, public upload, credential access, account change or production deployment without explicit authorization and enforced service permissions.
- No fabricated human inputs, research, experiment results, testimonials, fake engagement, or AI-disclosure evasion.
- Mandatory compliance checks fail closed; scores are internal editorial controls, not YouTube approval. Use current official sources, licenses, consent, channel-level originality and release manifest hash. No protected music retrieval. No direct agent publish.
- Use local tests: python -m unittest discover -s tests -v. Optional API: pip install -r requirements-api.txt; python -m uvicorn media_studio.api:app --host 127.0.0.1 --port 8000.
- Do not open development API beyond localhost. SQLite demo lacks production auth/RLS, real research, media rendering and external provider integrations.

## V3.1 mandatory continuity
Read docs/V3.1_CINEMATIC_CONTINUITY_EXTENSION.md. Ask duration and clip length explicitly, lock location then character/reference bibles before any footage, bind @speaker/voice and shot timings, GLOBAL VISUAL STYLE for each clip, cinematic shot direction, actual continuity references between continuous clips; review intentional cuts and independent final continuity QA. Do not treat mock structural helpers as media generation or visual fidelity. Enforce FR-023–035/T51–75 and existing compliance gates.

## V3.2 precedence and timebox
Read docs/V3.2_HYBRID_AND_48H_EXTENSION.md and tracking/rapid-backlog.json. Use prompt 33 before implementation. Keep FREE_ONLY default and all live providers/release disabled. Define all roles; execute only canonical pilot bundles, independent QA and compliance. Freeze contracts/partition work and validate actual artifacts. A 48-hour pilot is a stretch target (24 focused hours), not milestone acceptance. All paid API requests require real scoped quote, atomic reservation and separate explicit owner approval. Unknown charge holds; overrun freezes. Fixture router/ledger do not authorize actual dispatch. No real media, calibrated quality or published result claims without actual evidence.
