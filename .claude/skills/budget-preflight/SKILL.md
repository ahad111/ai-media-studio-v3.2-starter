---
name: budget-preflight
description: budget preflight for V3.2
---

# Budget Preflight

Use integer micro-USD server-side; require bounded quote bound to revision; hold atomic reservation across account/channel/day/month/project/run/scene. Unknown outcome holds reservation; settle actual once; freeze on overrun. No direct spending permission.

Return run/task ID, relevant FR/test IDs, input/output versions, evidence, status, unresolved issues and next action. See docs/V3.2_HYBRID_AND_48H_EXTENSION.md.
