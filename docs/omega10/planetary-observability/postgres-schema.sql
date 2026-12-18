-- KoreNet Omega 10 — Planetary Observability Mesh PostgreSQL schema
-- Owned schema: `pom`. POM stores only its own observability-intelligence
-- records (the signed planetary report snapshot it produced) — never live
-- fleet state. Persistence is OPTIONAL: when KORENET_PG_CONNECTION_STRING is
-- unset the store is a no-op and reports are still signed and returned.
-- Idempotent. This DDL mirrors pom/persistence.py.

CREATE SCHEMA IF NOT EXISTS pom;

CREATE TABLE IF NOT EXISTS pom.planetary_report (
    id             BIGSERIAL PRIMARY KEY,
    correlation_id TEXT NOT NULL,
    generated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    overall_health DOUBLE PRECISION NOT NULL,
    overall_status TEXT NOT NULL,
    region_count   INTEGER NOT NULL,
    service_count  INTEGER NOT NULL,
    report         JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_pom_planetary_report_correlation
    ON pom.planetary_report (correlation_id);

CREATE INDEX IF NOT EXISTS ix_pom_planetary_report_report_gin
    ON pom.planetary_report USING GIN (report);
