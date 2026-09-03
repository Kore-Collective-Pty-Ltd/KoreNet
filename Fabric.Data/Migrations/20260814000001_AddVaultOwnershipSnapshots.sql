-- Migration: AddVaultOwnershipSnapshots
-- Created: 2026-08-14
-- Description: Pre-change snapshot store for RB-VAULT-OWNERSHIP-BACKFILL-001.
--
-- The backfill rewrites ownership/custody columns on "Vaults". Before any write
-- it captures the exact prior value of every mutated row here, keyed by run.
-- Rollback restores from this table, so it must exist before the runbook may
-- apply changes.
--
-- Append-only by convention: rows are never updated, only inserted and read.

CREATE TABLE IF NOT EXISTS "VaultOwnershipSnapshots" (
    "Id"                    bigserial PRIMARY KEY,
    "RunCorrelationId"      uuid        NOT NULL,
    "RunbookId"             text        NOT NULL,
    "VaultId"               text        NOT NULL,
    "CapturedAt"            timestamptz NOT NULL DEFAULT now(),
    -- Exact prior values of the mutable ownership columns.
    "PriorOwnerId"              text    NOT NULL DEFAULT '',
    "PriorJointOwners"          text[]  NOT NULL DEFAULT '{}',
    "PriorCustodian"            text    NOT NULL DEFAULT '',
    "PriorSecondaryCustodians"  text[]  NOT NULL DEFAULT '{}',
    "PriorOwnershipTier"        integer NOT NULL DEFAULT 0,
    "PriorOwnershipEvidenceRef" text    NOT NULL DEFAULT '',
    "PriorAuditTrail"           text,
    "PriorLastModified"         timestamptz,
    -- Checksum over the immutable columns at capture time. Compared after the
    -- write; any difference means the run touched a forbidden column.
    "ImmutableChecksum"     text        NOT NULL,
    CONSTRAINT "UQ_VaultOwnershipSnapshots_Run_Vault"
        UNIQUE ("RunCorrelationId", "VaultId")
);

CREATE INDEX IF NOT EXISTS "IX_VaultOwnershipSnapshots_Run"
    ON "VaultOwnershipSnapshots" ("RunCorrelationId");
CREATE INDEX IF NOT EXISTS "IX_VaultOwnershipSnapshots_Vault"
    ON "VaultOwnershipSnapshots" ("VaultId");

COMMENT ON TABLE "VaultOwnershipSnapshots" IS
    'Pre-change snapshot of vault ownership columns for RB-VAULT-OWNERSHIP-BACKFILL-001. Append-only; the rollback source of truth.';
COMMENT ON COLUMN "VaultOwnershipSnapshots"."ImmutableChecksum" IS
    'Checksum over Balance, Currency, IsLocked, signers and limits at capture time. Must be unchanged after the write or the run is rolled back.';
