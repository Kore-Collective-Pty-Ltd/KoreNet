-- Migration: AddAtomicSwapStore
-- Created: 2026-11-26
-- Description: Durable store for atomic-swap attempts executed through
--   IBlockchainAtomicSwapService (KoreNet.API). PostgreSQL variant of
--   Migrations/SqlServer/20261126000003_AddAtomicSwapStore.sql.
--   One row per swap: written EXECUTING before the governed on-chain call,
--   updated to COMPLETED / FAILED with the real transaction hash afterwards.
--   No transaction hash is stored unless a real rail reports one.

CREATE TABLE IF NOT EXISTS "AtomicSwapRecords" (
    "SwapId" character varying(64) NOT NULL,
    "GiveAsset" character varying(32) NOT NULL,
    "GiveAmount" numeric(38,18) NOT NULL,
    "ReceiveAsset" character varying(32) NOT NULL,
    "FromAddress" character varying(256),
    "Network" character varying(64),
    "CorrelationId" character varying(128),
    "Status" character varying(32) NOT NULL,
    "TransactionHash" character varying(256),
    "Error" character varying(2000),
    "DetailsJson" text,
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "CompletedAtUtc" timestamp with time zone,
    CONSTRAINT "PK_AtomicSwapRecords" PRIMARY KEY ("SwapId")
);

CREATE INDEX IF NOT EXISTS "IX_AtomicSwapRecords_StatusCreatedAtUtc"
    ON "AtomicSwapRecords" ("Status", "CreatedAtUtc");
CREATE INDEX IF NOT EXISTS "IX_AtomicSwapRecords_CorrelationId"
    ON "AtomicSwapRecords" ("CorrelationId");
