-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------


CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE OR REPLACE FUNCTION generate_uetr_32()
RETURNS VARCHAR(32)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN REPLACE(gen_random_uuid()::text, '-', '');
END;
$$;

CREATE OR REPLACE FUNCTION validate_uetr(uetr_value VARCHAR)
RETURNS BOOLEAN
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN uetr_value ~ '^[0-9a-fA-F]{32}$';
END;
$$;

CREATE TABLE IF NOT EXISTS uetr_registry (
    id SERIAL PRIMARY KEY,
    uetr VARCHAR(32) NOT NULL UNIQUE,
    transaction_id VARCHAR(100),
    kore_id VARCHAR(34),
    message_type VARCHAR(10),
    amount DECIMAL(18,2),
    currency CHAR(3),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_by VARCHAR(100),
    metadata JSONB
);

CREATE INDEX IF NOT EXISTS idx_uetr_registry_uetr ON uetr_registry(uetr);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_transaction_id ON uetr_registry(transaction_id);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_kore_id ON uetr_registry(kore_id);
CREATE INDEX IF NOT EXISTS idx_uetr_registry_created_at ON uetr_registry(created_at);

CREATE OR REPLACE PROCEDURE register_uetr(
    p_transaction_id VARCHAR(100),
    p_kore_id VARCHAR(34),
    p_message_type VARCHAR(10),
    p_amount DECIMAL(18,2),
    p_currency CHAR(3),
    p_created_by VARCHAR(100),
    p_metadata JSONB DEFAULT NULL,
    OUT p_uetr VARCHAR(32)
)
LANGUAGE plpgsql
AS $$
BEGIN
    p_uetr := generate_uetr_32();
    
    INSERT INTO uetr_registry (
        uetr,
        transaction_id,
        kore_id,
        message_type,
        amount,
        currency,
        created_by,
        metadata
    ) VALUES (
        p_uetr,
        p_transaction_id,
        p_kore_id,
        p_message_type,
        p_amount,
        p_currency,
        p_created_by,
        p_metadata
    );
END;
$$;
