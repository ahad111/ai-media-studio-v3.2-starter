# n8n workflow blueprints (disabled, import/test only on local instance)

The JSON is an illustrative **manual trigger** to call the local demo batch endpoint. It is deliberately inactive. It assumes the demo API is on the host; inside a local Docker n8n container, host access depends on OS/network and binding. Do not expose the unauthenticated demo API to a public or shared network. For safer testing use n8n on the same local host and base URL http://127.0.0.1:8000; if containerized, use a private network and add authenticated backend first. Update URL in node after checking network. The schedule, secrets, authentication and real notification nodes are TODO; no YouTube action exists in the template.

Validate imported node versions against official https://docs.n8n.io/ and your installed n8n version. Do not activate real jobs until M02 acceptance. Runtime command and approvals belong to the backend; n8n must not duplicate state.

| Workflow | Trigger | Output / guard |
|---|---|---|
| WF01 | 07:00 Asia/Riyadh; proposed | Idempotent daily batch, policy/health fresh, notify owner |
| WF02 | Approval event | Send review link, owner-authenticated decision |
| WF03 | Provider webhook | Signature + dedup + event |
| WF04 | Daily | Official policy diff, pause critical change, manual review |
| WF05 | 24h/48h/7d/30d | Authorized analytics snapshots, missing stays unknown |
| WF06 | Error | Redacted incident, bounded retries |
| WF07 | Hourly/daily | Reserve/reconcile budget, data refresh/deletion |
| WF08 | Periodic | Reconcile remote private/status/schedule; no blind reupload |

V3.2: n8n schedules and notifies idempotent backend commands only. The budget broker and release service are mandatory; no direct paid provider or upload node. Review current SUL eligibility.
