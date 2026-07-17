-- KoreNet Database Schema Initialization
-- For FabricDb - Production Mode

-- Create Vaults table
CREATE TABLE IF NOT EXISTS "Vaults" (
    "Id" VARCHAR(255) PRIMARY KEY,
    "Owner" VARCHAR(255) NOT NULL,
    "Balance" DECIMAL(28, 8) NOT NULL DEFAULT 0,
    "Currency" VARCHAR(10) NOT NULL,
    "WeeklyLimit" DECIMAL(28, 8),
    "DailyLimit" DECIMAL(28, 8),
    "PerTxLimit" DECIMAL(28, 8),
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create StagedTransactions table
CREATE TABLE IF NOT EXISTS "StagedTransactions" (
    "Id" SERIAL PRIMARY KEY,
    "TransactionData" TEXT NOT NULL,
    "Status" VARCHAR(50) NOT NULL,
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT NOW(),
    "UpdatedAt" TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create SettlementTransactions table
CREATE TABLE IF NOT EXISTS "SettlementTransactions" (
    "Id" SERIAL PRIMARY KEY,
    "TransactionId" VARCHAR(255) NOT NULL,
    "Amount" DECIMAL(28, 8) NOT NULL,
    "Status" VARCHAR(50) NOT NULL,
    "SettledAt" TIMESTAMP NOT NULL,
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_vaults_owner ON "Vaults"("Owner");
CREATE INDEX IF NOT EXISTS idx_staged_status ON "StagedTransactions"("Status");
CREATE INDEX IF NOT EXISTS idx_settlement_txid ON "SettlementTransactions"("TransactionId");

-- Insert Sohar Bank vault if not exists
INSERT INTO "Vaults" ("Id", "Owner", "Balance", "Currency", "WeeklyLimit", "DailyLimit", "PerTxLimit")
VALUES ('sohar-bank-vault', 'Sohar Bank', 5000, 'BTC', 10000000, 2000000, 5000)
ON CONFLICT ("Id") DO NOTHING;

-- Display confirmation
SELECT 'Schema initialized successfully' as status;
SELECT COUNT(*) as vault_count FROM "Vaults";
