-- KoreNet Omega 20 — Carbon / Sustainability Intelligence persistence schema.
-- Append-only audit sink of the carbon reports CARB produced. CARB reads
-- telemetry + grid intensity upstream; this schema stores only its own signed
-- outputs. Applied idempotently by carb/persistence.py at startup. Emissions
-- are NUMERIC (exact).

CREATE SCHEMA IF NOT EXISTS carbon;

CREATE TABLE IF NOT EXISTS carbon.carbon_report (
    correlation_id            UUID PRIMARY KEY,
    generated_at              TIMESTAMPTZ NOT NULL,
    workload_count            INTEGER NOT NULL,
    total_kg_co2e             NUMERIC(24,6) NOT NULL,
    total_energy_kwh          NUMERIC(24,6) NOT NULL,
    potential_saving_kg_co2e  NUMERIC(24,6) NOT NULL,
    recommendation_count      INTEGER NOT NULL,
    proposal_count            INTEGER NOT NULL,
    report                    JSONB NOT NULL,
    lick_signature            JSONB
);

CREATE INDEX IF NOT EXISTS ix_carbon_report_generated_at
    ON carbon.carbon_report (generated_at DESC);

CREATE INDEX IF NOT EXISTS ix_carbon_report_jsonb
    ON carbon.carbon_report USING GIN (report jsonb_path_ops);

-- Convenience view: reports with material carbon-saving potential.
CREATE OR REPLACE VIEW carbon.material_savings AS
SELECT correlation_id,
       generated_at,
       total_kg_co2e,
       potential_saving_kg_co2e,
       recommendation_count,
       proposal_count
FROM carbon.carbon_report
WHERE potential_saving_kg_co2e > 0
ORDER BY potential_saving_kg_co2e DESC, generated_at DESC;

COMMENT ON TABLE carbon.carbon_report IS
  'Append-only audit trail of LICK-signed carbon / sustainability intelligence reports.';
COMMENT ON COLUMN carbon.carbon_report.potential_saving_kg_co2e IS
  'Exact NUMERIC kgCO2e reduction across all propose-only region recommendations.';
