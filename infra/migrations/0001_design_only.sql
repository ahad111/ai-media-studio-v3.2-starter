-- DESIGN SKETCH ONLY: not executed, not production migration.
-- Use Alembic, add remaining tables / tenancy / RLS tests / rollback and review.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE tenants (
    id uuid PRIMARY KEY, name text NOT NULL
);
CREATE TABLE channels (
    tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL,
    youtube_channel_id text, config jsonb NOT NULL DEFAULT '{}',
    paused boolean NOT NULL DEFAULT true,
    PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,youtube_channel_id)
);
CREATE TABLE production_runs (
    tenant_id uuid NOT NULL, id uuid NOT NULL, channel_id uuid NOT NULL,
    local_date date NOT NULL, state text NOT NULL, version integer NOT NULL DEFAULT 1,
    thread_id text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(tenant_id,id),
    FOREIGN KEY(tenant_id,channel_id) REFERENCES channels(tenant_id,id),
    UNIQUE(tenant_id,channel_id,local_date), UNIQUE(tenant_id,thread_id)
);
CREATE TABLE artifacts (
    tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL,
    kind text NOT NULL, revision integer NOT NULL, object_key text NOT NULL,
    sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
    PRIMARY KEY(tenant_id,id),
    FOREIGN KEY(tenant_id,run_id) REFERENCES production_runs(tenant_id,id)
);
CREATE TABLE approvals (
    tenant_id uuid NOT NULL, id uuid NOT NULL, run_id uuid NOT NULL,
    actor_id uuid NOT NULL, scope text NOT NULL, bound_hash text NOT NULL,
    decision text NOT NULL CHECK(decision IN ('APPROVE','REJECT')),
    expires_at timestamptz NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(tenant_id,id),
    FOREIGN KEY(tenant_id,run_id) REFERENCES production_runs(tenant_id,id)
);
CREATE TABLE outbox (
    tenant_id uuid NOT NULL REFERENCES tenants(id), event_id uuid NOT NULL,
    event_type text NOT NULL, payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz,
    PRIMARY KEY(tenant_id,event_id)
);
-- No service role/grants/RLS policy allowed to be assumed. Do NOT expose these
-- tables until auth context + verified tenant policies and full migrations exist.
