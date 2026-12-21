-- Migration: AddVaultOwnershipStructure
-- Created: 2026-08-13
-- Description: Adds joint-owner, secondary-custodian, ownership-tier and
--              ownership-evidence columns to "Vaults".
--
-- Rationale: VaultRecord previously carried a single "OwnerId" and a single
-- "Custodian". Instruments such as Investec certificate 103.357.777 record an
-- entity owner PLUS a joint natural-person owner PLUS two named custodians,
-- which the old shape could not represent. Records therefore collapsed the
-- custodian/tenant into "OwnerId", producing ownership that contradicts the
-- governing instruments.
--
-- Additive only. No existing column is altered or dropped, and no ownership
-- value is written here — backfill is performed by a separate gated runbook
-- once the governing instrument for each vault is identified.

ALTER TABLE "Vaults"
    ADD COLUMN IF NOT EXISTS "SecondaryCustodians" text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS "JointOwners"         text[] NOT NULL DEFAULT '{}',
    ADD COLUMN IF NOT EXISTS "OwnershipTier"       integer NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "OwnershipEvidenceRef" text   NOT NULL DEFAULT '';

COMMENT ON COLUMN "Vaults"."OwnerId" IS
    'Beneficial owner of record. Must correspond to the party named in the instrument at OwnershipEvidenceRef. Not a tenant or operator identifier.';
COMMENT ON COLUMN "Vaults"."JointOwners" IS
    'Additional owners of record holding jointly with OwnerId.';
COMMENT ON COLUMN "Vaults"."Custodian" IS
    'Primary custodian. Holds and operates; does not own.';
COMMENT ON COLUMN "Vaults"."SecondaryCustodians" IS
    'Additional custodians with signatory rights.';
COMMENT ON COLUMN "Vaults"."OwnershipTier" IS
    '0 Unassigned, 1 InfinityAccount, 2 InfinityVault, 3 InfinityFoundationAccount, 4 Corporate, 5 TenantCustodied, 6 SystemInternal.';
COMMENT ON COLUMN "Vaults"."OwnershipEvidenceRef" IS
    'Reference to the executed instrument evidencing ownership. Empty means unevidenced: the record must not be presented externally as proof of ownership.';

CREATE INDEX IF NOT EXISTS "IX_Vaults_OwnershipTier" ON "Vaults" ("OwnershipTier");
