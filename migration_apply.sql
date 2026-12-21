-- Apply pending EF migrations to korenet_fabric
-- Migration 1: 20260327132328_AddCredentialRegistrySystem
-- Migration 2: 20260328000000_AddUnifiedAccountFieldsToNostro (recorded only, superseded by Migration 3)
-- Migration 3: 20260402035329_AddLinkedBankAccounts

BEGIN;

-- === Migration 1: AddCredentialRegistrySystem ===

-- Rename column ULLSnapshots.Timestamp -> SnapshotAt
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name='ULLSnapshots' AND column_name='Timestamp') THEN
    ALTER TABLE "ULLSnapshots" RENAME COLUMN "Timestamp" TO "SnapshotAt";
  END IF;
END $$;

-- Add Metadata to ULLSnapshots
ALTER TABLE "ULLSnapshots" ADD COLUMN IF NOT EXISTS "Metadata" text;

-- Add VaultId to ULLSnapshots
ALTER TABLE "ULLSnapshots" ADD COLUMN IF NOT EXISTS "VaultId" character varying(100);

-- Alter partner_credentials.CredentialValue maxLength 512->4096
ALTER TABLE "partner_credentials" ALTER COLUMN "CredentialValue" TYPE character varying(4096);

-- Create card_network_bins
CREATE TABLE IF NOT EXISTS card_network_bins (
    id uuid NOT NULL,
    bin_number character varying(8) NOT NULL,
    network character varying(64) NOT NULL,
    issuer_ica character varying(64),
    issuer_name character varying(256) NOT NULL,
    card_type character varying(32),
    product_category character varying(64),
    bin_range_start character varying(19),
    bin_range_end character varying(19),
    country_code character varying(2),
    authorized_services character varying(512),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    activated_at timestamp with time zone,
    expires_at timestamp with time zone,
    credential_json jsonb NOT NULL,
    CONSTRAINT "PK_card_network_bins" PRIMARY KEY (id)
);

-- Create credential_registry
CREATE TABLE IF NOT EXISTS credential_registry (
    id uuid NOT NULL,
    entity_id character varying(128) NOT NULL,
    credential_type character varying(64) NOT NULL,
    credential_json jsonb NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone,
    expires_at timestamp with time zone,
    issuing_authority character varying(256),
    regulatory_framework character varying(512),
    credential_signature character varying(512),
    CONSTRAINT "PK_credential_registry" PRIMARY KEY (id)
);

-- Create entity_credential_maps
CREATE TABLE IF NOT EXISTS entity_credential_maps (
    id uuid NOT NULL,
    entity_id character varying(128) NOT NULL,
    entity_name character varying(256) NOT NULL,
    swift_bic character varying(11),
    ap_number character varying(16),
    has_treasury_license boolean NOT NULL,
    has_blockchain_license boolean NOT NULL,
    has_clearing_license boolean NOT NULL,
    has_sovereignty_registration boolean NOT NULL,
    has_cib_code boolean NOT NULL,
    has_isin_agency boolean NOT NULL,
    has_euroclear_membership boolean NOT NULL,
    has_clearstream_membership boolean NOT NULL,
    has_card_processor boolean NOT NULL,
    card_bin_count integer NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone,
    CONSTRAINT "PK_entity_credential_maps" PRIMARY KEY (id)
);

-- Create swift_bic_configurations
CREATE TABLE IF NOT EXISTS swift_bic_configurations (
    id uuid NOT NULL,
    swift_bic character varying(11) NOT NULL,
    country_code character varying(2) NOT NULL,
    institution_code character varying(4) NOT NULL,
    location_code character varying(2) NOT NULL,
    branch_code character varying(3) NOT NULL,
    institution_name character varying(256) NOT NULL,
    city character varying(128),
    address_line1 character varying(256),
    address_line2 character varying(256),
    postal_code character varying(32),
    is_active boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    credential_json jsonb,
    CONSTRAINT "PK_swift_bic_configurations" PRIMARY KEY (id)
);

-- Record Migration 1 in history
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260327132328_AddCredentialRegistrySystem', '9.0.0')
ON CONFLICT DO NOTHING;


-- === Migration 2: AddUnifiedAccountFieldsToNostro (record only — superseded by Migration 3) ===
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260328000000_AddUnifiedAccountFieldsToNostro', '9.0.0')
ON CONFLICT DO NOTHING;


-- === Migration 3: AddLinkedBankAccounts ===

-- Add account_role to nostro_accounts
ALTER TABLE "nostro_accounts" ADD COLUMN IF NOT EXISTS account_role text;

-- Add kore_id to nostro_accounts
ALTER TABLE "nostro_accounts" ADD COLUMN IF NOT EXISTS kore_id text;

-- Create linked_bank_accounts
CREATE TABLE IF NOT EXISTS linked_bank_accounts (
    id character varying(100) NOT NULL,
    vault_id character varying(100) NOT NULL,
    kore_id character varying(100) NOT NULL,
    role character varying(50) NOT NULL,
    account_name character varying(255),
    bank_name character varying(255),
    swift_code character varying(11),
    account_number character varying(50),
    currency character varying(10),
    jurisdiction character varying(100),
    available_balance numeric NOT NULL,
    pending_balance numeric NOT NULL,
    is_reconciled boolean NOT NULL,
    linked_at timestamp with time zone NOT NULL,
    linked_by character varying(255),
    CONSTRAINT "PK_linked_bank_accounts" PRIMARY KEY (id)
);

-- Record Migration 3 in history
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20260402035329_AddLinkedBankAccounts', '9.0.0')
ON CONFLICT DO NOTHING;


COMMIT;

-- Verify
SELECT "MigrationId" FROM "__EFMigrationsHistory" ORDER BY "MigrationId" DESC LIMIT 5;
SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('credential_registry','card_network_bins','entity_credential_maps','swift_bic_configurations','linked_bank_accounts') ORDER BY table_name;
