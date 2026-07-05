-- Migration: AddIsClientFacingToBankAccountPairing
-- Description: Add IsClientFacing column to BankAccountPairings table and set Bryan Maiden's Investec account as client-facing

-- Add the IsClientFacing column if it doesn't exist
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'BankAccountPairings' AND column_name = 'IsClientFacing'
    ) THEN
        ALTER TABLE "BankAccountPairings" ADD COLUMN "IsClientFacing" boolean NOT NULL DEFAULT false;
    END IF;
END $$;

-- Set Bryan Maiden's Investec account (account number 9022788817) as client-facing
UPDATE "BankAccountPairings"
SET "IsClientFacing" = true,
    "LastModified" = NOW()
WHERE "AccountNumber" = '9022788817'
  AND "BankName" LIKE '%Investec%'
  AND "SwiftCode" = 'IVESZAJJ';

-- Also update any existing bank account pairings for Bryan Maiden by vault reference
UPDATE "BankAccountPairings"
SET "IsClientFacing" = true,
    "LastModified" = NOW()
WHERE "VaultId" IN (
    SELECT "Id" FROM "Vaults" 
    WHERE "OwnerId" LIKE '%Bryan%Maiden%' 
       OR "OwnerId" LIKE '%bryan-maiden%'
       OR "OwnerId" LIKE '%bryan.maiden%'
)
AND "BankName" LIKE '%Investec%';
