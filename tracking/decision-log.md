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
