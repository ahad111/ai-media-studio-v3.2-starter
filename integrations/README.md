# Provider integration backlog

- LLM and source retrieval: verify API access, capabilities and permission; structured results, references, no secrets in prompts.
- Image, video, speech and sound: authorized provider capability check, commercial usage terms, evidence, cost estimate/reserve, job idempotency, validated files; no silent model substitution.
- Media renderer: FFmpeg/FFprobe, timeline, captions, audio mixing using authorized assets; no protected music retrieval.
- YouTube Data API: explicit private status, OAuth, correct channel, resumable upload, processing and Studio checks, immutable approved manifest, final gate, verified schedule. No connector included here.
- Analytics: owner scopes, source labeling, retention/revocation and derived metric policy compliance.
- Telegram: authenticated review links, idempotent alerts, no raw credentials or approval solely via message text.

Every adapter is disabled until owner authorizes credentials + spend and independent verification passes. Build mocks and contract tests first. Missing features stay blocked.

V3.2: candidate matrix production/config/provider-registry.json; all disabled. Implement adapter per §16 after verified rights/model terms, capability, actual benchmark, quote, scope/authorization and reconciliation. The local fixture router/ledger do NOT submit jobs.
