-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: statement and network-ack evidence tables for the Inward Confirmation Ingestor.
--
-- Companion to 20260719_inward_confirmations.sql. That table correlates on UETR
-- and is therefore only usable for messages that actually carry one.
--
--   * Account statements (MT940/MT942/MT950, camt.053) are multi-entry and carry
--     NO per-message UETR. They are captured here verbatim, with the references
--     the bank actually printed. A UETR is stored on an entry only when the bank
--     stated one; it is never synthesised to force a correlation.
--   * SWIFT system messages (MT012 delivery, MT019 abort/NAK) correlate by MIR,
--     not UETR. An MT019 is a NEGATIVE ack: the original message was NOT
--     delivered. Without this table those failures are invisible.
--
-- Capture-only: nothing here holds payment state or posts to any ledger.

CREATE SCHEMA IF NOT EXISTS settlement;

CREATE TABLE IF NOT EXISTS settlement.inward_statements (
    id                    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    statement_reference   varchar(140) NOT NULL,   -- MT :20: / camt Stmt/Id
    account               varchar(140) NOT NULL,   -- MT :25: / camt Acct/Id
    source                varchar(16)  NOT NULL,   -- MT940 | MT942 | MT950 | camt.053
    statement_number      varchar(32),
    sequence_number       varchar(32),
    opening_balance       numeric(38,4),
    opening_balance_date  varchar(32),
    closing_balance       numeric(38,4),
    closing_balance_date  varchar(32),
    currency              varchar(3),
    swift                 varchar(15),
    bank_name             varchar(200),
    entry_count           integer      NOT NULL DEFAULT 0,
    raw_payload_hash      varchar(64),
    captured_at           timestamptz  NOT NULL DEFAULT now(),
    evidence_ref          varchar(200),
    created_at            timestamptz  NOT NULL DEFAULT now()
);

-- Idempotency: re-posting the same statement is a no-op, not a duplicate.
-- COALESCE is required because statement_number is nullable and NULLs are
-- distinct under a plain UNIQUE constraint.
CREATE UNIQUE INDEX IF NOT EXISTS uq_inward_statement
    ON settlement.inward_statements
    (source, account, statement_reference, COALESCE(statement_number, ''));

CREATE INDEX IF NOT EXISTS ix_inward_statements_account
    ON settlement.inward_statements (account);
CREATE INDEX IF NOT EXISTS ix_inward_statements_captured_at
    ON settlement.inward_statements (captured_at DESC);

CREATE TABLE IF NOT EXISTS settlement.inward_statement_entries (
    id                          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    statement_id                uuid NOT NULL
        REFERENCES settlement.inward_statements (id) ON DELETE CASCADE,
    line_number                 integer      NOT NULL,   -- order within the statement
    value_date                  varchar(32),
    entry_date                  varchar(32),
    credit_debit                varchar(8),              -- CRDT | DBIT
    is_reversal                 boolean      NOT NULL DEFAULT false,
    amount                      numeric(38,4),
    currency                    varchar(3),
    transaction_type            varchar(16),             -- MT940 4-char type id
    account_owner_reference     varchar(140),            -- OUR reference
    account_servicer_reference  varchar(140),            -- the BANK's reference
    supplementary               text,
    narrative                   text,                    -- :86: / AddtlNtryInf
    uetr                        varchar(64),             -- only when stated by the bank
    created_at                  timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT uq_inward_statement_entry UNIQUE (statement_id, line_number)
);

CREATE INDEX IF NOT EXISTS ix_statement_entries_statement
    ON settlement.inward_statement_entries (statement_id);
CREATE INDEX IF NOT EXISTS ix_statement_entries_uetr
    ON settlement.inward_statement_entries (uetr) WHERE uetr IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_statement_entries_owner_ref
    ON settlement.inward_statement_entries (account_owner_reference)
    WHERE account_owner_reference IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_statement_entries_servicer_ref
    ON settlement.inward_statement_entries (account_servicer_reference)
    WHERE account_servicer_reference IS NOT NULL;

CREATE TABLE IF NOT EXISTS settlement.inward_system_acks (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source            varchar(16)  NOT NULL,   -- MT012 | MT019
    mir               varchar(64),             -- tag 106 Message Input Reference
    mur               varchar(64),             -- tag 108 Message User Reference
    reason_code       varchar(32),             -- tag 432 abort reason (MT019)
    receiver          varchar(32),             -- tag 102
    delivered         boolean      NOT NULL,   -- false for MT019 (NAK)
    raw_payload_hash  varchar(64),
    captured_at       timestamptz  NOT NULL DEFAULT now(),
    evidence_ref      varchar(200),
    created_at        timestamptz  NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_inward_system_ack
    ON settlement.inward_system_acks
    (source, COALESCE(mir, ''), COALESCE(mur, ''));

CREATE INDEX IF NOT EXISTS ix_system_acks_mir
    ON settlement.inward_system_acks (mir);
CREATE INDEX IF NOT EXISTS ix_system_acks_undelivered
    ON settlement.inward_system_acks (captured_at DESC) WHERE delivered = false;
