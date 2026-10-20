-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: inward_confirmations evidence table for the Inward Confirmation Ingestor.
--
-- Capture-only evidence store. Rows are GENUINE inbound bank confirmations
-- (MT910 / camt.054 / gpi Tracker) correlated to our outward payment by UETR.
-- The Payment Confirmation Reconciler reads this (via the ingestor's
-- EVIDENCE_SOURCE_URL) and reconciles on UETR. This table never holds payment
-- state; it holds the account-servicer (inward) reference the bank assigned.

CREATE SCHEMA IF NOT EXISTS settlement;

CREATE TABLE IF NOT EXISTS settlement.inward_confirmations (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    uetr               varchar(64)  NOT NULL,
    source             varchar(16)  NOT NULL,   -- MT910 | camt.054 | gpi
    bank_reference     varchar(140) NOT NULL,   -- inward / account-servicer reference
    swift              varchar(15),
    bank_name          varchar(200),
    bank_role          varchar(32)  NOT NULL DEFAULT 'unknown',
    amount             numeric(38,4),
    currency           varchar(3),
    ack_status         varchar(32),
    value_date         varchar(32),
    related_reference  varchar(140),
    raw_payload_hash   varchar(64),
    captured_at        timestamptz  NOT NULL DEFAULT now(),
    evidence_ref       varchar(200),
    created_at         timestamptz  NOT NULL DEFAULT now(),
    -- Idempotency: one capture per (uetr, source, bank_reference).
    CONSTRAINT uq_inward_confirmation UNIQUE (uetr, source, bank_reference)
);

CREATE INDEX IF NOT EXISTS ix_inward_confirmations_uetr
    ON settlement.inward_confirmations (uetr);
CREATE INDEX IF NOT EXISTS ix_inward_confirmations_captured_at
    ON settlement.inward_confirmations (captured_at DESC);
