-- DESIGN ONLY: NOT EXECUTED. Depends on 0001.
-- Complete project/scene entities, RLS, role grants, durable outbox and reversible
-- Alembic migration before use. No production write or provider dispatch.
CREATE TABLE provider_models (
  id uuid PRIMARY KEY, provider_key text NOT NULL, model_version text NOT NULL,
  adapter_version text NOT NULL, capabilities jsonb NOT NULL, weight_sha256 text,
  enabled boolean NOT NULL DEFAULT false, UNIQUE(provider_key, model_version, adapter_version)
);
CREATE TABLE provider_reviews (
  id uuid PRIMARY KEY, model_id uuid NOT NULL REFERENCES provider_models(id),
  kind text NOT NULL CHECK (kind IN ('LICENSE','CAPABILITY','BENCHMARK','SECURITY')),
  evidence jsonb NOT NULL, reviewer_id uuid NOT NULL, retrieved_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL, decision text NOT NULL CHECK(decision IN ('PASS','BLOCK','UNKNOWN'))
);
CREATE TABLE cost_quotes (
  tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL,
  provider_model_id uuid NOT NULL REFERENCES provider_models(id),
  revision_hash text NOT NULL, request_hash text NOT NULL, quote_hash text NOT NULL,
  max_microusd bigint NOT NULL CHECK(max_microusd>=0), currency text NOT NULL CHECK(currency='USD'),
  tariff_evidence jsonb NOT NULL, expires_at timestamptz NOT NULL,
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,quote_hash),
  FOREIGN KEY(tenant_id,run_id) REFERENCES production_runs(tenant_id,id)
);
CREATE TABLE spending_approvals (
  tenant_id uuid NOT NULL, id uuid NOT NULL, quote_id uuid NOT NULL,
  actor_id uuid NOT NULL, bound_hash text NOT NULL, expires_at timestamptz NOT NULL,
  max_microusd bigint NOT NULL CHECK(max_microusd>=0), created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,quote_id) REFERENCES cost_quotes(tenant_id,id)
);
CREATE TABLE budget_scopes (
  tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL,
  scope_kind text NOT NULL CHECK(scope_kind IN ('ACCOUNT_MONTH','CHANNEL_MONTH','CHANNEL_DAY','PROJECT','RUN','SCENE')),
  scope_key text NOT NULL, period_key text NOT NULL,
  cap_microusd bigint NOT NULL DEFAULT 0 CHECK(cap_microusd>=0),
  held_microusd bigint NOT NULL DEFAULT 0 CHECK(held_microusd>=0),
  actual_microusd bigint NOT NULL DEFAULT 0 CHECK(actual_microusd>=0),
  frozen boolean NOT NULL DEFAULT false, PRIMARY KEY(tenant_id,id),
  UNIQUE(tenant_id,scope_kind,scope_key,period_key)
);
CREATE TABLE route_decisions (
  tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL,
  revision_hash text NOT NULL, route_hash text NOT NULL, reasons jsonb NOT NULL,
  mode text NOT NULL CHECK(mode IN ('FREE_ONLY','HYBRID','CINEMATIC_PREMIUM','ADAPTIVE')),
  model_id uuid REFERENCES provider_models(id), provider_pin text,
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,run_id) REFERENCES production_runs(tenant_id,id)
);
CREATE TABLE spend_reservations (
  tenant_id uuid NOT NULL, id uuid NOT NULL, quote_id uuid NOT NULL,
  approval_id uuid, idempotency_key text NOT NULL, request_hash text NOT NULL,
  status text NOT NULL CHECK(status IN ('RESERVED','DISPATCH_INTENT','SUBMITTED','RECONCILING','SETTLED','RELEASED','OVERRUN')),
  max_microusd bigint NOT NULL CHECK(max_microusd>=0),
  actual_microusd bigint CHECK(actual_microusd>=0),
  external_job_id text, evidence jsonb NOT NULL DEFAULT '{}',
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,idempotency_key),
  FOREIGN KEY(tenant_id,quote_id) REFERENCES cost_quotes(tenant_id,id),
  FOREIGN KEY(tenant_id,approval_id) REFERENCES spending_approvals(tenant_id,id)
);
CREATE TABLE reservation_scope_links (
  tenant_id uuid NOT NULL, reservation_id uuid NOT NULL, scope_id uuid NOT NULL,
  PRIMARY KEY(tenant_id,reservation_id,scope_id),
  FOREIGN KEY(tenant_id,reservation_id) REFERENCES spend_reservations(tenant_id,id),
  FOREIGN KEY(tenant_id,scope_id) REFERENCES budget_scopes(tenant_id,id)
);
-- Use one transaction locking ALL applicable scope rows in canonical ID order,
-- verified quote/approval/request linkage and durable outbox; on actual overrun
-- record actual even if cap exceeded, freeze paid work. Never release hold on
-- timeout without confirmation. Add immutable audit events and tests. No RLS
-- assumed; DO NOT expose these design tables.
