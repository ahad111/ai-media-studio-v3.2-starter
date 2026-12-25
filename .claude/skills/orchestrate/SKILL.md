---
name: orchestrate
description: Advance production state safely
---

# Advance production state safely

Load versioned run and current policy; verify allowed transition, prerequisites and budget; dispatch scoped job idempotently; persist event/outbox; wait for approval or result; maintain checkpoint and retry limits.

Required output: structured findings, evidence references, status, risks and next action. If evidence or authorization is missing, return BLOCKED or NEEDS_REVIEW. Do not imply official YouTube approval. No paid or public side effect without authorized service gate.
