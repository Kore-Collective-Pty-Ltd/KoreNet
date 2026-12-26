-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Migration: vault attribution of bank-confirmed statement credits.
--
-- The gap this closes: a vault balance could previously only be set by writing a
-- number directly. Nothing linked a balance to evidence, so a seeded figure and a
-- real one were indistinguishable once written.
--
-- This table is the only sanctioned origin for a non-zero vault balance. One row
-- per (statement entry -> vault) attribution, carrying the evidence it came from.
--
-- Direction is one-way and deliberately so. A bank-confirmed credit MAY be
-- attributed to a vault; a vault row can never become money in an account. That
-- mirrors the subledger permission already agreed with the bank:
--   "An amount may be recognized once only" and "no fabricated Bank balance".
--
-- Consequences of the constraints below:
--   * UNIQUE (statement_entry_id) enforces recognise-once. The same bank credit
--     cannot be attributed to two vaults, nor twice to one.
--   * amount > 0 means this table can only ever evidence a credit. Reversals are
--     recorded by attributing the bank's own reversal entry, never by editing a row.
--   * The FK is ON DELETE RESTRICT, not CASCADE: deleting captured bank evidence
--     that a balance depends on must fail loudly rather than silently orphan it.

CREATE SCHEMA IF NOT EXISTS settlement;

CREATE TABLE IF NOT EXISTS settlement.vault_attributions (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vault_id            varchar(200) NOT NULL,
    statement_entry_id  uuid         NOT NULL
        REFERENCES settlement.inward_statement_entries (id) ON DELETE RESTRICT,
    statement_id        uuid         NOT NULL
        REFERENCES settlement.inward_statements (id) ON DELETE RESTRICT,
    amount              numeric(38,4) NOT NULL,
    currency            varchar(3)   NOT NULL,
    account             varchar(140) NOT NULL,   -- the bank account the credit landed in
    evidence_ref        varchar(200),            -- statement reference as printed by the bank
    runbook_id          varchar(120) NOT NULL,
    correlation_id      varchar(120) NOT NULL,
    attributed_by       varchar(200) NOT NULL,
    attributed_at       timestamptz  NOT NULL DEFAULT now(),
    created_at          timestamptz  NOT NULL DEFAULT now(),

    CONSTRAINT ck_vault_attribution_positive CHECK (amount > 0),
    CONSTRAINT ck_vault_attribution_currency CHECK (char_length(currency) = 3)
);

-- Recognise-once. This is the constraint that makes double counting impossible
-- rather than merely discouraged.
CREATE UNIQUE INDEX IF NOT EXISTS uq_vault_attribution_entry
    ON settlement.vault_attributions (statement_entry_id);

CREATE INDEX IF NOT EXISTS ix_vault_attributions_vault
    ON settlement.vault_attributions (vault_id);
CREATE INDEX IF NOT EXISTS ix_vault_attributions_attributed_at
    ON settlement.vault_attributions (attributed_at DESC);

COMMENT ON TABLE settlement.vault_attributions IS
    'Sanctioned origin of every non-zero vault balance. Each row ties a vault to one '
    'bank-confirmed statement credit. A balance not reconstructible from this table '
    'was not evidenced by a bank.';

-- Derived view: what each vault balance SHOULD be, from evidence alone.
-- Comparing this against public."VaultBalances" tells you, per vault, how much of a
-- reported balance is backed by a bank statement and how much was simply written.
CREATE OR REPLACE VIEW settlement.vault_attributed_balances AS
SELECT vault_id,
       currency,
       sum(amount)  AS attributed_balance,
       count(*)     AS attribution_count,
       max(attributed_at) AS last_attributed_at
  FROM settlement.vault_attributions
 GROUP BY vault_id, currency;
