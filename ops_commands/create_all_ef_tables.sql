-- KoreNet Entity Framework Tables Creation Script
-- This script creates ALL missing tables defined in FabricDbContext
-- Run against korenet_fabric database on korenetprog.postgres.database.azure.com
-- Generated: 2025-12-21

-- ============================================================================
-- IDENTITY AND SEQUENCE TABLES
-- ============================================================================

-- Identities table
CREATE TABLE IF NOT EXISTS "Identities" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Type" VARCHAR(50),
    "Name" VARCHAR(255),
    "Email" VARCHAR(255),
    "Phone" VARCHAR(50),
    "Status" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP
);

-- Values table
CREATE TABLE IF NOT EXISTS "Values" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Key" VARCHAR(255),
    "Value" TEXT,
    "Type" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sequences table
CREATE TABLE IF NOT EXISTS "Sequences" (
    "Type" VARCHAR(50) NOT NULL,
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentValue" INTEGER DEFAULT 0,
    PRIMARY KEY ("Type", "MonthYear")
);

-- KoreIdTypes table
CREATE TABLE IF NOT EXISTS "KoreIdTypes" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "TypeCode" VARCHAR(50),
    "Description" VARCHAR(255),
    "Prefix" VARCHAR(20),
    "IsActive" BOOLEAN DEFAULT TRUE
);

-- ============================================================================
-- TREASURY AND NETWORK TABLES
-- ============================================================================

-- KoreTreasuries table
CREATE TABLE IF NOT EXISTS "KoreTreasuries" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Name" VARCHAR(255),
    "Currency" VARCHAR(10),
    "Balance" DECIMAL(38,18) DEFAULT 0,
    "Status" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- KoreNetworks table
CREATE TABLE IF NOT EXISTS "KoreNetworks" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Name" VARCHAR(255),
    "Type" VARCHAR(50),
    "Status" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- KoreNetworkCurrents table
CREATE TABLE IF NOT EXISTS "KoreNetworkCurrents" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "NetworkId" VARCHAR(34),
    "CurrentValue" DECIMAL(38,18),
    "UpdatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- KoreCurrencies table
CREATE TABLE IF NOT EXISTS "KoreCurrencies" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "Code" VARCHAR(10),
    "Name" VARCHAR(100),
    "Symbol" VARCHAR(10),
    "Decimals" INTEGER DEFAULT 2,
    "IsActive" BOOLEAN DEFAULT TRUE
);

-- ULLSnapshots table
CREATE TABLE IF NOT EXISTS "ULLSnapshots" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultId" VARCHAR(100),
    "UllValue" DECIMAL(38,18),
    "Aggregated" DECIMAL(38,18),
    "SnapshotAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "Metadata" TEXT
);

-- KoreSequences table
CREATE TABLE IF NOT EXISTS "KoreSequences" (
    "MonthYear" VARCHAR(10) NOT NULL,
    "CurrentType" VARCHAR(50) NOT NULL,
    "Treasury" VARCHAR(50) NOT NULL,
    "Network" VARCHAR(50) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "CurrentValue" INTEGER DEFAULT 0,
    PRIMARY KEY ("MonthYear", "CurrentType", "Treasury", "Network", "Currency")
);

-- KoreGuidRegistry table
CREATE TABLE IF NOT EXISTS "KoreGuidRegistry" (
    "DisplayId" VARCHAR(34) PRIMARY KEY,
    "FullGuid" UUID NOT NULL,
    "EntityType" VARCHAR(50),
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- TreasuryPidCodes table
CREATE TABLE IF NOT EXISTS "TreasuryPidCodes" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "PidCode" VARCHAR(50),
    "TreasuryId" VARCHAR(34),
    "Description" VARCHAR(255),
    "IsActive" BOOLEAN DEFAULT TRUE
);

-- ============================================================================
-- USER AND MIGRATION TABLES
-- ============================================================================

-- ProductionUsers table
CREATE TABLE IF NOT EXISTS "ProductionUsers" (
    "UserId" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "Username" VARCHAR(100) UNIQUE NOT NULL,
    "Email" VARCHAR(255),
    "PasswordHash" VARCHAR(255),
    "SandboxUserId" VARCHAR(100),
    "AssociatedVaultId" VARCHAR(34),
    "Role" VARCHAR(50),
    "Status" VARCHAR(50) DEFAULT 'active',
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP,
    "LastLoginAt" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_ProductionUsers_SandboxUserId" ON "ProductionUsers" ("SandboxUserId");
CREATE INDEX IF NOT EXISTS "IX_ProductionUsers_AssociatedVaultId" ON "ProductionUsers" ("AssociatedVaultId");

-- UserMigrationHistory table
CREATE TABLE IF NOT EXISTS "UserMigrationHistory" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "MigrationId" VARCHAR(100),
    "SandboxUserId" VARCHAR(100),
    "ProductionUserId" UUID,
    "Status" VARCHAR(50),
    "ErrorMessage" TEXT,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "CompletedAt" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_UserMigrationHistory_MigrationId" ON "UserMigrationHistory" ("MigrationId");
CREATE INDEX IF NOT EXISTS "IX_UserMigrationHistory_Users" ON "UserMigrationHistory" ("SandboxUserId", "ProductionUserId");

-- MigrationNotifications table
CREATE TABLE IF NOT EXISTS "MigrationNotifications" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "MigrationId" VARCHAR(100),
    "NotificationType" VARCHAR(50),
    "Recipient" VARCHAR(255),
    "Subject" VARCHAR(255),
    "Body" TEXT,
    "Status" VARCHAR(50) DEFAULT 'pending',
    "SentAt" TIMESTAMP,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_MigrationNotifications_MigrationId" ON "MigrationNotifications" ("MigrationId");
CREATE INDEX IF NOT EXISTS "IX_MigrationNotifications_StatusCreated" ON "MigrationNotifications" ("Status", "CreatedAt");

-- ============================================================================
-- TREASURY TRANSFER TABLES
-- ============================================================================

-- TreasuryRecipients table
CREATE TABLE IF NOT EXISTS "TreasuryRecipients" (
    "RecipientId" VARCHAR(50) PRIMARY KEY,
    "RecipientCode" VARCHAR(50) NOT NULL,
    "RecipientType" VARCHAR(100) NOT NULL,
    "Name" VARCHAR(200) NOT NULL,
    "ExternalReference" VARCHAR(200) NOT NULL,
    "Provider" VARCHAR(100),
    "AccountIdentifier" VARCHAR(200),
    "Notes" VARCHAR(1000),
    "KycStatus" VARCHAR(50) DEFAULT 'pending',
    "Status" VARCHAR(50) DEFAULT 'active',
    "Metadata" TEXT,
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP,
    "CreatedBy" VARCHAR(100)
);

-- TreasuryReservations table
CREATE TABLE IF NOT EXISTS "TreasuryReservations" (
    "ReservationId" VARCHAR(50) PRIMARY KEY,
    "VaultId" VARCHAR(50) NOT NULL,
    "Amount" DECIMAL(18,2) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "Purpose" VARCHAR(200),
    "Status" VARCHAR(50) DEFAULT 'active',
    "ExpiresAt" TIMESTAMP,
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "ReleasedAt" TIMESTAMP
);

-- TreasuryTransfers table
CREATE TABLE IF NOT EXISTS "TreasuryTransfers" (
    "TransferId" VARCHAR(50) PRIMARY KEY,
    "FromVaultId" VARCHAR(50) NOT NULL,
    "ToRecipientCode" VARCHAR(50) NOT NULL,
    "ReservationId" VARCHAR(50),
    "Amount" DECIMAL(18,2) NOT NULL,
    "Currency" VARCHAR(10) NOT NULL,
    "TransferType" VARCHAR(50) NOT NULL,
    "Status" VARCHAR(50) NOT NULL DEFAULT 'processing',
    "Provider" VARCHAR(100),
    "Method" VARCHAR(100),
    "DestinationDetails" TEXT,
    "Metadata" TEXT,
    "ProviderReference" VARCHAR(200),
    "ErrorMessage" VARCHAR(1000),
    "WebhookUrl" VARCHAR(200),
    "CreatedAt" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "CompletedAt" TIMESTAMP,
    "InitiatedBy" VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_FromVaultId" ON "TreasuryTransfers" ("FromVaultId");
CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_Status" ON "TreasuryTransfers" ("Status");
CREATE INDEX IF NOT EXISTS "IX_TreasuryTransfers_CreatedAt" ON "TreasuryTransfers" ("CreatedAt");

-- ============================================================================
-- CARD TABLES
-- ============================================================================

-- CardRecords table
CREATE TABLE IF NOT EXISTS "CardRecords" (
    "Id" VARCHAR(34) PRIMARY KEY,
    "CardNumberHash" VARCHAR(255) UNIQUE,
    "VaultId" VARCHAR(34),
    "CardType" VARCHAR(50),
    "CardBrand" VARCHAR(50),
    "LastFourDigits" VARCHAR(4),
    "ExpiryMonth" INTEGER,
    "ExpiryYear" INTEGER,
    "CardholderName" VARCHAR(255),
    "Status" VARCHAR(50) DEFAULT 'active',
    "DailyLimit" DECIMAL(18,2),
    "MonthlyLimit" DECIMAL(18,2),
    "Currency" VARCHAR(10),
    "IsVirtual" BOOLEAN DEFAULT FALSE,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP,
    "ActivatedAt" TIMESTAMP,
    "BlockedAt" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_CardRecords_VaultId" ON "CardRecords" ("VaultId");

-- CardVaultPairings table
CREATE TABLE IF NOT EXISTS "CardVaultPairings" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "CardId" VARCHAR(34) NOT NULL,
    "VaultId" VARCHAR(34) NOT NULL,
    "PairingType" VARCHAR(50),
    "Status" VARCHAR(50) DEFAULT 'active',
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_CardId" ON "CardVaultPairings" ("CardId");
CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_VaultId" ON "CardVaultPairings" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_CardVaultPairings_CardVault" ON "CardVaultPairings" ("CardId", "VaultId");

-- CardTransactions table (note: entity uses snake_case)
CREATE TABLE IF NOT EXISTS "card_transactions" (
    "id" VARCHAR(34) PRIMARY KEY,
    "card_id" VARCHAR(100) NOT NULL,
    "vault_id" VARCHAR(100),
    "transaction_type" VARCHAR(50) NOT NULL,
    "amount" DOUBLE PRECISION NOT NULL,
    "currency" VARCHAR(10) NOT NULL,
    "settlement_type" VARCHAR(10),
    "settlement_id" VARCHAR(100),
    "settlement_status" VARCHAR(50),
    "blockchain_anchor_hash" VARCHAR(100),
    "reference" VARCHAR(200),
    "merchant_name" VARCHAR(255),
    "merchant_category" VARCHAR(100),
    "transaction_status" VARCHAR(50),
    "aml_check_passed" BOOLEAN,
    "sanctions_check_passed" BOOLEAN,
    "kyc_verification_passed" BOOLEAN,
    "created_at" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "settled_at" TIMESTAMP,
    "audit_trail" TEXT
);

CREATE INDEX IF NOT EXISTS "IX_card_transactions_card_id" ON "card_transactions" ("card_id");
CREATE INDEX IF NOT EXISTS "IX_card_transactions_vault_id" ON "card_transactions" ("vault_id");
CREATE INDEX IF NOT EXISTS "IX_card_transactions_settlement_id" ON "card_transactions" ("settlement_id");
CREATE INDEX IF NOT EXISTS "IX_card_transactions_transaction_status" ON "card_transactions" ("transaction_status");
CREATE INDEX IF NOT EXISTS "IX_card_transactions_created_at" ON "card_transactions" ("created_at");

-- ============================================================================
-- CIS (Corporate Information Sheet) TABLES
-- ============================================================================

-- CISRecords table
CREATE TABLE IF NOT EXISTS "CISRecords" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultId" VARCHAR(34),
    "CompanyName" VARCHAR(255),
    "RegistrationNumber" VARCHAR(100),
    "TaxId" VARCHAR(100),
    "Jurisdiction" VARCHAR(100),
    "IncorporationDate" DATE,
    "BusinessType" VARCHAR(100),
    "Industry" VARCHAR(100),
    "Address" TEXT,
    "Phone" VARCHAR(50),
    "Email" VARCHAR(255),
    "Website" VARCHAR(255),
    "KycStatus" VARCHAR(50) DEFAULT 'pending',
    "AmlStatus" VARCHAR(50) DEFAULT 'pending',
    "RiskRating" VARCHAR(50),
    "Status" VARCHAR(50) DEFAULT 'active',
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP,
    "VerifiedAt" TIMESTAMP
);

-- CISOfficers table
CREATE TABLE IF NOT EXISTS "CISOfficers" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "CISRecordId" UUID,
    "FullName" VARCHAR(255),
    "Position" VARCHAR(100),
    "Email" VARCHAR(255),
    "Phone" VARCHAR(50),
    "IdNumber" VARCHAR(100),
    "IdType" VARCHAR(50),
    "Nationality" VARCHAR(100),
    "DateOfBirth" DATE,
    "OwnershipPercentage" DECIMAL(5,2),
    "IsAuthorizedSignatory" BOOLEAN DEFAULT FALSE,
    "IsBeneficialOwner" BOOLEAN DEFAULT FALSE,
    "KycStatus" VARCHAR(50) DEFAULT 'pending',
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP
);

-- CISDocuments table
CREATE TABLE IF NOT EXISTS "CISDocuments" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "CISRecordId" UUID,
    "DocumentType" VARCHAR(100),
    "DocumentName" VARCHAR(255),
    "FilePath" VARCHAR(500),
    "FileHash" VARCHAR(100),
    "FileSize" BIGINT,
    "MimeType" VARCHAR(100),
    "Status" VARCHAR(50) DEFAULT 'pending',
    "VerifiedAt" TIMESTAMP,
    "ExpiresAt" TIMESTAMP,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- CISBiometrics table
CREATE TABLE IF NOT EXISTS "CISBiometrics" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "CISOfficerId" UUID,
    "BiometricType" VARCHAR(50),
    "BiometricHash" VARCHAR(255),
    "VerificationStatus" VARCHAR(50) DEFAULT 'pending',
    "VerifiedAt" TIMESTAMP,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ULLComplianceBroadcasts table
CREATE TABLE IF NOT EXISTS "ULLComplianceBroadcasts" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "BroadcastId" VARCHAR(100) UNIQUE,
    "EntityId" VARCHAR(100),
    "EntityType" VARCHAR(50),
    "KYCStatus" VARCHAR(50),
    "AMLStatus" VARCHAR(50),
    "OFACScreeningStatus" VARCHAR(50),
    "RiskScore" INTEGER,
    "ComplianceNotes" TEXT,
    "Timestamp" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "BroadcastPayload" TEXT
);

CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_EntityId" ON "ULLComplianceBroadcasts" ("EntityId");
CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_Timestamp" ON "ULLComplianceBroadcasts" ("Timestamp");
CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_EntityTimestamp" ON "ULLComplianceBroadcasts" ("EntityId", "Timestamp");
CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_KYCStatus" ON "ULLComplianceBroadcasts" ("KYCStatus");
CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_AMLStatus" ON "ULLComplianceBroadcasts" ("AMLStatus");
CREATE INDEX IF NOT EXISTS "IX_ULLComplianceBroadcasts_OFACScreeningStatus" ON "ULLComplianceBroadcasts" ("OFACScreeningStatus");

-- UccFilings table
CREATE TABLE IF NOT EXISTS "UccFilings" (
    "Id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "VaultId" VARCHAR(34),
    "FilingNumber" VARCHAR(100),
    "FilingType" VARCHAR(50),
    "FilingJurisdiction" VARCHAR(100),
    "DebtorName" VARCHAR(255),
    "SecuredPartyName" VARCHAR(255),
    "CollateralDescription" TEXT,
    "CollateralValue" DECIMAL(38,2),
    "M1Value" DECIMAL(38,2),
    "M0Value" DECIMAL(38,2),
    "M00Value" DECIMAL(38,2),
    "FilingDate" DATE,
    "ExpirationDate" DATE,
    "Status" VARCHAR(50) DEFAULT 'active',
    "VerificationStatus" VARCHAR(50) DEFAULT 'pending',
    "VerifiedAt" TIMESTAMP,
    "CreatedAt" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "UpdatedAt" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_UccFilings_VaultId" ON "UccFilings" ("VaultId");
CREATE INDEX IF NOT EXISTS "IX_UccFilings_FilingNumber" ON "UccFilings" ("FilingNumber");
CREATE INDEX IF NOT EXISTS "IX_UccFilings_Status" ON "UccFilings" ("Status");
CREATE INDEX IF NOT EXISTS "IX_UccFilings_VerificationStatus" ON "UccFilings" ("VerificationStatus");
CREATE INDEX IF NOT EXISTS "IX_UccFilings_VaultStatus" ON "UccFilings" ("VaultId", "Status");

-- ============================================================================
-- NOSTRO TABLES
-- ============================================================================

-- nostro_accounts table
CREATE TABLE IF NOT EXISTS "nostro_accounts" (
    "nostro_account_id" VARCHAR(100) PRIMARY KEY,
    "vault_id" VARCHAR(100) NOT NULL,
    "bank_name" VARCHAR(255) NOT NULL,
    "swift_code" VARCHAR(11) NOT NULL,
    "account_number" VARCHAR(50) NOT NULL,
    "currency" VARCHAR(10) NOT NULL,
    "jurisdiction" VARCHAR(100),
    "current_balance" DOUBLE PRECISION DEFAULT 0,
    "minimum_balance" DOUBLE PRECISION DEFAULT 0,
    "maximum_balance" DOUBLE PRECISION DEFAULT 0,
    "intermediary_bank" VARCHAR(255),
    "intermediary_swift" VARCHAR(11),
    "status" VARCHAR(50) DEFAULT 'active',
    "is_active" BOOLEAN DEFAULT TRUE,
    "is_reconciled" BOOLEAN DEFAULT FALSE,
    "enable_auto_reconciliation" BOOLEAN DEFAULT FALSE,
    "enable_real_time_settlement" BOOLEAN DEFAULT FALSE,
    "authorized_signers" TEXT,
    "pending_transactions" INTEGER DEFAULT 0,
    "pending_amount" DOUBLE PRECISION DEFAULT 0,
    "last_reconciliation_date" TIMESTAMP,
    "last_transaction_date" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP,
    "created_by" VARCHAR(100)
);

CREATE INDEX IF NOT EXISTS "IX_nostro_accounts_vault_id" ON "nostro_accounts" ("vault_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_accounts_swift_code" ON "nostro_accounts" ("swift_code");
CREATE INDEX IF NOT EXISTS "IX_nostro_accounts_vault_currency" ON "nostro_accounts" ("vault_id", "currency");

-- nostro_payment_authorizations table
CREATE TABLE IF NOT EXISTS "nostro_payment_authorizations" (
    "authorization_id" VARCHAR(100) PRIMARY KEY,
    "vault_id" VARCHAR(100) NOT NULL,
    "nostro_account_id" VARCHAR(100) NOT NULL,
    "payment_type" VARCHAR(50) NOT NULL,
    "daily_limit" DOUBLE PRECISION DEFAULT 0,
    "transaction_limit" DOUBLE PRECISION DEFAULT 0,
    "allowed_currencies" TEXT,
    "allowed_rails" TEXT,
    "require_multi_signature" BOOLEAN DEFAULT FALSE,
    "multi_signature_threshold" INTEGER DEFAULT 1,
    "authorized_signers" TEXT,
    "enable_auto_approval" BOOLEAN DEFAULT FALSE,
    "enable_compliance_checks" BOOLEAN DEFAULT TRUE,
    "status" VARCHAR(50) DEFAULT 'active',
    "is_active" BOOLEAN DEFAULT TRUE,
    "activated_at" TIMESTAMP,
    "expires_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_nostro_payment_authorizations_vault_id" ON "nostro_payment_authorizations" ("vault_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_payment_authorizations_nostro_account_id" ON "nostro_payment_authorizations" ("nostro_account_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_payment_authorizations_vault_active" ON "nostro_payment_authorizations" ("vault_id", "is_active");

-- nostro_transactions table
CREATE TABLE IF NOT EXISTS "nostro_transactions" (
    "transaction_id" VARCHAR(100) PRIMARY KEY,
    "payment_id" VARCHAR(100),
    "uetr" VARCHAR(36),
    "source_vault_id" VARCHAR(100),
    "target_nostro_account_id" VARCHAR(100),
    "amount" DOUBLE PRECISION NOT NULL,
    "currency" VARCHAR(10) NOT NULL,
    "payment_reference" VARCHAR(200),
    "payment_purpose" TEXT,
    "status" VARCHAR(50) DEFAULT 'pending',
    "swift_mt103" TEXT,
    "pacs008_message" TEXT,
    "comprehensive_pdf_path" VARCHAR(500),
    "executed_at" TIMESTAMP,
    "settlement_date" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "signers" TEXT,
    "enable_t0_settlement" BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS "IX_nostro_transactions_payment_id" ON "nostro_transactions" ("payment_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_transactions_uetr" ON "nostro_transactions" ("uetr");
CREATE INDEX IF NOT EXISTS "IX_nostro_transactions_source_vault_id" ON "nostro_transactions" ("source_vault_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_transactions_target_nostro_account_id" ON "nostro_transactions" ("target_nostro_account_id");
CREATE INDEX IF NOT EXISTS "IX_nostro_transactions_status" ON "nostro_transactions" ("status");

-- ============================================================================
-- VAULT FORCED CREDITS TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS "vault_forced_credits" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "vault_id" VARCHAR(100) NOT NULL,
    "correlation_id" VARCHAR(100) NOT NULL UNIQUE,
    "uetr" VARCHAR(36),
    "amount" DECIMAL(18,2) NOT NULL,
    "currency" VARCHAR(3) NOT NULL,
    "beneficiary_name" VARCHAR(255),
    "beneficiary_account_number" VARCHAR(50),
    "beneficiary_iban" VARCHAR(34),
    "target_bank_name" VARCHAR(255),
    "target_bank_swift" VARCHAR(11),
    "target_bank_branch" VARCHAR(100),
    "settlement_reference" VARCHAR(100),
    "usi_id" VARCHAR(100),
    "status" VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    "classification" VARCHAR(50),
    "sovereign_lick_signature" VARCHAR(256),
    "standard_lick_signature" VARCHAR(256),
    "universal_lick_signature" VARCHAR(256),
    "bank_common_account_status" VARCHAR(50),
    "bank_suspense_status" VARCHAR(50),
    "customer_ledger_status" VARCHAR(50),
    "visibility_status" VARCHAR(50),
    "is_spendable" BOOLEAN DEFAULT FALSE,
    "last_error" VARCHAR(1000),
    "retry_count" INTEGER DEFAULT 0,
    "metadata" TEXT,
    "initiator_kore_id" VARCHAR(100),
    "priority" VARCHAR(20),
    "created_at" TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP,
    "settled_at" TIMESTAMP,
    "posted_at" TIMESTAMP,
    "visible_at" TIMESTAMP,
    "row_version" BYTEA
);

CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_vault_id" ON "vault_forced_credits" ("vault_id");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_uetr" ON "vault_forced_credits" ("uetr");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_status" ON "vault_forced_credits" ("status");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_classification" ON "vault_forced_credits" ("classification");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_created_at" ON "vault_forced_credits" ("created_at");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_target_bank_name" ON "vault_forced_credits" ("target_bank_name");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_currency" ON "vault_forced_credits" ("currency");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_vault_status" ON "vault_forced_credits" ("vault_id", "status");
CREATE INDEX IF NOT EXISTS "IX_vault_forced_credits_created_status" ON "vault_forced_credits" ("created_at", "status");

-- ============================================================================
-- CREDIT LINE TABLES
-- ============================================================================

-- credit_lines table
CREATE TABLE IF NOT EXISTS "credit_lines" (
    "id" VARCHAR(50) PRIMARY KEY,
    "account_id" VARCHAR(100),
    "account_type" VARCHAR(50),
    "limit_amount" DECIMAL(28,8) NOT NULL,
    "currency" VARCHAR(10) DEFAULT 'USD',
    "used_amount" DECIMAL(28,8) DEFAULT 0,
    "available_amount" DECIMAL(28,8),
    "interest_rate" DECIMAL(10,4) DEFAULT 0,
    "status" VARCHAR(50) DEFAULT 'APPROVED',
    "approved_at" TIMESTAMP,
    "expires_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP,
    "operation_kore_id" VARCHAR(100),
    "sovereign_certificate_id" VARCHAR(100),
    "ull_broadcast_id" VARCHAR(100),
    "funding_source_vault_id" VARCHAR(100),
    "bank_name" VARCHAR(200),
    "bank_swift_code" VARCHAR(20),
    "account_number" VARCHAR(100),
    "relationship_manager_name" VARCHAR(200),
    "relationship_manager_email" VARCHAR(200),
    "bank_officer_name" VARCHAR(200),
    "bank_officer_email" VARCHAR(200),
    "is_active" BOOLEAN DEFAULT TRUE,
    "is_spendable" BOOLEAN DEFAULT TRUE,
    "is_callable" BOOLEAN DEFAULT TRUE,
    "is_monetisable" BOOLEAN DEFAULT TRUE,
    "is_tradable" BOOLEAN DEFAULT TRUE
);

-- credit_line_transactions table
CREATE TABLE IF NOT EXISTS "credit_line_transactions" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "credit_line_id" VARCHAR(50) NOT NULL,
    "transaction_type" VARCHAR(50) NOT NULL,
    "amount" DECIMAL(28,8) NOT NULL,
    "currency" VARCHAR(10),
    "balance_before" DECIMAL(28,8),
    "balance_after" DECIMAL(28,8),
    "reference" VARCHAR(200),
    "description" TEXT,
    "status" VARCHAR(50) DEFAULT 'completed',
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "processed_at" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_credit_line_transactions_credit_line_id" ON "credit_line_transactions" ("credit_line_id");

-- ============================================================================
-- AUDIT AND VISIBILITY TABLES
-- ============================================================================

-- audit_visibility_repairs table
CREATE TABLE IF NOT EXISTS "audit_visibility_repairs" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "repair_job_id" VARCHAR(100),
    "operation_type" VARCHAR(50),
    "target_entity_type" VARCHAR(50),
    "target_entity_id" VARCHAR(100),
    "kore_id" VARCHAR(100),
    "uetr" VARCHAR(36),
    "vault_id" VARCHAR(100),
    "bank_code" VARCHAR(20),
    "amount" DECIMAL(18,2),
    "currency" VARCHAR(10),
    "previous_status" VARCHAR(50),
    "new_status" VARCHAR(50),
    "repair_action" VARCHAR(100),
    "repair_details" TEXT,
    "sql_executed" TEXT,
    "affected_rows" INTEGER,
    "idempotency_key" VARCHAR(100) UNIQUE,
    "success" BOOLEAN,
    "error_message" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "completed_at" TIMESTAMP
);

CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_repair_job_id" ON "audit_visibility_repairs" ("repair_job_id");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_target_entity_id" ON "audit_visibility_repairs" ("target_entity_id");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_kore_id" ON "audit_visibility_repairs" ("kore_id");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_uetr" ON "audit_visibility_repairs" ("uetr");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_vault_id" ON "audit_visibility_repairs" ("vault_id");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_bank_code" ON "audit_visibility_repairs" ("bank_code");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_created_at" ON "audit_visibility_repairs" ("created_at");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_entity_type_id" ON "audit_visibility_repairs" ("target_entity_type", "target_entity_id");
CREATE INDEX IF NOT EXISTS "IX_audit_visibility_repairs_operation_created" ON "audit_visibility_repairs" ("operation_type", "created_at");

-- ============================================================================
-- KRPT (KoreNet Real-time Payment Transaction) TABLES
-- ============================================================================

-- krpt_triggers table
CREATE TABLE IF NOT EXISTS "krpt_triggers" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "trigger_type" VARCHAR(50),
    "trigger_source" VARCHAR(100),
    "trigger_condition" TEXT,
    "is_active" BOOLEAN DEFAULT TRUE,
    "priority" INTEGER DEFAULT 0,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP
);

-- krpt_events table
CREATE TABLE IF NOT EXISTS "krpt_events" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "trigger_id" UUID,
    "event_type" VARCHAR(50),
    "event_data" TEXT,
    "status" VARCHAR(50) DEFAULT 'pending',
    "processed_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- krpt_queue table
CREATE TABLE IF NOT EXISTS "krpt_queue" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "event_id" UUID,
    "priority" INTEGER DEFAULT 0,
    "retry_count" INTEGER DEFAULT 0,
    "max_retries" INTEGER DEFAULT 3,
    "status" VARCHAR(50) DEFAULT 'queued',
    "scheduled_at" TIMESTAMP,
    "started_at" TIMESTAMP,
    "completed_at" TIMESTAMP,
    "error_message" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- krpt_archive table
CREATE TABLE IF NOT EXISTS "krpt_archive" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "original_event_id" UUID,
    "event_type" VARCHAR(50),
    "event_data" TEXT,
    "processing_result" TEXT,
    "archived_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- SENTINEL TABLES
-- ============================================================================

-- sentinel_operators table
CREATE TABLE IF NOT EXISTS "sentinel_operators" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "operator_id" VARCHAR(100) UNIQUE,
    "name" VARCHAR(255),
    "email" VARCHAR(255),
    "role" VARCHAR(50),
    "permissions" TEXT,
    "is_active" BOOLEAN DEFAULT TRUE,
    "last_login_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP
);

-- audit_sentinel_operators table
CREATE TABLE IF NOT EXISTS "audit_sentinel_operators" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "operator_id" VARCHAR(100),
    "action" VARCHAR(100),
    "target_entity" VARCHAR(100),
    "target_id" VARCHAR(100),
    "details" TEXT,
    "ip_address" VARCHAR(50),
    "user_agent" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- sentinel_live_monitor_states table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_states" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "monitor_id" VARCHAR(100),
    "component_name" VARCHAR(100),
    "status" VARCHAR(50),
    "health_score" DECIMAL(5,2),
    "last_check_at" TIMESTAMP,
    "next_check_at" TIMESTAMP,
    "metadata" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP
);

-- sentinel_live_monitor_alerts table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_alerts" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "alert_id" VARCHAR(100),
    "monitor_id" VARCHAR(100),
    "severity" VARCHAR(20),
    "alert_type" VARCHAR(50),
    "message" TEXT,
    "is_acknowledged" BOOLEAN DEFAULT FALSE,
    "acknowledged_by" VARCHAR(100),
    "acknowledged_at" TIMESTAMP,
    "resolved_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- sentinel_live_monitor_artifacts table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_artifacts" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "artifact_id" VARCHAR(100),
    "monitor_id" VARCHAR(100),
    "artifact_type" VARCHAR(50),
    "file_path" VARCHAR(500),
    "file_hash" VARCHAR(100),
    "metadata" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- sentinel_live_monitor_recoveries table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_recoveries" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "recovery_id" VARCHAR(100),
    "alert_id" VARCHAR(100),
    "recovery_type" VARCHAR(50),
    "recovery_action" TEXT,
    "status" VARCHAR(50),
    "started_at" TIMESTAMP,
    "completed_at" TIMESTAMP,
    "result" TEXT,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- sentinel_live_monitor_downstream_systems table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_downstream_systems" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "system_id" VARCHAR(100),
    "system_name" VARCHAR(255),
    "system_type" VARCHAR(50),
    "endpoint_url" VARCHAR(500),
    "health_check_url" VARCHAR(500),
    "status" VARCHAR(50),
    "last_health_check" TIMESTAMP,
    "is_active" BOOLEAN DEFAULT TRUE,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMP
);

-- sentinel_live_monitor_authority_chain_links table
CREATE TABLE IF NOT EXISTS "sentinel_live_monitor_authority_chain_links" (
    "id" UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    "chain_id" VARCHAR(100),
    "link_order" INTEGER,
    "authority_name" VARCHAR(255),
    "authority_type" VARCHAR(50),
    "public_key" TEXT,
    "signature" TEXT,
    "is_valid" BOOLEAN DEFAULT TRUE,
    "validated_at" TIMESTAMP,
    "created_at" TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- VERIFY ALL TABLES CREATED
-- ============================================================================

SELECT table_name FROM information_schema.tables 
WHERE table_schema = 'public' 
ORDER BY table_name;
