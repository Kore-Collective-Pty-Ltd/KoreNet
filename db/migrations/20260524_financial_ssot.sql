-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Financial SSOT: single PostgreSQL source for all value-linked transactional records.
-- Database: korenet_crm

CREATE TABLE IF NOT EXISTS financial_ssot (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    record_id           TEXT NOT NULL,
    record_type         TEXT NOT NULL,
    category            TEXT NOT NULL DEFAULT 'instrument',
    name                TEXT,
    issuer              TEXT,
    holder              TEXT,
    currency            TEXT DEFAULT 'USD',
    amount              NUMERIC(24, 4),
    face_value          NUMERIC(24, 4),
    isin                TEXT,
    cusip               TEXT,
    instrument_kore_id  TEXT,
    uetr                TEXT,
    status              TEXT DEFAULT 'ACTIVE',
    issue_date          DATE,
    maturity_date       DATE,
    sector              TEXT,
    country             TEXT,
    source_system       TEXT NOT NULL,
    source_path         TEXT,
    metadata            JSONB DEFAULT '{}'::jsonb,
    ssot_effective_from DATE NOT NULL DEFAULT CURRENT_DATE,
    imported_at         TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (record_id, source_system)
);

CREATE INDEX IF NOT EXISTS financial_ssot_record_type_idx ON financial_ssot (record_type);
CREATE INDEX IF NOT EXISTS financial_ssot_isin_idx ON financial_ssot (isin) WHERE isin IS NOT NULL;
CREATE INDEX IF NOT EXISTS financial_ssot_category_idx ON financial_ssot (category);
CREATE INDEX IF NOT EXISTS financial_ssot_source_idx ON financial_ssot (source_system);

COMMENT ON TABLE financial_ssot IS
    'Canonical KoreNet financial record store: NCDs, bonds, T-bills, vaults, payments, transfers.';
