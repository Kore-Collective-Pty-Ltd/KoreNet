BEGIN;
CREATE SCHEMA IF NOT EXISTS executor_persistence;
REVOKE ALL ON SCHEMA executor_persistence FROM PUBLIC;
CREATE TABLE IF NOT EXISTS executor_persistence.schema_version (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    version integer NOT NULL CHECK (version = 1)
);
INSERT INTO executor_persistence.schema_version VALUES (true, 1) ON CONFLICT DO NOTHING;
CREATE TABLE IF NOT EXISTS executor_persistence.runs (
    tenant_id uuid NOT NULL,
    correlation_id uuid NOT NULL,
    runbook_id text NOT NULL,
    idempotency_key_sha256 text NOT NULL CHECK (idempotency_key_sha256 ~ '^[a-f0-9]{64}$'),
    parameters_sha256 text NOT NULL CHECK (parameters_sha256 ~ '^[a-f0-9]{64}$'),
    authority_id text NOT NULL,
    acceptance_receipt jsonb NOT NULL,
    phase text NOT NULL DEFAULT 'DISPATCHING' CHECK (phase IN ('DISPATCHING', 'ACCEPTED', 'COMPLETED', 'FAILED', 'UNKNOWN')),
    result text CHECK (result IS NULL OR jsonb_typeof(result::jsonb) IS NOT NULL),
    result_sha256 text CHECK (result_sha256 ~ '^[a-f0-9]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    recorded_at timestamptz,
    PRIMARY KEY (tenant_id, correlation_id),
    UNIQUE (tenant_id, runbook_id, idempotency_key_sha256),
    CHECK ((phase = 'DISPATCHING' AND recorded_at IS NULL AND result IS NULL AND result_sha256 IS NULL)
        OR (phase <> 'DISPATCHING' AND recorded_at IS NOT NULL AND result IS NOT NULL AND result_sha256 IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS executor_persistence.artifacts (
    tenant_id uuid NOT NULL,
    correlation_id uuid NOT NULL,
    name text NOT NULL CHECK (length(name) BETWEEN 1 AND 512),
    content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[a-f0-9]{64}$'),
    content bytea NOT NULL CHECK (octet_length(content) <= 67108864),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, correlation_id, name),
    FOREIGN KEY (tenant_id, correlation_id) REFERENCES executor_persistence.runs (tenant_id, correlation_id)
);
CREATE TABLE IF NOT EXISTS executor_persistence.operation_claims (
    tenant_id uuid NOT NULL,
    correlation_id uuid NOT NULL,
    runbook_id text NOT NULL,
    reference_sha256 text NOT NULL CHECK (reference_sha256 ~ '^[a-f0-9]{64}$'),
    idempotency_id uuid NOT NULL,
    payload_sha256 text NOT NULL CHECK (payload_sha256 ~ '^[a-f0-9]{64}$'),
    binding_sha256 text NOT NULL CHECK (binding_sha256 ~ '^[a-f0-9]{64}$'),
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, runbook_id, reference_sha256),
    UNIQUE (tenant_id, runbook_id, idempotency_id),
    FOREIGN KEY (tenant_id, correlation_id) REFERENCES executor_persistence.runs (tenant_id, correlation_id)
);
CREATE TABLE IF NOT EXISTS executor_persistence.evidence_exports (
    tenant_id uuid NOT NULL,
    bundle_sha256 text NOT NULL CHECK (bundle_sha256 ~ '^[a-f0-9]{64}$'),
    deployment_uid uuid NOT NULL,
    export_correlation_id uuid NOT NULL,
    exported_at timestamptz NOT NULL,
    raw_bundle bytea NOT NULL CHECK (octet_length(raw_bundle) <= 402653184),
    imported_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, bundle_sha256)
);
CREATE TABLE IF NOT EXISTS executor_persistence.historical_evidence (
    tenant_id uuid NOT NULL,
    bundle_sha256 text NOT NULL,
    deployment_uid uuid NOT NULL,
    pod_uid uuid NOT NULL,
    source_path text NOT NULL,
    content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[a-f0-9]{64}$'),
    content bytea NOT NULL CHECK (octet_length(content) <= 67108864),
    PRIMARY KEY (tenant_id, bundle_sha256, pod_uid, source_path),
    FOREIGN KEY (tenant_id, bundle_sha256) REFERENCES executor_persistence.evidence_exports (tenant_id, bundle_sha256)
);
CREATE INDEX IF NOT EXISTS historical_evidence_source_lookup
    ON executor_persistence.historical_evidence (tenant_id, deployment_uid, source_path);
REVOKE ALL ON ALL TABLES IN SCHEMA executor_persistence FROM PUBLIC;
COMMIT;
