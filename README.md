# AI Media Studio V3.2 — implementation starter (0.3.0)

**Start here.** This archive is a Claude Code project starter plus a runnable **local mock prototype**, not a complete AI media service. It consolidates the proposed V3.2 consolidated PRD/SRS, all 45 canonical role definitions, eight development agent definitions (A25 is shared), 27 reusable skills, backlog, 82 FR/NFR references and 118 baseline acceptance cases. The 118 baseline tests are specifications, not executed results. The 68 separate local prototype tests have been executed (see tracking/test-evidence.json).

## First session on Windows

1. Extract this ZIP anywhere you own (e.g. C:\Projects). Open the extracted `ai-media-studio-v3.2-starter` folder in VS Code.
2. Install Python 3.12+, Git and Claude Code using current official instructions: https://code.claude.com/docs/en/quickstart. Confirm tools using `python --version`, `git --version`, `claude --version`. WSL2 also works.
3. In PowerShell or WSL terminal at repository root:

```powershell
git init
python -m unittest discover -s tests -v
python -m media_studio demo
```

The demo uses a fixed synthetic date and scripted **AUTOMATED_TEST_FIXTURE** approval only to exercise persistence. It creates no real research, audio, images or video and cannot publish. The standard-library CLI needs no API key or paid dependency. Optional API tests skip when dependencies are unavailable. Do not claim skipped tests passed.

4. Optional local API / Swagger dashboard. Install API dependencies into an isolated environment. PowerShell without activating:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
.\.venv\Scripts\python.exe -m uvicorn media_studio.api:app --host 127.0.0.1 --port 8000
```

WSL/macOS: replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.
Open http://127.0.0.1:8000/docs for interactive **demo-only API**. Use localhost only: no production login, no tenant isolation and no public hosting. Exact dependency versions are based on the test environment; if package resolution fails, report and resolve with the Integration Engineer (do not remove safeguards).

5. Run `claude` from root. Paste **Prompt 33 — V3.2 initialization** from PROMPT_COOKBOOK.md. Review M00 plan; approve only after checking unresolved decisions. **Do not tell Claude to build everything in one turn.**

## Local mock manual approval flow

From repo root in PowerShell/WSL:

```text
python -m media_studio topics --date 2026-12-24
python -m media_studio list
python -m media_studio show RUN_ID
python -m media_studio decide RUN_ID --version 1 --hash PROPOSAL_HASH --action approve --topic b1-t1 --duration 43 --unit seconds --clip-seconds 10
python -m media_studio draft RUN_ID --version 2
python -m media_studio events RUN_ID
python -m media_studio gate RUN_ID
```

Replace RUN_ID and PROPOSAL_HASH with actual output values; use **current version**, not example numbers if a decision already happened. Instead of --topic, use --subject "My original topic" and optional --angle "My actual editorial angle". To reject all use --action reject_all without topic/subject; use the new revision. --action cancel ends the run. Use a distinct ISO date for another run or `--db .local/another.sqlite3` BEFORE subcommand for a new database. State persists under .local/; Git ignores it. Approved subject, event history, script outline and storyboard placeholder are saved; release remains blocked.

The mock candidates are **not** researched trends/RPM estimates. The output labels them and records source/QA as unknown. The system never creates a false research or human-authorship record.

## Structure

| Location | Purpose |
|---|---|
| CLAUDE.md / .claude/agents / .claude/skills | Standing development instructions, eight subagents and reusable workflows |
| docs/MASTER_PRD_SRS.md + original DOCX | Canonical specification (text conversion and original) |
| production/agent-registry.json + production/agents | 45 role contracts: 44 runtime, A25 aliases development architect |
| production/contracts + config | JSON schema and unverified channel/policy templates |
| media_studio | **Runnable** SQLite local CLI + optional FastAPI demo |
| tests | **Executed** prototype tests; baseline cases tracked separately |
| tracking | Requirements, milestones, test evidence, decision log, session handover |
| orchestration | Future LangGraph example and inactive n8n manual template |
| integrations | Disabled provider interface and integration backlog |
| infra / docker-compose.yml | Unexecuted PostgreSQL schema sketch and local infrastructure template |
| apps/frontend | Future dashboard backlog; not implemented |
| PROMPT_COOKBOOK.md | Session-by-session copyable instructions |

## Operating rules

- A25 (architect) is a shared role: 44 runtime roles + 8 development roles = 52 unique logical roles, preserving the 45 canonical identifiers. Do not deploy a separate model for every role.
- All production milestones remain NOT_STARTED; local demo tests are a starter proof, not M01/M02 acceptance.
- V3.2 sets FREE_ONLY and zero paid caps by default; optional hybrid spending requires separate explicit consent. No paid jobs in this archive.
- Production deployment requires auth/RLS, Postgres migrations, validated durable LangGraph execution, budget reservations, source-backed real research, independent evidence-linked policy gates, private upload reconciliation and owner consent.
- The policy registry is unverified, not current official certification. Verify official sources at development/release and store freshness and evidence.
- Docker, graph, n8n, SQL and external integration scaffolds were not executed. Never activate or expose them until their milestone tests pass. Docker is unnecessary for the CLI.
- Do not use this system to conceal AI, fabricate value, purchase traffic or copy protected materials. Missing licenses, uncertain rights and current policy gaps block release.

## V3.1 universal studio extension
Read section 15 in the updated Word/Markdown master and docs/V3.1_CINEMATIC_CONTINUITY_EXTENSION.md. For each run ask explicit total runtime and clip length; CLI prompts interactively when omitted, API requires target_duration_ms and preferred_clip_ms to approve. If testing in noninteractive mode, supply flags. Mock splits 43 seconds into 10+10+10+10+3 seconds and writes unapproved location/character placeholders; no actual media, likeness, lip-sync, or frame validation. The supplied realism prompt, five new skills, versioned contracts, universal genre/profile/series/dubbing/export/multi-channel requirements and 36 new baseline cases are design scaffolds. Use new DB or create a fresh run for V3.1; older runs lacking duration cannot draft without new approval. Public release remains disabled.

## V3.2 48-hour start
Read §16 and tracking/rapid-backlog.json. Confirm tool availability, real GPU memory, licenses, selected model and exact video profile. 24 focused hours across 48 elapsed is a stretch schedule; run Prompt 33, then R00–R11. A real 60–120s preview is a target, not delivered. No public upload. 

New executable **fixture-only** modules: media_studio/routing.py and budget.py; unit tests exercise modes, candidate gates, caps, idempotency, concurrent reservations and reconciliation. No real driver/adapter, actual quality or spend. Production auth and full multi-scope cap broker are not implemented. Provider registry contains disabled candidates, not approved integrations. New §16 takes precedence over conflicting budget/schedule defaults. See docs/AI_Media_Studio_V3.2_Master_PRD_and_SRS.docx.

For the first Claude Code session use **START_HERE_48H.md** and Prompt 33.
