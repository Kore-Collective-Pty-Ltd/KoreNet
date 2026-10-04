-- Migration: AddIfichStateStores
-- Created: 2026-11-01
-- Description: Generic durable state store for IFICH.Module — replaces the
--   static ConcurrentDictionary state in all ten IFICH services (guarantees,
--   evidence registry, settlement finality, netting, capital, risk,
--   recognition, notarisation, legal replay, violations). Secondary lookups
--   (by KoreId / participant / sequence) go through IfichStateIndexes;
--   monotonic counters through IfichSequences.
-- Required by: EfIfichStateStore (IFICH.Module)

CREATE TABLE IF NOT EXISTS "IfichStateEntries" (
    "StoreName" character varying(64) NOT NULL,
    "EntryKey" character varying(160) NOT NULL,
    "PayloadJson" text NOT NULL DEFAULT '{}',
    "CreatedAtUtc" timestamp with time zone NOT NULL,
    "UpdatedAtUtc" timestamp with time zone NOT NULL,
    CONSTRAINT "PK_IfichStateEntries" PRIMARY KEY ("StoreName", "EntryKey")
);

CREATE TABLE IF NOT EXISTS "IfichStateIndexes" (
    "StoreName" character varying(64) NOT NULL,
    "IndexName" character varying(64) NOT NULL,
    "IndexValue" character varying(160) NOT NULL,
    "EntryKey" character varying(160) NOT NULL,
    CONSTRAINT "PK_IfichStateIndexes" PRIMARY KEY ("StoreName", "IndexName", "IndexValue", "EntryKey")
);
CREATE INDEX IF NOT EXISTS "IX_IfichStateIndexes_Lookup" ON "IfichStateIndexes" ("StoreName", "IndexName", "IndexValue");

CREATE TABLE IF NOT EXISTS "IfichSequences" (
    "SequenceName" character varying(64) NOT NULL,
    "Value" bigint NOT NULL DEFAULT 0,
    CONSTRAINT "PK_IfichSequences" PRIMARY KEY ("SequenceName")
);
