
CREATE TABLE IF NOT EXISTS "ULLSnapshots" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "SnapshotAt" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "UllValue" NUMERIC(38, 18) NOT NULL,
    "Aggregated" NUMERIC(38, 18) NOT NULL,
    CONSTRAINT "CK_ULLSnapshots_Values_Positive" CHECK ("UllValue" >= 0 AND "Aggregated" >= 0)
);

CREATE INDEX IF NOT EXISTS "IX_ULLSnapshots_SnapshotAt" ON "ULLSnapshots" ("SnapshotAt" DESC);

COMMENT ON TABLE "ULLSnapshots" IS 'Unified Liquidity Layer snapshots for Basel III risk-weighted asset tracking';
COMMENT ON COLUMN "ULLSnapshots"."Id" IS 'Unique identifier for the snapshot';
COMMENT ON COLUMN "ULLSnapshots"."SnapshotAt" IS 'Timestamp when the snapshot was taken';
COMMENT ON COLUMN "ULLSnapshots"."UllValue" IS 'Current ULL value with 18 decimal precision';
COMMENT ON COLUMN "ULLSnapshots"."Aggregated" IS 'Aggregated ULL value with 18 decimal precision';
