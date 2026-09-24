-- Migration: VaultReservationV2
-- Created: 2026-05-07
-- Description: Two-phase treasury reservation protocol + VaultBalances split table
-- Required by: PrepareReservationAsync / sovereign stack treasury phases

ALTER TABLE "TreasuryReservations"
    ALTER COLUMN "Status" TYPE character varying(20);

UPDATE "TreasuryReservations" SET "Status" =
    CASE
        WHEN LOWER("Status") IN ('reserved', 'pending')              THEN 'RESERVED'
        WHEN LOWER("Status") IN ('committed', 'completed')           THEN 'COMMITTED'
        WHEN LOWER("Status") IN ('rolled_back', 'released')          THEN 'RELEASED'
        WHEN LOWER("Status") IN ('expired')                          THEN 'EXPIRED'
        ELSE 'EXPIRED'
    END
WHERE "Status" NOT IN ('RESERVED','COMMITTED','RELEASED','EXPIRED');

ALTER TABLE "TreasuryReservations"
    ADD COLUMN IF NOT EXISTS "IdempotencyKey" character varying(300) NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS "RequestHash"    character varying(128) NOT NULL DEFAULT 'legacy-migration',
    ADD COLUMN IF NOT EXISTS "ExpiresAt"      timestamp with time zone NOT NULL DEFAULT NOW(),
    ADD COLUMN IF NOT EXISTS "CommittedAt"    timestamp with time zone,
    ADD COLUMN IF NOT EXISTS "ReleasedAt"     timestamp with time zone,
    ADD COLUMN IF NOT EXISTS "CorrelationId"  character varying(100);

UPDATE "TreasuryReservations"
   SET "IdempotencyKey" = "ReservationId"
 WHERE "IdempotencyKey" = '';

CREATE UNIQUE INDEX IF NOT EXISTS "IX_TreasuryReservations_IdempotencyKey"
    ON "TreasuryReservations" ("IdempotencyKey");

CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_VaultId_Status_ExpiresAt"
    ON "TreasuryReservations" ("VaultId", "Status", "ExpiresAt");

CREATE INDEX IF NOT EXISTS "IX_TreasuryReservations_VaultId_CreatedAt"
    ON "TreasuryReservations" ("VaultId", "CreatedAt");

CREATE TABLE IF NOT EXISTS "VaultBalances" (
    "VaultId"          character varying(50)  NOT NULL,
    "Currency"         character varying(10)  NOT NULL,
    "AvailableBalance" numeric(18,2)          NOT NULL,
    "ReservedBalance"  numeric(18,2)          NOT NULL,
    "UpdatedAt"        timestamp with time zone NOT NULL,
    CONSTRAINT "PK_VaultBalances" PRIMARY KEY ("VaultId"),
    CONSTRAINT "CK_VaultBalances_NonNegative" CHECK ("AvailableBalance" >= 0 AND "ReservedBalance" >= 0)
);

INSERT INTO "VaultBalances" ("VaultId", "Currency", "AvailableBalance", "ReservedBalance", "UpdatedAt")
SELECT "Id",
       "Currency",
       GREATEST(CAST("Balance" AS numeric(18,2)), 0),
       0,
       NOW()
FROM "Vaults"
ON CONFLICT ("VaultId") DO NOTHING;

INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260507000001_VaultReservationV2', '10.0.3')
ON CONFLICT ("MigrationId") DO NOTHING;
