-- Append-only pre-change snapshots for RB-VAULT-OWNERSHIP-BACKFILL-001.
CREATE TABLE IF NOT EXISTS "VaultOwnershipSnapshots" (
    "Id" bigserial PRIMARY KEY,
    "RunCorrelationId" uuid NOT NULL,
    "RunbookId" text NOT NULL,
    "VaultId" text NOT NULL,
    "CapturedAt" timestamptz NOT NULL DEFAULT now(),
    "PriorOwnerId" text NOT NULL DEFAULT '',
    "PriorJointOwners" text[] NOT NULL DEFAULT '{}',
    "PriorCustodian" text NOT NULL DEFAULT '',
    "PriorSecondaryCustodians" text[] NOT NULL DEFAULT '{}',
    "PriorOwnershipTier" integer NOT NULL DEFAULT 0,
    "PriorOwnershipEvidenceRef" text NOT NULL DEFAULT '',
    "PriorAuditTrail" text,
    "PriorLastModified" timestamptz,
    "ImmutableChecksum" text NOT NULL,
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
