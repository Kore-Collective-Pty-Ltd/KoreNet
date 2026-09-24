CREATE TABLE IF NOT EXISTS "__EFMigrationsHistory" (
    "MigrationId" character varying(150) NOT NULL,
    "ProductVersion" character varying(32) NOT NULL,
    CONSTRAINT "PK___EFMigrationsHistory" PRIMARY KEY ("MigrationId")
);

START TRANSACTION;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE card_transactions (
        id character varying(34) NOT NULL,
        card_id text NOT NULL,
        vault_id text,
        transaction_type text NOT NULL,
        amount double precision NOT NULL,
        currency text NOT NULL,
        settlement_type text,
        settlement_id text,
        settlement_status text,
        blockchain_anchor_hash text,
        reference text,
        merchant_name text,
        merchant_category text,
        transaction_status text,
        aml_check_passed boolean,
        sanctions_check_passed boolean,
        kyc_verification_passed boolean,
        created_at timestamp with time zone NOT NULL,
        settled_at timestamp with time zone,
        audit_trail text,
        CONSTRAINT "PK_card_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE card_vault_pairings (
        id character varying(34) NOT NULL,
        card_id text NOT NULL,
        vault_id text NOT NULL,
        is_primary_funding boolean NOT NULL,
        pairing_status text,
        paired_at timestamp with time zone NOT NULL,
        dissolved_at timestamp with time zone,
        dissolution_reason text,
        audit_trail text,
        CONSTRAINT "PK_card_vault_pairings" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE cards (
        id character varying(34) NOT NULL,
        card_number_hash text NOT NULL,
        card_last_4 text NOT NULL,
        card_network text NOT NULL,
        vault_id text,
        is_primary_funding boolean NOT NULL,
        balance double precision NOT NULL,
        currency text,
        available_balance double precision NOT NULL,
        pending_balance double precision NOT NULL,
        is_active boolean NOT NULL,
        is_locked boolean NOT NULL,
        lock_reason text,
        auto_topup_enabled boolean NOT NULL,
        auto_topup_threshold double precision NOT NULL,
        auto_topup_amount double precision NOT NULL,
        daily_limit double precision,
        weekly_limit double precision,
        monthly_limit double precision,
        per_transaction_limit double precision,
        atm_daily_limit double precision,
        three_d_secure_enabled boolean NOT NULL,
        contactless_enabled boolean NOT NULL,
        online_transactions_enabled boolean NOT NULL,
        international_transactions_enabled boolean NOT NULL,
        atm_withdrawals_enabled boolean NOT NULL,
        ledger_sync_enabled boolean NOT NULL,
        balance_sync_enabled boolean NOT NULL,
        issuer_registration_id text,
        issuer_registration_status text,
        issuer_registration_date timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        last_modified timestamp with time zone NOT NULL,
        last_transaction_date timestamp with time zone,
        audit_trail text,
        CONSTRAINT "PK_cards" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE cis_records (
        registration_number character varying(50) NOT NULL,
        corporation_name character varying(200) NOT NULL,
        date_of_incorporation timestamp with time zone NOT NULL,
        incorporated_city character varying(100),
        incorporated_state character varying(100),
        incorporated_country character varying(100),
        registered_address character varying(500),
        mailing_address character varying(500),
        bank_name character varying(200),
        bank_address character varying(200),
        swift_code character varying(50),
        account_name character varying(200),
        local_bank_id character varying(100),
        bank_officer character varying(200),
        bank_notes text,
        certification_date timestamp with time zone NOT NULL,
        certifying_officer character varying(200),
        kyc_verified boolean NOT NULL,
        aml_cleared boolean NOT NULL,
        risk_level character varying(50),
        last_verification_date timestamp with time zone,
        verification_officer character varying(200),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_records" PRIMARY KEY (registration_number)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "Identities" (
        "Id" character varying(34) NOT NULL,
        "Username" text,
        "Email" text,
        "PasswordHash" bytea,
        "PasswordSalt" bytea,
        "CreatedAt" timestamp with time zone NOT NULL,
        "DisplayNumber" integer NOT NULL,
        CONSTRAINT "PK_Identities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreCurrencies" (
        "Code" character varying(3) NOT NULL,
        "Hex" character varying(3) NOT NULL,
        CONSTRAINT "PK_KoreCurrencies" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreGuidRegistry" (
        "DisplayId" character varying(34) NOT NULL,
        "FullGuid" uuid NOT NULL,
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_KoreGuidRegistry" PRIMARY KEY ("DisplayId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreIdTypes" (
        "Code" character varying(2) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreIdTypes" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreNetworkCurrents" (
        "Code" character varying(8) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreNetworkCurrents" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreNetworks" (
        "Code" character varying(5) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreNetworks" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreSequences" (
        "MonthYear" character varying(4) NOT NULL,
        "CurrentType" character varying(2) NOT NULL,
        "Treasury" character varying(1) NOT NULL,
        "Network" character varying(5) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "ParentSequence" integer NOT NULL,
        "CurrentSequence" integer NOT NULL,
        CONSTRAINT "PK_KoreSequences" PRIMARY KEY ("MonthYear", "CurrentType", "Treasury", "Network", "Currency")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "KoreTreasuries" (
        "Code" character varying(1) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreTreasuries" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "MigrationNotifications" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "MigrationId" character varying(34) NOT NULL,
        "NotificationType" character varying(50) NOT NULL,
        "Recipient" character varying(500) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "SentAt" timestamp with time zone,
        "RetryCount" integer NOT NULL,
        "ErrorMessage" text,
        "NotificationContent" text,
        CONSTRAINT "PK_MigrationNotifications" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "ProductionUsers" (
        "UserId" character varying(34) NOT NULL,
        "Username" character varying(200) NOT NULL,
        "EncryptedEmail" character varying(500) NOT NULL,
        "EncryptedFullName" character varying(500) NOT NULL,
        "UserType" character varying(50) NOT NULL,
        "SandboxUserId" character varying(34),
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastLoginAt" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "ComplianceVerified" boolean NOT NULL,
        "AssociatedVaultId" character varying(34),
        "Roles" text,
        "KycAmlCertificateId" character varying(1000),
        "KycAmlValidatedAt" timestamp with time zone,
        "LastComplianceCheckAt" timestamp with time zone,
        "ApiKeyHash" character varying(200),
        "ApiKeyCreatedAt" timestamp with time zone,
        "FailedLoginAttempts" integer NOT NULL,
        "AccountLockedUntil" timestamp with time zone,
        "Metadata" text,
        CONSTRAINT "PK_ProductionUsers" PRIMARY KEY ("UserId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "Sequences" (
        "Type" text NOT NULL,
        "MonthYear" text NOT NULL,
        "CurrentId" integer NOT NULL,
        CONSTRAINT "PK_Sequences" PRIMARY KEY ("Type", "MonthYear")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE settlement_transactions (
        id uuid NOT NULL,
        payment_id character varying(100) NOT NULL,
        status character varying(50) NOT NULL,
        gl_posted boolean NOT NULL,
        amount numeric(18,2) NOT NULL,
        currency character varying(3) NOT NULL,
        customer_id character varying(100),
        customer_name character varying(255),
        bank_name character varying(255),
        bank_swift character varying(11),
        vault_id character varying(100),
        settlement_reference character varying(100),
        uetr character varying(36),
        account_number character varying(50),
        branch_code character varying(20),
        gl_account character varying(50),
        description character varying(500),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        settled_at timestamp with time zone,
        posted_at timestamp with time zone,
        reconciled_at timestamp with time zone,
        last_error character varying(1000),
        retry_count integer NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_settlement_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "StagedTransactions" (
        "Id" uuid NOT NULL,
        "VaultId" character varying(128) NOT NULL,
        "Type" character varying(32) NOT NULL,
        "Amount" numeric(38,18) NOT NULL,
        "Currency" character varying(16) NOT NULL,
        "State" integer NOT NULL,
        "PreparedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "PreparedBy" character varying(128),
        "ApprovalsJson" text,
        "MetadataJson" text,
        "RowVersion" bytea,
        CONSTRAINT "PK_StagedTransactions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "TreasuryPidCodes" (
        "Id" character varying(34) NOT NULL,
        "PidCode" character varying(100) NOT NULL,
        "CodeType" character varying(50) NOT NULL,
        "Institution" character varying(100) NOT NULL,
        "TreasuryOperation" character varying(100) NOT NULL,
        "AmountLimit" double precision NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "AuditTrail" text,
        CONSTRAINT "PK_TreasuryPidCodes" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "TreasuryRecipients" (
        "RecipientId" character varying(50) NOT NULL,
        "RecipientCode" character varying(50) NOT NULL,
        "RecipientType" character varying(100) NOT NULL,
        "Name" character varying(200) NOT NULL,
        "ExternalReference" character varying(200) NOT NULL,
        "Provider" character varying(100),
        "AccountIdentifier" character varying(200),
        "Notes" character varying(1000),
        "KycStatus" character varying(50),
        "Status" character varying(50),
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "CreatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryRecipients" PRIMARY KEY ("RecipientId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "TreasuryReservations" (
        "ReservationId" character varying(50) NOT NULL,
        "VaultId" character varying(50) NOT NULL,
        "Amount" numeric(18,2) NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "Purpose" character varying(200) NOT NULL,
        "Reference" character varying(100),
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "ReservedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "InitiatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryReservations" PRIMARY KEY ("ReservationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "TreasuryTransfers" (
        "TransferId" character varying(50) NOT NULL,
        "FromVaultId" character varying(50) NOT NULL,
        "ToRecipientCode" character varying(50) NOT NULL,
        "ReservationId" character varying(50),
        "Amount" numeric(18,2) NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "TransferType" character varying(50) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "Provider" character varying(100),
        "Method" character varying(100),
        "DestinationDetails" text,
        "Metadata" text,
        "ProviderReference" character varying(200),
        "ErrorMessage" character varying(1000),
        "WebhookUrl" character varying(200),
        "CreatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "InitiatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryTransfers" PRIMARY KEY ("TransferId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "ULLComplianceBroadcasts" (
        "Id" uuid NOT NULL,
        "BroadcastId" uuid NOT NULL,
        "Timestamp" timestamp with time zone NOT NULL,
        "EntityId" text,
        "EntityName" text,
        "CISCorporationName" text,
        "CISRegistrationNumber" text,
        "CISDateOfIncorporation" timestamp with time zone NOT NULL,
        "CISJurisdiction" text,
        "CISRegisteredAddress" text,
        "CISBoardMemberCount" integer NOT NULL,
        "CISNonExecutiveDirectorCount" integer NOT NULL,
        "CISCertificationStatus" text,
        "CISCertificationDate" timestamp with time zone NOT NULL,
        "CISCertifyingOfficer" text,
        "BiometricsEnabled" boolean NOT NULL,
        "BiometricVerificationStatus" text,
        "BiometricLastVerificationDate" timestamp with time zone NOT NULL,
        "BiometricAverageVerificationScore" double precision NOT NULL,
        "BiometricRecordCount" integer NOT NULL,
        "KYCStatus" text,
        "AMLStatus" text,
        "RiskLevel" text,
        "LastKYCVerification" timestamp with time zone NOT NULL,
        "LastAMLScreening" timestamp with time zone NOT NULL,
        "SARBCompliant" boolean NOT NULL,
        "FICRegistered" boolean NOT NULL,
        "FATFCompliant" boolean NOT NULL,
        "ComplianceScore" double precision NOT NULL,
        "ComplianceFlags" text,
        "OFACScreeningStatus" text,
        "OFACCleared" boolean NOT NULL,
        "OFACLastScreeningDate" timestamp with time zone NOT NULL,
        "OFACSDNListMatch" boolean NOT NULL,
        "OFACConsolidatedListMatch" boolean NOT NULL,
        "OFACSanctionsMatch" boolean NOT NULL,
        "OFACRiskRating" text,
        "OFACScreeningResults" text,
        "SovereigntyStatus" text,
        "SovereigntyIsCompliant" boolean NOT NULL,
        "SovereigntyComplianceScore" double precision NOT NULL,
        "SovereigntyLastValidationDate" timestamp with time zone NOT NULL,
        "SovereigntyRecognizedJurisdictions" text,
        "SovereigntyRegulatoryAuthorities" text,
        "SovereigntyCrossBorderPermissions" text,
        "SovereigntyInternationalTreaties" text,
        "SovereigntyEntityClassification" text,
        "SovereigntyMultiJurisdictionalCompliance" boolean NOT NULL,
        "SovereigntyJurisdictionScores" text,
        "ReservesAttestationStatus" text,
        "ReservesIsAttested" boolean NOT NULL,
        "ReservesLastAuditDate" timestamp with time zone NOT NULL,
        "ReservesAuditorName" text,
        "ReservesAuditorFirm" text,
        "ReservesAssetsList" text,
        "ReservesTotalReservesUSD" numeric NOT NULL,
        "ReservesReserveCoverageRatio" double precision NOT NULL,
        "ReservesCollateralizationLevel" double precision NOT NULL,
        "ReservesProofType" text,
        "ReservesBlockchainProofHash" text,
        "ReservesNextAuditDate" timestamp with time zone NOT NULL,
        "BroadcastStatus" text,
        "Recipients" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_ULLComplianceBroadcasts" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "ULLSnapshots" (
        "Id" uuid NOT NULL,
        "Timestamp" timestamp with time zone NOT NULL,
        "UllValue" numeric(38,18) NOT NULL,
        "Aggregated" numeric(38,18) NOT NULL,
        CONSTRAINT "PK_ULLSnapshots" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "UserMigrationHistory" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "MigrationId" character varying(34) NOT NULL,
        "SandboxUserId" character varying(34),
        "ProductionUserId" character varying(34),
        "Status" character varying(50) NOT NULL,
        "Stage" character varying(50),
        "StartedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "KycAmlPassed" boolean NOT NULL,
        "OfacScreeningPassed" boolean NOT NULL,
        "RetryCount" integer NOT NULL,
        "ErrorDetails" text,
        "ValidationErrors" text,
        "AssignedRoles" text,
        "InitiatedBy" character varying(200),
        "AuditTrail" text,
        CONSTRAINT "PK_UserMigrationHistory" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "Values" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "Key" text,
        "Value" text,
        "Owner" text,
        "Updated" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_Values" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "Vaults" (
        "Id" character varying(34) NOT NULL,
        "Balance" double precision NOT NULL,
        "EncryptedOwnerId" text,
        "VaultType" integer NOT NULL,
        "IsPayLockXVault" boolean NOT NULL,
        "MultiSigThreshold" integer NOT NULL,
        "AuthorizedSigners" text,
        "WeeklyLimit" double precision NOT NULL,
        "DailyLimit" double precision NOT NULL,
        "PerTxLimit" double precision NOT NULL,
        "CallableInsuranceBondId" text,
        "Jurisdiction" integer,
        "RegulatoryComplianceLevel" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "AuditTrail" text,
        "IsLocked" boolean NOT NULL,
        "Currency" text,
        "VaultName" text,
        "PairedWallets" text,
        "IssuedCards" text,
        CONSTRAINT "PK_Vaults" PRIMARY KEY ("Id"),
        CONSTRAINT "CK_Vault_Amount_Ceiling" CHECK (WeeklyLimit <= 10000000 AND DailyLimit <= 2000000),
        CONSTRAINT "CK_Vault_Limits_Positive" CHECK (WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE cis_biometrics (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        passport_number character varying(50),
        social_security_number character varying(50),
        biometric_type character varying(100) NOT NULL,
        biometric_data bytea,
        biometric_hash character varying(500),
        capture_method character varying(100),
        capture_date timestamp with time zone NOT NULL,
        captured_by character varying(200),
        verified boolean NOT NULL,
        verification_date timestamp with time zone,
        verified_by character varying(200),
        verification_score numeric,
        verification_status character varying(50),
        expiry_date timestamp with time zone,
        active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_biometrics" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_biometrics_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE cis_documents (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        document_type character varying(100) NOT NULL,
        document_path character varying(500) NOT NULL,
        document_name character varying(200),
        document_category character varying(100),
        upload_date timestamp with time zone NOT NULL,
        uploaded_by character varying(200),
        verified boolean NOT NULL,
        verification_date timestamp with time zone,
        verified_by character varying(200),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_documents" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_documents_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE cis_officers (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        first_name character varying(100),
        middle_name character varying(100),
        last_name character varying(100),
        title character varying(200),
        officer_type character varying(50),
        gender character varying(20),
        date_of_birth timestamp with time zone,
        social_security_number character varying(50),
        country_of_citizenship character varying(100),
        languages character varying(200),
        passport_number character varying(50),
        passport_date_of_issue timestamp with time zone,
        passport_date_of_expiry timestamp with time zone,
        passport_issuing_authority character varying(100),
        home_address character varying(500),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_officers" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_officers_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE TABLE "BankAccountPairings" (
        "Id" character varying(34) NOT NULL,
        "VaultId" character varying(34),
        "BankName" text,
        "SwiftCode" text,
        "RoutingNumber" text,
        "IBAN" text,
        "AccountNumber" text,
        "AuthorizedSigners" text,
        "Jurisdiction" integer NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "IsGlobalCollateralAccount" boolean NOT NULL,
        "IsNostroAccount" boolean NOT NULL,
        "IsInfinityAccount" boolean NOT NULL,
        "CollateralAccountType" text,
        "NostroAccountReference" text,
        "EscrowEnabled" boolean NOT NULL,
        "LedgerSyncEnabled" boolean NOT NULL,
        "STPEnabled" boolean NOT NULL,
        "MoneyCreationEnabled" boolean NOT NULL,
        "GoldCertificatesEnabled" boolean NOT NULL,
        CONSTRAINT "PK_BankAccountPairings" PRIMARY KEY ("Id"),
        CONSTRAINT "CK_Banking_Features_Valid" CHECK (EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)),
        CONSTRAINT "FK_BankAccountPairings_Vaults_VaultId" FOREIGN KEY ("VaultId") REFERENCES "Vaults" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_BankAccountPairings_VaultId" ON "BankAccountPairings" ("VaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_transactions_card_id" ON card_transactions (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_transactions_created_at" ON card_transactions (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_transactions_settlement_id" ON card_transactions (settlement_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_transactions_transaction_status" ON card_transactions (transaction_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_transactions_vault_id" ON card_transactions (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_vault_pairings_card_id" ON card_vault_pairings (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_vault_pairings_card_id_vault_id" ON card_vault_pairings (card_id, vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_card_vault_pairings_vault_id" ON card_vault_pairings (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_cards_card_last_4" ON cards (card_last_4);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE UNIQUE INDEX "IX_cards_card_number_hash" ON cards (card_number_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_cards_vault_id" ON cards (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_cis_biometrics_registration_number" ON cis_biometrics (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_cis_documents_registration_number" ON cis_documents (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_cis_officers_registration_number" ON cis_officers (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_MigrationNotifications_MigrationId" ON "MigrationNotifications" ("MigrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_MigrationNotifications_Status_CreatedAt" ON "MigrationNotifications" ("Status", "CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ProductionUsers_AssociatedVaultId" ON "ProductionUsers" ("AssociatedVaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ProductionUsers_SandboxUserId" ON "ProductionUsers" ("SandboxUserId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE UNIQUE INDEX "IX_ProductionUsers_Username" ON "ProductionUsers" ("Username");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_AMLStatus" ON "ULLComplianceBroadcasts" ("AMLStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE UNIQUE INDEX "IX_ULLComplianceBroadcasts_BroadcastId" ON "ULLComplianceBroadcasts" ("BroadcastId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_EntityId" ON "ULLComplianceBroadcasts" ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_EntityId_Timestamp" ON "ULLComplianceBroadcasts" ("EntityId", "Timestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_KYCStatus" ON "ULLComplianceBroadcasts" ("KYCStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_OFACScreeningStatus" ON "ULLComplianceBroadcasts" ("OFACScreeningStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_Timestamp" ON "ULLComplianceBroadcasts" ("Timestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_UserMigrationHistory_MigrationId" ON "UserMigrationHistory" ("MigrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    CREATE INDEX "IX_UserMigrationHistory_SandboxUserId_ProductionUserId" ON "UserMigrationHistory" ("SandboxUserId", "ProductionUserId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251108045358_InitialFabricSchema') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251108045358_InitialFabricSchema', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "OwnerId" text NOT NULL DEFAULT '';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "OrganizationType" integer NOT NULL DEFAULT 0;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "EnableInfinityFeatures" boolean NOT NULL DEFAULT FALSE;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "EnableDrawdownManagement" boolean NOT NULL DEFAULT FALSE;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "EnableImmediateSettlement" boolean NOT NULL DEFAULT FALSE;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "Custodian" text NOT NULL DEFAULT '';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    ALTER TABLE "Vaults" ADD "IntegrationTags" text[] NOT NULL DEFAULT ARRAY[]::text[];
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251129111700_AddVaultMissingColumns') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251129111700_AddVaultMissingColumns', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "AuthorizedSigners" TYPE text[]
                    USING CASE
                        WHEN "AuthorizedSigners" IS NULL OR "AuthorizedSigners" = '' THEN ARRAY[]::text[]
                        ELSE string_to_array("AuthorizedSigners", ',')
                    END;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "PairedWallets" TYPE text[]
                    USING CASE
                        WHEN "PairedWallets" IS NULL OR "PairedWallets" = '' THEN ARRAY[]::text[]
                        ELSE string_to_array("PairedWallets", ',')
                    END;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "IssuedCards" TYPE text[]
                    USING CASE
                        WHEN "IssuedCards" IS NULL OR "IssuedCards" = '' THEN ARRAY[]::text[]
                        ELSE string_to_array("IssuedCards", ',')
                    END;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "AuthorizedSigners" SET DEFAULT ARRAY[]::text[];
                    
                    UPDATE "Vaults" SET "AuthorizedSigners" = ARRAY[]::text[] WHERE "AuthorizedSigners" IS NULL;
                    
                    ALTER TABLE "Vaults"
                    ALTER COLUMN "AuthorizedSigners" SET NOT NULL;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "PairedWallets" SET DEFAULT ARRAY[]::text[];
                    
                    UPDATE "Vaults" SET "PairedWallets" = ARRAY[]::text[] WHERE "PairedWallets" IS NULL;
                    
                    ALTER TABLE "Vaults"
                    ALTER COLUMN "PairedWallets" SET NOT NULL;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN

                    ALTER TABLE "Vaults"
                    ALTER COLUMN "IssuedCards" SET DEFAULT ARRAY[]::text[];
                    
                    UPDATE "Vaults" SET "IssuedCards" = ARRAY[]::text[] WHERE "IssuedCards" IS NULL;
                    
                    ALTER TABLE "Vaults"
                    ALTER COLUMN "IssuedCards" SET NOT NULL;
                
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251205041500_FixVaultArrayColumnTypes') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251205041500_FixVaultArrayColumnTypes', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE audit_visibility_repairs (
        id uuid NOT NULL,
        repair_job_id character varying(100) NOT NULL,
        operation_type character varying(50) NOT NULL,
        target_entity_type character varying(50) NOT NULL,
        target_entity_id character varying(100) NOT NULL,
        kore_id character varying(34),
        uetr character varying(36),
        vault_id character varying(100),
        beneficiary_id character varying(100),
        bank_code character varying(20),
        bank_name character varying(255),
        previous_state character varying(50) NOT NULL,
        new_state character varying(50) NOT NULL,
        previous_visibility_status character varying(50),
        new_visibility_status character varying(50),
        amount numeric(18,2),
        currency character varying(3),
        repair_action character varying(100) NOT NULL,
        repair_details text,
        sql_executed text,
        affected_rows integer NOT NULL,
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255),
        operator_role character varying(100),
        is_idempotent boolean NOT NULL,
        idempotency_key character varying(100),
        was_already_repaired boolean NOT NULL,
        success boolean NOT NULL,
        error_message character varying(1000),
        kore_chain_anchor_hash character varying(66),
        kore_chain_block_number character varying(20),
        ull_broadcast_id character varying(100),
        sentinel_trigger_id character varying(100),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_audit_visibility_repairs" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "CardRecords" (
        "Id" text NOT NULL,
        "CardNumberHash" text NOT NULL,
        "CardLast4" text NOT NULL,
        "CardNetwork" text NOT NULL,
        "VaultId" text,
        "IsPrimaryFunding" boolean NOT NULL,
        "Balance" double precision NOT NULL,
        "Currency" text,
        "AvailableBalance" double precision NOT NULL,
        "PendingBalance" double precision NOT NULL,
        "IsActive" boolean NOT NULL,
        "IsLocked" boolean NOT NULL,
        "AutoTopupEnabled" boolean NOT NULL,
        "AutoTopupThreshold" double precision NOT NULL,
        "AutoTopupAmount" double precision NOT NULL,
        "DailyLimit" double precision,
        "WeeklyLimit" double precision,
        "MonthlyLimit" double precision,
        "PerTransactionLimit" double precision,
        "AtmDailyLimit" double precision,
        "ThreeDSecureEnabled" boolean NOT NULL,
        "ContactlessEnabled" boolean NOT NULL,
        "OnlineTransactionsEnabled" boolean NOT NULL,
        "InternationalTransactionsEnabled" boolean NOT NULL,
        "AtmWithdrawalsEnabled" boolean NOT NULL,
        "LedgerSyncEnabled" boolean NOT NULL,
        "BalanceSyncEnabled" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "AuditTrail" text,
        CONSTRAINT "PK_CardRecords" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "CardTransactions" (
        id character varying(34) NOT NULL,
        card_id text NOT NULL,
        vault_id text,
        transaction_type text NOT NULL,
        amount double precision NOT NULL,
        currency text NOT NULL,
        settlement_type text,
        settlement_id text,
        settlement_status text,
        blockchain_anchor_hash text,
        reference text,
        merchant_name text,
        merchant_category text,
        transaction_status text,
        aml_check_passed boolean,
        sanctions_check_passed boolean,
        kyc_verification_passed boolean,
        created_at timestamp with time zone NOT NULL,
        settled_at timestamp with time zone,
        audit_trail text,
        CONSTRAINT "PK_CardTransactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "CardVaultPairings" (
        id text NOT NULL,
        card_id text NOT NULL,
        vault_id text NOT NULL,
        is_primary_funding boolean NOT NULL,
        pairing_status text,
        paired_at timestamp with time zone NOT NULL,
        dissolved_at timestamp with time zone,
        dissolution_reason text,
        audit_trail text,
        CONSTRAINT "PK_CardVaultPairings" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE cis_records (
        registration_number character varying(50) NOT NULL,
        corporation_name character varying(200) NOT NULL,
        date_of_incorporation timestamp with time zone NOT NULL,
        incorporated_city character varying(100),
        incorporated_state character varying(100),
        incorporated_country character varying(100),
        registered_address character varying(500),
        mailing_address character varying(500),
        bank_name character varying(200),
        bank_address character varying(200),
        swift_code character varying(50),
        account_name character varying(200),
        local_bank_id character varying(100),
        bank_officer character varying(200),
        bank_notes text,
        certification_date timestamp with time zone NOT NULL,
        certifying_officer character varying(200),
        kyc_verified boolean NOT NULL,
        aml_cleared boolean NOT NULL,
        risk_level character varying(50),
        last_verification_date timestamp with time zone,
        verification_officer character varying(200),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_records" PRIMARY KEY (registration_number)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE credit_line_transactions (
        id uuid NOT NULL,
        credit_line_id character varying(50) NOT NULL,
        transaction_type character varying(50) NOT NULL,
        amount numeric(28,8) NOT NULL,
        currency character varying(10),
        linked_transfer_id character varying(100),
        linked_treasury_transfer_id uuid,
        description character varying(500),
        status character varying(50),
        created_at timestamp with time zone NOT NULL,
        posted_at timestamp with time zone,
        operation_kore_id character varying(100),
        uetr character varying(100),
        audit_tags character varying(500),
        CONSTRAINT "PK_credit_line_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE credit_lines (
        id character varying(50) NOT NULL,
        account_id character varying(100),
        account_type character varying(50),
        limit_amount numeric(28,8) NOT NULL,
        currency character varying(10),
        used_amount numeric(28,8) NOT NULL,
        available_amount numeric(28,8) NOT NULL,
        interest_rate numeric(10,4) NOT NULL,
        status character varying(50),
        approved_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        operation_kore_id character varying(100),
        sovereign_certificate_id character varying(100),
        ull_broadcast_id character varying(100),
        funding_source_vault_id character varying(100),
        bank_name character varying(200),
        bank_swift_code character varying(20),
        account_number character varying(100),
        relationship_manager_name character varying(200),
        relationship_manager_email character varying(200),
        bank_officer_name character varying(200),
        bank_officer_email character varying(200),
        is_active boolean NOT NULL,
        is_spendable boolean NOT NULL,
        is_callable boolean NOT NULL,
        is_monetisable boolean NOT NULL,
        is_tradable boolean NOT NULL,
        CONSTRAINT "PK_credit_lines" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "Identities" (
        "Id" character varying(34) NOT NULL,
        "Username" text,
        "Email" text,
        "PasswordHash" bytea,
        "PasswordSalt" bytea,
        "CreatedAt" timestamp with time zone NOT NULL,
        "DisplayNumber" integer NOT NULL,
        CONSTRAINT "PK_Identities" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreCurrencies" (
        "Code" character varying(3) NOT NULL,
        "Hex" character varying(3) NOT NULL,
        CONSTRAINT "PK_KoreCurrencies" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreGuidRegistry" (
        "DisplayId" character varying(34) NOT NULL,
        "FullGuid" uuid NOT NULL,
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_KoreGuidRegistry" PRIMARY KEY ("DisplayId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreIdTypes" (
        "Code" character varying(2) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreIdTypes" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreNetworkCurrents" (
        "Code" character varying(8) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreNetworkCurrents" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreNetworks" (
        "Code" character varying(5) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreNetworks" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreSequences" (
        "MonthYear" character varying(4) NOT NULL,
        "CurrentType" character varying(2) NOT NULL,
        "Treasury" character varying(1) NOT NULL,
        "Network" character varying(5) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "ParentSequence" integer NOT NULL,
        "CurrentSequence" integer NOT NULL,
        CONSTRAINT "PK_KoreSequences" PRIMARY KEY ("MonthYear", "CurrentType", "Treasury", "Network", "Currency")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "KoreTreasuries" (
        "Code" character varying(1) NOT NULL,
        "Name" text NOT NULL,
        CONSTRAINT "PK_KoreTreasuries" PRIMARY KEY ("Code")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "MigrationNotifications" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "MigrationId" character varying(34) NOT NULL,
        "NotificationType" character varying(50) NOT NULL,
        "Recipient" character varying(500) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "SentAt" timestamp with time zone,
        "RetryCount" integer NOT NULL,
        "ErrorMessage" text,
        "NotificationContent" text,
        CONSTRAINT "PK_MigrationNotifications" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE nostro_accounts (
        nostro_account_id text NOT NULL,
        vault_id text NOT NULL,
        bank_name text NOT NULL,
        swift_code text NOT NULL,
        account_number text NOT NULL,
        currency text NOT NULL,
        jurisdiction text,
        current_balance double precision NOT NULL,
        minimum_balance double precision NOT NULL,
        maximum_balance double precision NOT NULL,
        intermediary_bank text,
        intermediary_swift text,
        status text,
        is_active boolean NOT NULL,
        is_reconciled boolean NOT NULL,
        enable_auto_reconciliation boolean NOT NULL,
        enable_real_time_settlement boolean NOT NULL,
        authorized_signers text,
        pending_transactions integer NOT NULL,
        pending_amount double precision NOT NULL,
        last_reconciliation_date timestamp with time zone,
        last_transaction_date timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        created_by text,
        CONSTRAINT "PK_nostro_accounts" PRIMARY KEY (nostro_account_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE nostro_payment_authorizations (
        authorization_id text NOT NULL,
        vault_id text NOT NULL,
        nostro_account_id text NOT NULL,
        payment_type text NOT NULL,
        daily_limit double precision NOT NULL,
        transaction_limit double precision NOT NULL,
        allowed_currencies text,
        allowed_rails text,
        require_multi_signature boolean NOT NULL,
        multi_signature_threshold integer NOT NULL,
        authorized_signers text,
        enable_auto_approval boolean NOT NULL,
        enable_compliance_checks boolean NOT NULL,
        status text,
        is_active boolean NOT NULL,
        activated_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nostro_payment_authorizations" PRIMARY KEY (authorization_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE nostro_transactions (
        transaction_id text NOT NULL,
        payment_id text,
        uetr text,
        source_vault_id text,
        target_nostro_account_id text,
        amount double precision NOT NULL,
        currency text,
        payment_reference text,
        payment_purpose text,
        status text,
        swift_mt103 text,
        pacs008_message text,
        comprehensive_pdf_path text,
        executed_at timestamp with time zone NOT NULL,
        settlement_date timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        signers text,
        enable_t0_settlement boolean NOT NULL,
        CONSTRAINT "PK_nostro_transactions" PRIMARY KEY (transaction_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "ProductionUsers" (
        "UserId" character varying(34) NOT NULL,
        "Username" character varying(200) NOT NULL,
        "EncryptedEmail" character varying(500) NOT NULL,
        "EncryptedFullName" character varying(500) NOT NULL,
        "UserType" character varying(50) NOT NULL,
        "SandboxUserId" character varying(34),
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastLoginAt" timestamp with time zone,
        "IsActive" boolean NOT NULL,
        "ComplianceVerified" boolean NOT NULL,
        "AssociatedVaultId" character varying(34),
        "Roles" text,
        "KycAmlCertificateId" character varying(1000),
        "KycAmlValidatedAt" timestamp with time zone,
        "LastComplianceCheckAt" timestamp with time zone,
        "ApiKeyHash" character varying(200),
        "ApiKeyCreatedAt" timestamp with time zone,
        "FailedLoginAttempts" integer NOT NULL,
        "AccountLockedUntil" timestamp with time zone,
        "Metadata" text,
        CONSTRAINT "PK_ProductionUsers" PRIMARY KEY ("UserId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "Sequences" (
        "Type" text NOT NULL,
        "MonthYear" text NOT NULL,
        "CurrentId" integer NOT NULL,
        CONSTRAINT "PK_Sequences" PRIMARY KEY ("Type", "MonthYear")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE settlement_transactions (
        id uuid NOT NULL,
        payment_id character varying(100) NOT NULL,
        status character varying(50) NOT NULL,
        gl_posted boolean NOT NULL,
        amount numeric(18,2) NOT NULL,
        currency character varying(3) NOT NULL,
        customer_id character varying(100),
        customer_name character varying(255),
        bank_name character varying(255),
        bank_swift character varying(11),
        vault_id character varying(100),
        settlement_reference character varying(100),
        uetr character varying(36),
        account_number character varying(50),
        branch_code character varying(20),
        gl_account character varying(50),
        description character varying(500),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        settled_at timestamp with time zone,
        posted_at timestamp with time zone,
        reconciled_at timestamp with time zone,
        last_error character varying(1000),
        retry_count integer NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_settlement_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "StagedTransactions" (
        "Id" uuid NOT NULL,
        "VaultId" character varying(128) NOT NULL,
        "Type" character varying(32) NOT NULL,
        "Amount" numeric(38,18) NOT NULL,
        "Currency" character varying(16) NOT NULL,
        "State" integer NOT NULL,
        "PreparedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "PreparedBy" character varying(128),
        "ApprovalsJson" text,
        "MetadataJson" text,
        "RowVersion" bytea,
        CONSTRAINT "PK_StagedTransactions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "TreasuryPidCodes" (
        "Id" character varying(34) NOT NULL,
        "PidCode" character varying(100) NOT NULL,
        "CodeType" character varying(50) NOT NULL,
        "Institution" character varying(100) NOT NULL,
        "TreasuryOperation" character varying(100) NOT NULL,
        "AmountLimit" double precision NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "AuditTrail" text,
        CONSTRAINT "PK_TreasuryPidCodes" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "TreasuryRecipients" (
        "RecipientId" character varying(50) NOT NULL,
        "RecipientCode" character varying(50) NOT NULL,
        "RecipientType" character varying(100) NOT NULL,
        "Name" character varying(200) NOT NULL,
        "ExternalReference" character varying(200) NOT NULL,
        "Provider" character varying(100),
        "AccountIdentifier" character varying(200),
        "Notes" character varying(1000),
        "KycStatus" character varying(50),
        "Status" character varying(50),
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "CreatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryRecipients" PRIMARY KEY ("RecipientId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "TreasuryReservations" (
        "ReservationId" character varying(50) NOT NULL,
        "VaultId" character varying(50) NOT NULL,
        "Amount" numeric(18,2) NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "Purpose" character varying(200) NOT NULL,
        "Reference" character varying(100),
        "Metadata" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "ReservedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "InitiatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryReservations" PRIMARY KEY ("ReservationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "TreasuryTransfers" (
        "TransferId" character varying(50) NOT NULL,
        "FromVaultId" character varying(50) NOT NULL,
        "ToRecipientCode" character varying(50) NOT NULL,
        "ReservationId" character varying(50),
        "Amount" numeric(18,2) NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "TransferType" character varying(50) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "Provider" character varying(100),
        "Method" character varying(100),
        "DestinationDetails" text,
        "Metadata" text,
        "ProviderReference" character varying(200),
        "ErrorMessage" character varying(1000),
        "WebhookUrl" character varying(200),
        "CreatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "InitiatedBy" character varying(100),
        CONSTRAINT "PK_TreasuryTransfers" PRIMARY KEY ("TransferId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "ULLComplianceBroadcasts" (
        "Id" uuid NOT NULL,
        "BroadcastId" uuid NOT NULL,
        "Timestamp" timestamp with time zone NOT NULL,
        "EntityId" text,
        "EntityName" text,
        "CISCorporationName" text,
        "CISRegistrationNumber" text,
        "CISDateOfIncorporation" timestamp with time zone NOT NULL,
        "CISJurisdiction" text,
        "CISRegisteredAddress" text,
        "CISBoardMemberCount" integer NOT NULL,
        "CISNonExecutiveDirectorCount" integer NOT NULL,
        "CISCertificationStatus" text,
        "CISCertificationDate" timestamp with time zone NOT NULL,
        "CISCertifyingOfficer" text,
        "BiometricsEnabled" boolean NOT NULL,
        "BiometricVerificationStatus" text,
        "BiometricLastVerificationDate" timestamp with time zone NOT NULL,
        "BiometricAverageVerificationScore" double precision NOT NULL,
        "BiometricRecordCount" integer NOT NULL,
        "KYCStatus" text,
        "AMLStatus" text,
        "RiskLevel" text,
        "LastKYCVerification" timestamp with time zone NOT NULL,
        "LastAMLScreening" timestamp with time zone NOT NULL,
        "SARBCompliant" boolean NOT NULL,
        "FICRegistered" boolean NOT NULL,
        "FATFCompliant" boolean NOT NULL,
        "ComplianceScore" double precision NOT NULL,
        "ComplianceFlags" text,
        "OFACScreeningStatus" text,
        "OFACCleared" boolean NOT NULL,
        "OFACLastScreeningDate" timestamp with time zone NOT NULL,
        "OFACSDNListMatch" boolean NOT NULL,
        "OFACConsolidatedListMatch" boolean NOT NULL,
        "OFACSanctionsMatch" boolean NOT NULL,
        "OFACRiskRating" text,
        "OFACScreeningResults" text,
        "SovereigntyStatus" text,
        "SovereigntyIsCompliant" boolean NOT NULL,
        "SovereigntyComplianceScore" double precision NOT NULL,
        "SovereigntyLastValidationDate" timestamp with time zone NOT NULL,
        "SovereigntyRecognizedJurisdictions" text,
        "SovereigntyRegulatoryAuthorities" text,
        "SovereigntyCrossBorderPermissions" text,
        "SovereigntyInternationalTreaties" text,
        "SovereigntyEntityClassification" text,
        "SovereigntyMultiJurisdictionalCompliance" boolean NOT NULL,
        "SovereigntyJurisdictionScores" text,
        "ReservesAttestationStatus" text,
        "ReservesIsAttested" boolean NOT NULL,
        "ReservesLastAuditDate" timestamp with time zone NOT NULL,
        "ReservesAuditorName" text,
        "ReservesAuditorFirm" text,
        "ReservesAssetsList" text,
        "ReservesTotalReservesUSD" numeric NOT NULL,
        "ReservesReserveCoverageRatio" double precision NOT NULL,
        "ReservesCollateralizationLevel" double precision NOT NULL,
        "ReservesProofType" text,
        "ReservesBlockchainProofHash" text,
        "ReservesNextAuditDate" timestamp with time zone NOT NULL,
        "BroadcastStatus" text,
        "Recipients" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_ULLComplianceBroadcasts" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "ULLSnapshots" (
        "Id" uuid NOT NULL,
        "Timestamp" timestamp with time zone NOT NULL,
        "UllValue" numeric(38,18) NOT NULL,
        "Aggregated" numeric(38,18) NOT NULL,
        CONSTRAINT "PK_ULLSnapshots" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "UserMigrationHistory" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "MigrationId" character varying(34) NOT NULL,
        "SandboxUserId" character varying(34),
        "ProductionUserId" character varying(34),
        "Status" character varying(50) NOT NULL,
        "Stage" character varying(50),
        "StartedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "KycAmlPassed" boolean NOT NULL,
        "OfacScreeningPassed" boolean NOT NULL,
        "RetryCount" integer NOT NULL,
        "ErrorDetails" text,
        "ValidationErrors" text,
        "AssignedRoles" text,
        "InitiatedBy" character varying(200),
        "AuditTrail" text,
        CONSTRAINT "PK_UserMigrationHistory" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "Values" (
        "Id" integer GENERATED BY DEFAULT AS IDENTITY,
        "Key" text,
        "Value" text,
        "Owner" text,
        "Updated" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_Values" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE vault_forced_credits (
        id uuid NOT NULL,
        vault_id character varying(100) NOT NULL,
        correlation_id character varying(100) NOT NULL,
        uetr character varying(36),
        amount numeric(18,2) NOT NULL,
        currency character varying(3) NOT NULL,
        beneficiary_name character varying(255),
        beneficiary_account_number character varying(50),
        beneficiary_iban character varying(34),
        target_bank_name character varying(255),
        target_bank_swift character varying(11),
        target_bank_branch character varying(100),
        settlement_reference character varying(100),
        usi_id character varying(100),
        status character varying(50) NOT NULL,
        classification character varying(50),
        sovereign_lick_signature character varying(256),
        standard_lick_signature character varying(256),
        universal_lick_signature character varying(256),
        bank_common_account_status character varying(50),
        bank_suspense_status character varying(50),
        customer_ledger_status character varying(50),
        visibility_status character varying(50),
        is_spendable boolean NOT NULL,
        last_error character varying(1000),
        retry_count integer NOT NULL,
        metadata text,
        initiator_kore_id character varying(100),
        priority character varying(20),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        settled_at timestamp with time zone,
        posted_at timestamp with time zone,
        visible_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_vault_forced_credits" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "Vaults" (
        "Id" character varying(34) NOT NULL,
        "OwnerId" text,
        "Balance" double precision NOT NULL,
        "EncryptedOwnerId" text,
        "VaultType" integer NOT NULL,
        "OrganizationType" integer NOT NULL,
        "IsPayLockXVault" boolean NOT NULL,
        "MultiSigThreshold" integer NOT NULL,
        "AuthorizedSigners" text[],
        "WeeklyLimit" double precision NOT NULL,
        "DailyLimit" double precision NOT NULL,
        "PerTxLimit" double precision NOT NULL,
        "CallableInsuranceBondId" text,
        "Jurisdiction" integer,
        "RegulatoryComplianceLevel" text,
        "EnableInfinityFeatures" boolean NOT NULL,
        "EnableDrawdownManagement" boolean NOT NULL,
        "EnableImmediateSettlement" boolean NOT NULL,
        "Custodian" text,
        "IntegrationTags" text[],
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "AuditTrail" text,
        "IsLocked" boolean NOT NULL,
        "Currency" text,
        "VaultName" text,
        "PairedWallets" text[],
        "IssuedCards" text[],
        CONSTRAINT "PK_Vaults" PRIMARY KEY ("Id"),
        CONSTRAINT "CK_Vault_Amount_Ceiling" CHECK (WeeklyLimit <= 10000000 AND DailyLimit <= 2000000),
        CONSTRAINT "CK_Vault_Limits_Positive" CHECK (WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE cis_biometrics (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        passport_number character varying(50),
        social_security_number character varying(50),
        biometric_type character varying(100) NOT NULL,
        biometric_data bytea,
        biometric_hash character varying(500),
        capture_method character varying(100),
        capture_date timestamp with time zone NOT NULL,
        captured_by character varying(200),
        verified boolean NOT NULL,
        verification_date timestamp with time zone,
        verified_by character varying(200),
        verification_score numeric,
        verification_status character varying(50),
        expiry_date timestamp with time zone,
        active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_biometrics" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_biometrics_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE cis_documents (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        document_type character varying(100) NOT NULL,
        document_path character varying(500) NOT NULL,
        document_name character varying(200),
        document_category character varying(100),
        upload_date timestamp with time zone NOT NULL,
        uploaded_by character varying(200),
        verified boolean NOT NULL,
        verification_date timestamp with time zone,
        verified_by character varying(200),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_documents" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_documents_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE cis_officers (
        id uuid NOT NULL,
        registration_number character varying(50) NOT NULL,
        first_name character varying(100),
        middle_name character varying(100),
        last_name character varying(100),
        title character varying(200),
        officer_type character varying(50),
        gender character varying(20),
        date_of_birth timestamp with time zone,
        social_security_number character varying(50),
        country_of_citizenship character varying(100),
        languages character varying(200),
        passport_number character varying(50),
        passport_date_of_issue timestamp with time zone,
        passport_date_of_expiry timestamp with time zone,
        passport_issuing_authority character varying(100),
        home_address character varying(500),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_cis_officers" PRIMARY KEY (id),
        CONSTRAINT "FK_cis_officers_cis_records_registration_number" FOREIGN KEY (registration_number) REFERENCES cis_records (registration_number) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "BankAccountPairings" (
        "Id" character varying(34) NOT NULL,
        "VaultId" character varying(34),
        "BankName" text,
        "SwiftCode" text,
        "RoutingNumber" text,
        "IBAN" text,
        "AccountNumber" text,
        "AuthorizedSigners" text,
        "Jurisdiction" integer NOT NULL,
        "IsActive" boolean NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LastModified" timestamp with time zone NOT NULL,
        "IsGlobalCollateralAccount" boolean NOT NULL,
        "IsNostroAccount" boolean NOT NULL,
        "IsInfinityAccount" boolean NOT NULL,
        "CollateralAccountType" text,
        "NostroAccountReference" text,
        "EscrowEnabled" boolean NOT NULL,
        "LedgerSyncEnabled" boolean NOT NULL,
        "STPEnabled" boolean NOT NULL,
        "MoneyCreationEnabled" boolean NOT NULL,
        "GoldCertificatesEnabled" boolean NOT NULL,
        CONSTRAINT "PK_BankAccountPairings" PRIMARY KEY ("Id"),
        CONSTRAINT "CK_Banking_Features_Valid" CHECK (EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)),
        CONSTRAINT "FK_BankAccountPairings_Vaults_VaultId" FOREIGN KEY ("VaultId") REFERENCES "Vaults" ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE TABLE "UccFilings" (
        "Id" text NOT NULL,
        "VaultId" character varying(34),
        "FilingNumber" character varying(100) NOT NULL,
        "FilingDate" timestamp with time zone NOT NULL,
        "Jurisdiction" character varying(200) NOT NULL,
        "StateCode" character varying(10),
        "DebtorName" character varying(500) NOT NULL,
        "DebtorAddress" character varying(1000),
        "SecuredPartyName" character varying(500) NOT NULL,
        "SecuredPartyAddress" character varying(1000),
        "AssigneeName" character varying(500),
        "CollateralDescription" text NOT NULL,
        "CollateralValue" numeric(38,2) NOT NULL,
        "Currency" character varying(10),
        "M1Value" numeric(38,2),
        "M0Value" numeric(38,2),
        "M00Value" numeric(38,2),
        "PdfDocumentHash" character varying(64) NOT NULL,
        "PdfDocumentPath" character varying(1000),
        "Status" character varying(50) NOT NULL,
        "ExpiryDate" timestamp with time zone,
        "VerificationUrl" character varying(1000),
        "ContactName" character varying(200),
        "ContactEmail" character varying(200),
        "ContactPhone" character varying(50),
        "Purpose" character varying(1000),
        "FilingType" character varying(100),
        "VerificationStatus" character varying(50),
        "CisNameMatchScore" double precision,
        "ComplianceNotes" text,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(200),
        CONSTRAINT "PK_UccFilings" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_UccFilings_Vaults_VaultId" FOREIGN KEY ("VaultId") REFERENCES "Vaults" ("Id") ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_bank_code" ON audit_visibility_repairs (bank_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_created_at" ON audit_visibility_repairs (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE UNIQUE INDEX "IX_audit_visibility_repairs_idempotency_key" ON audit_visibility_repairs (idempotency_key) WHERE [idempotency_key] IS NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_kore_id" ON audit_visibility_repairs (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_operation_type_created_at" ON audit_visibility_repairs (operation_type, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_repair_job_id" ON audit_visibility_repairs (repair_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_target_entity_id" ON audit_visibility_repairs (target_entity_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_target_entity_type_target_entity_id" ON audit_visibility_repairs (target_entity_type, target_entity_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_uetr" ON audit_visibility_repairs (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_audit_visibility_repairs_vault_id" ON audit_visibility_repairs (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_BankAccountPairings_VaultId" ON "BankAccountPairings" ("VaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE UNIQUE INDEX "IX_CardRecords_CardNumberHash" ON "CardRecords" ("CardNumberHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardRecords_VaultId" ON "CardRecords" ("VaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardTransactions_card_id" ON "CardTransactions" (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardTransactions_created_at" ON "CardTransactions" (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardTransactions_settlement_id" ON "CardTransactions" (settlement_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardTransactions_transaction_status" ON "CardTransactions" (transaction_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardTransactions_vault_id" ON "CardTransactions" (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardVaultPairings_card_id" ON "CardVaultPairings" (card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardVaultPairings_card_id_vault_id" ON "CardVaultPairings" (card_id, vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_CardVaultPairings_vault_id" ON "CardVaultPairings" (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_cis_biometrics_registration_number" ON cis_biometrics (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_cis_documents_registration_number" ON cis_documents (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_cis_officers_registration_number" ON cis_officers (registration_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_MigrationNotifications_MigrationId" ON "MigrationNotifications" ("MigrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_MigrationNotifications_Status_CreatedAt" ON "MigrationNotifications" ("Status", "CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_accounts_swift_code" ON nostro_accounts (swift_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_accounts_vault_id" ON nostro_accounts (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_accounts_vault_id_currency" ON nostro_accounts (vault_id, currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_payment_authorizations_nostro_account_id" ON nostro_payment_authorizations (nostro_account_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_payment_authorizations_vault_id" ON nostro_payment_authorizations (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_payment_authorizations_vault_id_is_active" ON nostro_payment_authorizations (vault_id, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_transactions_payment_id" ON nostro_transactions (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_transactions_source_vault_id" ON nostro_transactions (source_vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_transactions_status" ON nostro_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_transactions_target_nostro_account_id" ON nostro_transactions (target_nostro_account_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_nostro_transactions_uetr" ON nostro_transactions (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ProductionUsers_AssociatedVaultId" ON "ProductionUsers" ("AssociatedVaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ProductionUsers_SandboxUserId" ON "ProductionUsers" ("SandboxUserId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE UNIQUE INDEX "IX_ProductionUsers_Username" ON "ProductionUsers" ("Username");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UccFilings_FilingNumber" ON "UccFilings" ("FilingNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UccFilings_Status" ON "UccFilings" ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UccFilings_VaultId" ON "UccFilings" ("VaultId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UccFilings_VaultId_Status" ON "UccFilings" ("VaultId", "Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UccFilings_VerificationStatus" ON "UccFilings" ("VerificationStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_AMLStatus" ON "ULLComplianceBroadcasts" ("AMLStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE UNIQUE INDEX "IX_ULLComplianceBroadcasts_BroadcastId" ON "ULLComplianceBroadcasts" ("BroadcastId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_EntityId" ON "ULLComplianceBroadcasts" ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_EntityId_Timestamp" ON "ULLComplianceBroadcasts" ("EntityId", "Timestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_KYCStatus" ON "ULLComplianceBroadcasts" ("KYCStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_OFACScreeningStatus" ON "ULLComplianceBroadcasts" ("OFACScreeningStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_ULLComplianceBroadcasts_Timestamp" ON "ULLComplianceBroadcasts" ("Timestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UserMigrationHistory_MigrationId" ON "UserMigrationHistory" ("MigrationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_UserMigrationHistory_SandboxUserId_ProductionUserId" ON "UserMigrationHistory" ("SandboxUserId", "ProductionUserId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_classification" ON vault_forced_credits (classification);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE UNIQUE INDEX "IX_vault_forced_credits_correlation_id" ON vault_forced_credits (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_created_at" ON vault_forced_credits (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_created_at_status" ON vault_forced_credits (created_at, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_currency" ON vault_forced_credits (currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_status" ON vault_forced_credits (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_target_bank_name" ON vault_forced_credits (target_bank_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_uetr" ON vault_forced_credits (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_vault_id" ON vault_forced_credits (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    CREATE INDEX "IX_vault_forced_credits_vault_id_status" ON vault_forced_credits (vault_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251206220352_AddAuditVisibilityRepairs') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251206220352_AddAuditVisibilityRepairs', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE krpt_triggers (
        id uuid NOT NULL,
        trigger_id character varying(100) NOT NULL,
        name character varying(255) NOT NULL,
        description character varying(1000),
        trigger_type character varying(50) NOT NULL,
        severity character varying(20),
        vault_id character varying(100),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        condition_expression text,
        action_payload text,
        is_active boolean NOT NULL,
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        archive_reason character varying(500),
        last_fired_at timestamp with time zone,
        fire_count integer NOT NULL,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone NOT NULL,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_krpt_triggers" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_krpt_triggers_trigger_id" ON krpt_triggers (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_name" ON krpt_triggers (name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_trigger_type" ON krpt_triggers (trigger_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_vault_id" ON krpt_triggers (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_environment_id" ON krpt_triggers (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_incident_id" ON krpt_triggers (incident_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_sentinel_operator_id" ON krpt_triggers (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_is_active" ON krpt_triggers (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_is_archived" ON krpt_triggers (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_created_at" ON krpt_triggers (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_is_active_is_archived" ON krpt_triggers (is_active, is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_triggers_vault_id_is_active" ON krpt_triggers (vault_id, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE krpt_events (
        id uuid NOT NULL,
        event_id character varying(100) NOT NULL,
        trigger_id character varying(100),
        event_type character varying(50) NOT NULL,
        name character varying(255) NOT NULL,
        description character varying(1000),
        severity character varying(20),
        vault_id character varying(100),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        payload_json text,
        result_json text,
        status character varying(50),
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        raised_at_utc timestamp with time zone NOT NULL,
        ingested_at_utc timestamp with time zone,
        processed_at_utc timestamp with time zone,
        completed_at_utc timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_krpt_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_krpt_events_event_id" ON krpt_events (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_trigger_id" ON krpt_events (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_event_type" ON krpt_events (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_vault_id" ON krpt_events (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_environment_id" ON krpt_events (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_incident_id" ON krpt_events (incident_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_sentinel_operator_id" ON krpt_events (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_status" ON krpt_events (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_is_archived" ON krpt_events (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_raised_at_utc" ON krpt_events (raised_at_utc);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_created_at" ON krpt_events (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_events_trigger_id_status" ON krpt_events (trigger_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE krpt_queue (
        id uuid NOT NULL,
        queue_item_id character varying(100) NOT NULL,
        trigger_id character varying(100),
        event_id character varying(100),
        action_type character varying(50) NOT NULL,
        action_payload text,
        priority integer NOT NULL,
        vault_id character varying(100),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        status character varying(50),
        result_json text,
        error_message character varying(1000),
        retry_count integer NOT NULL,
        max_retries integer NOT NULL,
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        scheduled_at timestamp with time zone NOT NULL,
        started_at timestamp with time zone,
        completed_at timestamp with time zone,
        next_retry_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_krpt_queue" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_krpt_queue_queue_item_id" ON krpt_queue (queue_item_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_trigger_id" ON krpt_queue (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_event_id" ON krpt_queue (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_action_type" ON krpt_queue (action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_vault_id" ON krpt_queue (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_status" ON krpt_queue (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_is_archived" ON krpt_queue (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_scheduled_at" ON krpt_queue (scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_created_at" ON krpt_queue (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_queue_status_priority_scheduled_at" ON krpt_queue (status, priority, scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE krpt_archive (
        id uuid NOT NULL,
        archive_id character varying(100) NOT NULL,
        original_id uuid NOT NULL,
        original_record_id character varying(100) NOT NULL,
        record_type character varying(50) NOT NULL,
        original_data_json text NOT NULL,
        trigger_id character varying(100),
        event_id character varying(100),
        queue_item_id character varying(100),
        vault_id character varying(100),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        archive_reason character varying(500) NOT NULL,
        archive_category character varying(50) NOT NULL,
        stale_days integer,
        original_created_at timestamp with time zone NOT NULL,
        original_updated_at timestamp with time zone,
        archived_at timestamp with time zone NOT NULL,
        archived_by character varying(100) NOT NULL,
        archived_by_role character varying(100),
        cleanup_job_id character varying(100),
        is_dry_run boolean NOT NULL,
        metadata text,
        row_version bytea,
        CONSTRAINT "PK_krpt_archive" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_krpt_archive_archive_id" ON krpt_archive (archive_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_original_id" ON krpt_archive (original_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_record_type" ON krpt_archive (record_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_trigger_id" ON krpt_archive (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_event_id" ON krpt_archive (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_vault_id" ON krpt_archive (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_archive_category" ON krpt_archive (archive_category);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_archived_at" ON krpt_archive (archived_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_cleanup_job_id" ON krpt_archive (cleanup_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_krpt_archive_record_type_archived_at" ON krpt_archive (record_type, archived_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE sentinel_operators (
        id uuid NOT NULL,
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255) NOT NULL,
        display_name character varying(255),
        email character varying(255),
        operator_type character varying(50),
        role character varying(100) NOT NULL,
        kore_identity_id character varying(100),
        azure_principal_id character varying(100),
        app_registration_id character varying(100),
        service_principal_id character varying(100),
        api_key_hash character varying(255),
        api_key_prefix character varying(10),
        api_key_expires_at timestamp with time zone,
        access_token_hash character varying(255),
        access_token_expires_at timestamp with time zone,
        is_active boolean NOT NULL,
        is_authorized boolean NOT NULL,
        authorized_by character varying(100),
        authorized_at timestamp with time zone,
        authorization_notes character varying(1000),
        is_canonical_allowed boolean NOT NULL,
        trust_level character varying(50),
        permissions_json text,
        last_activity_at timestamp with time zone,
        last_login_at timestamp with time zone,
        login_count integer NOT NULL,
        disabled_at timestamp with time zone,
        disabled_by character varying(100),
        disable_reason character varying(500),
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone NOT NULL,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_sentinel_operators" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_sentinel_operators_operator_id" ON sentinel_operators (operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_operator_name" ON sentinel_operators (operator_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_email" ON sentinel_operators (email);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_role" ON sentinel_operators (role);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_kore_identity_id" ON sentinel_operators (kore_identity_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_is_active" ON sentinel_operators (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_is_authorized" ON sentinel_operators (is_authorized);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_is_canonical_allowed" ON sentinel_operators (is_canonical_allowed);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_created_at" ON sentinel_operators (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_sentinel_operators_is_active_is_authorized" ON sentinel_operators (is_active, is_authorized);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE TABLE audit_sentinel_operators (
        id uuid NOT NULL,
        audit_id character varying(100) NOT NULL,
        prune_job_id character varying(100),
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255),
        operator_email character varying(255),
        operator_type character varying(50),
        operator_role character varying(100),
        action_type character varying(50) NOT NULL,
        previous_state_json text,
        new_state_json text,
        previous_is_active boolean,
        new_is_active boolean,
        previous_is_authorized boolean,
        new_is_authorized boolean,
        api_key_revoked boolean NOT NULL,
        access_token_revoked boolean NOT NULL,
        sentinel_role_disabled boolean NOT NULL,
        reason character varying(500),
        reason_category character varying(50),
        krpt_actions_reviewed integer NOT NULL,
        krpt_anomalies_found integer NOT NULL,
        krpt_review_notes text,
        performed_by character varying(100) NOT NULL,
        performed_by_role character varying(100),
        approved_by character varying(100),
        approved_at timestamp with time zone,
        ceo_approval_required boolean NOT NULL,
        ceo_approved boolean NOT NULL,
        ceo_approved_by character varying(100),
        ceo_approved_at timestamp with time zone,
        success boolean NOT NULL,
        error_message character varying(1000),
        is_dry_run boolean NOT NULL,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_audit_sentinel_operators" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE UNIQUE INDEX "IX_audit_sentinel_operators_audit_id" ON audit_sentinel_operators (audit_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_prune_job_id" ON audit_sentinel_operators (prune_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_operator_id" ON audit_sentinel_operators (operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_action_type" ON audit_sentinel_operators (action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_performed_by" ON audit_sentinel_operators (performed_by);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_created_at" ON audit_sentinel_operators (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_operator_id_action_type" ON audit_sentinel_operators (operator_id, action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    CREATE INDEX "IX_audit_sentinel_operators_prune_job_id_created_at" ON audit_sentinel_operators (prune_job_id, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207024000_AddKRPTAndSentinelEntities') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251207024000_AddKRPTAndSentinelEntities', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_triggers ADD metadata text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_triggers ADD source_system character varying(100);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_events ADD archive_reason character varying(500);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_events ADD source_system character varying(100);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_events ADD metadata text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_events ADD error_message character varying(2000);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_queue ADD archive_reason character varying(500);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_queue ADD payload_json text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_queue ADD metadata text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE krpt_queue ADD last_error character varying(2000);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    ALTER TABLE sentinel_operators ADD metadata text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251207041600_AddMissingKRPTAndSentinelColumns') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251207041600_AddMissingKRPTAndSentinelColumns', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE audit_ledger_reanchor (
        id uuid NOT NULL,
        reanchor_job_id character varying(100) NOT NULL,
        operation_type character varying(50) NOT NULL,
        source_table character varying(100) NOT NULL,
        source_record_id character varying(100) NOT NULL,
        kore_id character varying(34),
        vault_id character varying(100),
        ledger_account_id character varying(100),
        beneficiary_id character varying(100),
        uetr character varying(36),
        mt103_reference character varying(100),
        iso20022_msg_id character varying(100),
        amount numeric(18,2),
        currency character varying(3),
        anomaly_type character varying(100) NOT NULL,
        anomaly_description character varying(1000),
        repair_action character varying(100) NOT NULL,
        repair_details text,
        sql_executed text,
        affected_rows integer NOT NULL,
        previous_kore_id character varying(34),
        new_kore_id character varying(34),
        previous_vault_id character varying(100),
        new_vault_id character varying(100),
        previous_beneficiary_id character varying(100),
        new_beneficiary_id character varying(100),
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255),
        is_idempotent boolean NOT NULL,
        idempotency_key character varying(100),
        was_already_repaired boolean NOT NULL,
        success boolean NOT NULL,
        error_message character varying(1000),
        kore_chain_anchor_hash character varying(66),
        ull_broadcast_id character varying(100),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_audit_ledger_reanchor" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE audit_sentinel_operators (
        id uuid NOT NULL,
        audit_id character varying(100) NOT NULL,
        prune_job_id character varying(100) NOT NULL,
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255) NOT NULL,
        operator_email character varying(255),
        operator_type character varying(50),
        operator_role character varying(100),
        action_type character varying(50) NOT NULL,
        previous_state_json text,
        new_state_json text,
        previous_is_active boolean,
        new_is_active boolean,
        previous_is_authorized boolean,
        new_is_authorized boolean,
        api_key_revoked boolean NOT NULL,
        access_token_revoked boolean NOT NULL,
        sentinel_role_disabled boolean NOT NULL,
        reason character varying(1000) NOT NULL,
        reason_category character varying(50),
        krpt_actions_reviewed integer NOT NULL,
        krpt_anomalies_found integer NOT NULL,
        krpt_review_notes text,
        performed_by character varying(100) NOT NULL,
        performed_by_role character varying(100),
        approved_by character varying(100),
        approved_at timestamp with time zone,
        ceo_approval_required boolean NOT NULL,
        ceo_approved boolean,
        ceo_approved_by character varying(100),
        ceo_approved_at timestamp with time zone,
        success boolean NOT NULL,
        error_message character varying(2000),
        is_dry_run boolean NOT NULL,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_audit_sentinel_operators" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE beneficiaries (
        id uuid NOT NULL,
        beneficiary_id character varying(100) NOT NULL,
        beneficiary_name character varying(255) NOT NULL,
        beneficiary_type character varying(50),
        account_number character varying(50),
        account_name character varying(255),
        iban character varying(34),
        bank_name character varying(255),
        bank_code character varying(20),
        swift_code character varying(11),
        routing_number character varying(20),
        branch_code character varying(20),
        country_code character varying(2),
        address character varying(500),
        city character varying(100),
        postal_code character varying(20),
        kore_id character varying(34),
        vault_id character varying(100),
        kyc_status character varying(50),
        aml_status character varying(50),
        sanctions_status character varying(50),
        is_verified boolean NOT NULL,
        verified_at timestamp with time zone,
        verified_by character varying(100),
        is_active boolean NOT NULL,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_beneficiaries" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE kore_id_anchors (
        id uuid NOT NULL,
        kore_id character varying(34) NOT NULL,
        vault_id character varying(100),
        ledger_account_id character varying(100),
        beneficiary_id character varying(100),
        uetr character varying(36),
        mt103_reference character varying(100),
        iso20022_msg_id character varying(100),
        pacs008_msg_id character varying(100),
        payment_id character varying(100),
        settlement_reference character varying(100),
        anchor_type character varying(50) NOT NULL,
        anchor_status character varying(50) NOT NULL,
        amount numeric(18,2),
        currency character varying(3),
        source_system character varying(100),
        source_transaction_id character varying(100),
        is_reanchored boolean NOT NULL,
        reanchor_job_id character varying(100),
        reanchored_at timestamp with time zone,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_kore_id_anchors" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE krpt_archive (
        id uuid NOT NULL,
        archive_id character varying(100) NOT NULL,
        original_id uuid NOT NULL,
        original_record_id character varying(100) NOT NULL,
        record_type character varying(50) NOT NULL,
        original_data_json text NOT NULL,
        trigger_id character varying(100),
        event_id character varying(100),
        queue_item_id character varying(100),
        vault_id character varying(34),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        archive_reason character varying(500) NOT NULL,
        archive_category character varying(50) NOT NULL,
        stale_days integer,
        original_created_at timestamp with time zone NOT NULL,
        original_updated_at timestamp with time zone,
        archived_at timestamp with time zone NOT NULL,
        archived_by character varying(100) NOT NULL,
        archived_by_role character varying(100),
        cleanup_job_id character varying(100) NOT NULL,
        is_dry_run boolean NOT NULL,
        metadata text,
        row_version bytea,
        CONSTRAINT "PK_krpt_archive" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE krpt_events (
        id uuid NOT NULL,
        event_id character varying(100) NOT NULL,
        trigger_id character varying(100) NOT NULL,
        event_type character varying(100) NOT NULL,
        name character varying(255) NOT NULL,
        severity character varying(20) NOT NULL,
        source_system character varying(100),
        vault_id character varying(34),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        payload_json text,
        result_json text,
        metadata text,
        status character varying(50) NOT NULL,
        error_message character varying(2000),
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        archive_reason character varying(500),
        raised_at_utc timestamp with time zone NOT NULL,
        ingested_at_utc timestamp with time zone NOT NULL,
        processed_at_utc timestamp with time zone,
        completed_at_utc timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_krpt_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE krpt_queue (
        id uuid NOT NULL,
        queue_item_id character varying(100) NOT NULL,
        trigger_id character varying(100) NOT NULL,
        event_id character varying(100),
        action_type character varying(100) NOT NULL,
        priority integer NOT NULL,
        vault_id character varying(34),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        payload_json text,
        metadata text,
        status character varying(50) NOT NULL,
        retry_count integer NOT NULL,
        max_retries integer NOT NULL,
        last_error character varying(2000),
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        archive_reason character varying(500),
        scheduled_at timestamp with time zone NOT NULL,
        started_at timestamp with time zone,
        completed_at timestamp with time zone,
        next_retry_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_krpt_queue" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE krpt_triggers (
        id uuid NOT NULL,
        trigger_id character varying(100) NOT NULL,
        name character varying(255) NOT NULL,
        trigger_type character varying(50) NOT NULL,
        severity character varying(20) NOT NULL,
        description character varying(1000),
        source_system character varying(100),
        vault_id character varying(34),
        environment_id character varying(100),
        incident_id character varying(100),
        sentinel_operator_id character varying(100),
        condition_expression text,
        action_payload text,
        metadata text,
        is_active boolean NOT NULL,
        is_archived boolean NOT NULL,
        archived_at timestamp with time zone,
        archived_by character varying(100),
        archive_reason character varying(500),
        last_fired_at timestamp with time zone,
        fire_count integer NOT NULL,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_krpt_triggers" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_alerts (
        id uuid NOT NULL,
        alert_id character varying(100) NOT NULL,
        condition character varying(100) NOT NULL,
        severity character varying(50) NOT NULL,
        description character varying(2000) NOT NULL,
        correlation_id character varying(100),
        vault_id character varying(34),
        transaction_id character varying(100),
        sentinel_operator_id character varying(100),
        affected_systems_json text,
        context_json text,
        recovery_actions_json text,
        raised_at timestamp with time zone NOT NULL,
        acknowledged_at timestamp with time zone,
        acknowledged_by character varying(100),
        resolved_at timestamp with time zone,
        resolved_by character varying(100),
        is_active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_alerts" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_artifacts (
        id uuid NOT NULL,
        artifact_id character varying(100) NOT NULL,
        artifact_type character varying(100) NOT NULL,
        correlation_id character varying(100),
        vault_id character varying(34),
        transaction_id character varying(100),
        data_json text NOT NULL,
        data_hash character varying(128),
        is_immutable boolean NOT NULL,
        signed_by character varying(100),
        signature bytea,
        metadata_json text,
        collected_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_artifacts" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_authority_chain_links (
        id uuid NOT NULL,
        chain_id character varying(100) NOT NULL,
        position integer NOT NULL,
        authority character varying(255) NOT NULL,
        role character varying(100) NOT NULL,
        signature character varying(512),
        is_valid boolean NOT NULL,
        authorized_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_authority_chain_links" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_downstream_systems (
        id uuid NOT NULL,
        system_id character varying(100) NOT NULL,
        system_name character varying(255) NOT NULL,
        status character varying(50) NOT NULL,
        last_ack_at timestamp with time zone,
        pending_messages integer NOT NULL,
        failed_messages integer NOT NULL,
        response_time_ms double precision NOT NULL,
        endpoint_url character varying(500),
        health_check_url character varying(500),
        is_active boolean NOT NULL,
        metadata_json text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_downstream_systems" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_recoveries (
        id uuid NOT NULL,
        recovery_id character varying(100) NOT NULL,
        triggering_condition character varying(100) NOT NULL,
        triggering_alert_id uuid,
        status character varying(50) NOT NULL,
        attempt_number integer NOT NULL,
        max_attempts integer NOT NULL,
        vault_id character varying(34),
        transaction_id character varying(100),
        operation_id character varying(100),
        actions_json text,
        context_json text,
        result_json text,
        error_message character varying(2000),
        success boolean NOT NULL,
        started_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        duration_ms bigint,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_recoveries" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_live_monitor_states (
        id uuid NOT NULL,
        state_id character varying(100) NOT NULL,
        monitor_mode character varying(50) NOT NULL,
        health_status character varying(50) NOT NULL,
        system_health_score double precision NOT NULL,
        active_alerts_count integer NOT NULL,
        total_events_processed bigint NOT NULL,
        total_alerts_raised bigint NOT NULL,
        total_recoveries_attempted bigint NOT NULL,
        total_recoveries_succeeded bigint NOT NULL,
        total_recoveries_failed bigint NOT NULL,
        average_recovery_time_ms double precision NOT NULL,
        current_queue_depth integer NOT NULL,
        lick_verify_enabled boolean NOT NULL,
        krpt_verify_enabled boolean NOT NULL,
        auto_recover_enabled boolean NOT NULL,
        monitoring_interval_ms integer NOT NULL,
        authority_chain_id character varying(100),
        authority_chain_last_updated timestamp with time zone,
        authority_chain_is_stale boolean NOT NULL,
        mirror_primary_node_id character varying(100),
        mirror_replica_node_id character varying(100),
        mirror_drift_ms bigint NOT NULL,
        mirror_drift_detected boolean NOT NULL,
        downstream_pending_acks integer NOT NULL,
        downstream_healthy_systems integer NOT NULL,
        downstream_total_systems integer NOT NULL,
        posting_queue_depth integer NOT NULL,
        posting_queue_is_stalled boolean NOT NULL,
        posting_queue_stalled_since timestamp with time zone,
        current_recovery_id uuid,
        current_recovery_condition character varying(100),
        state_snapshot_json text,
        metrics_json text,
        configuration_json text,
        timestamp timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_sentinel_live_monitor_states" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE sentinel_operators (
        id uuid NOT NULL,
        operator_id character varying(100) NOT NULL,
        operator_name character varying(255) NOT NULL,
        display_name character varying(255),
        email character varying(255),
        operator_type character varying(50) NOT NULL,
        role character varying(100) NOT NULL,
        kore_identity_id character varying(100),
        azure_principal_id character varying(100),
        app_registration_id character varying(100),
        service_principal_id character varying(100),
        api_key_hash character varying(128),
        api_key_prefix character varying(10),
        api_key_expires_at timestamp with time zone,
        access_token_hash character varying(128),
        access_token_expires_at timestamp with time zone,
        is_active boolean NOT NULL,
        is_authorized boolean NOT NULL,
        authorized_by character varying(100),
        authorized_at timestamp with time zone,
        authorization_notes character varying(1000),
        is_canonical_allowed boolean NOT NULL,
        trust_level character varying(50),
        permissions_json text,
        metadata text,
        last_activity_at timestamp with time zone,
        last_login_at timestamp with time zone,
        login_count integer NOT NULL,
        disabled_at timestamp with time zone,
        disabled_by character varying(100),
        disable_reason character varying(500),
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_sentinel_operators" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE treasury_ops_contacts (
        contact_id text NOT NULL,
        country character varying(100) NOT NULL,
        country_code character varying(3),
        institution_name character varying(500) NOT NULL,
        institution_type character varying(100),
        swift_code character varying(11),
        department character varying(200),
        contact_name character varying(200),
        contact_title character varying(200),
        contact_email character varying(500),
        contact_phone character varying(100),
        secondary_email character varying(500),
        secondary_phone character varying(100),
        contact_type character varying(50) NOT NULL,
        status character varying(50) NOT NULL,
        verification_level character varying(50),
        ops_risk_flag boolean NOT NULL,
        ops_risk_reason character varying(1000),
        last_verified_at timestamp with time zone,
        verified_by character varying(200),
        verification_method character varying(100),
        verification_reference character varying(500),
        sentinel_notified boolean NOT NULL,
        sentinel_notification_at timestamp with time zone,
        notes text,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        created_by character varying(200),
        updated_by character varying(200),
        CONSTRAINT "PK_treasury_ops_contacts" PRIMARY KEY (contact_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE TABLE treasury_ops_outreach_logs (
        outreach_id text NOT NULL,
        contact_id text,
        country character varying(100) NOT NULL,
        institution_name character varying(500) NOT NULL,
        request_type character varying(50) NOT NULL,
        priority_level character varying(20) NOT NULL,
        requestor_identity character varying(200) NOT NULL,
        requestor_email character varying(500),
        recipient_email character varying(500) NOT NULL,
        recipient_name character varying(200),
        email_subject character varying(500),
        email_body text,
        email_sent boolean NOT NULL,
        email_sent_at timestamp with time zone,
        email_message_id character varying(500),
        email_delivery_status character varying(50),
        response_received boolean NOT NULL,
        response_received_at timestamp with time zone,
        response_content text,
        response_from character varying(500),
        status character varying(50) NOT NULL,
        escalation_level integer NOT NULL,
        escalated_at timestamp with time zone,
        escalation_reason character varying(1000),
        escalation_contact_id character varying(100),
        response_deadline timestamp with time zone NOT NULL,
        sla_breached boolean NOT NULL,
        sla_breach_at timestamp with time zone,
        audit_trail text,
        lick_signature character varying(500),
        lick_timestamp timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        created_by character varying(200),
        CONSTRAINT "PK_treasury_ops_outreach_logs" PRIMARY KEY (outreach_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_anomaly_type" ON audit_ledger_reanchor (anomaly_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_beneficiary_id" ON audit_ledger_reanchor (beneficiary_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_created_at" ON audit_ledger_reanchor (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_audit_ledger_reanchor_idempotency_key" ON audit_ledger_reanchor (idempotency_key) WHERE [idempotency_key] IS NOT NULL;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_kore_id" ON audit_ledger_reanchor (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_operation_type_created_at" ON audit_ledger_reanchor (operation_type, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_reanchor_job_id" ON audit_ledger_reanchor (reanchor_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_source_record_id" ON audit_ledger_reanchor (source_record_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_source_table" ON audit_ledger_reanchor (source_table);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_source_table_source_record_id" ON audit_ledger_reanchor (source_table, source_record_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_success" ON audit_ledger_reanchor (success);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_uetr" ON audit_ledger_reanchor (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_ledger_reanchor_vault_id" ON audit_ledger_reanchor (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_action_type" ON audit_sentinel_operators (action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_audit_sentinel_operators_audit_id" ON audit_sentinel_operators (audit_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_created_at" ON audit_sentinel_operators (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_is_dry_run" ON audit_sentinel_operators (is_dry_run);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_operator_id" ON audit_sentinel_operators (operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_operator_id_action_type" ON audit_sentinel_operators (operator_id, action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_operator_name" ON audit_sentinel_operators (operator_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_performed_by" ON audit_sentinel_operators (performed_by);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_prune_job_id" ON audit_sentinel_operators (prune_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_prune_job_id_created_at" ON audit_sentinel_operators (prune_job_id, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_audit_sentinel_operators_success" ON audit_sentinel_operators (success);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_account_number" ON beneficiaries (account_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_aml_status" ON beneficiaries (aml_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_beneficiaries_beneficiary_id" ON beneficiaries (beneficiary_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_beneficiary_name" ON beneficiaries (beneficiary_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_country_code" ON beneficiaries (country_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_created_at" ON beneficiaries (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_iban" ON beneficiaries (iban);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_is_active" ON beneficiaries (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_kore_id" ON beneficiaries (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_kyc_status" ON beneficiaries (kyc_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_swift_code" ON beneficiaries (swift_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_beneficiaries_vault_id" ON beneficiaries (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_anchor_status" ON kore_id_anchors (anchor_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_beneficiary_id" ON kore_id_anchors (beneficiary_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_created_at" ON kore_id_anchors (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_iso20022_msg_id" ON kore_id_anchors (iso20022_msg_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_kore_id" ON kore_id_anchors (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_kore_id_vault_id" ON kore_id_anchors (kore_id, vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_ledger_account_id" ON kore_id_anchors (ledger_account_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_mt103_reference" ON kore_id_anchors (mt103_reference);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_payment_id" ON kore_id_anchors (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_uetr" ON kore_id_anchors (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_uetr_kore_id" ON kore_id_anchors (uetr, kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_kore_id_anchors_vault_id" ON kore_id_anchors (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_archive_category" ON krpt_archive (archive_category);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_krpt_archive_archive_id" ON krpt_archive (archive_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_archived_at" ON krpt_archive (archived_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_cleanup_job_id" ON krpt_archive (cleanup_job_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_environment_id" ON krpt_archive (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_event_id" ON krpt_archive (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_original_id" ON krpt_archive (original_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_original_record_id" ON krpt_archive (original_record_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_queue_item_id" ON krpt_archive (queue_item_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_record_type" ON krpt_archive (record_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_record_type_archived_at" ON krpt_archive (record_type, archived_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_sentinel_operator_id" ON krpt_archive (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_trigger_id" ON krpt_archive (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_archive_vault_id" ON krpt_archive (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_created_at" ON krpt_events (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_environment_id" ON krpt_events (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_krpt_events_event_id" ON krpt_events (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_event_type" ON krpt_events (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_incident_id" ON krpt_events (incident_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_is_archived" ON krpt_events (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_is_archived_raised_at_utc" ON krpt_events (is_archived, raised_at_utc);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_raised_at_utc" ON krpt_events (raised_at_utc);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_sentinel_operator_id" ON krpt_events (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_status" ON krpt_events (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_trigger_id" ON krpt_events (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_trigger_id_status" ON krpt_events (trigger_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_events_vault_id" ON krpt_events (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_action_type" ON krpt_queue (action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_created_at" ON krpt_queue (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_environment_id" ON krpt_queue (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_event_id" ON krpt_queue (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_is_archived" ON krpt_queue (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_is_archived_status" ON krpt_queue (is_archived, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_priority" ON krpt_queue (priority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_krpt_queue_queue_item_id" ON krpt_queue (queue_item_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_scheduled_at" ON krpt_queue (scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_sentinel_operator_id" ON krpt_queue (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_status" ON krpt_queue (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_status_priority_scheduled_at" ON krpt_queue (status, priority, scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_trigger_id" ON krpt_queue (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_queue_vault_id" ON krpt_queue (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_created_at" ON krpt_triggers (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_environment_id" ON krpt_triggers (environment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_incident_id" ON krpt_triggers (incident_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_is_active" ON krpt_triggers (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_is_active_is_archived" ON krpt_triggers (is_active, is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_is_archived" ON krpt_triggers (is_archived);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_name" ON krpt_triggers (name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_sentinel_operator_id" ON krpt_triggers (sentinel_operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_krpt_triggers_trigger_id" ON krpt_triggers (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_trigger_type" ON krpt_triggers (trigger_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_vault_id" ON krpt_triggers (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_krpt_triggers_vault_id_is_active" ON krpt_triggers (vault_id, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_alerts_alert_id" ON sentinel_live_monitor_alerts (alert_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_condition" ON sentinel_live_monitor_alerts (condition);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_condition_is_active" ON sentinel_live_monitor_alerts (condition, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_correlation_id" ON sentinel_live_monitor_alerts (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_is_active" ON sentinel_live_monitor_alerts (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_raised_at" ON sentinel_live_monitor_alerts (raised_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_alerts_vault_id" ON sentinel_live_monitor_alerts (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_artifacts_artifact_id" ON sentinel_live_monitor_artifacts (artifact_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_artifacts_artifact_type" ON sentinel_live_monitor_artifacts (artifact_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_artifacts_artifact_type_collected_at" ON sentinel_live_monitor_artifacts (artifact_type, collected_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_artifacts_collected_at" ON sentinel_live_monitor_artifacts (collected_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_artifacts_correlation_id" ON sentinel_live_monitor_artifacts (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_artifacts_vault_id" ON sentinel_live_monitor_artifacts (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_authority_chain_links_authority" ON sentinel_live_monitor_authority_chain_links (authority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_authority_chain_links_chain_id" ON sentinel_live_monitor_authority_chain_links (chain_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_authority_chain_links_chain_id_positi~" ON sentinel_live_monitor_authority_chain_links (chain_id, position);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_authority_chain_links_is_valid" ON sentinel_live_monitor_authority_chain_links (is_valid);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_downstream_systems_is_active" ON sentinel_live_monitor_downstream_systems (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_downstream_systems_status" ON sentinel_live_monitor_downstream_systems (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_downstream_systems_status_is_active" ON sentinel_live_monitor_downstream_systems (status, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_downstream_systems_system_id" ON sentinel_live_monitor_downstream_systems (system_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_recoveries_recovery_id" ON sentinel_live_monitor_recoveries (recovery_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_recoveries_started_at" ON sentinel_live_monitor_recoveries (started_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_recoveries_status" ON sentinel_live_monitor_recoveries (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_recoveries_triggering_alert_id" ON sentinel_live_monitor_recoveries (triggering_alert_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_recoveries_triggering_condition" ON sentinel_live_monitor_recoveries (triggering_condition);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_recoveries_triggering_condition_status" ON sentinel_live_monitor_recoveries (triggering_condition, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_states_health_status" ON sentinel_live_monitor_states (health_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_states_monitor_mode" ON sentinel_live_monitor_states (monitor_mode);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_live_monitor_states_state_id" ON sentinel_live_monitor_states (state_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_live_monitor_states_timestamp" ON sentinel_live_monitor_states (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_app_registration_id" ON sentinel_operators (app_registration_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_azure_principal_id" ON sentinel_operators (azure_principal_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_created_at" ON sentinel_operators (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_email" ON sentinel_operators (email);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_is_active" ON sentinel_operators (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_is_active_is_authorized" ON sentinel_operators (is_active, is_authorized);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_is_authorized" ON sentinel_operators (is_authorized);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_is_canonical_allowed" ON sentinel_operators (is_canonical_allowed);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_kore_identity_id" ON sentinel_operators (kore_identity_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE UNIQUE INDEX "IX_sentinel_operators_operator_id" ON sentinel_operators (operator_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_operator_name" ON sentinel_operators (operator_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_operator_type" ON sentinel_operators (operator_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_role" ON sentinel_operators (role);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_role_is_active" ON sentinel_operators (role, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_sentinel_operators_service_principal_id" ON sentinel_operators (service_principal_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_contact_type" ON treasury_ops_contacts (contact_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_country" ON treasury_ops_contacts (country);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_country_institution_name" ON treasury_ops_contacts (country, institution_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_country_status" ON treasury_ops_contacts (country, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_institution_name" ON treasury_ops_contacts (institution_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_ops_risk_flag" ON treasury_ops_contacts (ops_risk_flag);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_status" ON treasury_ops_contacts (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_contacts_swift_code" ON treasury_ops_contacts (swift_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_contact_id" ON treasury_ops_outreach_logs (contact_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_contact_id_created_at" ON treasury_ops_outreach_logs (contact_id, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_country" ON treasury_ops_outreach_logs (country);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_country_status" ON treasury_ops_outreach_logs (country, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_institution_name" ON treasury_ops_outreach_logs (institution_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_priority_level" ON treasury_ops_outreach_logs (priority_level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_request_type" ON treasury_ops_outreach_logs (request_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_request_type_status" ON treasury_ops_outreach_logs (request_type, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_response_deadline" ON treasury_ops_outreach_logs (response_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_sla_breached" ON treasury_ops_outreach_logs (sla_breached);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    CREATE INDEX "IX_treasury_ops_outreach_logs_status" ON treasury_ops_outreach_logs (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251220125737_TreasuryOpsContactRegister') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251220125737_TreasuryOpsContactRegister', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE bond_records (
        id uuid NOT NULL,
        bond_id character varying(100) NOT NULL,
        bond_type character varying(100) NOT NULL,
        face_value numeric(18,2) NOT NULL,
        currency character varying(10),
        beneficiary character varying(255),
        counterparty character varying(255),
        guarantor character varying(255),
        status character varying(50) NOT NULL,
        issue_date timestamp with time zone NOT NULL,
        maturity_date timestamp with time zone NOT NULL,
        is_active boolean NOT NULL,
        vault_id character varying(100),
        lloyds_policy_id character varying(100),
        lloyds_coverage_amount numeric(18,2),
        lloyds_max_value numeric(18,2),
        lloyds_claims_contact character varying(255),
        lloyds_claims_email character varying(255),
        lloyds_claims_phone character varying(50),
        binance_trading_symbol character varying(50),
        binance_trading_pair character varying(50),
        binance_current_price numeric(18,8),
        binance_volume_24h numeric(18,2),
        certificate_hash character varying(255),
        notarised_by character varying(255),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_bond_records" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_balances (
        id uuid NOT NULL,
        wallet_id character varying(100) NOT NULL,
        symbol character varying(20) NOT NULL,
        network character varying(50),
        total_balance numeric(28,18) NOT NULL,
        available_balance numeric(28,18) NOT NULL,
        pending_balance numeric(28,18) NOT NULL,
        staked_balance numeric(28,18) NOT NULL,
        usd_value numeric(18,2) NOT NULL,
        last_updated timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_crypto_balances" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_deposit_addresses (
        id uuid NOT NULL,
        wallet_id character varying(100) NOT NULL,
        address character varying(255) NOT NULL,
        network character varying(50) NOT NULL,
        memo character varying(255),
        is_active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_crypto_deposit_addresses" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_exchange_quotes (
        id uuid NOT NULL,
        quote_id character varying(100) NOT NULL,
        from_symbol character varying(20) NOT NULL,
        to_symbol character varying(20) NOT NULL,
        from_amount numeric(28,18) NOT NULL,
        to_amount numeric(28,18) NOT NULL,
        exchange_rate numeric(28,18) NOT NULL,
        fee numeric(28,18) NOT NULL,
        status character varying(50) NOT NULL,
        created_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        executed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_crypto_exchange_quotes" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_staking_records (
        id uuid NOT NULL,
        staking_id character varying(100) NOT NULL,
        wallet_id character varying(100) NOT NULL,
        symbol character varying(20) NOT NULL,
        amount numeric(28,18) NOT NULL,
        apy numeric(10,4) NOT NULL,
        status character varying(50) NOT NULL,
        staked_at timestamp with time zone NOT NULL,
        unlock_at timestamp with time zone NOT NULL,
        unstaked_at timestamp with time zone,
        rewards_earned numeric(28,18) NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_crypto_staking_records" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_transactions (
        id uuid NOT NULL,
        transaction_id character varying(100) NOT NULL,
        tx_hash character varying(255),
        wallet_id character varying(100) NOT NULL,
        transaction_type character varying(50) NOT NULL,
        amount numeric(28,18) NOT NULL,
        symbol character varying(20),
        network character varying(50),
        status character varying(50) NOT NULL,
        from_address character varying(255),
        to_address character varying(255),
        fee numeric(28,18) NOT NULL,
        confirmations integer NOT NULL,
        block_number bigint,
        metadata text,
        created_at timestamp with time zone NOT NULL,
        confirmed_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_crypto_transactions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE TABLE crypto_wallets (
        id uuid NOT NULL,
        wallet_id character varying(100) NOT NULL,
        user_id character varying(100) NOT NULL,
        wallet_name character varying(255) NOT NULL,
        wallet_type character varying(50),
        chain_id character varying(50),
        address character varying(255),
        supported_networks text,
        status character varying(50) NOT NULL,
        is_active boolean NOT NULL,
        vault_id character varying(100),
        metadata text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_crypto_wallets" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_beneficiary" ON bond_records (beneficiary);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_beneficiary_status" ON bond_records (beneficiary, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_bond_records_bond_id" ON bond_records (bond_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_bond_type" ON bond_records (bond_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_counterparty" ON bond_records (counterparty);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_is_active" ON bond_records (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_maturity_date" ON bond_records (maturity_date);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_status" ON bond_records (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_status_is_active" ON bond_records (status, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_bond_records_vault_id" ON bond_records (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_crypto_balances_wallet_id_symbol" ON crypto_balances (wallet_id, symbol);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_deposit_addresses_address" ON crypto_deposit_addresses (address);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_deposit_addresses_wallet_id" ON crypto_deposit_addresses (wallet_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_deposit_addresses_wallet_id_network" ON crypto_deposit_addresses (wallet_id, network);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_crypto_exchange_quotes_quote_id" ON crypto_exchange_quotes (quote_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_exchange_quotes_status" ON crypto_exchange_quotes (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_crypto_staking_records_staking_id" ON crypto_staking_records (staking_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_staking_records_status" ON crypto_staking_records (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_staking_records_wallet_id" ON crypto_staking_records (wallet_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_transactions_created_at" ON crypto_transactions (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_transactions_status" ON crypto_transactions (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_crypto_transactions_transaction_id" ON crypto_transactions (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_transactions_tx_hash" ON crypto_transactions (tx_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_transactions_wallet_id" ON crypto_transactions (wallet_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_wallets_status" ON crypto_wallets (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_wallets_user_id" ON crypto_wallets (user_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE INDEX "IX_crypto_wallets_vault_id" ON crypto_wallets (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    CREATE UNIQUE INDEX "IX_crypto_wallets_wallet_id" ON crypto_wallets (wallet_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20251226094528_AddBondAndCryptoEntities') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20251226094528_AddBondAndCryptoEntities', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'ops') THEN
            CREATE SCHEMA ops;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'settlement') THEN
            CREATE SCHEMA settlement;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'card_issuance') THEN
            CREATE SCHEMA card_issuance;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'dashboard') THEN
            CREATE SCHEMA dashboard;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    ALTER TABLE "UccFilings" ALTER COLUMN "Id" TYPE uuid;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    ALTER TABLE "CardRecords" ADD "HolderKoreId" text;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.approval_request (
        id uuid NOT NULL,
        approval_request_id character varying(100) NOT NULL,
        kore_id character varying(100),
        correlation_id uuid,
        transaction_id character varying(100),
        case_id uuid,
        freeze_id uuid,
        approval_type character varying(50) NOT NULL,
        approval_reason character varying(2000) NOT NULL,
        requested_by_user_id character varying(100) NOT NULL,
        requested_by_user_name character varying(255) NOT NULL,
        requested_by_role character varying(100),
        requested_at timestamp with time zone NOT NULL,
        status character varying(20) NOT NULL,
        current_step integer NOT NULL,
        total_steps integer NOT NULL,
        approval_chain_json jsonb NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        expired boolean NOT NULL,
        expired_at timestamp with time zone,
        priority character varying(20) NOT NULL,
        amount numeric(18,4),
        currency character varying(3),
        context_hash character varying(128) NOT NULL,
        context_json jsonb,
        supporting_documents_json jsonb,
        final_approver_user_id character varying(100),
        final_approver_user_name character varying(255),
        final_approver_role character varying(100),
        completed_at timestamp with time zone,
        final_approval_hash character varying(128),
        rejection_reason character varying(2000),
        rejection_category character varying(50),
        can_resubmit boolean NOT NULL,
        resubmit_requirements_json jsonb,
        conditions_json jsonb,
        effective_from timestamp with time zone,
        effective_until timestamp with time zone,
        comments character varying(2000),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_approval_request" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE audit_events (
        id uuid NOT NULL,
        event_type character varying(100) NOT NULL,
        entity_id character varying(100) NOT NULL,
        entity_type character varying(100),
        action character varying(100),
        user_id character varying(100),
        details_json text,
        timestamp timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_audit_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.bank_profile (
        id uuid NOT NULL,
        bank_code character varying(20) NOT NULL,
        bank_name character varying(255) NOT NULL,
        swift_bic character varying(11),
        country_code character varying(2),
        feed_type character varying(50) NOT NULL,
        feed_source character varying(50),
        feed_endpoint character varying(500),
        feed_credentials_key_vault_ref character varying(255),
        feed_polling_interval_minutes integer NOT NULL,
        feed_timezone character varying(50),
        sla_provider_ack_minutes integer NOT NULL,
        sla_bank_credit_minutes integer NOT NULL,
        sla_statement_minutes integer NOT NULL,
        sla_resolution_minutes integer NOT NULL,
        correlation_order_json jsonb,
        parsing_regex_json jsonb,
        escalation_matrix_json jsonb,
        circuit_breaker_enabled boolean NOT NULL,
        circuit_breaker_failure_threshold integer NOT NULL,
        circuit_breaker_recovery_timeout_seconds integer NOT NULL,
        circuit_breaker_state character varying(20),
        circuit_breaker_last_failure_at timestamp with time zone,
        circuit_breaker_failure_count integer NOT NULL,
        max_transaction_amount numeric(18,4),
        daily_limit numeric(18,4),
        supported_currencies_json jsonb,
        notification_channels_json jsonb,
        contact_email character varying(255),
        contact_phone character varying(50),
        operations_hours_json jsonb,
        holiday_calendar_json jsonb,
        is_active boolean NOT NULL,
        deactivated_at timestamp with time zone,
        deactivated_reason character varying(500),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_bank_profile" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.card_stock_batches (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        scheme character varying(50) NOT NULL,
        product_tier character varying(50) NOT NULL,
        program_code character varying(100) NOT NULL,
        supplier character varying(200) NOT NULL,
        batch_ref character varying(100) NOT NULL,
        quantity integer NOT NULL,
        status character varying(50) NOT NULL,
        received_at timestamp with time zone NOT NULL,
        qc_passed_at timestamp with time zone,
        locked_at timestamp with time zone,
        depleted_at timestamp with time zone,
        supplier_invoice_ref character varying(100),
        supplier_delivery_note character varying(100),
        warehouse_location character varying(200),
        bin_range character varying(20),
        card_design_ref character varying(100),
        chip_type character varying(50),
        contactless_enabled boolean NOT NULL,
        dual_interface boolean NOT NULL,
        notes text,
        lick_signature_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_card_stock_batches" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.event_dedupe (
        id uuid NOT NULL,
        event_id uuid NOT NULL,
        event_type character varying(100) NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        idempotency_key character varying(255),
        dedupe_hash character varying(128) NOT NULL,
        first_seen_at timestamp with time zone NOT NULL,
        last_seen_at timestamp with time zone,
        occurrence_count integer NOT NULL,
        processed boolean NOT NULL,
        processed_at timestamp with time zone,
        processing_result character varying(50),
        result_state character varying(50),
        source_system character varying(100),
        source_component character varying(100),
        expires_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_event_dedupe" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.event_inbox (
        id uuid NOT NULL,
        event_id uuid NOT NULL,
        event_type character varying(100) NOT NULL,
        event_version character varying(20) NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        timestamp_utc timestamp with time zone NOT NULL,
        source_system character varying(100) NOT NULL,
        source_component character varying(100) NOT NULL,
        source_instance character varying(100),
        severity character varying(20) NOT NULL,
        state_hint character varying(50),
        payload_json jsonb NOT NULL,
        metadata_json jsonb,
        idempotency_key character varying(255),
        causation_id uuid,
        trace_id character varying(100),
        span_id character varying(100),
        status character varying(20) NOT NULL,
        processed_at timestamp with time zone,
        processing_attempts integer NOT NULL,
        last_attempt_at timestamp with time zone,
        last_error character varying(2000),
        next_retry_at timestamp with time zone,
        dead_lettered boolean NOT NULL,
        dead_lettered_at timestamp with time zone,
        dead_letter_reason character varying(500),
        received_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_event_inbox" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.evidence_pack (
        id uuid NOT NULL,
        evidence_pack_id character varying(100) NOT NULL,
        kore_id character varying(100),
        correlation_id uuid,
        transaction_id character varying(100),
        case_id uuid,
        freeze_id uuid,
        mismatch_id uuid,
        pack_type character varying(50) NOT NULL,
        pack_description character varying(2000),
        blob_container character varying(100) NOT NULL,
        blob_path character varying(500) NOT NULL,
        pack_hash character varying(128) NOT NULL,
        pack_size_bytes bigint NOT NULL,
        pack_format character varying(20) NOT NULL,
        document_count integer NOT NULL,
        contents_manifest_json jsonb,
        time_range_from timestamp with time zone,
        time_range_to timestamp with time zone,
        created_by_system character varying(100),
        created_by_component character varying(100),
        triggered_by_user character varying(100),
        triggered_by_rule_id uuid,
        retention_days integer NOT NULL,
        expires_at timestamp with time zone,
        legal_hold boolean NOT NULL,
        legal_hold_applied_at timestamp with time zone,
        legal_hold_applied_by character varying(100),
        legal_hold_reason character varying(500),
        required_role character varying(100),
        authorized_users_json jsonb,
        access_log_json jsonb,
        blockchain_anchor_tx character varying(128),
        blockchain_anchor_at timestamp with time zone,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_evidence_pack" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.limits_profiles (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        profile_name character varying(200) NOT NULL,
        profile_description character varying(1000),
        program_code character varying(100) NOT NULL,
        daily_limit numeric(18,2) NOT NULL,
        per_transaction_limit numeric(18,2) NOT NULL,
        weekly_limit numeric(18,2),
        monthly_limit numeric(18,2),
        annual_limit numeric(18,2),
        currency character varying(3) NOT NULL,
        atm_allowed boolean NOT NULL,
        atm_daily_limit numeric(18,2),
        atm_per_transaction_limit numeric(18,2),
        atm_weekly_limit numeric(18,2),
        online_allowed boolean NOT NULL,
        online_daily_limit numeric(18,2),
        contactless_allowed boolean NOT NULL,
        contactless_per_transaction_limit numeric(18,2),
        contactless_daily_limit numeric(18,2),
        international_allowed boolean NOT NULL,
        international_daily_limit numeric(18,2),
        mcc_allowlist_json jsonb,
        mcc_blocklist_json jsonb,
        merchant_allowlist_json jsonb,
        merchant_blocklist_json jsonb,
        geo_rules_json jsonb,
        velocity_rules_json jsonb,
        time_based_rules_json jsonb,
        risk_rules_json jsonb,
        is_default boolean NOT NULL,
        is_active boolean NOT NULL,
        effective_from timestamp with time zone,
        effective_until timestamp with time zone,
        created_by character varying(100),
        approved_by character varying(100),
        approved_at timestamp with time zone,
        lick_signature_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_limits_profiles" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.notification_outbox (
        id uuid NOT NULL,
        notification_id character varying(100) NOT NULL,
        kore_id character varying(100),
        correlation_id uuid,
        case_id uuid,
        approval_request_id uuid,
        rule_execution_id uuid,
        notification_type character varying(50) NOT NULL,
        channel character varying(50) NOT NULL,
        recipient character varying(500) NOT NULL,
        recipient_name character varying(255),
        recipient_role character varying(100),
        subject character varying(500) NOT NULL,
        body text NOT NULL,
        body_format character varying(20),
        template_id character varying(100),
        template_data_json jsonb,
        priority character varying(20) NOT NULL,
        status character varying(20) NOT NULL,
        scheduled_at timestamp with time zone,
        sent_at timestamp with time zone,
        delivered_at timestamp with time zone,
        read_at timestamp with time zone,
        failed_at timestamp with time zone,
        failure_reason character varying(2000),
        retry_count integer NOT NULL,
        max_retries integer NOT NULL,
        next_retry_at timestamp with time zone,
        external_message_id character varying(255),
        external_status character varying(50),
        external_response_json jsonb,
        attachments_json jsonb,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_notification_outbox" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.payment (
        id uuid NOT NULL,
        kore_id uuid NOT NULL,
        rail character varying(20) NOT NULL,
        amount numeric(20,2) NOT NULL,
        currency character varying(3) NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        current_state character varying(50) NOT NULL,
        visibility_state character varying(30) NOT NULL,
        is_frozen boolean NOT NULL,
        frozen_at timestamp with time zone,
        freeze_reason character varying(500),
        instruction_id character varying(100),
        end_to_end_id character varying(100),
        uetr uuid,
        fedwire_ref character varying(50),
        sender_institution character varying(255),
        receiver_institution character varying(255),
        sender_account_ref character varying(255),
        receiver_account_ref character varying(255),
        source_vault_id character varying(100),
        target_vault_id character varying(100),
        beneficiary_name character varying(255),
        beneficiary_account character varying(100),
        description character varying(500),
        metadata_json jsonb,
        correlation_id uuid,
        row_version bytea,
        CONSTRAINT "PK_payment" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.payment_status_view (
        payment_id uuid NOT NULL,
        kore_id uuid NOT NULL,
        current_state character varying(50) NOT NULL,
        visibility_state character varying(30) NOT NULL,
        is_frozen boolean NOT NULL,
        rail character varying(20) NOT NULL,
        amount numeric(20,2) NOT NULL,
        currency character varying(3) NOT NULL,
        beneficiary_name character varying(255),
        sender_institution character varying(255),
        receiver_institution character varying(255),
        uetr uuid,
        last_evidence_at timestamp with time zone,
        last_evidence_type character varying(50),
        sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        escalation_level integer NOT NULL,
        active_trigger_count integer NOT NULL,
        open_escalation_count integer NOT NULL,
        settlement_status character varying(30),
        latest_ack_status character varying(30),
        customer_visible boolean NOT NULL,
        funds_available boolean NOT NULL,
        hold_code character varying(50),
        created_at timestamp with time zone NOT NULL,
        refreshed_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_payment_status_view" PRIMARY KEY (payment_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.sentinel_rule (
        id uuid NOT NULL,
        rule_code character varying(50) NOT NULL,
        rule_name character varying(255) NOT NULL,
        rule_description character varying(2000),
        rule_category character varying(50) NOT NULL,
        rule_type character varying(50) NOT NULL,
        trigger_event_types_json jsonb NOT NULL,
        condition_expression text NOT NULL,
        condition_parameters_json jsonb,
        action_type character varying(50) NOT NULL,
        action_parameters_json jsonb,
        target_state character varying(50),
        priority integer NOT NULL,
        severity character varying(20),
        bank_codes_json jsonb,
        provider_ids_json jsonb,
        min_amount numeric(18,4),
        max_amount numeric(18,4),
        currencies_json jsonb,
        cooldown_seconds integer,
        max_executions_per_hour integer,
        dedupe_window_seconds integer,
        requires_approval boolean NOT NULL,
        approval_roles_json jsonb,
        notification_channels_json jsonb,
        notification_template character varying(500),
        is_enabled boolean NOT NULL,
        enabled_at timestamp with time zone,
        disabled_at timestamp with time zone,
        disabled_reason character varying(500),
        effective_from timestamp with time zone,
        effective_until timestamp with time zone,
        execution_count bigint NOT NULL,
        last_executed_at timestamp with time zone,
        last_execution_result character varying(50),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_sentinel_rule" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE dashboard.transaction_case (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        uetr uuid,
        bank character varying(100) NOT NULL,
        channel character varying(50) NOT NULL,
        amount numeric(18,4) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date timestamp with time zone NOT NULL,
        posted_at timestamp with time zone NOT NULL,
        ledger_hash character varying(128) NOT NULL,
        ack_status character varying(20) NOT NULL,
        ack_types_seen text[],
        tier integer NOT NULL,
        tier_entered_at timestamp with time zone NOT NULL,
        sla_deadline_at timestamp with time zone,
        materiality character varying(10) NOT NULL,
        risk_flags text[],
        next_action character varying(500),
        owner character varying(100),
        last_contact_at timestamp with time zone,
        last_response_classification character varying(30),
        evidence_pack_uris text[],
        audit_hash_manifest_uri character varying(500),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_transaction_case" PRIMARY KEY (id),
        CONSTRAINT "AK_transaction_case_kore_id" UNIQUE (kore_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.txn_state (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        current_state character varying(50) NOT NULL,
        previous_state character varying(50),
        state_entered_at timestamp with time zone NOT NULL,
        state_exited_at timestamp with time zone,
        transaction_id character varying(100),
        provider_id character varying(100),
        provider_reference character varying(255),
        bank_code character varying(20),
        bank_reference character varying(255),
        uetr uuid,
        trn character varying(50),
        amount numeric(18,4),
        currency character varying(3),
        beneficiary_id character varying(100),
        beneficiary_name character varying(255),
        source_vault_id character varying(100),
        escalation_level integer NOT NULL,
        sla_deadline_provider_ack timestamp with time zone,
        sla_deadline_bank_credit timestamp with time zone,
        sla_deadline_statement timestamp with time zone,
        sla_deadline_resolution timestamp with time zone,
        sla_breached boolean NOT NULL,
        sla_breach_type character varying(50),
        sla_breached_at timestamp with time zone,
        freeze_id uuid,
        kill_switch_id uuid,
        case_id uuid,
        mismatch_id uuid,
        evidence_pack_id uuid,
        last_event_id uuid,
        last_event_type character varying(100),
        last_event_at timestamp with time zone,
        transition_count integer NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_txn_state" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.approval_step (
        id uuid NOT NULL,
        approval_request_id uuid NOT NULL,
        step_number integer NOT NULL,
        required_role character varying(50) NOT NULL,
        required_user_id character varying(100),
        status character varying(20) NOT NULL,
        approver_user_id character varying(100),
        approver_user_name character varying(255),
        approver_role character varying(100),
        processed_at timestamp with time zone,
        decision character varying(20),
        comments character varying(2000),
        signature_hash character varying(128),
        delegation_from_user_id character varying(100),
        delegation_reason character varying(500),
        skipped boolean NOT NULL,
        skip_reason character varying(500),
        reminder_sent boolean NOT NULL,
        reminder_sent_at timestamp with time zone,
        reminder_count integer NOT NULL,
        escalated boolean NOT NULL,
        escalated_at timestamp with time zone,
        escalated_to_user_id character varying(100),
        deadline timestamp with time zone,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_approval_step" PRIMARY KEY (id),
        CONSTRAINT "FK_approval_step_approval_request_approval_request_id" FOREIGN KEY (approval_request_id) REFERENCES ops.approval_request (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.bank_feed_cursor (
        id uuid NOT NULL,
        bank_profile_id uuid NOT NULL,
        bank_code character varying(20) NOT NULL,
        account_number character varying(50) NOT NULL,
        feed_type character varying(50) NOT NULL,
        last_statement_date timestamp with time zone,
        last_statement_number character varying(50),
        last_transaction_date timestamp with time zone,
        last_transaction_reference character varying(255),
        last_closing_balance numeric(18,4),
        last_closing_balance_date timestamp with time zone,
        cursor_position character varying(500),
        cursor_metadata_json jsonb,
        last_poll_at timestamp with time zone NOT NULL,
        last_poll_status character varying(50),
        last_poll_error character varying(2000),
        last_successful_poll_at timestamp with time zone,
        consecutive_failures integer NOT NULL,
        total_statements_processed bigint NOT NULL,
        total_transactions_processed bigint NOT NULL,
        next_poll_at timestamp with time zone,
        is_paused boolean NOT NULL,
        paused_at timestamp with time zone,
        paused_reason character varying(500),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_bank_feed_cursor" PRIMARY KEY (id),
        CONSTRAINT "FK_bank_feed_cursor_bank_profile_bank_profile_id" FOREIGN KEY (bank_profile_id) REFERENCES ops.bank_profile (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.bank_ack (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        bank_role character varying(30) NOT NULL,
        bank_name character varying(255) NOT NULL,
        swift character varying(11),
        ack_status character varying(30) NOT NULL,
        ack_ref character varying(100),
        ack_at timestamp with time zone NOT NULL,
        raw_payload_hash character varying(64),
        message_type character varying(50),
        reason_code character varying(50),
        reason_description character varying(500),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        CONSTRAINT "PK_bank_ack" PRIMARY KEY (id),
        CONSTRAINT "FK_bank_ack_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.payment_state_transition (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        from_state character varying(50) NOT NULL,
        to_state character varying(50) NOT NULL,
        trigger character varying(100) NOT NULL,
        actor character varying(255) NOT NULL,
        at timestamp with time zone NOT NULL,
        correlation_id uuid NOT NULL,
        evidence_refs jsonb,
        reason character varying(500),
        actor_ip character varying(45),
        actor_user_agent character varying(500),
        lick_signature_id uuid,
        metadata_json jsonb,
        CONSTRAINT "PK_payment_state_transition" PRIMARY KEY (id),
        CONSTRAINT "FK_payment_state_transition_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.post_settlement_trigger (
        id uuid NOT NULL,
        payment_id uuid,
        trigger_type character varying(50) NOT NULL,
        status character varying(20) NOT NULL,
        armed_at timestamp with time zone NOT NULL,
        fired_at timestamp with time zone,
        resolved_at timestamp with time zone,
        severity character varying(20) NOT NULL,
        payload jsonb,
        lick_verified boolean NOT NULL,
        lick_signature_id uuid,
        sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        escalation_level integer,
        resolution_notes character varying(1000),
        resolved_by character varying(100),
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_post_settlement_trigger" PRIMARY KEY (id),
        CONSTRAINT "FK_post_settlement_trigger_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.posting_visibility (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        is_customer_visible boolean NOT NULL,
        available_balance_indicated boolean NOT NULL,
        last_checked_at timestamp with time zone NOT NULL,
        hold_code character varying(50),
        hold_reason character varying(500),
        hold_release_date timestamp with time zone,
        ops_ticket character varying(100),
        notes character varying(1000),
        source character varying(50),
        statement_ref character varying(100),
        statement_date timestamp with time zone,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        updated_by character varying(100),
        CONSTRAINT "PK_posting_visibility" PRIMARY KEY (id),
        CONSTRAINT "FK_posting_visibility_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.settlement_confirmation (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        clearing_system character varying(20) NOT NULL,
        clearing_ref character varying(100),
        confirmed_at timestamp with time zone NOT NULL,
        status character varying(30) NOT NULL,
        raw_payload_hash character varying(64),
        source character varying(30) NOT NULL,
        value_date timestamp with time zone,
        settlement_amount numeric(20,2),
        settlement_currency character varying(3),
        exchange_rate numeric(18,8),
        fees numeric(18,2),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        CONSTRAINT "PK_settlement_confirmation" PRIMARY KEY (id),
        CONSTRAINT "FK_settlement_confirmation_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE dashboard.escalation_event (
        id uuid NOT NULL,
        event_id character varying(100) NOT NULL,
        kore_id character varying(100) NOT NULL,
        timestamp timestamp with time zone NOT NULL,
        tier integer NOT NULL,
        action character varying(500) NOT NULL,
        outcome character varying(500) NOT NULL,
        artifact_uri character varying(500),
        hash character varying(128),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_escalation_event" PRIMARY KEY (id),
        CONSTRAINT "FK_escalation_event_transaction_case_kore_id" FOREIGN KEY (kore_id) REFERENCES dashboard.transaction_case (kore_id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.escalation_record (
        id uuid NOT NULL,
        escalation_id character varying(100) NOT NULL,
        kore_id character varying(100),
        correlation_id uuid,
        txn_state_id uuid,
        case_id uuid,
        escalation_type character varying(50) NOT NULL,
        escalation_reason character varying(2000) NOT NULL,
        escalation_category character varying(50) NOT NULL,
        previous_level integer NOT NULL,
        new_level integer NOT NULL,
        escalated_at timestamp with time zone NOT NULL,
        escalated_by_system character varying(100),
        escalated_by_component character varying(100),
        escalated_by_user character varying(100),
        escalated_by_rule_id uuid,
        escalated_by_rule_name character varying(255),
        trigger_event_id uuid,
        trigger_event_type character varying(100),
        previous_assignee_user_id character varying(100),
        previous_assignee_team character varying(100),
        new_assignee_user_id character varying(100),
        new_assignee_team character varying(100),
        previous_priority character varying(20),
        new_priority character varying(20),
        previous_sla_deadline timestamp with time zone,
        new_sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        sla_breach_type character varying(50),
        sla_breach_duration_ms bigint,
        amount numeric(18,4),
        currency character varying(3),
        bank_code character varying(20),
        provider_id character varying(100),
        notifications_sent_json jsonb,
        actions_taken_json jsonb,
        resolved boolean NOT NULL,
        resolved_at timestamp with time zone,
        resolved_by character varying(100),
        resolution_summary character varying(2000),
        escalation_duration_ms bigint,
        context_snapshot_json jsonb,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_escalation_record" PRIMARY KEY (id),
        CONSTRAINT "FK_escalation_record_txn_state_txn_state_id" FOREIGN KEY (txn_state_id) REFERENCES ops.txn_state (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.sentinel_rule_execution (
        id uuid NOT NULL,
        rule_id uuid NOT NULL,
        rule_code character varying(50) NOT NULL,
        rule_name character varying(255) NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        txn_state_id uuid,
        trigger_event_id uuid NOT NULL,
        trigger_event_type character varying(100) NOT NULL,
        evaluated_at timestamp with time zone NOT NULL,
        condition_met boolean NOT NULL,
        condition_evaluation_json jsonb,
        action_executed boolean NOT NULL,
        action_type character varying(50),
        action_result character varying(50),
        action_output_json jsonb,
        action_error character varying(2000),
        action_executed_at timestamp with time zone,
        action_duration_ms bigint,
        suppressed boolean NOT NULL,
        suppression_reason character varying(500),
        cooldown_active boolean NOT NULL,
        cooldown_expires_at timestamp with time zone,
        dedupe_key character varying(255),
        dedupe_hit boolean NOT NULL,
        created_case_id uuid,
        created_freeze_id uuid,
        created_approval_id uuid,
        created_evidence_pack_id uuid,
        notifications_sent_json jsonb,
        logic_app_run_id character varying(255),
        execution_context_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_sentinel_rule_execution" PRIMARY KEY (id),
        CONSTRAINT "FK_sentinel_rule_execution_sentinel_rule_rule_id" FOREIGN KEY (rule_id) REFERENCES ops.sentinel_rule (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_sentinel_rule_execution_txn_state_txn_state_id" FOREIGN KEY (txn_state_id) REFERENCES ops.txn_state (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.txn_state_history (
        id uuid NOT NULL,
        txn_state_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        correlation_id uuid NOT NULL,
        from_state character varying(50) NOT NULL,
        to_state character varying(50) NOT NULL,
        trigger_event_type character varying(100) NOT NULL,
        trigger_event_id uuid NOT NULL,
        transition_at timestamp with time zone NOT NULL,
        transition_duration_ms bigint,
        is_valid_transition boolean NOT NULL,
        rejection_reason character varying(500),
        sla_status_at_transition character varying(50),
        escalation_level_at_transition integer NOT NULL,
        triggered_by_system character varying(100),
        triggered_by_component character varying(100),
        triggered_by_user character varying(100),
        rule_id uuid,
        rule_name character varying(255),
        snapshot_json jsonb,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_txn_state_history" PRIMARY KEY (id),
        CONSTRAINT "FK_txn_state_history_txn_state_txn_state_id" FOREIGN KEY (txn_state_id) REFERENCES ops.txn_state (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE ops.approval_audit_hash (
        id uuid NOT NULL,
        approval_request_id uuid NOT NULL,
        approval_step_id uuid,
        sequence_number integer NOT NULL,
        action_type character varying(50) NOT NULL,
        action_timestamp timestamp with time zone NOT NULL,
        actor_user_id character varying(100),
        actor_user_name character varying(255),
        actor_role character varying(100),
        data_hash character varying(128) NOT NULL,
        previous_hash character varying(128) NOT NULL,
        chain_hash character varying(128) NOT NULL,
        data_snapshot_json jsonb,
        signature character varying(512),
        signature_algorithm character varying(50),
        certificate_thumbprint character varying(128),
        blockchain_anchor_tx character varying(128),
        blockchain_anchor_at timestamp with time zone,
        verified boolean NOT NULL,
        verified_at timestamp with time zone,
        verification_result character varying(50),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_approval_audit_hash" PRIMARY KEY (id),
        CONSTRAINT "FK_approval_audit_hash_approval_request_approval_request_id" FOREIGN KEY (approval_request_id) REFERENCES ops.approval_request (id) ON DELETE CASCADE,
        CONSTRAINT "FK_approval_audit_hash_approval_step_approval_step_id" FOREIGN KEY (approval_step_id) REFERENCES ops.approval_step (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE settlement.post_settlement_escalation (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        level character varying(30) NOT NULL,
        status character varying(20) NOT NULL,
        channel character varying(20) NOT NULL,
        recipient character varying(255) NOT NULL,
        message_hash character varying(64),
        subject character varying(255),
        reason character varying(1000) NOT NULL,
        trigger_id uuid,
        external_ticket_ref character varying(100),
        acked_at timestamp with time zone,
        acked_by character varying(100),
        closed_at timestamp with time zone,
        closed_by character varying(100),
        resolution_notes character varying(2000),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_post_settlement_escalation" PRIMARY KEY (id),
        CONSTRAINT "FK_post_settlement_escalation_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES settlement.payment (id) ON DELETE CASCADE,
        CONSTRAINT "FK_post_settlement_escalation_post_settlement_trigger_trigger_~" FOREIGN KEY (trigger_id) REFERENCES settlement.post_settlement_trigger (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.card_issuance_audit_events (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        event_id uuid NOT NULL,
        event_type character varying(100) NOT NULL,
        subject_type character varying(100) NOT NULL,
        subject_id character varying(100) NOT NULL,
        correlation_id uuid,
        causation_id uuid,
        payload_json jsonb NOT NULL,
        previous_state_json jsonb,
        new_state_json jsonb,
        actor_id character varying(100),
        actor_type character varying(50),
        actor_ip_address character varying(50),
        actor_user_agent character varying(500),
        lick_signature_hash character varying(128),
        lick_signature_timestamp timestamp with time zone,
        lick_variant character varying(100),
        sentinel_trace_id character varying(100),
        krpt_route character varying(200),
        idempotency_key character varying(100),
        program_code character varying(100),
        vault_id character varying(100),
        issued_card_id bigint,
        risk_score integer,
        risk_factors_json jsonb,
        compliance_flags_json jsonb,
        blockchain_anchor_hash character varying(128),
        blockchain_anchor_timestamp timestamp with time zone,
        blockchain_network character varying(50),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_card_issuance_audit_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.card_stock_items (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        batch_id bigint NOT NULL,
        physical_serial_ref character varying(100),
        chip_uid character varying(100),
        status character varying(50) NOT NULL,
        reserved_for_tenant_id character varying(100),
        reserved_at timestamp with time zone,
        personalized_at timestamp with time zone,
        shipped_at timestamp with time zone,
        destroyed_at timestamp with time zone,
        issued_card_id bigint,
        personalization_job_ref character varying(100),
        shipping_tracking_ref character varying(200),
        shipping_carrier character varying(100),
        shipping_address_encrypted text,
        destruction_reason character varying(500),
        destruction_certificate_ref character varying(100),
        qc_status character varying(50),
        qc_notes text,
        lick_signature_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_card_stock_items" PRIMARY KEY (id),
        CONSTRAINT "FK_card_stock_items_card_stock_batches_batch_id" FOREIGN KEY (batch_id) REFERENCES card_issuance.card_stock_batches (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.issued_cards (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        external_card_id uuid NOT NULL,
        program_code character varying(100) NOT NULL,
        processor_card_ref character varying(200),
        masked_pan character varying(20) NOT NULL,
        expiry_mmyy character varying(4) NOT NULL,
        scheme character varying(50) NOT NULL,
        product_tier character varying(50) NOT NULL,
        card_type character varying(50) NOT NULL,
        lifecycle_status character varying(50) NOT NULL,
        activation_status character varying(50) NOT NULL,
        cvv_status character varying(50) NOT NULL,
        pin_status character varying(50) NOT NULL,
        mirror_group_id uuid,
        cardholder_name_encrypted text,
        cardholder_kore_id character varying(100),
        billing_address_encrypted text,
        shipping_address_encrypted text,
        card_stock_item_id bigint,
        limits_profile_id bigint,
        replacement_for_card_id bigint,
        replacement_reason character varying(200),
        last_transaction_at timestamp with time zone,
        last_authorization_at timestamp with time zone,
        fraud_block_at timestamp with time zone,
        fraud_block_reason character varying(500),
        closure_reason character varying(500),
        closure_requested_by character varying(100),
        lick_signature_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        activated_at timestamp with time zone,
        suspended_at timestamp with time zone,
        closed_at timestamp with time zone,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_issued_cards" PRIMARY KEY (id),
        CONSTRAINT "FK_issued_cards_card_stock_items_card_stock_item_id" FOREIGN KEY (card_stock_item_id) REFERENCES card_issuance.card_stock_items (id),
        CONSTRAINT "FK_issued_cards_issued_cards_replacement_for_card_id" FOREIGN KEY (replacement_for_card_id) REFERENCES card_issuance.issued_cards (id),
        CONSTRAINT "FK_issued_cards_limits_profiles_limits_profile_id" FOREIGN KEY (limits_profile_id) REFERENCES card_issuance.limits_profiles (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.vault_instrument_bindings (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        vault_id character varying(100) NOT NULL,
        instrument_type character varying(50) NOT NULL,
        issued_card_id bigint NOT NULL,
        binding_state character varying(50) NOT NULL,
        spending_state character varying(50) NOT NULL,
        limits_profile_id bigint,
        liquidity_direction character varying(50) NOT NULL,
        kore_id character varying(100) NOT NULL,
        lick_signature_hash character varying(128),
        lick_signature_timestamp timestamp with time zone,
        lick_variant character varying(100),
        authorized_by character varying(200),
        authorization_notes text,
        dampening_window_ends_at timestamp with time zone,
        freeze_reason character varying(500),
        freeze_initiated_by character varying(100),
        frozen_at timestamp with time zone,
        unbound_at timestamp with time zone,
        unbind_reason character varying(500),
        sentinel_alert_id character varying(100),
        risk_score integer,
        last_risk_assessment_at timestamp with time zone,
        auto_topup_enabled boolean NOT NULL,
        auto_topup_threshold numeric(18,2),
        auto_topup_amount numeric(18,2),
        auto_topup_currency character varying(3),
        created_at timestamp with time zone NOT NULL,
        activated_at timestamp with time zone,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_vault_instrument_bindings" PRIMARY KEY (id),
        CONSTRAINT "FK_vault_instrument_bindings_issued_cards_issued_card_id" FOREIGN KEY (issued_card_id) REFERENCES card_issuance.issued_cards (id) ON DELETE RESTRICT,
        CONSTRAINT "FK_vault_instrument_bindings_limits_profiles_limits_profile_id" FOREIGN KEY (limits_profile_id) REFERENCES card_issuance.limits_profiles (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE TABLE card_issuance.virtual_card_mirrors (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        mirror_group_id uuid NOT NULL,
        issued_card_id bigint NOT NULL,
        virtual_token_ref character varying(200),
        device_account_number character varying(100),
        wallet_provisioning_state character varying(50) NOT NULL,
        mirror_state character varying(50) NOT NULL,
        token_status character varying(50) NOT NULL,
        wallet_provider character varying(100),
        wallet_account_id character varying(200),
        device_type character varying(50),
        device_name character varying(200),
        device_id character varying(200),
        device_id_encrypted text,
        token_requestor_id character varying(100),
        token_reference_id character varying(200),
        token_expiry_mmyy character varying(4),
        last_four_dpan character varying(4),
        provisioned_at timestamp with time zone,
        activated_at timestamp with time zone,
        suspended_at timestamp with time zone,
        deactivated_at timestamp with time zone,
        suspension_reason character varying(500),
        deactivation_reason character varying(500),
        lick_signature_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_virtual_card_mirrors" PRIMARY KEY (id),
        CONSTRAINT "FK_virtual_card_mirrors_issued_cards_issued_card_id" FOREIGN KEY (issued_card_id) REFERENCES card_issuance.issued_cards (id) ON DELETE RESTRICT
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_audit_hash_action_timestamp" ON ops.approval_audit_hash (action_timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_audit_hash_approval_request_id" ON ops.approval_audit_hash (approval_request_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_approval_audit_hash_approval_request_id_sequence_number" ON ops.approval_audit_hash (approval_request_id, sequence_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_audit_hash_approval_step_id" ON ops.approval_audit_hash (approval_step_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_audit_hash_blockchain_anchor_tx" ON ops.approval_audit_hash (blockchain_anchor_tx);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_audit_hash_chain_hash" ON ops.approval_audit_hash (chain_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_approval_request_approval_request_id" ON ops.approval_request (approval_request_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_approval_type" ON ops.approval_request (approval_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_approval_type_status" ON ops.approval_request (approval_type, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_case_id" ON ops.approval_request (case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_correlation_id" ON ops.approval_request (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_expires_at" ON ops.approval_request (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_freeze_id" ON ops.approval_request (freeze_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_kore_id" ON ops.approval_request (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_priority" ON ops.approval_request (priority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_requested_at" ON ops.approval_request (requested_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_requested_by_user_id" ON ops.approval_request (requested_by_user_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_status" ON ops.approval_request (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_status_expires_at" ON ops.approval_request (status, expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_request_transaction_id" ON ops.approval_request (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_approval_request_id" ON ops.approval_step (approval_request_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_approval_step_approval_request_id_step_number" ON ops.approval_step (approval_request_id, step_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_approver_user_id" ON ops.approval_step (approver_user_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_processed_at" ON ops.approval_step (processed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_required_role" ON ops.approval_step (required_role);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_required_role_status" ON ops.approval_step (required_role, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_approval_step_status" ON ops.approval_step (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_ack_ack_at" ON settlement.bank_ack (ack_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_ack_ack_ref" ON settlement.bank_ack (ack_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_ack_ack_status" ON settlement.bank_ack (ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_ack_payment_id_ack_status" ON settlement.bank_ack (payment_id, ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_ack_payment_id_bank_role" ON settlement.bank_ack (payment_id, bank_role);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_account_number" ON ops.bank_feed_cursor (account_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_bank_code" ON ops.bank_feed_cursor (bank_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_bank_feed_cursor_bank_code_account_number" ON ops.bank_feed_cursor (bank_code, account_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_bank_profile_id" ON ops.bank_feed_cursor (bank_profile_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_bank_profile_id_account_number" ON ops.bank_feed_cursor (bank_profile_id, account_number);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_is_paused" ON ops.bank_feed_cursor (is_paused);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_feed_cursor_last_poll_at" ON ops.bank_feed_cursor (last_poll_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_bank_profile_bank_code" ON ops.bank_profile (bank_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_profile_bank_code_is_active" ON ops.bank_profile (bank_code, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_profile_feed_type" ON ops.bank_profile (feed_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_profile_is_active" ON ops.bank_profile (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_bank_profile_swift_bic" ON ops.bank_profile (swift_bic);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_actor_id" ON card_issuance.card_issuance_audit_events (actor_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_correlation_id" ON card_issuance.card_issuance_audit_events (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_created_at" ON card_issuance.card_issuance_audit_events (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_card_issuance_audit_events_event_id" ON card_issuance.card_issuance_audit_events (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_event_type" ON card_issuance.card_issuance_audit_events (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_event_type_created_at" ON card_issuance.card_issuance_audit_events (event_type, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_idempotency_key" ON card_issuance.card_issuance_audit_events (idempotency_key);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_issued_card_id" ON card_issuance.card_issuance_audit_events (issued_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_issued_card_id_event_type" ON card_issuance.card_issuance_audit_events (issued_card_id, event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_program_code" ON card_issuance.card_issuance_audit_events (program_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_program_code_event_type" ON card_issuance.card_issuance_audit_events (program_code, event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_subject_id" ON card_issuance.card_issuance_audit_events (subject_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_subject_type" ON card_issuance.card_issuance_audit_events (subject_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_subject_type_subject_id" ON card_issuance.card_issuance_audit_events (subject_type, subject_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_subject_type_subject_id_created_~" ON card_issuance.card_issuance_audit_events (subject_type, subject_id, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_vault_id" ON card_issuance.card_issuance_audit_events (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_issuance_audit_events_vault_id_event_type" ON card_issuance.card_issuance_audit_events (vault_id, event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_card_stock_batches_batch_ref" ON card_issuance.card_stock_batches (batch_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_created_at" ON card_issuance.card_stock_batches (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_product_tier" ON card_issuance.card_stock_batches (product_tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_program_code" ON card_issuance.card_stock_batches (program_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_program_code_status" ON card_issuance.card_stock_batches (program_code, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_scheme" ON card_issuance.card_stock_batches (scheme);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_scheme_product_tier_status" ON card_issuance.card_stock_batches (scheme, product_tier, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_status" ON card_issuance.card_stock_batches (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_batches_supplier" ON card_issuance.card_stock_batches (supplier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_batch_id" ON card_issuance.card_stock_items (batch_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_batch_id_status" ON card_issuance.card_stock_items (batch_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_chip_uid" ON card_issuance.card_stock_items (chip_uid);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_created_at" ON card_issuance.card_stock_items (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_issued_card_id" ON card_issuance.card_stock_items (issued_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_physical_serial_ref" ON card_issuance.card_stock_items (physical_serial_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_reserved_for_tenant_id" ON card_issuance.card_stock_items (reserved_for_tenant_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_status" ON card_issuance.card_stock_items (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_card_stock_items_status_reserved_for_tenant_id" ON card_issuance.card_stock_items (status, reserved_for_tenant_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_action" ON dashboard.escalation_event (action);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_action_outcome" ON dashboard.escalation_event (action, outcome);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_created_at" ON dashboard.escalation_event (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_escalation_event_event_id" ON dashboard.escalation_event (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_kore_id" ON dashboard.escalation_event (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_kore_id_timestamp" ON dashboard.escalation_event (kore_id, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_outcome" ON dashboard.escalation_event (outcome);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_tier" ON dashboard.escalation_event (tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_tier_timestamp" ON dashboard.escalation_event (tier, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_event_timestamp" ON dashboard.escalation_event (timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_bank_code" ON ops.escalation_record (bank_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_case_id" ON ops.escalation_record (case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_correlation_id" ON ops.escalation_record (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_escalated_at" ON ops.escalation_record (escalated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_escalation_category" ON ops.escalation_record (escalation_category);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_escalation_record_escalation_id" ON ops.escalation_record (escalation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_escalation_type" ON ops.escalation_record (escalation_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_escalation_type_escalated_at" ON ops.escalation_record (escalation_type, escalated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_kore_id" ON ops.escalation_record (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_new_level" ON ops.escalation_record (new_level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_new_level_resolved" ON ops.escalation_record (new_level, resolved);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_provider_id" ON ops.escalation_record (provider_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_resolved" ON ops.escalation_record (resolved);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_resolved_escalated_at" ON ops.escalation_record (resolved, escalated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_sla_breached" ON ops.escalation_record (sla_breached);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_escalation_record_txn_state_id" ON ops.escalation_record (txn_state_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_event_dedupe_dedupe_hash" ON ops.event_dedupe (dedupe_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_dedupe_event_id" ON ops.event_dedupe (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_dedupe_event_type_kore_id_correlation_id" ON ops.event_dedupe (event_type, kore_id, correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_dedupe_expires_at" ON ops.event_dedupe (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_dedupe_first_seen_at" ON ops.event_dedupe (first_seen_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_dedupe_idempotency_key" ON ops.event_dedupe (idempotency_key);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_correlation_id" ON ops.event_inbox (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_dead_lettered" ON ops.event_inbox (dead_lettered);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_event_inbox_event_id" ON ops.event_inbox (event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_event_type" ON ops.event_inbox (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_event_type_kore_id" ON ops.event_inbox (event_type, kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_idempotency_key" ON ops.event_inbox (idempotency_key);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_kore_id" ON ops.event_inbox (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_kore_id_received_at" ON ops.event_inbox (kore_id, received_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_next_retry_at" ON ops.event_inbox (next_retry_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_processed_at" ON ops.event_inbox (processed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_received_at" ON ops.event_inbox (received_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_status" ON ops.event_inbox (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_event_inbox_status_next_retry_at" ON ops.event_inbox (status, next_retry_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_blockchain_anchor_tx" ON ops.evidence_pack (blockchain_anchor_tx);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_case_id" ON ops.evidence_pack (case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_correlation_id" ON ops.evidence_pack (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_created_at" ON ops.evidence_pack (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_evidence_pack_evidence_pack_id" ON ops.evidence_pack (evidence_pack_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_expires_at" ON ops.evidence_pack (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_freeze_id" ON ops.evidence_pack (freeze_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_kore_id" ON ops.evidence_pack (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_legal_hold" ON ops.evidence_pack (legal_hold);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_mismatch_id" ON ops.evidence_pack (mismatch_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_pack_hash" ON ops.evidence_pack (pack_hash);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_pack_type" ON ops.evidence_pack (pack_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_pack_type_created_at" ON ops.evidence_pack (pack_type, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_evidence_pack_transaction_id" ON ops.evidence_pack (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_activated_at" ON card_issuance.issued_cards (activated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_activation_status" ON card_issuance.issued_cards (activation_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_card_stock_item_id" ON card_issuance.issued_cards (card_stock_item_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_card_type" ON card_issuance.issued_cards (card_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_cardholder_kore_id" ON card_issuance.issued_cards (cardholder_kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_cardholder_kore_id_lifecycle_status" ON card_issuance.issued_cards (cardholder_kore_id, lifecycle_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_created_at" ON card_issuance.issued_cards (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_issued_cards_external_card_id" ON card_issuance.issued_cards (external_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_lifecycle_status" ON card_issuance.issued_cards (lifecycle_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_lifecycle_status_activation_status" ON card_issuance.issued_cards (lifecycle_status, activation_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_limits_profile_id" ON card_issuance.issued_cards (limits_profile_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_masked_pan" ON card_issuance.issued_cards (masked_pan);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_mirror_group_id" ON card_issuance.issued_cards (mirror_group_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_processor_card_ref" ON card_issuance.issued_cards (processor_card_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_product_tier" ON card_issuance.issued_cards (product_tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_program_code" ON card_issuance.issued_cards (program_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_program_code_lifecycle_status" ON card_issuance.issued_cards (program_code, lifecycle_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_replacement_for_card_id" ON card_issuance.issued_cards (replacement_for_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_scheme" ON card_issuance.issued_cards (scheme);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_issued_cards_scheme_product_tier_lifecycle_status" ON card_issuance.issued_cards (scheme, product_tier, lifecycle_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_created_at" ON card_issuance.limits_profiles (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_currency" ON card_issuance.limits_profiles (currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_is_active" ON card_issuance.limits_profiles (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_is_default" ON card_issuance.limits_profiles (is_default);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_profile_name" ON card_issuance.limits_profiles (profile_name);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_program_code" ON card_issuance.limits_profiles (program_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_program_code_is_active" ON card_issuance.limits_profiles (program_code, is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_limits_profiles_program_code_is_default" ON card_issuance.limits_profiles (program_code, is_default);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_approval_request_id" ON ops.notification_outbox (approval_request_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_case_id" ON ops.notification_outbox (case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_channel" ON ops.notification_outbox (channel);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_channel_status" ON ops.notification_outbox (channel, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_correlation_id" ON ops.notification_outbox (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_kore_id" ON ops.notification_outbox (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_next_retry_at" ON ops.notification_outbox (next_retry_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_notification_outbox_notification_id" ON ops.notification_outbox (notification_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_notification_type" ON ops.notification_outbox (notification_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_priority" ON ops.notification_outbox (priority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_scheduled_at" ON ops.notification_outbox (scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_sent_at" ON ops.notification_outbox (sent_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_status" ON ops.notification_outbox (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_status_next_retry_at" ON ops.notification_outbox (status, next_retry_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_notification_outbox_status_scheduled_at" ON ops.notification_outbox (status, scheduled_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_correlation_id" ON settlement.payment (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_created_at" ON settlement.payment (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_current_state" ON settlement.payment (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_current_state_is_frozen" ON settlement.payment (current_state, is_frozen);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_fedwire_ref" ON settlement.payment (fedwire_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_is_frozen" ON settlement.payment (is_frozen);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_payment_kore_id" ON settlement.payment (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_rail_current_state" ON settlement.payment (rail, current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_uetr" ON settlement.payment (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_at" ON settlement.payment_state_transition (at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_correlation_id" ON settlement.payment_state_transition (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_from_state_to_state" ON settlement.payment_state_transition (from_state, to_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_payment_id" ON settlement.payment_state_transition (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_payment_id_at" ON settlement.payment_state_transition (payment_id, at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_state_transition_to_state" ON settlement.payment_state_transition (to_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_current_state" ON settlement.payment_status_view (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_current_state_is_frozen" ON settlement.payment_status_view (current_state, is_frozen);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_escalation_level" ON settlement.payment_status_view (escalation_level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_is_frozen" ON settlement.payment_status_view (is_frozen);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_payment_status_view_kore_id" ON settlement.payment_status_view (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_last_evidence_at" ON settlement.payment_status_view (last_evidence_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_sla_breached_sla_deadline" ON settlement.payment_status_view (sla_breached, sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_sla_deadline" ON settlement.payment_status_view (sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_payment_status_view_visibility_state" ON settlement.payment_status_view (visibility_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_created_at" ON settlement.post_settlement_escalation (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_level" ON settlement.post_settlement_escalation (level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_level_status" ON settlement.post_settlement_escalation (level, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_payment_id" ON settlement.post_settlement_escalation (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_payment_id_status" ON settlement.post_settlement_escalation (payment_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_status" ON settlement.post_settlement_escalation (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_escalation_trigger_id" ON settlement.post_settlement_escalation (trigger_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_armed_at" ON settlement.post_settlement_trigger (armed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_fired_at" ON settlement.post_settlement_trigger (fired_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_payment_id" ON settlement.post_settlement_trigger (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_payment_id_status" ON settlement.post_settlement_trigger (payment_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_sla_deadline" ON settlement.post_settlement_trigger (sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_status" ON settlement.post_settlement_trigger (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_status_trigger_type" ON settlement.post_settlement_trigger (status, trigger_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_post_settlement_trigger_trigger_type" ON settlement.post_settlement_trigger (trigger_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_posting_visibility_is_customer_visible" ON settlement.posting_visibility (is_customer_visible);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_posting_visibility_last_checked_at" ON settlement.posting_visibility (last_checked_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_posting_visibility_payment_id" ON settlement.posting_visibility (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_posting_visibility_payment_id_is_customer_visible" ON settlement.posting_visibility (payment_id, is_customer_visible);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_effective_from" ON ops.sentinel_rule (effective_from);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_effective_until" ON ops.sentinel_rule (effective_until);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_is_enabled" ON ops.sentinel_rule (is_enabled);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_is_enabled_priority" ON ops.sentinel_rule (is_enabled, priority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_priority" ON ops.sentinel_rule (priority);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_rule_category" ON ops.sentinel_rule (rule_category);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_rule_category_is_enabled" ON ops.sentinel_rule (rule_category, is_enabled);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_sentinel_rule_rule_code" ON ops.sentinel_rule (rule_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_rule_type" ON ops.sentinel_rule (rule_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_action_executed" ON ops.sentinel_rule_execution (action_executed);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_condition_met" ON ops.sentinel_rule_execution (condition_met);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_correlation_id" ON ops.sentinel_rule_execution (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_created_case_id" ON ops.sentinel_rule_execution (created_case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_created_freeze_id" ON ops.sentinel_rule_execution (created_freeze_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_evaluated_at" ON ops.sentinel_rule_execution (evaluated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_kore_id" ON ops.sentinel_rule_execution (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_kore_id_evaluated_at" ON ops.sentinel_rule_execution (kore_id, evaluated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_rule_code" ON ops.sentinel_rule_execution (rule_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_rule_id" ON ops.sentinel_rule_execution (rule_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_rule_id_evaluated_at" ON ops.sentinel_rule_execution (rule_id, evaluated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_trigger_event_id" ON ops.sentinel_rule_execution (trigger_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_sentinel_rule_execution_txn_state_id" ON ops.sentinel_rule_execution (txn_state_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_settlement_confirmation_clearing_ref" ON settlement.settlement_confirmation (clearing_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_settlement_confirmation_confirmed_at" ON settlement.settlement_confirmation (confirmed_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_settlement_confirmation_payment_id" ON settlement.settlement_confirmation (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_settlement_confirmation_payment_id_status" ON settlement.settlement_confirmation (payment_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_settlement_confirmation_status" ON settlement.settlement_confirmation (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_ack_status" ON dashboard.transaction_case (ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_bank" ON dashboard.transaction_case (bank);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_bank_tier" ON dashboard.transaction_case (bank, tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_channel" ON dashboard.transaction_case (channel);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_correlation_id" ON dashboard.transaction_case (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_created_at" ON dashboard.transaction_case (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_currency" ON dashboard.transaction_case (currency);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_transaction_case_kore_id" ON dashboard.transaction_case (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_last_contact_at" ON dashboard.transaction_case (last_contact_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_last_response_classification" ON dashboard.transaction_case (last_response_classification);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_materiality" ON dashboard.transaction_case (materiality);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_materiality_ack_status" ON dashboard.transaction_case (materiality, ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_owner" ON dashboard.transaction_case (owner);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_posted_at" ON dashboard.transaction_case (posted_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_sla_deadline_at" ON dashboard.transaction_case (sla_deadline_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_sla_deadline_at_tier" ON dashboard.transaction_case (sla_deadline_at, tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_tier" ON dashboard.transaction_case (tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_tier_ack_status" ON dashboard.transaction_case (tier, ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_tier_entered_at" ON dashboard.transaction_case (tier_entered_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_tier_materiality" ON dashboard.transaction_case (tier, materiality);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_uetr" ON dashboard.transaction_case (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_transaction_case_value_date" ON dashboard.transaction_case (value_date);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_bank_code" ON ops.txn_state (bank_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_bank_code_current_state" ON ops.txn_state (bank_code, current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_beneficiary_id" ON ops.txn_state (beneficiary_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_case_id" ON ops.txn_state (case_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_correlation_id" ON ops.txn_state (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_created_at" ON ops.txn_state (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_current_state" ON ops.txn_state (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_current_state_sla_breached" ON ops.txn_state (current_state, sla_breached);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_freeze_id" ON ops.txn_state (freeze_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_txn_state_kore_id" ON ops.txn_state (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_provider_id" ON ops.txn_state (provider_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_provider_id_current_state" ON ops.txn_state (provider_id, current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_sla_breached" ON ops.txn_state (sla_breached);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_source_vault_id" ON ops.txn_state (source_vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_transaction_id" ON ops.txn_state (transaction_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_uetr" ON ops.txn_state (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_correlation_id" ON ops.txn_state_history (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_from_state" ON ops.txn_state_history (from_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_is_valid_transition" ON ops.txn_state_history (is_valid_transition);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_kore_id" ON ops.txn_state_history (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_kore_id_transition_at" ON ops.txn_state_history (kore_id, transition_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_rule_id" ON ops.txn_state_history (rule_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_to_state" ON ops.txn_state_history (to_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_transition_at" ON ops.txn_state_history (transition_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_trigger_event_type" ON ops.txn_state_history (trigger_event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_txn_state_id" ON ops.txn_state_history (txn_state_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_txn_state_history_txn_state_id_transition_at" ON ops.txn_state_history (txn_state_id, transition_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_activated_at" ON card_issuance.vault_instrument_bindings (activated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_binding_state" ON card_issuance.vault_instrument_bindings (binding_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_binding_state_spending_state" ON card_issuance.vault_instrument_bindings (binding_state, spending_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_created_at" ON card_issuance.vault_instrument_bindings (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_instrument_type" ON card_issuance.vault_instrument_bindings (instrument_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_issued_card_id" ON card_issuance.vault_instrument_bindings (issued_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_issued_card_id_binding_state" ON card_issuance.vault_instrument_bindings (issued_card_id, binding_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_kore_id" ON card_issuance.vault_instrument_bindings (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_limits_profile_id" ON card_issuance.vault_instrument_bindings (limits_profile_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_spending_state" ON card_issuance.vault_instrument_bindings (spending_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_vault_id" ON card_issuance.vault_instrument_bindings (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_vault_instrument_bindings_vault_id_binding_state" ON card_issuance.vault_instrument_bindings (vault_id, binding_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE UNIQUE INDEX "IX_vault_instrument_bindings_vault_id_issued_card_id" ON card_issuance.vault_instrument_bindings (vault_id, issued_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_created_at" ON card_issuance.virtual_card_mirrors (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_issued_card_id" ON card_issuance.virtual_card_mirrors (issued_card_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_issued_card_id_token_status" ON card_issuance.virtual_card_mirrors (issued_card_id, token_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_mirror_group_id" ON card_issuance.virtual_card_mirrors (mirror_group_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_mirror_group_id_mirror_state" ON card_issuance.virtual_card_mirrors (mirror_group_id, mirror_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_mirror_state" ON card_issuance.virtual_card_mirrors (mirror_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_token_status" ON card_issuance.virtual_card_mirrors (token_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_virtual_token_ref" ON card_issuance.virtual_card_mirrors (virtual_token_ref);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_wallet_provider" ON card_issuance.virtual_card_mirrors (wallet_provider);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_wallet_provider_wallet_provisioning_st~" ON card_issuance.virtual_card_mirrors (wallet_provider, wallet_provisioning_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    CREATE INDEX "IX_virtual_card_mirrors_wallet_provisioning_state" ON card_issuance.virtual_card_mirrors (wallet_provisioning_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    ALTER TABLE card_issuance.card_issuance_audit_events ADD CONSTRAINT "FK_card_issuance_audit_events_issued_cards_issued_card_id" FOREIGN KEY (issued_card_id) REFERENCES card_issuance.issued_cards (id) ON DELETE RESTRICT;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    ALTER TABLE card_issuance.card_stock_items ADD CONSTRAINT "FK_card_stock_items_issued_cards_issued_card_id" FOREIGN KEY (issued_card_id) REFERENCES card_issuance.issued_cards (id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260107201526_CardIssuanceSchema') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260107201526_CardIssuanceSchema', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'invariants') THEN
            CREATE SCHEMA invariants;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'treasury') THEN
            CREATE SCHEMA treasury;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'settlement_authority') THEN
            CREATE SCHEMA settlement_authority;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'teams') THEN
            CREATE SCHEMA teams;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE invariants.acknowledgement_events (
        id uuid NOT NULL,
        ack_id character varying(100) NOT NULL,
        ack_type character varying(30) NOT NULL,
        source character varying(100) NOT NULL,
        kore_id uuid NOT NULL,
        uetr uuid,
        amount numeric(20,2) NOT NULL,
        currency character varying(3) NOT NULL,
        acknowledged_at timestamp with time zone NOT NULL,
        is_posted boolean NOT NULL,
        posted_at timestamp with time zone,
        posting_sla_deadline timestamp with time zone,
        posting_sla_breached boolean NOT NULL,
        escalation_triggered boolean NOT NULL,
        escalation_level integer,
        raw_payload_json jsonb,
        evidence_hash character varying(128) NOT NULL,
        vault_id character varying(34),
        beneficiary_account_ref character varying(255),
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_acknowledgement_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE invariants.axiomatic_state_machines (
        id uuid NOT NULL,
        machine_code character varying(50) NOT NULL,
        name character varying(255) NOT NULL,
        description character varying(2000),
        current_state character varying(50) NOT NULL,
        previous_state character varying(50),
        is_converged boolean NOT NULL,
        converged_at timestamp with time zone,
        terminal_state character varying(50),
        kore_id uuid,
        uetr uuid,
        vault_id character varying(34),
        state_definition_json jsonb NOT NULL,
        transition_history_json jsonb,
        context_json jsonb,
        transition_count integer NOT NULL,
        last_transition_at timestamp with time zone,
        sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        is_locked boolean NOT NULL,
        locked_at timestamp with time zone,
        correlation_id uuid,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_axiomatic_state_machines" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE invariants.foundational_invariants (
        id uuid NOT NULL,
        invariant_code character varying(50) NOT NULL,
        name character varying(255) NOT NULL,
        description character varying(2000) NOT NULL,
        category character varying(50) NOT NULL,
        enforcement_level character varying(20) NOT NULL,
        is_active boolean NOT NULL,
        is_locked boolean NOT NULL,
        locked_at timestamp with time zone,
        locked_by character varying(100),
        validation_expression text,
        violation_message character varying(1000) NOT NULL,
        violation_severity character varying(20) NOT NULL,
        violation_action character varying(30) NOT NULL,
        violation_count bigint NOT NULL,
        last_violation_at timestamp with time zone,
        configuration_json jsonb,
        metadata_json jsonb,
        version integer NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_foundational_invariants" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE treasury.ledger_truth_event (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        uetr uuid,
        message_type character varying(30) NOT NULL,
        message_reference character varying(100),
        bank_swift character varying(11) NOT NULL,
        bank_name character varying(255),
        ack_status character varying(30) NOT NULL,
        ack_reference character varying(100),
        ack_timestamp timestamp with time zone,
        settlement_reference character varying(100),
        settlement_system character varying(30),
        posting_status character varying(30) NOT NULL,
        posting_timestamp timestamp with time zone,
        amount numeric(38,4) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date timestamp with time zone,
        beneficiary_account character varying(50),
        beneficiary_name character varying(255),
        beneficiary_bank_swift character varying(11),
        originator_account character varying(50),
        originator_name character varying(255),
        originator_bank_swift character varying(11),
        liability_clock_start timestamp with time zone,
        sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        impairment_type character varying(50),
        impairment_duration_minutes integer,
        shadow_ledger_account character varying(100),
        shadow_ledger_type character varying(30),
        treasury_assertion_status character varying(30),
        treasury_assertion_at timestamp with time zone,
        treasury_assertion_reference character varying(100),
        lick_signature character varying(512),
        lick_timestamp timestamp with time zone,
        sentinel_mode character varying(20),
        sentinel_escalation_level integer NOT NULL,
        forensic_pack_generated boolean NOT NULL,
        forensic_pack_reference character varying(100),
        raw_message_json jsonb,
        metadata_json jsonb,
        received_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_ledger_truth_event" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_audit_hashes (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "HashId" character varying(36) NOT NULL,
        "EntityType" character varying(50) NOT NULL,
        "EntityId" character varying(36) NOT NULL,
        "KoreId" character varying(34),
        "HashAlgorithm" character varying(50) NOT NULL,
        "ContentHash" character varying(128) NOT NULL,
        "PreviousHash" character varying(128),
        "ChainHash" character varying(128),
        "IsBlockchainAnchored" boolean NOT NULL,
        "BlockchainAnchoredAt" timestamp with time zone,
        "BlockchainNetwork" character varying(100),
        "BlockchainTxHash" character varying(100),
        "BlockNumber" bigint,
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_audit_hashes" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_bank_acks (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "AckId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "AckType" character varying(50) NOT NULL,
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "AckStatus" character varying(50) NOT NULL,
        "AckReference" character varying(100),
        "AckCode" character varying(50),
        "AckMessage" character varying(500),
        "Rail" character varying(50) NOT NULL,
        "MessageType" character varying(50) NOT NULL,
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "AckReceivedAt" timestamp with time zone NOT NULL,
        "IsPositiveAck" boolean NOT NULL,
        "IsSettlementFinal" boolean NOT NULL,
        "TriggersDeterministicPosting" boolean NOT NULL,
        "RawAckPayload" jsonb,
        "ParsedAckData" jsonb,
        "AckHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_bank_acks" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "TRN" character varying(50),
        "IMAD" character varying(50),
        "OMAD" character varying(50),
        "EventType" character varying(50) NOT NULL,
        "MessageType" character varying(50) NOT NULL,
        "Rail" character varying(50) NOT NULL,
        "SourceBank" character varying(100) NOT NULL,
        "SourceBankSwift" character varying(20),
        "TargetBank" character varying(100) NOT NULL,
        "TargetBankSwift" character varying(20),
        "Amount" numeric(38,2) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "PostingStatus" character varying(50) NOT NULL,
        "BankAckReceived" boolean NOT NULL,
        "BankAckReceivedAt" timestamp with time zone,
        "InternallyPosted" boolean NOT NULL,
        "InternallyPostedAt" timestamp with time zone,
        "SyntheticMt910Generated" boolean NOT NULL,
        "SyntheticMt910GeneratedAt" timestamp with time zone,
        "SyntheticCamtGenerated" boolean NOT NULL,
        "SyntheticCamtGeneratedAt" timestamp with time zone,
        "PostingDemandEmitted" boolean NOT NULL,
        "PostingDemandEmittedAt" timestamp with time zone,
        "SlaStatus" character varying(50),
        "SlaBreachMinutes" integer,
        "OriginalMessageJson" jsonb,
        "SyntheticMt910Json" jsonb,
        "SyntheticCamtJson" jsonb,
        "PostingDemandJson" jsonb,
        "AuditHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_evidence_packs (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "PackId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "PackType" character varying(50) NOT NULL,
        "TargetRegulator" character varying(50) NOT NULL,
        "Jurisdiction" character varying(50) NOT NULL,
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "PackStatus" character varying(50) NOT NULL,
        "GeneratedAt" timestamp with time zone NOT NULL,
        "IsSubmitted" boolean NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "SubmissionReference" character varying(100),
        "PdfPath" character varying(500),
        "JsonPath" character varying(500),
        "ZipPath" character varying(500),
        "TimelineJson" jsonb,
        "AckProofsJson" jsonb,
        "PostingFailuresJson" jsonb,
        "ExposureMapJson" jsonb,
        "LegalAssertionsJson" jsonb,
        "PackHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_evidence_packs" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_force_release_notices (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "NoticeId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "EscalationId" character varying(36),
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "BankCode" character varying(50) NOT NULL,
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "NoticeType" character varying(50) NOT NULL,
        "NoticeStatus" character varying(50) NOT NULL,
        "GeneratedAt" timestamp with time zone NOT NULL,
        "SentAt" timestamp with time zone,
        "Deadline" timestamp with time zone NOT NULL,
        "AckReferences" character varying(500),
        "SlaBreachDetails" character varying(500),
        "DemandedActions" character varying(1000),
        "EscalationPath" character varying(500),
        "PdfPath" character varying(500),
        "DocxPath" character varying(500),
        "JsonPath" character varying(500),
        "NoticeContentJson" jsonb,
        "BankContactsJson" jsonb,
        "NoticeHash" character varying(128),
        "EvidenceHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_force_release_notices" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_ledger_exposures (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ExposureId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "InferredLedgerName" character varying(100) NOT NULL,
        "TrapState" character varying(50) NOT NULL,
        "HoldClassification" character varying(50) NOT NULL,
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "SlaBreachTimestamp" timestamp with time zone,
        "SlaBreachMinutes" integer,
        "NarrativeContradictionIndex" numeric(5,2),
        "BankNarrative" character varying(1000),
        "KoreNetNarrative" character varying(1000),
        "ContradictionDetails" character varying(1000),
        "IsExposureActive" boolean NOT NULL,
        "ExposureResolvedAt" timestamp with time zone,
        "ResolutionNotes" character varying(500),
        "EvidenceJson" jsonb,
        "TimelineJson" jsonb,
        "ExposureHash" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_ledger_exposures" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_posting_assertions (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "AssertionId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "AssertionType" character varying(50) NOT NULL,
        "AssertionStatus" character varying(50) NOT NULL,
        "Amount" numeric(38,2) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "BeneficiaryLedger" character varying(100) NOT NULL,
        "TreasuryLedger" character varying(100) NOT NULL,
        "AssertedAt" timestamp with time zone NOT NULL,
        "IsWithdrawalReady" boolean NOT NULL,
        "WithdrawalReadyAt" timestamp with time zone,
        "BankAckId" character varying(36),
        "BankAckTimestamp" timestamp with time zone,
        "BankPostedCredit" boolean NOT NULL,
        "BankPostedCreditAt" timestamp with time zone,
        "SlaThresholdMinutes" integer NOT NULL,
        "SlaBreached" boolean NOT NULL,
        "SlaBreachedAt" timestamp with time zone,
        "PostingDemandJson" jsonb,
        "SyntheticMt910Json" jsonb,
        "TreasuryBookingInstructionJson" jsonb,
        "AssertionHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_posting_assertions" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_regulator_cases (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "CaseId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "EvidencePackId" character varying(36),
        "Regulator" character varying(50) NOT NULL,
        "Jurisdiction" character varying(50) NOT NULL,
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "CaseStatus" character varying(50) NOT NULL,
        "SubmissionMode" character varying(50) NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "SubmissionReference" character varying(100),
        "RegulatorCaseNumber" character varying(100),
        "RegulatorAcknowledgedAt" timestamp with time zone,
        "RegulatorResponse" character varying(500),
        "RegulatorRespondedAt" timestamp with time zone,
        "ResolutionStatus" character varying(50),
        "ResolvedAt" timestamp with time zone,
        "ResolutionNotes" character varying(1000),
        "SubmissionPayloadJson" jsonb,
        "ResponsePayloadJson" jsonb,
        "CaseHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_regulator_cases" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_sentinel_escalations (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EscalationId" character varying(36) NOT NULL,
        "EventId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "UETR" character varying(36),
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "Amount" numeric(38,2),
        "Currency" character varying(3),
        "CurrentTier" integer NOT NULL,
        "TierName" character varying(50) NOT NULL,
        "TriggerType" character varying(50) NOT NULL,
        "TriggerReason" character varying(500),
        "EscalationStatus" character varying(50) NOT NULL,
        "EscalationStartedAt" timestamp with time zone NOT NULL,
        "TierStartedAt" timestamp with time zone,
        "TierSlaMinutes" integer NOT NULL,
        "TierSlaDeadline" timestamp with time zone,
        "TierSlaBreached" boolean NOT NULL,
        "TierSlaBreachedAt" timestamp with time zone,
        "HumanGateRequired" boolean NOT NULL,
        "HumanGateAcknowledged" boolean NOT NULL,
        "HumanGateAcknowledgedAt" timestamp with time zone,
        "HumanGateAcknowledgedBy" character varying(100),
        "CurrentActions" character varying(500),
        "NotificationsSent" character varying(500),
        "EscalationResolvedAt" timestamp with time zone,
        "ResolutionType" character varying(50),
        "ResolutionNotes" character varying(1000),
        "TierHistoryJson" jsonb,
        "EvidenceJson" jsonb,
        "EscalationHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_sentinel_escalations" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_withdrawal_plan_steps (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "StepId" character varying(36) NOT NULL,
        "PlanId" character varying(36) NOT NULL,
        "StepOrder" integer NOT NULL,
        "BankName" character varying(100) NOT NULL,
        "BankSwift" character varying(20),
        "BankCode" character varying(50) NOT NULL,
        "Amount" numeric(38,2) NOT NULL,
        "Currency" character varying(3),
        "StepStatus" character varying(50) NOT NULL,
        "ScheduledAt" timestamp with time zone,
        "ExecutedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "IsBlocked" boolean NOT NULL,
        "BlockReason" character varying(500),
        "BlockedAt" timestamp with time zone,
        "IsAdapted" boolean NOT NULL,
        "AdaptationReason" character varying(500),
        "AssertionId" character varying(36),
        "EvidencePackId" character varying(36),
        "ExecutionDetailsJson" jsonb,
        "StepHash" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_settlement_authority_withdrawal_plan_steps" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE settlement_authority.settlement_authority_withdrawal_plans (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "PlanId" character varying(36) NOT NULL,
        "KoreId" character varying(34) NOT NULL,
        "PlanName" character varying(50) NOT NULL,
        "Strategy" character varying(50) NOT NULL,
        "PlanStatus" character varying(50) NOT NULL,
        "TotalAmount" numeric(38,2) NOT NULL,
        "Currency" character varying(3),
        "TotalBanks" integer NOT NULL,
        "CompletedBanks" integer NOT NULL,
        "FailedBanks" integer NOT NULL,
        "BlockedBanks" integer NOT NULL,
        "PlannedAt" timestamp with time zone NOT NULL,
        "ExecutionStartedAt" timestamp with time zone,
        "ExecutionCompletedAt" timestamp with time zone,
        "BankTargetsJson" jsonb,
        "ExecutionSequenceJson" jsonb,
        "ExecutionLogsJson" jsonb,
        "AdaptationsJson" jsonb,
        "AssertionLinksJson" jsonb,
        "EvidenceLinksJson" jsonb,
        "PlaybookPath" character varying(500),
        "PlanHash" character varying(128),
        "LickSignature" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "CreatedBy" character varying(100),
        "UpdatedBy" character varying(100),
        CONSTRAINT "PK_settlement_authority_withdrawal_plans" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE teams.teams_case (
        id uuid NOT NULL,
        kore_id uuid NOT NULL,
        uetr uuid,
        trn character varying(64),
        bank character varying(64) NOT NULL,
        severity integer NOT NULL,
        state integer NOT NULL,
        current_milestone character varying(32),
        teams_team_id character varying(128) NOT NULL,
        teams_channel_id character varying(128) NOT NULL,
        teams_message_id character varying(128),
        teams_web_url character varying(1024),
        amount numeric(18,4) NOT NULL,
        currency character varying(3),
        human_summary character varying(2000),
        next_action character varying(500),
        pack_url character varying(1024),
        case_url character varying(1024),
        correlation_id uuid,
        event_type character varying(64),
        metadata_json text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        resolved_at timestamp with time zone,
        resolved_by character varying(256),
        resolution_proof character varying(1024),
        row_version bytea,
        CONSTRAINT "PK_teams_case" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryCryptoPurchaseAuditTrail" (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "CorrelationId" character varying(100) NOT NULL,
        "EventType" character varying(100) NOT NULL,
        "PayloadJson" text NOT NULL,
        "SignedHash" character varying(128) NOT NULL,
        "PreviousHash" character varying(128),
        "CreatedAt" timestamp with time zone NOT NULL,
        "KoreId" character varying(100),
        "IMAD" character varying(50),
        "OMAD" character varying(50),
        "OrderId" character varying(100),
        "WithdrawalId" character varying(100),
        "TxId" character varying(66),
        CONSTRAINT "PK_TreasuryCryptoPurchaseAuditTrail" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryPaymentIntents" (
        "Id" uuid NOT NULL,
        "CorrelationId" character varying(100) NOT NULL,
        "IdempotencyKey" character varying(128) NOT NULL,
        "AmountUsd" numeric(38,2) NOT NULL,
        "SourceBank" character varying(200) NOT NULL,
        "Rail" character varying(20) NOT NULL,
        "Asset" character varying(20) NOT NULL,
        "OrderType" character varying(20) NOT NULL,
        "WithdrawalNetwork" character varying(20) NOT NULL,
        "DestinationWalletErc20" character varying(42) NOT NULL,
        "RequestedByKoreId" character varying(100) NOT NULL,
        "KoreId" character varying(100),
        "DeadlineUtc" timestamp with time zone NOT NULL,
        "Memo" character varying(500),
        "Status" integer NOT NULL,
        "RequiredApprovers" integer NOT NULL,
        "CurrentApprovers" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "ErrorMessage" character varying(1000),
        "ErrorCode" character varying(50),
        "Metadata" text,
        CONSTRAINT "PK_TreasuryPaymentIntents" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryWhitelistedWallets" (
        "Id" uuid NOT NULL,
        "Address" character varying(42) NOT NULL,
        "Network" character varying(20) NOT NULL,
        "Label" character varying(200) NOT NULL,
        "AddedByKoreId" character varying(100) NOT NULL,
        "AddedAt" timestamp with time zone NOT NULL,
        "IsActive" boolean NOT NULL,
        "DeactivatedAt" timestamp with time zone,
        "DeactivatedByKoreId" character varying(100),
        "Notes" character varying(500),
        "SanctionsScreened" boolean NOT NULL,
        "LastSanctionsCheckAt" timestamp with time zone,
        CONSTRAINT "PK_TreasuryWhitelistedWallets" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE invariants.convergence_obligations (
        id uuid NOT NULL,
        obligation_id character varying(100) NOT NULL,
        ack_event_id uuid NOT NULL,
        status character varying(30) NOT NULL,
        target_state character varying(50) NOT NULL,
        current_state character varying(50) NOT NULL,
        sla_deadline timestamp with time zone NOT NULL,
        sla_breached boolean NOT NULL,
        sla_breached_at timestamp with time zone,
        escalation_tier integer NOT NULL,
        converged_at timestamp with time zone,
        retry_count integer NOT NULL,
        last_retry_at timestamp with time zone,
        evidence_pack_id uuid,
        actions_json jsonb,
        correlation_id uuid,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_convergence_obligations" PRIMARY KEY (id),
        CONSTRAINT "FK_convergence_obligations_acknowledgement_events_ack_event_id" FOREIGN KEY (ack_event_id) REFERENCES invariants.acknowledgement_events (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE invariants.invariant_violations (
        id uuid NOT NULL,
        invariant_id uuid NOT NULL,
        invariant_code character varying(50) NOT NULL,
        violated_at timestamp with time zone NOT NULL,
        severity character varying(20) NOT NULL,
        context character varying(100) NOT NULL,
        actor_id character varying(100),
        kore_id uuid,
        vault_id character varying(34),
        transaction_id character varying(100),
        message character varying(2000) NOT NULL,
        stack_trace text,
        request_payload_json jsonb,
        action_taken character varying(30) NOT NULL,
        is_resolved boolean NOT NULL,
        resolved_at timestamp with time zone,
        resolved_by character varying(100),
        resolution_notes character varying(2000),
        correlation_id uuid,
        evidence_hash character varying(128),
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_invariant_violations" PRIMARY KEY (id),
        CONSTRAINT "FK_invariant_violations_foundational_invariants_invariant_id" FOREIGN KEY (invariant_id) REFERENCES invariants.foundational_invariants (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE treasury.shadow_ledger_mapping (
        id uuid NOT NULL,
        ledger_truth_event_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        bank_swift character varying(11) NOT NULL,
        bank_name character varying(255),
        shadow_ledger_type character varying(30) NOT NULL,
        shadow_account_id character varying(100),
        shadow_account_name character varying(255),
        original_beneficiary_account character varying(50),
        impairment_type character varying(50) NOT NULL,
        impairment_reason character varying(500),
        impairment_code character varying(50),
        amount numeric(38,4) NOT NULL,
        currency character varying(3) NOT NULL,
        detected_at timestamp with time zone NOT NULL,
        liability_clock_start timestamp with time zone NOT NULL,
        impairment_duration_minutes integer NOT NULL,
        resolution_deadline timestamp with time zone,
        resolution_status character varying(30) NOT NULL,
        resolved_at timestamp with time zone,
        resolution_reference character varying(100),
        resolution_method character varying(50),
        escalation_level integer NOT NULL,
        escalation_tier character varying(30),
        last_escalation_at timestamp with time zone,
        evidence_pack_reference character varying(100),
        forensic_pack_generated boolean NOT NULL,
        forensic_pack_reference character varying(100),
        bank_contact_attempted boolean NOT NULL,
        bank_contact_at timestamp with time zone,
        bank_response_received boolean NOT NULL,
        bank_response_at timestamp with time zone,
        bank_response_summary character varying(1000),
        detection_method character varying(50),
        detection_confidence integer NOT NULL,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_shadow_ledger_mapping" PRIMARY KEY (id),
        CONSTRAINT "FK_shadow_ledger_mapping_ledger_truth_event_ledger_truth_event~" FOREIGN KEY (ledger_truth_event_id) REFERENCES treasury.ledger_truth_event (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE treasury.treasury_override_posting (
        id uuid NOT NULL,
        ledger_truth_event_id uuid,
        kore_id character varying(100) NOT NULL,
        uetr uuid,
        vault_id character varying(100) NOT NULL,
        target_vault_id character varying(100),
        bank_swift character varying(11) NOT NULL,
        bank_name character varying(255),
        assertion_type character varying(50) NOT NULL,
        assertion_status character varying(30) NOT NULL,
        amount numeric(38,4) NOT NULL,
        currency character varying(3) NOT NULL,
        value_date timestamp with time zone,
        beneficiary_account character varying(50),
        beneficiary_name character varying(255),
        beneficiary_bank_swift character varying(11),
        initiated_at timestamp with time zone NOT NULL,
        asserted_at timestamp with time zone,
        released_at timestamp with time zone,
        reconciled_at timestamp with time zone,
        assertion_reference character varying(100),
        internal_mt910_reference character varying(100),
        internal_camt_reference character varying(100),
        lick_signature character varying(512),
        lick_timestamp timestamp with time zone,
        lick_variant character varying(50),
        lick_signer_id character varying(100),
        spend_before_post boolean NOT NULL,
        lawyer_trust_routing boolean NOT NULL,
        vault_liquidity_shift boolean NOT NULL,
        policy_gate character varying(100),
        policy_approval_reference character varying(100),
        authorized_signers jsonb,
        multisig_threshold integer NOT NULL,
        multisig_collected integer NOT NULL,
        bank_posting_status character varying(30),
        bank_posting_at timestamp with time zone,
        bank_posting_reference character varying(100),
        reconciliation_status character varying(30),
        reconciliation_mismatch_amount numeric(38,4),
        reconciliation_notes character varying(1000),
        evidence_pack_reference character varying(100),
        audit_trail_hash character varying(64),
        blockchain_anchor_hash character varying(100),
        blockchain_anchor_at timestamp with time zone,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_treasury_override_posting" PRIMARY KEY (id),
        CONSTRAINT "FK_treasury_override_posting_ledger_truth_event_ledger_truth_e~" FOREIGN KEY (ledger_truth_event_id) REFERENCES treasury.ledger_truth_event (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE teams.teams_approval (
        id uuid NOT NULL,
        case_id uuid NOT NULL,
        action_name character varying(64) NOT NULL,
        action_hash character varying(128) NOT NULL,
        required_groups character varying(1024) NOT NULL,
        status integer NOT NULL,
        requested_by_aad_id character varying(128),
        requested_by_display_name character varying(256),
        correlation_id uuid,
        context_json text,
        created_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone,
        completed_at timestamp with time zone,
        final_status_reason character varying(1024),
        row_version bytea,
        CONSTRAINT "PK_teams_approval" PRIMARY KEY (id),
        CONSTRAINT "FK_teams_approval_teams_case_case_id" FOREIGN KEY (case_id) REFERENCES teams.teams_case (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE teams.teams_audit_log (
        id uuid NOT NULL,
        case_id uuid,
        actor_aad_id character varying(128),
        actor_display_name character varying(256),
        actor_role character varying(64),
        action character varying(128) NOT NULL,
        action_category character varying(64),
        payload_json text,
        response_json text,
        correlation_id uuid NOT NULL,
        success boolean NOT NULL,
        error text,
        error_code character varying(64),
        duration_ms integer,
        source_ip character varying(64),
        user_agent character varying(512),
        teams_channel_id character varying(128),
        teams_message_id character varying(128),
        timestamp timestamp with time zone NOT NULL,
        CONSTRAINT "PK_teams_audit_log" PRIMARY KEY (id),
        CONSTRAINT "FK_teams_audit_log_teams_case_case_id" FOREIGN KEY (case_id) REFERENCES teams.teams_case (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE teams.teams_escalation_pack (
        id uuid NOT NULL,
        case_id uuid NOT NULL,
        kore_id uuid,
        uetr uuid,
        trn character varying(64),
        bank character varying(64) NOT NULL,
        storage_uri character varying(2048) NOT NULL,
        hash_sha256 character varying(128) NOT NULL,
        file_size_bytes bigint NOT NULL,
        content_type character varying(64),
        file_name character varying(256),
        components_json text,
        generated_by_aad_id character varying(128),
        generated_by_display_name character varying(256),
        correlation_id uuid,
        download_count integer NOT NULL,
        last_downloaded_at timestamp with time zone,
        expires_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_teams_escalation_pack" PRIMARY KEY (id),
        CONSTRAINT "FK_teams_escalation_pack_teams_case_case_id" FOREIGN KEY (case_id) REFERENCES teams.teams_case (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryApprovalRecords" (
        "Id" uuid NOT NULL,
        "TreasuryPaymentIntentId" uuid NOT NULL,
        "ApproverKoreId" character varying(100) NOT NULL,
        "Signature" character varying(512) NOT NULL,
        "SignatureType" character varying(50) NOT NULL,
        "ApprovedAt" timestamp with time zone NOT NULL,
        "ApprovalComment" character varying(500),
        "IpAddress" character varying(50),
        "UserAgent" character varying(200),
        "PayloadHash" character varying(128) NOT NULL,
        CONSTRAINT "PK_TreasuryApprovalRecords" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryApprovalRecords_TreasuryPaymentIntents_TreasuryPaym~" FOREIGN KEY ("TreasuryPaymentIntentId") REFERENCES "TreasuryPaymentIntents" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryFedwireDetails" (
        "Id" uuid NOT NULL,
        "TreasuryPaymentIntentId" uuid NOT NULL,
        "IMAD" character varying(50) NOT NULL,
        "OMAD" character varying(50),
        "Sender" character varying(200) NOT NULL,
        "SenderABA" character varying(11) NOT NULL,
        "Receiver" character varying(200),
        "ReceiverABA" character varying(11),
        "Status" character varying(50) NOT NULL,
        "Amount" numeric(38,2) NOT NULL,
        "Currency" character varying(3) NOT NULL,
        "FedReference" character varying(100),
        "AckAt" timestamp with time zone,
        "SettledAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "RawAckPayload" text,
        CONSTRAINT "PK_TreasuryFedwireDetails" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryFedwireDetails_TreasuryPaymentIntents_TreasuryPayme~" FOREIGN KEY ("TreasuryPaymentIntentId") REFERENCES "TreasuryPaymentIntents" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryLiquidityCredits" (
        "Id" uuid NOT NULL,
        "TreasuryPaymentIntentId" uuid NOT NULL,
        "AmountUsd" numeric(38,2) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "LiquidityPoolId" character varying(100) NOT NULL,
        "BalanceBefore" numeric(38,2),
        "BalanceAfter" numeric(38,2),
        "CreditedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "LedgerEntryHash" character varying(128),
        "CreditReference" character varying(100),
        CONSTRAINT "PK_TreasuryLiquidityCredits" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryLiquidityCredits_TreasuryPaymentIntents_TreasuryPay~" FOREIGN KEY ("TreasuryPaymentIntentId") REFERENCES "TreasuryPaymentIntents" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE treasury.sentinel_enforcement_action (
        id uuid NOT NULL,
        ledger_truth_event_id uuid,
        shadow_ledger_mapping_id uuid,
        kore_id character varying(100) NOT NULL,
        uetr uuid,
        bank_swift character varying(11) NOT NULL,
        bank_name character varying(255),
        enforcement_mode character varying(20) NOT NULL,
        action_type character varying(50) NOT NULL,
        action_status character varying(30) NOT NULL,
        trigger_condition character varying(100) NOT NULL,
        trigger_description character varying(500),
        escalation_tier character varying(30) NOT NULL,
        escalation_level integer NOT NULL,
        sla_hours integer NOT NULL,
        sla_deadline timestamp with time zone,
        sla_breached boolean NOT NULL,
        triggered_at timestamp with time zone NOT NULL,
        started_at timestamp with time zone,
        completed_at timestamp with time zone,
        action_reference character varying(100),
        amount numeric(38,4),
        currency character varying(3),
        posting_demand_reference character varying(100),
        posting_demand_sent_at timestamp with time zone,
        posting_demand_acknowledged boolean NOT NULL,
        posting_demand_ack_at timestamp with time zone,
        withdrawal_instruction_reference character varying(100),
        withdrawal_instruction_prepared_at timestamp with time zone,
        withdrawal_executed boolean NOT NULL,
        withdrawal_executed_at timestamp with time zone,
        treasury_escalation_reference character varying(100),
        treasury_escalation_sent_at timestamp with time zone,
        regulator_evidence_reference character varying(100),
        regulator_evidence_prepared_at timestamp with time zone,
        regulator_submission_ready boolean NOT NULL,
        human_gate_required boolean NOT NULL,
        human_gate_actor character varying(100),
        human_gate_acknowledged boolean NOT NULL,
        human_gate_ack_at timestamp with time zone,
        forensic_pack_reference character varying(100),
        forensic_pack_generated_at timestamp with time zone,
        bank_contact_method character varying(30),
        bank_contact_reference character varying(100),
        bank_response_received boolean NOT NULL,
        bank_response_at timestamp with time zone,
        bank_response_classification character varying(50),
        bank_response_summary character varying(1000),
        next_action_scheduled timestamp with time zone,
        next_action_type character varying(50),
        auto_escalation_enabled boolean NOT NULL,
        lick_signature character varying(512),
        lick_timestamp timestamp with time zone,
        evidence_hash character varying(64),
        audit_trail_hash character varying(64),
        result_summary character varying(1000),
        error_message character varying(1000),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_sentinel_enforcement_action" PRIMARY KEY (id),
        CONSTRAINT "FK_sentinel_enforcement_action_ledger_truth_event_ledger_truth~" FOREIGN KEY (ledger_truth_event_id) REFERENCES treasury.ledger_truth_event (id),
        CONSTRAINT "FK_sentinel_enforcement_action_shadow_ledger_mapping_shadow_le~" FOREIGN KEY (shadow_ledger_mapping_id) REFERENCES treasury.shadow_ledger_mapping (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE teams.teams_approval_decision (
        id uuid NOT NULL,
        approval_id uuid NOT NULL,
        actor_aad_id character varying(128) NOT NULL,
        actor_display_name character varying(256) NOT NULL,
        actor_group character varying(128) NOT NULL,
        decision integer NOT NULL,
        reason character varying(1024),
        correlation_id uuid,
        timestamp timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_teams_approval_decision" PRIMARY KEY (id),
        CONSTRAINT "FK_teams_approval_decision_teams_approval_approval_id" FOREIGN KEY (approval_id) REFERENCES teams.teams_approval (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryMarketOrders" (
        "Id" uuid NOT NULL,
        "LiquidityCreditId" uuid NOT NULL,
        "Asset" character varying(20) NOT NULL,
        "Side" character varying(10) NOT NULL,
        "Type" character varying(10) NOT NULL,
        "QuoteAmountUsd" numeric(38,2) NOT NULL,
        "FilledAmount" numeric(38,8),
        "AvgPrice" numeric(38,8),
        "ExternalRef" character varying(100),
        "Exchange" character varying(50),
        "Status" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "FilledAt" timestamp with time zone,
        "ConfirmedAt" timestamp with time zone,
        "ErrorMessage" character varying(1000),
        "RawOrderResponse" text,
        CONSTRAINT "PK_TreasuryMarketOrders" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryMarketOrders_TreasuryLiquidityCredits_LiquidityCred~" FOREIGN KEY ("LiquidityCreditId") REFERENCES "TreasuryLiquidityCredits" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE treasury.forensic_regulator_pack (
        id uuid NOT NULL,
        ledger_truth_event_id uuid,
        shadow_ledger_mapping_id uuid,
        sentinel_action_id uuid,
        kore_id character varying(100) NOT NULL,
        uetr uuid,
        bank_swift character varying(11) NOT NULL,
        bank_name character varying(255),
        pack_type character varying(50) NOT NULL,
        pack_status character varying(30) NOT NULL,
        pack_reference character varying(100) NOT NULL,
        pack_version integer NOT NULL,
        target_regulator character varying(50),
        target_jurisdiction character varying(100),
        incident_type character varying(50) NOT NULL,
        incident_severity character varying(20),
        incident_start timestamp with time zone,
        incident_end timestamp with time zone,
        incident_duration_hours integer,
        amount numeric(38,4),
        currency character varying(3),
        executive_summary text,
        transaction_timeline_json jsonb,
        suppression_evidence_json jsonb,
        bank_obligation_json jsonb,
        legal_annex_json jsonb,
        supporting_documents_json jsonb,
        pdf_blob_reference character varying(500),
        pdf_size_bytes bigint,
        pdf_hash character varying(64),
        generated_at timestamp with time zone NOT NULL,
        generated_by character varying(100),
        reviewed_at timestamp with time zone,
        reviewed_by character varying(100),
        review_notes character varying(2000),
        approved_at timestamp with time zone,
        approved_by character varying(100),
        approval_notes character varying(2000),
        submitted_at timestamp with time zone,
        submitted_by character varying(100),
        submission_reference character varying(100),
        regulator_ack_received boolean NOT NULL,
        regulator_ack_at timestamp with time zone,
        regulator_ack_reference character varying(100),
        bank_briefing_sent boolean NOT NULL,
        bank_briefing_sent_at timestamp with time zone,
        bank_briefing_reference character varying(100),
        bank_response_received boolean NOT NULL,
        bank_response_at timestamp with time zone,
        bank_response_summary character varying(2000),
        lick_signature character varying(512),
        lick_timestamp timestamp with time zone,
        notarized_by_bw_maiden boolean NOT NULL,
        notarized_by_general_benjii boolean NOT NULL,
        notarized_by_kore_society boolean NOT NULL,
        notarized_by_notary_public boolean NOT NULL,
        notarization_at timestamp with time zone,
        notarization_certificate_reference character varying(100),
        blockchain_anchor_hash character varying(100),
        blockchain_anchor_at timestamp with time zone,
        evidence_hash character varying(64),
        audit_trail_hash character varying(64),
        retention_years integer NOT NULL,
        retention_expiry timestamp with time zone,
        confidentiality_level character varying(30),
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_forensic_regulator_pack" PRIMARY KEY (id),
        CONSTRAINT "FK_forensic_regulator_pack_ledger_truth_event_ledger_truth_eve~" FOREIGN KEY (ledger_truth_event_id) REFERENCES treasury.ledger_truth_event (id),
        CONSTRAINT "FK_forensic_regulator_pack_sentinel_enforcement_action_sentine~" FOREIGN KEY (sentinel_action_id) REFERENCES treasury.sentinel_enforcement_action (id),
        CONSTRAINT "FK_forensic_regulator_pack_shadow_ledger_mapping_shadow_ledger~" FOREIGN KEY (shadow_ledger_mapping_id) REFERENCES treasury.shadow_ledger_mapping (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE TABLE "TreasuryCryptoWithdrawals" (
        "Id" uuid NOT NULL,
        "MarketOrderId" uuid NOT NULL,
        "Asset" character varying(20) NOT NULL,
        "Network" character varying(20) NOT NULL,
        "Amount" numeric(38,8) NOT NULL,
        "DestinationAddress" character varying(42) NOT NULL,
        "TxId" character varying(66),
        "Status" integer NOT NULL,
        "EstimatedGasUsd" numeric(38,8),
        "ActualGasUsd" numeric(38,8),
        "GasPriceGwei" numeric(38,8),
        "GasLimit" integer,
        "RequiredConfirmations" integer NOT NULL,
        "CurrentConfirmations" integer NOT NULL,
        "BlockNumber" bigint,
        "BlockHash" character varying(66),
        "WithdrawalId" character varying(100),
        "CreatedAt" timestamp with time zone NOT NULL,
        "TxIdAssignedAt" timestamp with time zone,
        "ConfirmedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "ErrorMessage" character varying(1000),
        "RawWithdrawalResponse" text,
        CONSTRAINT "PK_TreasuryCryptoWithdrawals" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryCryptoWithdrawals_TreasuryMarketOrders_MarketOrderId" FOREIGN KEY ("MarketOrderId") REFERENCES "TreasuryMarketOrders" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_acknowledgement_events_ack_id" ON invariants.acknowledgement_events (ack_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_acknowledgement_events_ack_type" ON invariants.acknowledgement_events (ack_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_acknowledgement_events_acknowledged_at" ON invariants.acknowledgement_events (acknowledged_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_acknowledgement_events_is_posted" ON invariants.acknowledgement_events (is_posted);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_acknowledgement_events_kore_id" ON invariants.acknowledgement_events (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_acknowledgement_events_uetr" ON invariants.acknowledgement_events (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_axiomatic_state_machines_current_state" ON invariants.axiomatic_state_machines (current_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_axiomatic_state_machines_is_converged" ON invariants.axiomatic_state_machines (is_converged);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_axiomatic_state_machines_machine_code" ON invariants.axiomatic_state_machines (machine_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_convergence_obligations_ack_event_id" ON invariants.convergence_obligations (ack_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_convergence_obligations_obligation_id" ON invariants.convergence_obligations (obligation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_convergence_obligations_sla_deadline" ON invariants.convergence_obligations (sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_convergence_obligations_status" ON invariants.convergence_obligations (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_bank_swift" ON treasury.forensic_regulator_pack (bank_swift);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_generated_at" ON treasury.forensic_regulator_pack (generated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_kore_id" ON treasury.forensic_regulator_pack (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_ledger_truth_event_id" ON treasury.forensic_regulator_pack (ledger_truth_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_pack_status" ON treasury.forensic_regulator_pack (pack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_pack_type" ON treasury.forensic_regulator_pack (pack_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_sentinel_action_id" ON treasury.forensic_regulator_pack (sentinel_action_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_shadow_ledger_mapping_id" ON treasury.forensic_regulator_pack (shadow_ledger_mapping_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_forensic_regulator_pack_target_regulator" ON treasury.forensic_regulator_pack (target_regulator);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_foundational_invariants_category" ON invariants.foundational_invariants (category);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_foundational_invariants_enforcement_level" ON invariants.foundational_invariants (enforcement_level);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_foundational_invariants_invariant_code" ON invariants.foundational_invariants (invariant_code);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_foundational_invariants_is_active" ON invariants.foundational_invariants (is_active);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_invariant_violations_invariant_id" ON invariants.invariant_violations (invariant_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_invariant_violations_is_resolved" ON invariants.invariant_violations (is_resolved);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_invariant_violations_severity" ON invariants.invariant_violations (severity);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_invariant_violations_violated_at" ON invariants.invariant_violations (violated_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_bank_swift_ack_status" ON treasury.ledger_truth_event (bank_swift, ack_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_kore_id" ON treasury.ledger_truth_event (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_liability_clock_start" ON treasury.ledger_truth_event (liability_clock_start);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_message_type_received_at" ON treasury.ledger_truth_event (message_type, received_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_posting_status" ON treasury.ledger_truth_event (posting_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_settlement_reference" ON treasury.ledger_truth_event (settlement_reference);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_ledger_truth_event_uetr" ON treasury.ledger_truth_event (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_action_status" ON treasury.sentinel_enforcement_action (action_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_action_type" ON treasury.sentinel_enforcement_action (action_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_bank_swift" ON treasury.sentinel_enforcement_action (bank_swift);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_enforcement_mode" ON treasury.sentinel_enforcement_action (enforcement_mode);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_escalation_tier" ON treasury.sentinel_enforcement_action (escalation_tier);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_kore_id" ON treasury.sentinel_enforcement_action (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_ledger_truth_event_id" ON treasury.sentinel_enforcement_action (ledger_truth_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_shadow_ledger_mapping_id" ON treasury.sentinel_enforcement_action (shadow_ledger_mapping_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_sentinel_enforcement_action_triggered_at" ON treasury.sentinel_enforcement_action (triggered_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_BlockchainAnchoredAt" ON settlement_authority.settlement_authority_audit_hashes ("BlockchainAnchoredAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_BlockchainNetwork" ON settlement_authority.settlement_authority_audit_hashes ("BlockchainNetwork");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_BlockchainTxHash" ON settlement_authority.settlement_authority_audit_hashes ("BlockchainTxHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_ChainHash" ON settlement_authority.settlement_authority_audit_hashes ("ChainHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_ContentHash" ON settlement_authority.settlement_authority_audit_hashes ("ContentHash");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_CreatedAt" ON settlement_authority.settlement_authority_audit_hashes ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_EntityId" ON settlement_authority.settlement_authority_audit_hashes ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_EntityType" ON settlement_authority.settlement_authority_audit_hashes ("EntityType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_EntityType_EntityId" ON settlement_authority.settlement_authority_audit_hashes ("EntityType", "EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_audit_hashes_HashId" ON settlement_authority.settlement_authority_audit_hashes ("HashId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_IsBlockchainAnchored" ON settlement_authority.settlement_authority_audit_hashes ("IsBlockchainAnchored");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_IsBlockchainAnchored_Bloc~" ON settlement_authority.settlement_authority_audit_hashes ("IsBlockchainAnchored", "BlockchainNetwork");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_KoreId" ON settlement_authority.settlement_authority_audit_hashes ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_audit_hashes_KoreId_EntityType" ON settlement_authority.settlement_authority_audit_hashes ("KoreId", "EntityType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_bank_acks_AckId" ON settlement_authority.settlement_authority_bank_acks ("AckId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_AckReceivedAt" ON settlement_authority.settlement_authority_bank_acks ("AckReceivedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_AckStatus" ON settlement_authority.settlement_authority_bank_acks ("AckStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_AckType" ON settlement_authority.settlement_authority_bank_acks ("AckType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_BankName" ON settlement_authority.settlement_authority_bank_acks ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_BankName_AckStatus" ON settlement_authority.settlement_authority_bank_acks ("BankName", "AckStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_CreatedAt" ON settlement_authority.settlement_authority_bank_acks ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_EventId" ON settlement_authority.settlement_authority_bank_acks ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_EventId_AckType" ON settlement_authority.settlement_authority_bank_acks ("EventId", "AckType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_IsPositiveAck" ON settlement_authority.settlement_authority_bank_acks ("IsPositiveAck");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_IsPositiveAck_IsSettlementFi~" ON settlement_authority.settlement_authority_bank_acks ("IsPositiveAck", "IsSettlementFinal");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_IsSettlementFinal" ON settlement_authority.settlement_authority_bank_acks ("IsSettlementFinal");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_KoreId" ON settlement_authority.settlement_authority_bank_acks ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_MessageType" ON settlement_authority.settlement_authority_bank_acks ("MessageType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_Rail" ON settlement_authority.settlement_authority_bank_acks ("Rail");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_TriggersDeterministicPosting" ON settlement_authority.settlement_authority_bank_acks ("TriggersDeterministicPosting");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_bank_acks_UETR" ON settlement_authority.settlement_authority_bank_acks ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_BankAckReceived" ON settlement_authority.settlement_authority_events ("BankAckReceived");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_BankAckReceived_InternallyPosted" ON settlement_authority.settlement_authority_events ("BankAckReceived", "InternallyPosted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_CreatedAt" ON settlement_authority.settlement_authority_events ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_events_EventId" ON settlement_authority.settlement_authority_events ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_EventType" ON settlement_authority.settlement_authority_events ("EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_IMAD" ON settlement_authority.settlement_authority_events ("IMAD");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_InternallyPosted" ON settlement_authority.settlement_authority_events ("InternallyPosted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_KoreId" ON settlement_authority.settlement_authority_events ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_KoreId_EventType" ON settlement_authority.settlement_authority_events ("KoreId", "EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_MessageType" ON settlement_authority.settlement_authority_events ("MessageType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_OMAD" ON settlement_authority.settlement_authority_events ("OMAD");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_PostingStatus" ON settlement_authority.settlement_authority_events ("PostingStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_Rail" ON settlement_authority.settlement_authority_events ("Rail");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_Rail_MessageType" ON settlement_authority.settlement_authority_events ("Rail", "MessageType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_SlaStatus" ON settlement_authority.settlement_authority_events ("SlaStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_SourceBank" ON settlement_authority.settlement_authority_events ("SourceBank");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_SourceBank_Status" ON settlement_authority.settlement_authority_events ("SourceBank", "Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_Status" ON settlement_authority.settlement_authority_events ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_TargetBank" ON settlement_authority.settlement_authority_events ("TargetBank");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_TRN" ON settlement_authority.settlement_authority_events ("TRN");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_events_UETR" ON settlement_authority.settlement_authority_events ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_BankName" ON settlement_authority.settlement_authority_evidence_packs ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_BankName_PackType" ON settlement_authority.settlement_authority_evidence_packs ("BankName", "PackType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_CreatedAt" ON settlement_authority.settlement_authority_evidence_packs ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_EventId" ON settlement_authority.settlement_authority_evidence_packs ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_GeneratedAt" ON settlement_authority.settlement_authority_evidence_packs ("GeneratedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_IsSubmitted" ON settlement_authority.settlement_authority_evidence_packs ("IsSubmitted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_Jurisdiction" ON settlement_authority.settlement_authority_evidence_packs ("Jurisdiction");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_Jurisdiction_IsSubmitted" ON settlement_authority.settlement_authority_evidence_packs ("Jurisdiction", "IsSubmitted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_KoreId" ON settlement_authority.settlement_authority_evidence_packs ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_evidence_packs_PackId" ON settlement_authority.settlement_authority_evidence_packs ("PackId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_PackStatus" ON settlement_authority.settlement_authority_evidence_packs ("PackStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_PackType" ON settlement_authority.settlement_authority_evidence_packs ("PackType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_SubmittedAt" ON settlement_authority.settlement_authority_evidence_packs ("SubmittedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_TargetRegulator" ON settlement_authority.settlement_authority_evidence_packs ("TargetRegulator");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_TargetRegulator_PackSta~" ON settlement_authority.settlement_authority_evidence_packs ("TargetRegulator", "PackStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_evidence_packs_UETR" ON settlement_authority.settlement_authority_evidence_packs ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_BankCode" ON settlement_authority.settlement_authority_force_release_notices ("BankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_BankCode_NoticeS~" ON settlement_authority.settlement_authority_force_release_notices ("BankCode", "NoticeStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_BankName" ON settlement_authority.settlement_authority_force_release_notices ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_CreatedAt" ON settlement_authority.settlement_authority_force_release_notices ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_Deadline" ON settlement_authority.settlement_authority_force_release_notices ("Deadline");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_Deadline_NoticeS~" ON settlement_authority.settlement_authority_force_release_notices ("Deadline", "NoticeStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_EscalationId" ON settlement_authority.settlement_authority_force_release_notices ("EscalationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_EventId" ON settlement_authority.settlement_authority_force_release_notices ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_GeneratedAt" ON settlement_authority.settlement_authority_force_release_notices ("GeneratedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_KoreId" ON settlement_authority.settlement_authority_force_release_notices ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_force_release_notices_NoticeId" ON settlement_authority.settlement_authority_force_release_notices ("NoticeId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_NoticeStatus" ON settlement_authority.settlement_authority_force_release_notices ("NoticeStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_NoticeType" ON settlement_authority.settlement_authority_force_release_notices ("NoticeType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_NoticeType_Notic~" ON settlement_authority.settlement_authority_force_release_notices ("NoticeType", "NoticeStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_SentAt" ON settlement_authority.settlement_authority_force_release_notices ("SentAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_force_release_notices_UETR" ON settlement_authority.settlement_authority_force_release_notices ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_BankName" ON settlement_authority.settlement_authority_ledger_exposures ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_BankName_TrapState" ON settlement_authority.settlement_authority_ledger_exposures ("BankName", "TrapState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_CreatedAt" ON settlement_authority.settlement_authority_ledger_exposures ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_EventId" ON settlement_authority.settlement_authority_ledger_exposures ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_ledger_exposures_ExposureId" ON settlement_authority.settlement_authority_ledger_exposures ("ExposureId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_HoldClassification" ON settlement_authority.settlement_authority_ledger_exposures ("HoldClassification");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_InferredLedgerName" ON settlement_authority.settlement_authority_ledger_exposures ("InferredLedgerName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_IsExposureActive" ON settlement_authority.settlement_authority_ledger_exposures ("IsExposureActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_IsExposureActive_Trap~" ON settlement_authority.settlement_authority_ledger_exposures ("IsExposureActive", "TrapState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_KoreId" ON settlement_authority.settlement_authority_ledger_exposures ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_KoreId_IsExposureActi~" ON settlement_authority.settlement_authority_ledger_exposures ("KoreId", "IsExposureActive");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_SlaBreachTimestamp" ON settlement_authority.settlement_authority_ledger_exposures ("SlaBreachTimestamp");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_TrapState" ON settlement_authority.settlement_authority_ledger_exposures ("TrapState");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_ledger_exposures_UETR" ON settlement_authority.settlement_authority_ledger_exposures ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_AssertedAt" ON settlement_authority.settlement_authority_posting_assertions ("AssertedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_posting_assertions_AssertionId" ON settlement_authority.settlement_authority_posting_assertions ("AssertionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_AssertionStatus" ON settlement_authority.settlement_authority_posting_assertions ("AssertionStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_AssertionType" ON settlement_authority.settlement_authority_posting_assertions ("AssertionType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_BankAckId" ON settlement_authority.settlement_authority_posting_assertions ("BankAckId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_BeneficiaryLedger" ON settlement_authority.settlement_authority_posting_assertions ("BeneficiaryLedger");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_CreatedAt" ON settlement_authority.settlement_authority_posting_assertions ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_EventId" ON settlement_authority.settlement_authority_posting_assertions ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_IsWithdrawalReady" ON settlement_authority.settlement_authority_posting_assertions ("IsWithdrawalReady");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_IsWithdrawalReady_A~" ON settlement_authority.settlement_authority_posting_assertions ("IsWithdrawalReady", "AssertionStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_KoreId" ON settlement_authority.settlement_authority_posting_assertions ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_KoreId_AssertionSta~" ON settlement_authority.settlement_authority_posting_assertions ("KoreId", "AssertionStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_SlaBreached" ON settlement_authority.settlement_authority_posting_assertions ("SlaBreached");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_SlaBreached_Asserti~" ON settlement_authority.settlement_authority_posting_assertions ("SlaBreached", "AssertionStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_TreasuryLedger" ON settlement_authority.settlement_authority_posting_assertions ("TreasuryLedger");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_posting_assertions_UETR" ON settlement_authority.settlement_authority_posting_assertions ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_BankName" ON settlement_authority.settlement_authority_regulator_cases ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_BankName_CaseStatus" ON settlement_authority.settlement_authority_regulator_cases ("BankName", "CaseStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_regulator_cases_CaseId" ON settlement_authority.settlement_authority_regulator_cases ("CaseId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_CaseStatus" ON settlement_authority.settlement_authority_regulator_cases ("CaseStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_CreatedAt" ON settlement_authority.settlement_authority_regulator_cases ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_EventId" ON settlement_authority.settlement_authority_regulator_cases ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_EvidencePackId" ON settlement_authority.settlement_authority_regulator_cases ("EvidencePackId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_Jurisdiction" ON settlement_authority.settlement_authority_regulator_cases ("Jurisdiction");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_Jurisdiction_Submissio~" ON settlement_authority.settlement_authority_regulator_cases ("Jurisdiction", "SubmissionMode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_KoreId" ON settlement_authority.settlement_authority_regulator_cases ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_Regulator" ON settlement_authority.settlement_authority_regulator_cases ("Regulator");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_Regulator_CaseStatus" ON settlement_authority.settlement_authority_regulator_cases ("Regulator", "CaseStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_RegulatorCaseNumber" ON settlement_authority.settlement_authority_regulator_cases ("RegulatorCaseNumber");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_ResolutionStatus" ON settlement_authority.settlement_authority_regulator_cases ("ResolutionStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_SubmissionMode" ON settlement_authority.settlement_authority_regulator_cases ("SubmissionMode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_SubmittedAt" ON settlement_authority.settlement_authority_regulator_cases ("SubmittedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_regulator_cases_UETR" ON settlement_authority.settlement_authority_regulator_cases ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_BankName" ON settlement_authority.settlement_authority_sentinel_escalations ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_BankName_Escalati~" ON settlement_authority.settlement_authority_sentinel_escalations ("BankName", "EscalationStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_CreatedAt" ON settlement_authority.settlement_authority_sentinel_escalations ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_CurrentTier" ON settlement_authority.settlement_authority_sentinel_escalations ("CurrentTier");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_CurrentTier_Escal~" ON settlement_authority.settlement_authority_sentinel_escalations ("CurrentTier", "EscalationStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_sentinel_escalations_EscalationId" ON settlement_authority.settlement_authority_sentinel_escalations ("EscalationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_EscalationStarted~" ON settlement_authority.settlement_authority_sentinel_escalations ("EscalationStartedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_EscalationStatus" ON settlement_authority.settlement_authority_sentinel_escalations ("EscalationStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_EventId" ON settlement_authority.settlement_authority_sentinel_escalations ("EventId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_HumanGateAcknowle~" ON settlement_authority.settlement_authority_sentinel_escalations ("HumanGateAcknowledged");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_HumanGateRequired" ON settlement_authority.settlement_authority_sentinel_escalations ("HumanGateRequired");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_HumanGateRequired~" ON settlement_authority.settlement_authority_sentinel_escalations ("HumanGateRequired", "HumanGateAcknowledged");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_KoreId" ON settlement_authority.settlement_authority_sentinel_escalations ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_TierName" ON settlement_authority.settlement_authority_sentinel_escalations ("TierName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_TierSlaBreached" ON settlement_authority.settlement_authority_sentinel_escalations ("TierSlaBreached");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_TriggerType" ON settlement_authority.settlement_authority_sentinel_escalations ("TriggerType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_sentinel_escalations_UETR" ON settlement_authority.settlement_authority_sentinel_escalations ("UETR");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_AssertionId" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("AssertionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_BankCode" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("BankCode");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_BankCode_StepSta~" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("BankCode", "StepStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_BankName" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("BankName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_CreatedAt" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_EvidencePackId" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("EvidencePackId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_ExecutedAt" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("ExecutedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_IsAdapted" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("IsAdapted");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_IsBlocked" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("IsBlocked");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_PlanId" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("PlanId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_PlanId_StepOrder" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("PlanId", "StepOrder");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_PlanId_StepStatus" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("PlanId", "StepStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_ScheduledAt" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("ScheduledAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_withdrawal_plan_steps_StepId" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("StepId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_StepOrder" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("StepOrder");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plan_steps_StepStatus" ON settlement_authority.settlement_authority_withdrawal_plan_steps ("StepStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_CreatedAt" ON settlement_authority.settlement_authority_withdrawal_plans ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_ExecutionCompletedAt" ON settlement_authority.settlement_authority_withdrawal_plans ("ExecutionCompletedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_ExecutionStartedAt" ON settlement_authority.settlement_authority_withdrawal_plans ("ExecutionStartedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_KoreId" ON settlement_authority.settlement_authority_withdrawal_plans ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE UNIQUE INDEX "IX_settlement_authority_withdrawal_plans_PlanId" ON settlement_authority.settlement_authority_withdrawal_plans ("PlanId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_PlanName" ON settlement_authority.settlement_authority_withdrawal_plans ("PlanName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_PlannedAt" ON settlement_authority.settlement_authority_withdrawal_plans ("PlannedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_PlanStatus" ON settlement_authority.settlement_authority_withdrawal_plans ("PlanStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_PlanStatus_PlannedAt" ON settlement_authority.settlement_authority_withdrawal_plans ("PlanStatus", "PlannedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_Strategy" ON settlement_authority.settlement_authority_withdrawal_plans ("Strategy");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_settlement_authority_withdrawal_plans_Strategy_PlanStatus" ON settlement_authority.settlement_authority_withdrawal_plans ("Strategy", "PlanStatus");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_shadow_ledger_mapping_bank_swift_shadow_ledger_type" ON treasury.shadow_ledger_mapping (bank_swift, shadow_ledger_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_shadow_ledger_mapping_detected_at" ON treasury.shadow_ledger_mapping (detected_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_shadow_ledger_mapping_impairment_type" ON treasury.shadow_ledger_mapping (impairment_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_shadow_ledger_mapping_ledger_truth_event_id" ON treasury.shadow_ledger_mapping (ledger_truth_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_shadow_ledger_mapping_resolution_status" ON treasury.shadow_ledger_mapping (resolution_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_case_status" ON teams.teams_approval (case_id, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_expires" ON teams.teams_approval (expires_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_status_created" ON teams.teams_approval (status, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_decision_actor" ON teams.teams_approval_decision (actor_aad_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_decision_approval" ON teams.teams_approval_decision (approval_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_approval_decision_group_decision" ON teams.teams_approval_decision (actor_group, decision);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_audit_log_action_timestamp" ON teams.teams_audit_log (action, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_audit_log_actor_timestamp" ON teams.teams_audit_log (actor_aad_id, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_audit_log_case_timestamp" ON teams.teams_audit_log (case_id, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_audit_log_correlation" ON teams.teams_audit_log (correlation_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_audit_log_success_timestamp" ON teams.teams_audit_log (success, timestamp);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_bank_state" ON teams.teams_case (bank, state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_channel_message" ON teams.teams_case (teams_channel_id, teams_message_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_kore_id" ON teams.teams_case (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_state_created" ON teams.teams_case (state, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_trn" ON teams.teams_case (trn);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_case_uetr" ON teams.teams_case (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_escalation_pack_bank_created" ON teams.teams_escalation_pack (bank, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_escalation_pack_case_created" ON teams.teams_escalation_pack (case_id, created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_teams_escalation_pack_hash" ON teams.teams_escalation_pack (hash_sha256);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_asserted_at" ON treasury.treasury_override_posting (asserted_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_assertion_status" ON treasury.treasury_override_posting (assertion_status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_bank_swift" ON treasury.treasury_override_posting (bank_swift);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_kore_id" ON treasury.treasury_override_posting (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_ledger_truth_event_id" ON treasury.treasury_override_posting (ledger_truth_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_treasury_override_posting_vault_id" ON treasury.treasury_override_posting (vault_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_TreasuryApprovalRecords_TreasuryPaymentIntentId" ON "TreasuryApprovalRecords" ("TreasuryPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_TreasuryCryptoWithdrawals_MarketOrderId" ON "TreasuryCryptoWithdrawals" ("MarketOrderId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_TreasuryFedwireDetails_TreasuryPaymentIntentId" ON "TreasuryFedwireDetails" ("TreasuryPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_TreasuryLiquidityCredits_TreasuryPaymentIntentId" ON "TreasuryLiquidityCredits" ("TreasuryPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    CREATE INDEX "IX_TreasuryMarketOrders_LiquidityCreditId" ON "TreasuryMarketOrders" ("LiquidityCreditId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260118230645_TreasuryCryptoPurchase') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260118230645_TreasuryCryptoPurchase', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP CONSTRAINT "FK_TreasuryCryptoWithdrawals_TreasuryMarketOrders_MarketOrderId";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP CONSTRAINT "PK_TreasuryCryptoWithdrawals";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    DROP INDEX "IX_TreasuryCryptoWithdrawals_MarketOrderId";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "ActualGasUsd";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "BlockHash";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "BlockNumber";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "CurrentConfirmations";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "EstimatedGasUsd";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "GasPriceGwei";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" DROP COLUMN "RequiredConfirmations";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'railsync') THEN
            CREATE SCHEMA railsync;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'treasury_crypto') THEN
            CREATE SCHEMA treasury_crypto;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE "TreasuryCryptoWithdrawals" RENAME TO treasury_crypto_withdrawals;
    ALTER TABLE treasury_crypto_withdrawals SET SCHEMA treasury_crypto;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals RENAME COLUMN "MarketOrderId" TO "TreasuryCryptoMarketOrderId";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals RENAME COLUMN "GasLimit" TO "Confirmations";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals RENAME COLUMN "ConfirmedAt" TO "UpdatedAt";
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "WithdrawalId" TYPE character varying(50);
    UPDATE treasury_crypto.treasury_crypto_withdrawals SET "WithdrawalId" = '' WHERE "WithdrawalId" IS NULL;
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "WithdrawalId" SET NOT NULL;
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "WithdrawalId" SET DEFAULT '';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "TxId" TYPE character varying(100);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "Status" TYPE character varying(50);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "ErrorMessage" TYPE character varying(500);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ALTER COLUMN "DestinationAddress" TYPE character varying(100);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ADD "ConfirmedOnChainAt" timestamp with time zone;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ADD "ExternalWithdrawalId" character varying(100) NOT NULL DEFAULT '';
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ADD "Fee" numeric(38,8);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ADD CONSTRAINT "PK_treasury_crypto_withdrawals" PRIMARY KEY ("Id");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.canonical_payment (
        id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        direction character varying(20) NOT NULL,
        corridor character varying(20) NOT NULL,
        expected_gross_amount numeric(20,4) NOT NULL,
        expected_net_amount numeric(20,4) NOT NULL,
        currency character varying(3) NOT NULL,
        payer_identifier character varying(255),
        payer_name character varying(255),
        payer_bic character varying(11),
        payee_identifier character varying(255),
        payee_name character varying(255),
        payee_bic character varying(11),
        sending_account character varying(100),
        receiving_account character varying(100),
        source_vault_id character varying(100),
        target_vault_id character varying(100),
        created_at timestamp with time zone NOT NULL,
        value_date_expected timestamp with time zone,
        value_date_actual timestamp with time zone,
        classification character varying(50) NOT NULL,
        booking_instruction_id character varying(100),
        risk_flags_json text,
        finality_state character varying(50) NOT NULL,
        economic_finality boolean NOT NULL,
        economic_finality_at timestamp with time zone,
        uetr uuid,
        trn character varying(50),
        rail character varying(30) NOT NULL,
        rail_reference character varying(100),
        rail_sync_state character varying(50) NOT NULL,
        rail_sync_state_entered_at timestamp with time zone NOT NULL,
        previous_rail_sync_state character varying(50),
        nostro_account_ref character varying(100),
        gl_account_ref character varying(100),
        subledger_account_ref character varying(100),
        fee_model character varying(10),
        total_fees numeric(18,4),
        remittance_info character varying(500),
        correlation_id uuid,
        metadata_json jsonb,
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_canonical_payment" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.external_event (
        id uuid NOT NULL,
        external_event_id character varying(128) NOT NULL,
        source character varying(50) NOT NULL,
        event_type character varying(100) NOT NULL,
        received_at timestamp with time zone NOT NULL,
        event_time_raw timestamp with time zone,
        raw_payload jsonb NOT NULL,
        normalized_payload jsonb,
        idempotency_key character varying(255) NOT NULL,
        payload_hash character varying(128) NOT NULL,
        uetr uuid,
        transaction_reference character varying(100),
        amount numeric(20,4),
        currency character varying(3),
        value_date timestamp with time zone,
        sender_bic character varying(11),
        receiver_bic character varying(11),
        account_number character varying(50),
        statement_id character varying(100),
        statement_line_index integer,
        processed boolean NOT NULL,
        processed_at timestamp with time zone,
        processing_result character varying(50),
        processing_error character varying(2000),
        occurrence_count integer NOT NULL,
        last_seen_at timestamp with time zone,
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        row_version bytea,
        CONSTRAINT "PK_external_event" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.idempotency_key (
        id uuid NOT NULL,
        idempotency_key character varying(255) NOT NULL,
        source character varying(50) NOT NULL,
        event_type character varying(100) NOT NULL,
        first_event_id uuid NOT NULL,
        first_seen_at timestamp with time zone NOT NULL,
        last_seen_at timestamp with time zone NOT NULL,
        occurrence_count integer NOT NULL,
        all_event_ids_json text,
        first_payload_hash character varying(128) NOT NULL,
        processed boolean NOT NULL,
        processed_at timestamp with time zone,
        processing_result character varying(50),
        payment_id uuid,
        key_components_json jsonb,
        correlation_id uuid,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_idempotency_key" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE regulatory_restrictions (
        restriction_id uuid NOT NULL,
        entity_id character varying(100),
        restriction_type character varying(100) NOT NULL,
        reason character varying(1000),
        created_at timestamp with time zone NOT NULL,
        regulatory_reference character varying(200),
        sanctions_program character varying(200),
        fedwire_ref character varying(100),
        sla_deadline timestamp with time zone,
        source character varying(50) NOT NULL,
        is_active boolean NOT NULL,
        updated_at timestamp with time zone,
        deactivated_at timestamp with time zone,
        deactivated_by character varying(100),
        CONSTRAINT "PK_regulatory_restrictions" PRIMARY KEY (restriction_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_audit_trail (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "CorrelationId" character varying(50) NOT NULL,
        "EventType" character varying(100) NOT NULL,
        "EntityType" character varying(50) NOT NULL,
        "EntityId" uuid,
        "PayloadJson" text NOT NULL,
        "PayloadHash" character varying(128) NOT NULL,
        "PreviousHash" character varying(128),
        "SignedHash" character varying(128) NOT NULL,
        "SignedBy" character varying(100) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "IpAddress" character varying(50),
        "UserAgent" character varying(200),
        CONSTRAINT "PK_treasury_crypto_audit_trail" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_payment_intents (
        "Id" uuid NOT NULL,
        "CorrelationId" character varying(50) NOT NULL,
        "IdempotencyKey" character varying(128) NOT NULL,
        "KoreId" character varying(100) NOT NULL,
        "AmountUsd" numeric(38,2) NOT NULL,
        "SourceCurrency" character varying(10) NOT NULL,
        "SourceBank" character varying(200) NOT NULL,
        "Rail" character varying(20) NOT NULL,
        "TargetAsset" character varying(20) NOT NULL,
        "OrderType" character varying(20) NOT NULL,
        "WithdrawalNetwork" character varying(20) NOT NULL,
        "DestinationWallet" character varying(100) NOT NULL,
        "RequestedBy" character varying(100) NOT NULL,
        "Memo" character varying(500),
        "DeadlineUtc" timestamp with time zone,
        "Status" character varying(50) NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "ErrorMessage" character varying(1000),
        "ErrorCode" character varying(50),
        "Metadata" text,
        CONSTRAINT "PK_treasury_crypto_payment_intents" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE "TreasuryCryptoPurchaseWithdrawals" (
        "Id" uuid NOT NULL,
        "MarketOrderId" uuid NOT NULL,
        "Asset" character varying(20) NOT NULL,
        "Network" character varying(20) NOT NULL,
        "Amount" numeric(38,8) NOT NULL,
        "DestinationAddress" character varying(42) NOT NULL,
        "TxId" character varying(66),
        "Status" integer NOT NULL,
        "EstimatedGasUsd" numeric(38,8),
        "ActualGasUsd" numeric(38,8),
        "GasPriceGwei" numeric(38,8),
        "GasLimit" integer,
        "RequiredConfirmations" integer NOT NULL,
        "CurrentConfirmations" integer NOT NULL,
        "BlockNumber" bigint,
        "BlockHash" character varying(66),
        "WithdrawalId" character varying(100),
        "CreatedAt" timestamp with time zone NOT NULL,
        "TxIdAssignedAt" timestamp with time zone,
        "ConfirmedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "ErrorMessage" character varying(1000),
        "RawWithdrawalResponse" text,
        CONSTRAINT "PK_TreasuryCryptoPurchaseWithdrawals" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_TreasuryCryptoPurchaseWithdrawals_TreasuryMarketOrders_Mark~" FOREIGN KEY ("MarketOrderId") REFERENCES "TreasuryMarketOrders" ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.evidence_bundle (
        id uuid NOT NULL,
        bundle_id character varying(50) NOT NULL,
        payment_id uuid NOT NULL,
        kore_id character varying(100) NOT NULL,
        bundle_type character varying(50) NOT NULL,
        status character varying(30) NOT NULL,
        external_events_json jsonb,
        settlement_confirmations_json jsonb,
        statement_lines_json jsonb,
        gl_postings_json jsonb,
        subledger_postings_json jsonb,
        matching_decisions_json jsonb,
        break_history_json jsonb,
        state_transitions_json jsonb,
        reversals_json jsonb,
        compliance_checks_json jsonb,
        risk_assessments_json jsonb,
        timeline_json jsonb,
        summary_json jsonb,
        artifact_count integer NOT NULL,
        bundle_hash character varying(128),
        blockchain_anchor_tx character varying(128),
        blockchain_anchor_at timestamp with time zone,
        exported_for_audit boolean NOT NULL,
        exported_for_audit_at timestamp with time zone,
        audit_export_ref character varying(100),
        exported_for_regulator boolean NOT NULL,
        exported_for_regulator_at timestamp with time zone,
        regulator_export_ref character varying(100),
        exported_for_discovery boolean NOT NULL,
        exported_for_discovery_at timestamp with time zone,
        discovery_export_ref character varying(100),
        blob_path character varying(500),
        blob_size_bytes bigint,
        export_format character varying(20),
        legal_hold boolean NOT NULL,
        legal_hold_at timestamp with time zone,
        legal_hold_reason character varying(500),
        retention_days integer NOT NULL,
        expires_at timestamp with time zone,
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_evidence_bundle" PRIMARY KEY (id),
        CONSTRAINT "FK_evidence_bundle_canonical_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES railsync.canonical_payment (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.reconciliation_break (
        id uuid NOT NULL,
        break_id character varying(50) NOT NULL,
        break_type character varying(50) NOT NULL,
        payment_id uuid,
        kore_id character varying(100),
        severity character varying(10) NOT NULL,
        status character varying(30) NOT NULL,
        previous_status character varying(30),
        owner_queue character varying(50) NOT NULL,
        assigned_to character varying(100),
        opened_at timestamp with time zone NOT NULL,
        sla_deadline timestamp with time zone NOT NULL,
        sla_breached boolean NOT NULL,
        sla_breached_at timestamp with time zone,
        age_bucket character varying(20) NOT NULL,
        title character varying(500) NOT NULL,
        description character varying(4000),
        evidence_bundle_json jsonb,
        expected_amount numeric(20,4),
        actual_amount numeric(20,4),
        amount_variance numeric(20,4),
        currency character varying(3),
        nostro_account_ref character varying(100),
        gl_account_ref character varying(100),
        subledger_account_ref character varying(100),
        external_event_ids_json text,
        resolution_notes character varying(4000),
        resolution_type character varying(50),
        resolution_reference character varying(100),
        resolved_at timestamp with time zone,
        resolved_by character varying(100),
        escalation_count integer NOT NULL,
        last_escalated_at timestamp with time zone,
        escalation_history_json text,
        audit_trail_json jsonb,
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        created_by character varying(100),
        updated_at timestamp with time zone,
        updated_by character varying(100),
        row_version bytea,
        CONSTRAINT "PK_reconciliation_break" PRIMARY KEY (id),
        CONSTRAINT "FK_reconciliation_break_canonical_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES railsync.canonical_payment (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.artifact_link (
        id uuid NOT NULL,
        payment_id uuid NOT NULL,
        external_event_id uuid NOT NULL,
        match_strength character varying(20) NOT NULL,
        match_reason character varying(2000) NOT NULL,
        confidence_score numeric(5,4) NOT NULL,
        matching_tier integer NOT NULL,
        matched_fields_json text,
        matched_values_json jsonb,
        is_manual boolean NOT NULL,
        manual_linked_by character varying(100),
        manual_link_reason character varying(1000),
        verified boolean NOT NULL,
        verified_at timestamp with time zone,
        verified_by character varying(100),
        disputed boolean NOT NULL,
        dispute_reason character varying(1000),
        amount_variance numeric(20,4),
        variance_explanation character varying(500),
        variance_within_tolerance boolean,
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_artifact_link" PRIMARY KEY (id),
        CONSTRAINT "FK_artifact_link_canonical_payment_payment_id" FOREIGN KEY (payment_id) REFERENCES railsync.canonical_payment (id) ON DELETE CASCADE,
        CONSTRAINT "FK_artifact_link_external_event_external_event_id" FOREIGN KEY (external_event_id) REFERENCES railsync.external_event (id) ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_approval_records (
        "Id" uuid NOT NULL,
        "TreasuryCryptoPaymentIntentId" uuid NOT NULL,
        "ApproverKoreId" character varying(100) NOT NULL,
        "ApproverName" character varying(200) NOT NULL,
        "ApprovalType" character varying(50) NOT NULL,
        "Signature" character varying(512) NOT NULL,
        "LickVariant" character varying(50) NOT NULL,
        "SignatureTimestamp" bigint NOT NULL,
        "ApprovedAt" timestamp with time zone NOT NULL,
        "Comments" character varying(500),
        "Metadata" text,
        CONSTRAINT "PK_treasury_crypto_approval_records" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_crypto_approval_records_treasury_crypto_payment_in~" FOREIGN KEY ("TreasuryCryptoPaymentIntentId") REFERENCES treasury_crypto.treasury_crypto_payment_intents ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_fedwire_details (
        "Id" uuid NOT NULL,
        "TreasuryCryptoPaymentIntentId" uuid NOT NULL,
        "FedwireId" character varying(50) NOT NULL,
        "IMAD" character varying(50) NOT NULL,
        "OMAD" character varying(50),
        "Sender" character varying(200) NOT NULL,
        "SenderBic" character varying(20) NOT NULL,
        "SenderRoutingNumber" character varying(20) NOT NULL,
        "Amount" numeric(38,2) NOT NULL,
        "Currency" character varying(10) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "AckAt" timestamp with time zone,
        "SettledAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "ErrorMessage" character varying(500),
        "RawFedwireMessage" text,
        "RawAckMessage" text,
        CONSTRAINT "PK_treasury_crypto_fedwire_details" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_crypto_fedwire_details_treasury_crypto_payment_int~" FOREIGN KEY ("TreasuryCryptoPaymentIntentId") REFERENCES treasury_crypto.treasury_crypto_payment_intents ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_liquidity_credits (
        "Id" uuid NOT NULL,
        "TreasuryCryptoPaymentIntentId" uuid NOT NULL,
        "CreditId" character varying(50) NOT NULL,
        "AmountUsd" numeric(38,2) NOT NULL,
        "LiquidityPoolId" character varying(100) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "CreditedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "ErrorMessage" character varying(500),
        "Metadata" text,
        CONSTRAINT "PK_treasury_crypto_liquidity_credits" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_crypto_liquidity_credits_treasury_crypto_payment_i~" FOREIGN KEY ("TreasuryCryptoPaymentIntentId") REFERENCES treasury_crypto.treasury_crypto_payment_intents ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_state_transitions (
        "Id" uuid NOT NULL,
        "TreasuryCryptoPaymentIntentId" uuid NOT NULL,
        "FromState" character varying(50) NOT NULL,
        "ToState" character varying(50) NOT NULL,
        "Trigger" character varying(100) NOT NULL,
        "TransitionedAt" timestamp with time zone NOT NULL,
        "TransitionedBy" character varying(100),
        "Reason" character varying(500),
        "Metadata" text,
        CONSTRAINT "PK_treasury_crypto_state_transitions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_crypto_state_transitions_treasury_crypto_payment_i~" FOREIGN KEY ("TreasuryCryptoPaymentIntentId") REFERENCES treasury_crypto.treasury_crypto_payment_intents ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE railsync.reversal (
        id uuid NOT NULL,
        reversal_id character varying(50) NOT NULL,
        original_payment_id uuid NOT NULL,
        original_kore_id character varying(100) NOT NULL,
        reversal_type character varying(50) NOT NULL,
        status character varying(30) NOT NULL,
        original_amount numeric(20,4) NOT NULL,
        recovered_amount numeric(20,4),
        currency character varying(3) NOT NULL,
        reason character varying(500) NOT NULL,
        reason_code character varying(20),
        recovery_confirmed boolean NOT NULL,
        recovery_confirmed_at timestamp with time zone,
        recovery_evidence_json jsonb,
        trigger_event_id uuid,
        recovery_event_id uuid,
        reversal_uetr uuid,
        reversal_reference character varying(100),
        initiating_party character varying(255),
        ledger_updated boolean NOT NULL,
        ledger_updated_at timestamp with time zone,
        break_id uuid,
        correlation_id uuid,
        metadata_json jsonb,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone,
        row_version bytea,
        CONSTRAINT "PK_reversal" PRIMARY KEY (id),
        CONSTRAINT "FK_reversal_canonical_payment_original_payment_id" FOREIGN KEY (original_payment_id) REFERENCES railsync.canonical_payment (id) ON DELETE CASCADE,
        CONSTRAINT "FK_reversal_reconciliation_break_break_id" FOREIGN KEY (break_id) REFERENCES railsync.reconciliation_break (id) ON DELETE SET NULL
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE TABLE treasury_crypto.treasury_crypto_market_orders (
        "Id" uuid NOT NULL,
        "TreasuryCryptoLiquidityCreditId" uuid NOT NULL,
        "OrderId" character varying(50) NOT NULL,
        "ExternalOrderId" character varying(100) NOT NULL,
        "Asset" character varying(20) NOT NULL,
        "Side" character varying(10) NOT NULL,
        "Type" character varying(10) NOT NULL,
        "TradingPair" character varying(20) NOT NULL,
        "QuoteAmountUsd" numeric(38,2) NOT NULL,
        "FilledAmount" numeric(38,8),
        "AvgPrice" numeric(38,8),
        "Fee" numeric(38,8),
        "FeeCurrency" character varying(20),
        "Exchange" character varying(50) NOT NULL,
        "Status" character varying(50) NOT NULL,
        "FilledAt" timestamp with time zone,
        "ConfirmedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone,
        "ErrorMessage" character varying(500),
        "RawOrderResponse" text,
        CONSTRAINT "PK_treasury_crypto_market_orders" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_treasury_crypto_market_orders_treasury_crypto_liquidity_cre~" FOREIGN KEY ("TreasuryCryptoLiquidityCreditId") REFERENCES treasury_crypto.treasury_crypto_liquidity_credits ("Id") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_withdrawals_ExternalWithdrawalId" ON treasury_crypto.treasury_crypto_withdrawals ("ExternalWithdrawalId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_withdrawals_Status" ON treasury_crypto.treasury_crypto_withdrawals ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_withdrawals_TreasuryCryptoMarketOrderId" ON treasury_crypto.treasury_crypto_withdrawals ("TreasuryCryptoMarketOrderId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_withdrawals_TxId" ON treasury_crypto.treasury_crypto_withdrawals ("TxId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_withdrawals_WithdrawalId" ON treasury_crypto.treasury_crypto_withdrawals ("WithdrawalId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_artifact_link_confidence_score" ON railsync.artifact_link (confidence_score);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_artifact_link_created_at" ON railsync.artifact_link (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_artifact_link_external_event_id" ON railsync.artifact_link (external_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_artifact_link_match_strength" ON railsync.artifact_link (match_strength);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_artifact_link_payment_id" ON railsync.artifact_link (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_artifact_link_payment_id_external_event_id" ON railsync.artifact_link (payment_id, external_event_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_classification" ON railsync.canonical_payment (classification);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_corridor" ON railsync.canonical_payment (corridor);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_created_at" ON railsync.canonical_payment (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_direction" ON railsync.canonical_payment (direction);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_economic_finality" ON railsync.canonical_payment (economic_finality);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_finality_state" ON railsync.canonical_payment (finality_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_canonical_payment_kore_id" ON railsync.canonical_payment (kore_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_rail_sync_state" ON railsync.canonical_payment (rail_sync_state);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_uetr" ON railsync.canonical_payment (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_canonical_payment_value_date_expected" ON railsync.canonical_payment (value_date_expected);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_evidence_bundle_bundle_type" ON railsync.evidence_bundle (bundle_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_evidence_bundle_created_at" ON railsync.evidence_bundle (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_evidence_bundle_exported_for_audit" ON railsync.evidence_bundle (exported_for_audit);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_evidence_bundle_exported_for_regulator" ON railsync.evidence_bundle (exported_for_regulator);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_evidence_bundle_payment_id" ON railsync.evidence_bundle (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_event_time_raw" ON railsync.external_event (event_time_raw);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_event_type" ON railsync.external_event (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_external_event_idempotency_key" ON railsync.external_event (idempotency_key);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_processed" ON railsync.external_event (processed);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_received_at" ON railsync.external_event (received_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_source" ON railsync.external_event (source);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_source_event_type" ON railsync.external_event (source, event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_external_event_source_received_at" ON railsync.external_event (source, received_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_idempotency_key_event_type" ON railsync.idempotency_key (event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_idempotency_key_first_seen_at" ON railsync.idempotency_key (first_seen_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_idempotency_key_idempotency_key" ON railsync.idempotency_key (idempotency_key);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_idempotency_key_source" ON railsync.idempotency_key (source);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_idempotency_key_source_event_type" ON railsync.idempotency_key (source, event_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_age_bucket" ON railsync.reconciliation_break (age_bucket);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_break_type" ON railsync.reconciliation_break (break_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_opened_at" ON railsync.reconciliation_break (opened_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_owner_queue" ON railsync.reconciliation_break (owner_queue);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_owner_queue_status" ON railsync.reconciliation_break (owner_queue, status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_payment_id" ON railsync.reconciliation_break (payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_severity" ON railsync.reconciliation_break (severity);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_sla_deadline" ON railsync.reconciliation_break (sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_status" ON railsync.reconciliation_break (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_status_severity" ON railsync.reconciliation_break (status, severity);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reconciliation_break_status_sla_deadline" ON railsync.reconciliation_break (status, sla_deadline);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_break_id" ON railsync.reversal (break_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_created_at" ON railsync.reversal (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_original_payment_id" ON railsync.reversal (original_payment_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_recovery_confirmed" ON railsync.reversal (recovery_confirmed);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_reversal_type" ON railsync.reversal (reversal_type);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_reversal_status" ON railsync.reversal (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_approval_records_ApproverKoreId" ON treasury_crypto.treasury_crypto_approval_records ("ApproverKoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_approval_records_TreasuryCryptoPaymentInte~1" ON treasury_crypto.treasury_crypto_approval_records ("TreasuryCryptoPaymentIntentId", "ApproverKoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_approval_records_TreasuryCryptoPaymentInten~" ON treasury_crypto.treasury_crypto_approval_records ("TreasuryCryptoPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_audit_trail_CorrelationId" ON treasury_crypto.treasury_crypto_audit_trail ("CorrelationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_audit_trail_CreatedAt" ON treasury_crypto.treasury_crypto_audit_trail ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_audit_trail_EntityType" ON treasury_crypto.treasury_crypto_audit_trail ("EntityType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_audit_trail_EventType" ON treasury_crypto.treasury_crypto_audit_trail ("EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_fedwire_details_FedwireId" ON treasury_crypto.treasury_crypto_fedwire_details ("FedwireId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_fedwire_details_IMAD" ON treasury_crypto.treasury_crypto_fedwire_details ("IMAD");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_fedwire_details_Status" ON treasury_crypto.treasury_crypto_fedwire_details ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_fedwire_details_TreasuryCryptoPaymentIntent~" ON treasury_crypto.treasury_crypto_fedwire_details ("TreasuryCryptoPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_liquidity_credits_CreditId" ON treasury_crypto.treasury_crypto_liquidity_credits ("CreditId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_liquidity_credits_Status" ON treasury_crypto.treasury_crypto_liquidity_credits ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_liquidity_credits_TreasuryCryptoPaymentInte~" ON treasury_crypto.treasury_crypto_liquidity_credits ("TreasuryCryptoPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_market_orders_ExternalOrderId" ON treasury_crypto.treasury_crypto_market_orders ("ExternalOrderId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_market_orders_OrderId" ON treasury_crypto.treasury_crypto_market_orders ("OrderId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_market_orders_Status" ON treasury_crypto.treasury_crypto_market_orders ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_market_orders_TreasuryCryptoLiquidityCredit~" ON treasury_crypto.treasury_crypto_market_orders ("TreasuryCryptoLiquidityCreditId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_payment_intents_CorrelationId" ON treasury_crypto.treasury_crypto_payment_intents ("CorrelationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_payment_intents_CreatedAt" ON treasury_crypto.treasury_crypto_payment_intents ("CreatedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE UNIQUE INDEX "IX_treasury_crypto_payment_intents_IdempotencyKey" ON treasury_crypto.treasury_crypto_payment_intents ("IdempotencyKey");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_payment_intents_KoreId" ON treasury_crypto.treasury_crypto_payment_intents ("KoreId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_payment_intents_Status" ON treasury_crypto.treasury_crypto_payment_intents ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_state_transitions_TransitionedAt" ON treasury_crypto.treasury_crypto_state_transitions ("TransitionedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_treasury_crypto_state_transitions_TreasuryCryptoPaymentInte~" ON treasury_crypto.treasury_crypto_state_transitions ("TreasuryCryptoPaymentIntentId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    CREATE INDEX "IX_TreasuryCryptoPurchaseWithdrawals_MarketOrderId" ON "TreasuryCryptoPurchaseWithdrawals" ("MarketOrderId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    ALTER TABLE treasury_crypto.treasury_crypto_withdrawals ADD CONSTRAINT "FK_treasury_crypto_withdrawals_treasury_crypto_market_orders_T~" FOREIGN KEY ("TreasuryCryptoMarketOrderId") REFERENCES treasury_crypto.treasury_crypto_market_orders ("Id") ON DELETE CASCADE;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131144217_AddRegulatoryRestrictionsTable') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260131144217_AddRegulatoryRestrictionsTable', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    ALTER TABLE regulatory_restrictions ADD entity_name character varying(200);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    ALTER TABLE regulatory_restrictions ADD reference_entity_name character varying(200);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    ALTER TABLE regulatory_restrictions ADD reported_by character varying(200);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    ALTER TABLE regulatory_restrictions ADD reporting_entity_name character varying(200);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    ALTER TABLE regulatory_restrictions ADD target_entity_name character varying(200);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260131151447_AddEntityNameFieldsToRegulatoryRestrictions') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260131151447_AddEntityNameFieldsToRegulatoryRestrictions', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_applications (
        application_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        asset_name character varying(256) NOT NULL,
        symbol character varying(32) NOT NULL,
        asset_type character varying(64) NOT NULL,
        asset_class character varying(64) NOT NULL,
        issuer_entity_id character varying(64) NOT NULL,
        application_state character varying(64) NOT NULL,
        jurisdictions jsonb,
        custody_model character varying(64),
        issuance_model character varying(64),
        redemption_model character varying(64),
        supply_policy jsonb,
        transfer_rules jsonb,
        risk_declaration jsonb,
        legal_documentation jsonb,
        reserve_proof jsonb,
        compliance_disclosures jsonb,
        requested_capabilities jsonb,
        target_platforms jsonb,
        submission_data jsonb,
        validation_results jsonb,
        validation_result jsonb,
        review_notes jsonb,
        rejection_reasons jsonb,
        reviewed_by character varying(256),
        submitted_by character varying(64),
        submitted_at timestamp with time zone NOT NULL,
        validated_at timestamp with time zone,
        reviewed_at timestamp with time zone,
        approved_at timestamp with time zone,
        rejected_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_applications" PRIMARY KEY (application_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_audit_log (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        asset_id character varying(64) NOT NULL,
        action character varying(128) NOT NULL,
        actor character varying(256) NOT NULL,
        actor_role character varying(64),
        from_state character varying(64),
        to_state character varying(64),
        detail jsonb,
        policy_evaluation jsonb,
        ip_address character varying(64),
        correlation_id character varying(128),
        evidence_hash text,
        is_immutable boolean NOT NULL,
        retention_expires_at timestamp with time zone NOT NULL,
        occurred_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_asset_audit_log" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_capability_contracts (
        contract_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        settlement_rails jsonb,
        ledger_requirements jsonb,
        reporting_obligations jsonb,
        compliance_controls jsonb,
        monitoring_controls jsonb,
        liquidity_features jsonb,
        monetisation_permissions jsonb,
        transfer_permissions jsonb,
        upgrade_roadmap jsonb,
        risk_report jsonb,
        contract_signature text,
        signed_by character varying(64),
        signed_at timestamp with time zone,
        is_active boolean NOT NULL,
        contract_state character varying(32),
        contract_version integer NOT NULL,
        version integer NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_capability_contracts" PRIMARY KEY (contract_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_dissolution_records (
        dissolution_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        dissolution_mode character varying(64) NOT NULL,
        dissolution_state character varying(64) NOT NULL,
        threshold_signatures jsonb,
        ledger_entry_hash text,
        supply_at_dissolution numeric(38,18) NOT NULL,
        circulating_at_dissolution numeric(38,18) NOT NULL,
        frozen_at_dissolution numeric(38,18) NOT NULL,
        supply_reconciliation jsonb,
        reconciliation_report jsonb,
        target_asset_id character varying(64),
        replacement_asset_id character varying(64),
        balance_migration jsonb,
        lick_operations_required integer NOT NULL,
        lick_operations_completed integer NOT NULL,
        lick_operation_log jsonb,
        scheduled_at timestamp with time zone,
        expiry_date timestamp with time zone,
        execution_log jsonb,
        initiated_by character varying(64),
        approvals jsonb,
        started_at timestamp with time zone NOT NULL,
        initiated_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_dissolution_records" PRIMARY KEY (dissolution_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_integrations (
        integration_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        integration_type character varying(128) NOT NULL,
        target_system character varying(256) NOT NULL,
        integration_state character varying(64),
        status character varying(64),
        endpoint text,
        configuration jsonb,
        config jsonb,
        health_check_url text,
        supports_replay boolean NOT NULL,
        supports_idempotency boolean NOT NULL,
        supports_tracing boolean NOT NULL,
        supports_failover boolean NOT NULL,
        last_sync_at timestamp with time zone,
        last_verified_at timestamp with time zone,
        provisioned_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_integrations" PRIMARY KEY (integration_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_liquidity_events (
        event_id bigint GENERATED BY DEFAULT AS IDENTITY,
        asset_id character varying(64) NOT NULL,
        profile_id character varying(64) NOT NULL,
        operation character varying(64) NOT NULL,
        source_type character varying(64) NOT NULL,
        amount numeric(38,18) NOT NULL,
        currency character varying(16),
        previous_balance numeric(38,18) NOT NULL,
        new_balance numeric(38,18) NOT NULL,
        operation_data jsonb,
        policy_check jsonb,
        initiated_by character varying(64),
        approvals jsonb,
        policy_check_result character varying(64),
        signature text,
        signature_hash text,
        is_reversible boolean NOT NULL,
        reversed_at timestamp with time zone,
        reversal_reason character varying(64),
        occurred_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_liquidity_events" PRIMARY KEY (event_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_liquidity_profiles (
        profile_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        liquidity_state character varying(64) NOT NULL,
        liquidity_sources jsonb,
        active_sources jsonb,
        total_liquidity numeric(38,18) NOT NULL,
        available_liquidity numeric(38,18) NOT NULL,
        reserved_liquidity numeric(38,18) NOT NULL,
        frozen_liquidity numeric(38,18) NOT NULL,
        throttled_liquidity numeric(38,18) NOT NULL,
        minimum_liquidity_threshold numeric(38,18) NOT NULL,
        maximum_liquidity_cap numeric(38,18) NOT NULL,
        throttle_policy jsonb,
        throttle_config jsonb,
        rebalance_policy jsonb,
        rebalance_config jsonb,
        pool_allocations jsonb,
        is_throttled boolean NOT NULL,
        is_frozen boolean NOT NULL,
        last_rebalance_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_liquidity_profiles" PRIMARY KEY (profile_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_monetisation_records (
        monetisation_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        monetisation_type character varying(64) NOT NULL,
        monetisation_state character varying(64) NOT NULL,
        counterparty_id character varying(64),
        principal_amount numeric(38,18) NOT NULL,
        yield_rate numeric(10,6) NOT NULL,
        accrued_yield numeric(38,18) NOT NULL,
        duration_days integer NOT NULL,
        terms jsonb,
        policy_approval jsonb,
        risk_score_at_creation numeric(5,2) NOT NULL,
        monitoring_config jsonb,
        is_revocable boolean NOT NULL,
        revoked_at timestamp with time zone,
        revocation_reason character varying(256),
        initiated_by character varying(64),
        approvals jsonb,
        expires_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        maturity_date timestamp with time zone,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_monetisation_records" PRIMARY KEY (monetisation_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_monitoring_events (
        event_id bigint GENERATED BY DEFAULT AS IDENTITY,
        asset_id character varying(64) NOT NULL,
        event_type character varying(128) NOT NULL,
        severity character varying(32) NOT NULL,
        description text,
        event_data jsonb,
        metric_values jsonb,
        threshold_breached jsonb,
        thresholds_breached jsonb,
        auto_action_taken text,
        auto_action_executed boolean NOT NULL,
        auto_actions_taken jsonb,
        escalation_level character varying(32),
        requires_escalation boolean NOT NULL,
        escalated_to character varying(64),
        correlation_id character varying(128),
        resolved boolean NOT NULL,
        resolved_at timestamp with time zone,
        resolution_detail character varying(256),
        detected_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_monitoring_events" PRIMARY KEY (event_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_reporting_subscriptions (
        subscription_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        subscription_type character varying(64) NOT NULL,
        report_type character varying(128) NOT NULL,
        schedule text,
        webhook_url text,
        configuration jsonb,
        is_active boolean NOT NULL,
        subscribed_by character varying(64),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_reporting_subscriptions" PRIMARY KEY (subscription_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_risk_scores (
        score_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        overall_score numeric(5,2) NOT NULL,
        risk_tier character varying(32) NOT NULL,
        volatility_score numeric(5,2) NOT NULL,
        liquidity_depth_score numeric(5,2) NOT NULL,
        settlement_reliability_score numeric(5,2) NOT NULL,
        redemption_pressure_score numeric(5,2) NOT NULL,
        anomaly_signal_score numeric(5,2) NOT NULL,
        jurisdiction_risk_score numeric(5,2) NOT NULL,
        compliance_flag_score numeric(5,2) NOT NULL,
        issuer_health_score numeric(5,2) NOT NULL,
        scoring_inputs jsonb,
        factor_weights jsonb,
        triggered_controls jsonb,
        triggered_action text,
        score_change numeric(5,2) NOT NULL,
        previous_tier character varying(64),
        previous_score numeric(5,2) NOT NULL,
        evaluated_by character varying(256),
        evidence_hash text,
        evaluated_at timestamp with time zone NOT NULL,
        computed_at timestamp with time zone NOT NULL,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_risk_scores" PRIMARY KEY (score_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE asset_tokenisation_records (
        tokenisation_id character varying(64) NOT NULL,
        asset_id character varying(64) NOT NULL,
        source_asset_type character varying(64) NOT NULL,
        tokenisation_type character varying(64) NOT NULL,
        tokenisation_state character varying(64) NOT NULL,
        amount numeric(38,18) NOT NULL,
        legal_authority jsonb,
        legal_authority_proof jsonb,
        custody_proof jsonb,
        reserve_proof jsonb,
        issuance_rules jsonb,
        redemption_rules jsonb,
        underlying_asset_ref text,
        token_contract_address text,
        mint_transaction_hash text,
        tokenised_amount numeric(38,18) NOT NULL,
        validation_results jsonb,
        actor character varying(256),
        initiated_by character varying(64),
        approvals jsonb,
        evidence_hash text,
        tokenised_at timestamp with time zone NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        audit_hash character varying(64),
        CONSTRAINT "PK_asset_tokenisation_records" PRIMARY KEY (tokenisation_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE assets (
        asset_id character varying(64) NOT NULL,
        asset_name character varying(256) NOT NULL,
        symbol character varying(32) NOT NULL,
        asset_type character varying(64) NOT NULL,
        asset_class character varying(64) NOT NULL,
        issuer_entity_id character varying(64) NOT NULL,
        lifecycle_state character varying(64) NOT NULL,
        jurisdictions jsonb,
        custody_model character varying(64) NOT NULL,
        issuance_model character varying(64) NOT NULL,
        redemption_model character varying(64) NOT NULL,
        supply_policy jsonb,
        transfer_rules jsonb,
        risk_declaration jsonb,
        legal_documentation jsonb,
        reserve_proof jsonb,
        compliance_disclosures jsonb,
        requested_capabilities jsonb,
        target_platforms jsonb,
        total_supply numeric(38,18) NOT NULL,
        circulating_supply numeric(38,18) NOT NULL,
        frozen_supply numeric(38,18) NOT NULL,
        denomination_currency character varying(16),
        is_transferable boolean NOT NULL,
        is_mintable boolean NOT NULL,
        is_burnable boolean NOT NULL,
        is_freezable boolean NOT NULL,
        capability_contract_id character varying(64),
        liquidity_profile_id character varying(64),
        current_risk_score numeric(5,2) NOT NULL,
        current_risk_tier character varying(32),
        metadata jsonb,
        created_by character varying(64),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        activated_at timestamp with time zone,
        dissolved_at timestamp with time zone,
        audit_hash character varying(64),
        CONSTRAINT "PK_assets" PRIMARY KEY (asset_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE bank_applications (
        "ApplicationId" character varying(64) NOT NULL,
        "InstitutionName" character varying(256) NOT NULL,
        "InstitutionType" character varying(64),
        "SwiftBic" character varying(16),
        "LegalEntityIdentifier" character varying(32),
        "RegistrationNumber" character varying(64),
        "JurisdictionCountry" character varying(4),
        "HeadquartersAddress" character varying(512),
        "Website" character varying(256),
        "RailsCapabilities" jsonb,
        "ContactMatrix" jsonb,
        "ComplianceStack" jsonb,
        "IpRanges" jsonb,
        "RequestedModules" jsonb,
        "Documents" jsonb,
        "RiskScore" numeric(5,2) NOT NULL,
        "Status" character varying(32) NOT NULL DEFAULT 'draft',
        "ValidationResult" character varying(64),
        "ValidationDetails" jsonb,
        "IdempotencyKey" character varying(128),
        "SubmittedByEmail" character varying(256),
        "SubmittedByName" character varying(256),
        "SubmittedByIp" character varying(64),
        "ReviewedBy" character varying(256),
        "ReviewNotes" character varying(2048),
        "TrackingUrl" character varying(512),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "ReviewedAt" timestamp with time zone,
        "ActivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_bank_applications" PRIMARY KEY ("ApplicationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE compliance_policies (
        "PolicyId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "Framework" character varying(64) NOT NULL,
        "ControlId" character varying(128) NOT NULL,
        "ControlName" character varying(256) NOT NULL,
        "Description" character varying(512),
        "Status" character varying(32) NOT NULL,
        "Evidence" jsonb,
        "MappedControls" jsonb,
        "Assessor" character varying(256),
        "LastAssessedAt" timestamp with time zone,
        "NextAssessmentAt" timestamp with time zone,
        "Version" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_compliance_policies" PRIMARY KEY ("PolicyId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE config_map_entries (
        "EntryId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "ConfigType" character varying(64) NOT NULL,
        "ConfigKey" character varying(256) NOT NULL,
        "ConfigValue" jsonb,
        "Version" integer NOT NULL,
        "Status" character varying(32) DEFAULT 'active',
        "ModifiedBy" character varying(256),
        "ChangeReason" character varying(512),
        "PreviousValue" jsonb,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_config_map_entries" PRIMARY KEY ("EntryId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE country_application_audit_events (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        application_id text,
        event_type text,
        actor text,
        event_data text,
        ip_address text,
        audit_hash text,
        occurred_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_country_application_audit_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE country_application_documents (
        document_id text NOT NULL,
        application_id text,
        file_name text,
        content_type text,
        file_size_bytes bigint NOT NULL,
        file_hash text,
        blob_storage_path text,
        scan_status text,
        document_type text,
        is_encrypted boolean NOT NULL,
        legal_hold boolean NOT NULL,
        retention_days integer NOT NULL,
        uploaded_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_country_application_documents" PRIMARY KEY (document_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE country_application_state_transitions (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        application_id text,
        from_state text,
        to_state text,
        triggered_by text,
        reason text,
        audit_hash text,
        transitioned_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_country_application_state_transitions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE country_applications (
        application_id text NOT NULL,
        legal_name text,
        short_name text,
        jurisdiction text,
        capital text,
        official_gov_domain text,
        official_finance_domain text,
        central_bank_domain text,
        contact_ops_email text,
        contact_treasury_ops_email text,
        contact_escalation_email text,
        contact_management_email text,
        requested_capabilities text,
        ip_ranges text,
        documents_json text,
        certificates_json text,
        ministry_list text,
        constitutional_model text,
        elections_authority text,
        risk_score integer NOT NULL,
        validation_status text,
        state text,
        tracking_token text,
        submitted_by_email text,
        submitted_by_name text,
        submitted_by_ip text,
        reviewer_id text,
        reviewer_team text,
        review_notes text,
        rejection_reason text,
        idempotency_key text,
        audit_hash text,
        submitted_at timestamp with time zone,
        reviewed_at timestamp with time zone,
        validated_at timestamp with time zone,
        provisioned_at timestamp with time zone,
        activated_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_country_applications" PRIMARY KEY (application_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE credential_lifecycle_entries (
        "EntryId" character varying(64) NOT NULL,
        "CredentialId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "Action" character varying(64) NOT NULL,
        "Reason" character varying(256),
        "PreviousStatus" character varying(64),
        "NewStatus" character varying(64),
        "ScheduledAt" timestamp with time zone,
        "ExecutedAt" timestamp with time zone,
        "NextRotationAt" timestamp with time zone,
        "InitiatedBy" character varying(256),
        "Status" character varying(32),
        "CreatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_credential_lifecycle_entries" PRIMARY KEY ("EntryId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entities (
        "EntityId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityName" character varying(256) NOT NULL,
        "EntityClass" character varying(64) NOT NULL,
        "Status" character varying(32),
        "Tier" character varying(32),
        "PrimaryDomain" character varying(256),
        "AdminDomain" character varying(256),
        "ApiCredentials" jsonb,
        "SigningKeys" jsonb,
        "AllowedScopes" jsonb,
        "RateLimits" jsonb,
        "IpAllowlist" jsonb,
        "PermissionTemplate" jsonb,
        "Contacts" jsonb,
        "EnabledModules" jsonb,
        "IntegrationConfig" jsonb,
        "CompliancePosture" jsonb,
        "SlaRules" jsonb,
        "RoutingLogic" jsonb,
        "AutomationTriggers" jsonb,
        "MonitoringThresholds" jsonb,
        "ApprovalRequirements" jsonb,
        "RiskModel" jsonb,
        "MaturityScore" numeric(5,2) NOT NULL,
        "RiskScore" numeric(5,2) NOT NULL,
        "DirectoryListed" boolean NOT NULL,
        "ConfigVersion" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "ActivatedAt" timestamp with time zone,
        "SuspendedAt" timestamp with time zone,
        "DeactivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entities" PRIMARY KEY ("EntityId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_applications (
        "ApplicationId" character varying(64) NOT NULL,
        "EntityName" character varying(256) NOT NULL,
        "EntityClass" character varying(64) NOT NULL,
        "RegulatoryStatus" character varying(64),
        "Licenses" jsonb,
        "ServicesProvided" jsonb,
        "IntegrationsRequired" jsonb,
        "IpRanges" jsonb,
        "Contacts" jsonb,
        "TechnicalCapabilities" jsonb,
        "SecurityModel" jsonb,
        "CompliancePosture" jsonb,
        "RequestedPermissions" jsonb,
        "Documents" jsonb,
        "RiskScore" numeric(5,2) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "ValidationState" character varying(64),
        "ValidationDetails" jsonb,
        "IdempotencyKey" character varying(128),
        "SubmittedByEmail" character varying(256),
        "SubmittedByName" character varying(256),
        "SubmittedByIp" character varying(64),
        "ReviewedBy" character varying(256),
        "ReviewNotes" character varying(1024),
        "Website" character varying(256),
        "DomainName" character varying(128),
        "HeadquartersAddress" character varying(512),
        "JurisdictionCountry" character varying(128),
        "RegistrationNumber" character varying(128),
        "EntityId" character varying(64),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "ReviewedAt" timestamp with time zone,
        "ActivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_applications" PRIMARY KEY ("ApplicationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_audit_trail (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EntityId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "IpAddress" character varying(64),
        "UserAgent" character varying(256),
        "CorrelationId" character varying(64),
        "AuditHash" character varying(64),
        "IsImmutable" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        "RetentionExpiresAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_audit_trail" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_metrics_snapshots (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EntityId" character varying(64) NOT NULL,
        "IntegrationId" character varying(64),
        "LatencyMs" numeric(10,2) NOT NULL,
        "ErrorRate" numeric(5,4) NOT NULL,
        "ThroughputRpm" bigint NOT NULL,
        "RetryCount" bigint NOT NULL,
        "HealthStatus" character varying(32),
        "DetailedMetrics" jsonb,
        "AnomalyDetection" jsonb,
        "RecordedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_metrics_snapshots" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_security_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EntityId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "EventData" jsonb,
        "SourceIp" character varying(64),
        "UserAgent" character varying(256),
        "ActionTaken" character varying(32),
        "CorrelationId" character varying(64),
        "AuditHash" character varying(64),
        "IsImmutable" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        "RetentionExpiresAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_security_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE governance_audit_logs (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "TenantId" character varying(64) NOT NULL,
        "Category" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "ResourceType" character varying(128) NOT NULL,
        "ResourceId" character varying(128) NOT NULL,
        "EventData" jsonb,
        "PreviousState" jsonb,
        "NewState" jsonb,
        "IpAddress" character varying(64),
        "UserAgent" character varying(256),
        "Immutable" boolean NOT NULL,
        "RetentionDays" integer NOT NULL,
        "IntegrityHash" character varying(128) NOT NULL,
        "PreviousHash" character varying(128),
        "OccurredAt" timestamp with time zone NOT NULL,
        "RetainUntil" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_governance_audit_logs" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE kingdom_application_audit_events (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        application_id text,
        event_type text,
        actor text,
        actor_chain text,
        event_data text,
        ip_address text,
        audit_hash text,
        occurred_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_kingdom_application_audit_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE kingdom_application_documents (
        document_id text NOT NULL,
        application_id text,
        file_name text,
        content_type text,
        file_size_bytes bigint NOT NULL,
        file_hash text,
        blob_storage_path text,
        scan_status text,
        document_type text,
        is_encrypted boolean NOT NULL,
        legal_hold boolean NOT NULL,
        retention_days integer NOT NULL,
        uploaded_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_kingdom_application_documents" PRIMARY KEY (document_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE kingdom_application_state_transitions (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        application_id text,
        from_state text,
        to_state text,
        triggered_by text,
        approval_chain text,
        reason text,
        audit_hash text,
        transitioned_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_kingdom_application_state_transitions" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE kingdom_applications (
        application_id text NOT NULL,
        legal_name text,
        short_name text,
        jurisdiction text,
        capital text,
        official_gov_domain text,
        official_finance_domain text,
        central_bank_domain text,
        contact_ops_email text,
        contact_treasury_ops_email text,
        contact_escalation_email text,
        contact_management_email text,
        requested_capabilities text,
        ip_ranges text,
        documents_json text,
        certificates_json text,
        monarchy_type text,
        royal_offices text,
        royal_signing_authority text,
        royal_treasury_contact text,
        court_ops_contact text,
        royal_audit_contact text,
        dual_control_required boolean NOT NULL,
        royal_ca_required boolean NOT NULL,
        risk_score integer NOT NULL,
        validation_status text,
        state text,
        tracking_token text,
        submitted_by_email text,
        submitted_by_name text,
        submitted_by_ip text,
        reviewer_id text,
        reviewer_team text,
        review_notes text,
        rejection_reason text,
        gov_approval_status text,
        royal_approval_status text,
        gov_approver_id text,
        royal_approver_id text,
        idempotency_key text,
        audit_hash text,
        submitted_at timestamp with time zone,
        reviewed_at timestamp with time zone,
        validated_at timestamp with time zone,
        gov_approved_at timestamp with time zone,
        royal_approved_at timestamp with time zone,
        provisioned_at timestamp with time zone,
        activated_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_kingdom_applications" PRIMARY KEY (application_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE module_registrations (
        "ModuleId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "ModuleName" character varying(128) NOT NULL,
        "ModuleType" character varying(64) NOT NULL,
        "Version" character varying(32),
        "Status" character varying(32) DEFAULT 'registered',
        "Configuration" jsonb,
        "Metrics" jsonb,
        "HealthStatus" jsonb,
        "Endpoint" character varying(256),
        "RegisteredAt" timestamp with time zone NOT NULL,
        "LastHeartbeatAt" timestamp with time zone,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_module_registrations" PRIMARY KEY ("ModuleId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_compliance_evidence (
        evidence_id text NOT NULL,
        tenant_id text,
        policy_pack text,
        evidence_type text,
        who text,
        what text,
        why text,
        approval_chain text,
        evidence_data text,
        is_compliant boolean NOT NULL,
        generated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_compliance_evidence" PRIMARY KEY (evidence_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_report_subscriptions (
        subscription_id text NOT NULL,
        tenant_id text,
        report_type text,
        delivery_method text,
        schedule_cron text,
        recipients text,
        threshold_config text,
        is_active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_report_subscriptions" PRIMARY KEY (subscription_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_sovereign_audit_log (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        tenant_id text,
        entity_type text,
        action text,
        actor text,
        actor_chain text,
        resource text,
        detail text,
        ip_address text,
        device_posture text,
        geo_location text,
        risk_level text,
        policy_check_result text,
        evidence_hash text,
        is_reversible boolean NOT NULL,
        reversed_at timestamp with time zone,
        retention_expires_at timestamp with time zone NOT NULL,
        occurred_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_sovereign_audit_log" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_tenant_credentials (
        credential_id text NOT NULL,
        tenant_id text,
        credential_type text,
        credential_purpose text,
        trust_root text,
        issued_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone NOT NULL,
        revoked_at timestamp with time zone,
        is_active boolean NOT NULL,
        metadata text,
        CONSTRAINT "PK_nation_tenant_credentials" PRIMARY KEY (credential_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_tenant_modules (
        module_id text NOT NULL,
        tenant_id text,
        module_name text,
        module_version text,
        status text,
        kill_switch_active boolean NOT NULL,
        metrics_endpoint text,
        config_json text,
        enabled_at timestamp with time zone,
        disabled_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_tenant_modules" PRIMARY KEY (module_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_tenant_roles (
        role_id text NOT NULL,
        tenant_id text,
        role_name text,
        role_category text,
        permissions text,
        requires_dual_control boolean NOT NULL,
        approval_chain text,
        is_active boolean NOT NULL,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_tenant_roles" PRIMARY KEY (role_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE nation_tenants (
        tenant_id text NOT NULL,
        application_id text,
        entity_type text,
        legal_name text,
        short_name text,
        portal_domain text,
        admin_portal_domain text,
        onboarding_site_url text,
        user_onboarding_site_url text,
        rbac_template text,
        enabled_modules text,
        ip_allowlist text,
        jwt_validity_days integer NOT NULL,
        mtls_enabled boolean NOT NULL,
        dual_trust_roots boolean NOT NULL,
        dual_control_enabled boolean NOT NULL,
        status text,
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        activated_at timestamp with time zone,
        deactivated_at timestamp with time zone,
        CONSTRAINT "PK_nation_tenants" PRIMARY KEY (tenant_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE onboarding_approvals (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        case_id character varying(64) NOT NULL,
        approval_type character varying(64) NOT NULL,
        approver character varying(256) NOT NULL,
        approver_role character varying(64),
        approval_chain character varying(64),
        decision character varying(32) NOT NULL,
        reason character varying(1024),
        conditions text,
        evidence_ref character varying(512),
        signature character varying(512),
        audit_hash character varying(64),
        decided_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_onboarding_approvals" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE onboarding_artifacts (
        artifact_id character varying(64) NOT NULL,
        case_id character varying(64) NOT NULL,
        artifact_type character varying(64) NOT NULL,
        file_name character varying(256),
        content_type character varying(128),
        file_size_bytes bigint NOT NULL,
        file_hash character varying(128),
        blob_storage_path character varying(512),
        content_json text,
        is_encrypted boolean NOT NULL,
        is_signed boolean NOT NULL,
        signature character varying(512),
        retention_days integer NOT NULL,
        created_at timestamp with time zone NOT NULL,
        expires_at timestamp with time zone,
        CONSTRAINT "PK_onboarding_artifacts" PRIMARY KEY (artifact_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE onboarding_cases (
        case_id character varying(64) NOT NULL,
        entity_type integer NOT NULL,
        target_platforms text NOT NULL,
        state integer NOT NULL,
        risk_score numeric(5,2) NOT NULL,
        risk_tier integer NOT NULL,
        submitted_payload_ref character varying(512),
        negotiated_capabilities_ref character varying(512),
        capability_contract_ref character varying(512),
        entity_name character varying(256) NOT NULL,
        entity_class character varying(64),
        jurisdiction_country character varying(128),
        registration_number character varying(128),
        domain_name character varying(256),
        website character varying(256),
        contact_email character varying(256),
        payload_json text,
        metadata_json text,
        owner character varying(256),
        reviewers text,
        idempotency_key character varying(128),
        audit_hash character varying(64),
        payload_signature character varying(512),
        source_ip character varying(64),
        created_at timestamp with time zone NOT NULL,
        updated_at timestamp with time zone NOT NULL,
        submitted_at timestamp with time zone,
        reviewed_at timestamp with time zone,
        approved_at timestamp with time zone,
        provisioned_at timestamp with time zone,
        activated_at timestamp with time zone,
        rolled_back_at timestamp with time zone,
        CONSTRAINT "PK_onboarding_cases" PRIMARY KEY (case_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE onboarding_state_events (
        id bigint GENERATED BY DEFAULT AS IDENTITY,
        case_id character varying(64) NOT NULL,
        from_state integer NOT NULL,
        to_state integer NOT NULL,
        reason character varying(1024) NOT NULL,
        actor character varying(256) NOT NULL,
        actor_signature character varying(512),
        audit_hash character varying(64),
        ip_address character varying(64),
        metadata_json text,
        transitioned_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_onboarding_state_events" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE onboarding_tasks (
        task_id character varying(64) NOT NULL,
        case_id character varying(64) NOT NULL,
        step_name character varying(128) NOT NULL,
        step_order integer NOT NULL,
        status character varying(32) NOT NULL,
        retry_count integer NOT NULL,
        max_retries integer NOT NULL,
        is_compensatable boolean NOT NULL,
        compensation_status character varying(32),
        input_json text,
        output_json text,
        error_json text,
        depends_on text,
        started_at timestamp with time zone,
        completed_at timestamp with time zone,
        created_at timestamp with time zone NOT NULL,
        CONSTRAINT "PK_onboarding_tasks" PRIMARY KEY (task_id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE optimization_recommendations (
        "RecommendationId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "Category" character varying(64) NOT NULL,
        "Title" character varying(256) NOT NULL,
        "Description" text,
        "Impact" character varying(32) NOT NULL,
        "Effort" character varying(32) NOT NULL,
        "Metrics" jsonb,
        "CongestionForecast" jsonb,
        "Status" character varying(32) NOT NULL,
        "Priority" integer NOT NULL,
        "DetectedAt" timestamp with time zone NOT NULL,
        "ResolvedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_optimization_recommendations" PRIMARY KEY ("RecommendationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE orchestration_events (
        "EventId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "WorkflowType" character varying(64) NOT NULL,
        "WorkflowId" character varying(128) NOT NULL,
        "StepName" character varying(64) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "Input" jsonb,
        "Output" jsonb,
        "ErrorMessage" character varying(512),
        "RetryCount" integer NOT NULL,
        "StartedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_orchestration_events" PRIMARY KEY ("EventId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_applications (
        "ApplicationId" character varying(64) NOT NULL,
        "OrganizationName" character varying(256) NOT NULL,
        "IntegrationType" character varying(64) NOT NULL,
        "TargetPlatforms" jsonb,
        "PlatformCapabilities" jsonb,
        "PlatformPermissions" jsonb,
        "PlatformIntegrations" jsonb,
        "TechnicalCapabilities" jsonb,
        "ApisOffered" jsonb,
        "SupportedProtocols" jsonb,
        "SecurityModel" jsonb,
        "IpRanges" jsonb,
        "ContactMatrix" jsonb,
        "CompliancePosture" jsonb,
        "RequestedPermissions" jsonb,
        "Documents" jsonb,
        "RiskScore" numeric(5,2) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "ValidationState" character varying(64),
        "ValidationDetails" jsonb,
        "IdempotencyKey" character varying(128),
        "SubmittedByEmail" character varying(256),
        "SubmittedByName" character varying(256),
        "SubmittedByIp" character varying(64),
        "ReviewedBy" character varying(256),
        "ReviewNotes" character varying(1024),
        "Website" character varying(256),
        "DomainName" character varying(128),
        "HeadquartersAddress" character varying(512),
        "JurisdictionCountry" character varying(128),
        "RegistrationNumber" character varying(128),
        "PartnerId" character varying(64),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "SubmittedAt" timestamp with time zone,
        "ReviewedAt" timestamp with time zone,
        "ActivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_applications" PRIMARY KEY ("ApplicationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_audit_trail (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "PartnerId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "IpAddress" character varying(64),
        "UserAgent" character varying(256),
        "CorrelationId" character varying(64),
        "AuditHash" character varying(64),
        "IsImmutable" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        "RetentionExpiresAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_audit_trail" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_metrics_snapshots (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "PartnerId" character varying(64) NOT NULL,
        "IntegrationId" character varying(64) NOT NULL,
        "Platform" character varying(32),
        "ApiLatencyMs" numeric(10,2) NOT NULL,
        "ErrorRate" numeric(5,4) NOT NULL,
        "ThroughputRpm" bigint NOT NULL,
        "RetryCount" bigint NOT NULL,
        "HealthStatus" character varying(32),
        "DetailedMetrics" jsonb,
        "RecordedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_metrics_snapshots" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_sync_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "IntegrationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "SyncType" character varying(32) NOT NULL,
        "Direction" character varying(32) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "RecordsProcessed" bigint NOT NULL,
        "RecordsFailed" bigint NOT NULL,
        "ErrorDetails" jsonb,
        "DriftReport" jsonb,
        "StartedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_sync_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partners (
        "PartnerId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "OrganizationName" character varying(256) NOT NULL,
        "IntegrationType" character varying(64) NOT NULL,
        "Status" character varying(32),
        "Tier" character varying(32),
        "TargetPlatforms" jsonb,
        "PlatformCapabilities" jsonb,
        "PlatformPermissions" jsonb,
        "PlatformIntegrations" jsonb,
        "PlatformEndpoints" jsonb,
        "PlatformRateLimits" jsonb,
        "ApiCredentials" jsonb,
        "WebhookEndpoints" jsonb,
        "SigningKeys" jsonb,
        "AllowedScopes" jsonb,
        "RateLimits" jsonb,
        "IpAllowlist" jsonb,
        "EndpointRestrictions" jsonb,
        "PermissionTiers" jsonb,
        "ContactMatrix" jsonb,
        "EnabledModules" jsonb,
        "IntegrationConfig" jsonb,
        "CompliancePosture" jsonb,
        "MaturityScore" numeric(5,2) NOT NULL,
        "MaturityDetails" jsonb,
        "RiskScore" numeric(5,2) NOT NULL,
        "RiskScoreKoreNet" numeric(5,2) NOT NULL,
        "RiskScoreKoreNation" numeric(5,2) NOT NULL,
        "RiskDetails" jsonb,
        "SandboxEnabled" boolean NOT NULL,
        "SandboxEndpoint" character varying(256),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "ActivatedAt" timestamp with time zone,
        "SuspendedAt" timestamp with time zone,
        "DeactivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partners" PRIMARY KEY ("PartnerId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE platform_audit_trail (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "TenantId" character varying(64) NOT NULL,
        "EntityType" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "PreviousState" jsonb,
        "NewState" jsonb,
        "IpAddress" character varying(64),
        "AuditHash" character varying(64),
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_platform_audit_trail" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE playbook_audit_entries (
        "AuditId" character varying(64) NOT NULL,
        "DocumentSlug" character varying(128) NOT NULL,
        "Action" character varying(32) NOT NULL,
        "ActorId" character varying(256),
        "ActorType" character varying(32),
        "Version" integer NOT NULL,
        "ContentHash" character varying(128),
        "Details" jsonb,
        "Timestamp" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_playbook_audit_entries" PRIMARY KEY ("AuditId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE playbook_documents (
        "DocumentId" character varying(64) NOT NULL,
        "Slug" character varying(128) NOT NULL,
        "Title" character varying(256) NOT NULL,
        "Content" text NOT NULL,
        "ContentHash" character varying(128),
        "Version" integer NOT NULL,
        "Status" character varying(32),
        "Category" character varying(64),
        "Tags" jsonb,
        "ChangeReason" character varying(512),
        "ModifiedBy" character varying(256),
        "LastSyncedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_playbook_documents" PRIMARY KEY ("DocumentId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE rail_maturity_scores (
        "ScoreId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "RailId" character varying(64) NOT NULL,
        "OverallScore" numeric(5,2) NOT NULL,
        "ConnectivityScore" numeric(5,2) NOT NULL,
        "RealTimeCapabilityScore" numeric(5,2) NOT NULL,
        "SecurityScore" numeric(5,2) NOT NULL,
        "SyncReliabilityScore" numeric(5,2) NOT NULL,
        "ObservabilityScore" numeric(5,2) NOT NULL,
        "AutomationScore" numeric(5,2) NOT NULL,
        "ResilienceScore" numeric(5,2) NOT NULL,
        "DimensionDetails" jsonb,
        "Roadmap" jsonb,
        "QuickWins" jsonb,
        "MediumUpgrades" jsonb,
        "ArchitectureUpgrades" jsonb,
        "Version" integer NOT NULL,
        "ScoredAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_rail_maturity_scores" PRIMARY KEY ("ScoreId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE rail_provisions (
        "RailId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "RailType" character varying(64) NOT NULL,
        "RailName" character varying(128) NOT NULL,
        "Status" character varying(32) DEFAULT 'provisioning',
        "ConnectionConfig" jsonb,
        "Capabilities" jsonb,
        "UipPropagation" boolean NOT NULL,
        "UetrPropagation" boolean NOT NULL,
        "UniversalLedgerMapping" boolean NOT NULL,
        "RealTimeSync" boolean NOT NULL,
        "BackfillSync" boolean NOT NULL,
        "Reconciliation" boolean NOT NULL,
        "DriftDetection" boolean NOT NULL,
        "Replay" boolean NOT NULL,
        "Idempotency" boolean NOT NULL,
        "SyncState" jsonb,
        "LastSyncStatus" character varying(64),
        "LastSyncAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_rail_provisions" PRIMARY KEY ("RailId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE reliability_events (
        "EventId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "EventType" character varying(64) NOT NULL,
        "ServiceName" character varying(128) NOT NULL,
        "ReplayData" jsonb,
        "CorrelationId" character varying(128),
        "IdempotencyKey" character varying(128),
        "Status" character varying(32) NOT NULL,
        "IsReplayed" boolean NOT NULL,
        "ReplayCount" integer NOT NULL,
        "FailoverTarget" character varying(64),
        "OccurredAt" timestamp with time zone NOT NULL,
        "ReplayedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_reliability_events" PRIMARY KEY ("EventId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE report_artifacts (
        "ArtifactId" character varying(64) NOT NULL,
        "SubscriptionId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "ReportName" character varying(128) NOT NULL,
        "OutputFormat" character varying(32),
        "StoragePath" character varying(512),
        "FileSizeBytes" bigint NOT NULL,
        "Status" character varying(32) DEFAULT 'generated',
        "GeneratedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_report_artifacts" PRIMARY KEY ("ArtifactId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE report_subscriptions (
        "SubscriptionId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "ReportName" character varying(128) NOT NULL,
        "ReportType" character varying(64) NOT NULL,
        "Schedule" character varying(64) NOT NULL,
        "Recipients" jsonb,
        "Filters" jsonb,
        "Parameters" jsonb,
        "OutputFormat" character varying(32),
        "Status" character varying(32) DEFAULT 'active',
        "LastGeneratedAt" timestamp with time zone,
        "NextScheduledAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_report_subscriptions" PRIMARY KEY ("SubscriptionId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE risk_assessments (
        "AssessmentId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "SubjectType" character varying(64) NOT NULL,
        "SubjectId" character varying(128) NOT NULL,
        "OverallRiskScore" numeric(5,2) NOT NULL,
        "JurisdictionScore" numeric(5,2) NOT NULL,
        "BehaviorScore" numeric(5,2) NOT NULL,
        "AnomalyScore" numeric(5,2) NOT NULL,
        "DocumentScore" numeric(5,2) NOT NULL,
        "IpReputationScore" numeric(5,2) NOT NULL,
        "Decision" character varying(32) NOT NULL,
        "Factors" jsonb,
        "Recommendations" jsonb,
        "Version" integer NOT NULL,
        "AssessedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_risk_assessments" PRIMARY KEY ("AssessmentId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE security_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "TenantId" character varying(64) NOT NULL,
        "EventType" character varying(64) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "ActorId" character varying(256),
        "SourceIp" character varying(64),
        "DeviceFingerprint" character varying(128),
        "GeoLocation" character varying(64),
        "EventData" jsonb,
        "Resolution" character varying(32),
        "OccurredAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_security_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE sentinel_chat_conversations (
        "ConversationId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "UserId" character varying(256) NOT NULL,
        "Persona" character varying(64) NOT NULL,
        "Status" character varying(32) DEFAULT 'active',
        "AssignedTo" character varying(64),
        "Priority" character varying(32),
        "IsEscalated" boolean NOT NULL,
        "EscalatedTo" character varying(256),
        "Subject" character varying(512),
        "Tags" jsonb,
        "RbacContext" jsonb,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "ClosedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_sentinel_chat_conversations" PRIMARY KEY ("ConversationId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE sentinel_chat_messages (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ConversationId" character varying(64) NOT NULL,
        "SenderId" character varying(256) NOT NULL,
        "SenderType" character varying(32) NOT NULL,
        "Content" text NOT NULL,
        "Attachments" jsonb,
        "Metadata" jsonb,
        "SentAt" timestamp with time zone NOT NULL,
        "ReadAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_sentinel_chat_messages" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE settlement_configurations (
        "ConfigId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "RailId" character varying(64) NOT NULL,
        "SettlementWindows" jsonb,
        "CutoffTimes" jsonb,
        "CurrencyMappings" jsonb,
        "CounterpartyMappings" jsonb,
        "RoutingLogic" jsonb,
        "CapabilityFlags" jsonb,
        "DefaultCurrency" character varying(16),
        "SettlementMode" character varying(64),
        "Version" integer NOT NULL,
        "Status" character varying(32) DEFAULT 'active',
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_settlement_configurations" PRIMARY KEY ("ConfigId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE sre_metrics_snapshots (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "TenantId" character varying(64) NOT NULL,
        "ServiceName" character varying(128) NOT NULL,
        "MetricName" character varying(64) NOT NULL,
        "Value" numeric(18,6) NOT NULL,
        "Labels" jsonb,
        "RecordedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_sre_metrics_snapshots" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE sre_slo_definitions (
        "SloId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "ServiceName" character varying(128) NOT NULL,
        "MetricName" character varying(64) NOT NULL,
        "TargetValue" numeric(10,4) NOT NULL,
        "TargetUnit" character varying(16),
        "CurrentValue" numeric(10,4) NOT NULL,
        "Status" character varying(32) DEFAULT 'healthy',
        "AlertConfig" jsonb,
        "ErrorBudget" jsonb,
        "WindowDays" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_sre_slo_definitions" PRIMARY KEY ("SloId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE tenant_credentials (
        "CredentialId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "CredentialType" character varying(64) NOT NULL,
        "AdminEmail" character varying(256) NOT NULL,
        "AdminName" character varying(256),
        "JwtConfig" jsonb,
        "MtlsCertificateInfo" jsonb,
        "LickSignatureConfig" jsonb,
        "MfaEnabled" boolean NOT NULL,
        "DeviceTrustEnabled" boolean NOT NULL,
        "IpAllowlist" jsonb,
        "Status" character varying(32) DEFAULT 'active',
        "IssuedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_tenant_credentials" PRIMARY KEY ("CredentialId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE tenant_provisions (
        "TenantId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "InstitutionName" character varying(256) NOT NULL,
        "BankSlug" character varying(128) NOT NULL,
        "PrimaryDomain" character varying(256) NOT NULL,
        "AdminDomain" character varying(256) NOT NULL,
        "Status" character varying(32) DEFAULT 'pending',
        "DirectoryListing" jsonb,
        "OnboardingPortals" jsonb,
        "DnsRecords" jsonb,
        "TlsCertificates" jsonb,
        "IngressConfig" jsonb,
        "ProvisionedBy" character varying(64),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "ActivatedAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_tenant_provisions" PRIMARY KEY ("TenantId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE threat_defense_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "TenantId" character varying(64) NOT NULL,
        "ThreatType" character varying(64) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "SourceIp" character varying(64),
        "RequestPath" character varying(256),
        "PayloadSignature" character varying(128),
        "Nonce" character varying(128),
        "ThreatDetails" jsonb,
        "Action" character varying(32) NOT NULL,
        "CircuitBreakerTripped" boolean NOT NULL,
        "DetectedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_threat_defense_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE validation_gate_results (
        "ResultId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "GateName" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "MonitoringLive" boolean NOT NULL,
        "LogsVerified" boolean NOT NULL,
        "SecurityActive" boolean NOT NULL,
        "RailsValidated" boolean NOT NULL,
        "FailoverTested" boolean NOT NULL,
        "ReportingActive" boolean NOT NULL,
        "CheckDetails" jsonb,
        "Blockers" jsonb,
        "ValidatedBy" character varying(256),
        "ValidatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_validation_gate_results" PRIMARY KEY ("ResultId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE zero_trust_policies (
        "PolicyId" character varying(64) NOT NULL,
        "TenantId" character varying(64) NOT NULL,
        "PolicyName" character varying(128) NOT NULL,
        "PolicyType" character varying(64) NOT NULL,
        "Rules" jsonb,
        "DeviceFingerprints" jsonb,
        "GeoVelocityConfig" jsonb,
        "BehavioralBaseline" jsonb,
        "PrivilegeAnomalyConfig" jsonb,
        "ContinuousAuthEnabled" boolean NOT NULL,
        "ReauthIntervalMinutes" integer NOT NULL,
        "Status" character varying(32),
        "Version" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_zero_trust_policies" PRIMARY KEY ("PolicyId")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE bank_application_audit_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "IpAddress" character varying(64),
        "AuditHash" character varying(64),
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_application_audit_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_application_audit_events_bank_applications_Application~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE bank_application_documents (
        "DocumentId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "FileName" character varying(256) NOT NULL,
        "ContentType" character varying(128),
        "FileSizeBytes" bigint NOT NULL,
        "FileHash" character varying(128),
        "BlobStoragePath" character varying(512),
        "ScanStatus" character varying(32) DEFAULT 'pending',
        "ScanResult" character varying(512),
        "DocumentType" character varying(64),
        "IsEncrypted" boolean NOT NULL DEFAULT TRUE,
        "UploadedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_bank_application_documents" PRIMARY KEY ("DocumentId"),
        CONSTRAINT "FK_bank_application_documents_bank_applications_ApplicationId" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE bank_application_state_transitions (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "FromStatus" character varying(32) NOT NULL,
        "ToStatus" character varying(32) NOT NULL,
        "TriggeredBy" character varying(256),
        "Reason" character varying(1024),
        "AuditHash" character varying(64),
        "TransitionedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_application_state_transitions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_application_state_transitions_bank_applications_Applic~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_compliance_mappings (
        "MappingId" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "Framework" character varying(64) NOT NULL,
        "ControlId" character varying(128) NOT NULL,
        "ControlDescription" character varying(256),
        "ComplianceStatus" character varying(32),
        "Evidence" jsonb,
        "GapAnalysis" jsonb,
        "LastAssessedAt" timestamp with time zone,
        "NextReviewAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_compliance_mappings" PRIMARY KEY ("MappingId"),
        CONSTRAINT "FK_entity_compliance_mappings_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_config_versions (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "EntityId" character varying(64) NOT NULL,
        "Version" integer NOT NULL,
        "ConfigType" character varying(64) NOT NULL,
        "ConfigData" jsonb,
        "ChangedBy" character varying(256),
        "ChangeReason" character varying(1024),
        "AuditHash" character varying(64),
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_config_versions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_entity_config_versions_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_credentials (
        "CredentialId" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "CredentialType" character varying(64) NOT NULL,
        "CredentialValue" character varying(512),
        "Metadata" jsonb,
        "Status" character varying(32),
        "IssuedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        "LastUsedAt" timestamp with time zone,
        "LastRotatedAt" timestamp with time zone,
        "UsageCount" integer NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_credentials" PRIMARY KEY ("CredentialId"),
        CONSTRAINT "FK_entity_credentials_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_governance_policies (
        "PolicyId" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "PolicyType" character varying(128) NOT NULL,
        "PolicyName" character varying(256) NOT NULL,
        "PolicyRules" jsonb,
        "EnforcementLevel" character varying(32),
        "IsActive" boolean NOT NULL,
        "Version" integer NOT NULL,
        "CreatedBy" character varying(256),
        "AuditHash" character varying(64),
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_governance_policies" PRIMARY KEY ("PolicyId"),
        CONSTRAINT "FK_entity_governance_policies_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_integrations (
        "IntegrationId" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "IntegrationType" character varying(64) NOT NULL,
        "Protocol" character varying(64) NOT NULL,
        "Endpoint" character varying(256),
        "Status" character varying(32),
        "SchemaMapping" jsonb,
        "TransformationRules" jsonb,
        "ReconciliationConfig" jsonb,
        "ReplayConfig" jsonb,
        "IdempotencyConfig" jsonb,
        "HealthStatus" jsonb,
        "Metrics" jsonb,
        "ConfigVersion" integer NOT NULL,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "LastSyncAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_integrations" PRIMARY KEY ("IntegrationId"),
        CONSTRAINT "FK_entity_integrations_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_risk_assessments (
        "AssessmentId" character varying(64) NOT NULL,
        "EntityId" character varying(64) NOT NULL,
        "OverallRiskScore" numeric(5,2) NOT NULL,
        "BehaviorScore" numeric(5,2) NOT NULL,
        "UptimeScore" numeric(5,2) NOT NULL,
        "ComplianceScore" numeric(5,2) NOT NULL,
        "AnomalyScore" numeric(5,2) NOT NULL,
        "IncidentScore" numeric(5,2) NOT NULL,
        "RiskFactors" jsonb,
        "Mitigations" jsonb,
        "RiskLevel" character varying(32),
        "AssessedAt" timestamp with time zone NOT NULL,
        "NextAssessmentAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_risk_assessments" PRIMARY KEY ("AssessmentId"),
        CONSTRAINT "FK_entity_risk_assessments_entities_EntityId" FOREIGN KEY ("EntityId") REFERENCES entities ("EntityId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_application_audit_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "IpAddress" character varying(64),
        "AuditHash" character varying(64),
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_application_audit_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_entity_application_audit_events_entity_applications_Applica~" FOREIGN KEY ("ApplicationId") REFERENCES entity_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_application_documents (
        "DocumentId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "FileName" character varying(256) NOT NULL,
        "ContentType" character varying(128),
        "FileSizeBytes" bigint NOT NULL,
        "FileHash" character varying(128),
        "BlobStoragePath" character varying(512),
        "ScanStatus" character varying(32),
        "ScanResult" character varying(512),
        "DocumentType" character varying(64),
        "IsEncrypted" boolean NOT NULL,
        "SignedUrl" character varying(512),
        "SignedUrlExpiresAt" timestamp with time zone,
        "UploadedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "RetentionExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_entity_application_documents" PRIMARY KEY ("DocumentId"),
        CONSTRAINT "FK_entity_application_documents_entity_applications_Applicatio~" FOREIGN KEY ("ApplicationId") REFERENCES entity_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_application_state_transitions (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "FromStatus" character varying(32) NOT NULL,
        "ToStatus" character varying(32) NOT NULL,
        "TriggeredBy" character varying(256),
        "Reason" character varying(1024),
        "AuditHash" character varying(64),
        "TransitionedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_entity_application_state_transitions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_entity_application_state_transitions_entity_applications_Ap~" FOREIGN KEY ("ApplicationId") REFERENCES entity_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE entity_verification_results (
        "VerificationId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "CheckType" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "Details" jsonb,
        "ConfidenceScore" numeric(5,2) NOT NULL,
        "Source" character varying(256),
        "ExecutedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_entity_verification_results" PRIMARY KEY ("VerificationId"),
        CONSTRAINT "FK_entity_verification_results_entity_applications_Application~" FOREIGN KEY ("ApplicationId") REFERENCES entity_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_application_audit_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EventType" character varying(128) NOT NULL,
        "Actor" character varying(256) NOT NULL,
        "EventData" jsonb,
        "IpAddress" character varying(64),
        "AuditHash" character varying(64),
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_application_audit_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_application_audit_events_partner_applications_Appli~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_application_documents (
        "DocumentId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "FileName" character varying(256) NOT NULL,
        "ContentType" character varying(128),
        "FileSizeBytes" bigint NOT NULL,
        "FileHash" character varying(128),
        "BlobStoragePath" character varying(512),
        "ScanStatus" character varying(32),
        "ScanResult" character varying(512),
        "DocumentType" character varying(64),
        "IsEncrypted" boolean NOT NULL,
        "SignedUrl" character varying(512),
        "SignedUrlExpiresAt" timestamp with time zone,
        "UploadedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "RetentionExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_partner_application_documents" PRIMARY KEY ("DocumentId"),
        CONSTRAINT "FK_partner_application_documents_partner_applications_Applicat~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_application_state_transitions (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "FromStatus" character varying(32) NOT NULL,
        "ToStatus" character varying(32) NOT NULL,
        "TriggeredBy" character varying(256),
        "Reason" character varying(1024),
        "AuditHash" character varying(64),
        "TransitionedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_application_state_transitions" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_application_state_transitions_partner_applications_~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_verification_results (
        "VerificationId" character varying(64) NOT NULL,
        "ApplicationId" character varying(64) NOT NULL,
        "CheckType" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "Details" jsonb,
        "ConfidenceScore" numeric(5,2) NOT NULL,
        "Source" character varying(256),
        "ExecutedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_verification_results" PRIMARY KEY ("VerificationId"),
        CONSTRAINT "FK_partner_verification_results_partner_applications_Applicati~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_compliance_mappings (
        "MappingId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "Framework" character varying(64) NOT NULL,
        "ControlId" character varying(128) NOT NULL,
        "ControlDescription" character varying(256),
        "ComplianceStatus" character varying(32),
        "Evidence" jsonb,
        "GapAnalysis" jsonb,
        "LastAssessedAt" timestamp with time zone,
        "NextReviewAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_compliance_mappings" PRIMARY KEY ("MappingId"),
        CONSTRAINT "FK_partner_compliance_mappings_partners_PartnerId" FOREIGN KEY ("PartnerId") REFERENCES partners ("PartnerId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_credentials (
        "CredentialId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "CredentialType" character varying(64) NOT NULL,
        "Platform" character varying(32),
        "PlatformScopes" jsonb,
        "PlatformSigningKeys" jsonb,
        "CredentialValue" character varying(512),
        "Metadata" jsonb,
        "Status" character varying(32),
        "IssuedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        "LastUsedAt" timestamp with time zone,
        "LastRotatedAt" timestamp with time zone,
        "UsageCount" integer NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_credentials" PRIMARY KEY ("CredentialId"),
        CONSTRAINT "FK_partner_credentials_partners_PartnerId" FOREIGN KEY ("PartnerId") REFERENCES partners ("PartnerId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_integrations (
        "IntegrationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "Platform" character varying(32) NOT NULL,
        "IntegrationType" character varying(64) NOT NULL,
        "Protocol" character varying(64) NOT NULL,
        "Endpoint" character varying(256),
        "Status" character varying(32),
        "SchemaMapping" jsonb,
        "TransformationRules" jsonb,
        "ValidationRules" jsonb,
        "NormalizationConfig" jsonb,
        "SyncConfig" jsonb,
        "HealthStatus" jsonb,
        "Metrics" jsonb,
        "CreatedAt" timestamp with time zone NOT NULL,
        "UpdatedAt" timestamp with time zone NOT NULL,
        "LastSyncAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_integrations" PRIMARY KEY ("IntegrationId"),
        CONSTRAINT "FK_partner_integrations_partners_PartnerId" FOREIGN KEY ("PartnerId") REFERENCES partners ("PartnerId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_maturity_scores (
        "ScoreId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "OverallScore" numeric(5,2) NOT NULL,
        "SecurityPostureScore" numeric(5,2) NOT NULL,
        "UptimeScore" numeric(5,2) NOT NULL,
        "LatencyScore" numeric(5,2) NOT NULL,
        "SchemaComplianceScore" numeric(5,2) NOT NULL,
        "ReliabilityScore" numeric(5,2) NOT NULL,
        "AutomationScore" numeric(5,2) NOT NULL,
        "ScoreBreakdown" jsonb,
        "UpgradeRoadmap" jsonb,
        "Recommendations" jsonb,
        "ScoredAt" timestamp with time zone NOT NULL,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_maturity_scores" PRIMARY KEY ("ScoreId"),
        CONSTRAINT "FK_partner_maturity_scores_partners_PartnerId" FOREIGN KEY ("PartnerId") REFERENCES partners ("PartnerId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE TABLE partner_risk_assessments (
        "AssessmentId" character varying(64) NOT NULL,
        "PartnerId" character varying(64) NOT NULL,
        "OverallRiskScore" numeric(5,2) NOT NULL,
        "RiskScoreKoreNet" numeric(5,2) NOT NULL,
        "RiskScoreKoreNation" numeric(5,2) NOT NULL,
        "Platform" character varying(32),
        "BehaviorScore" numeric(5,2) NOT NULL,
        "UptimeScore" numeric(5,2) NOT NULL,
        "AnomalyScore" numeric(5,2) NOT NULL,
        "SchemaViolationScore" numeric(5,2) NOT NULL,
        "IncidentScore" numeric(5,2) NOT NULL,
        "RiskFactors" jsonb,
        "Mitigations" jsonb,
        "RiskLevel" character varying(32),
        "AssessedAt" timestamp with time zone NOT NULL,
        "NextAssessmentAt" timestamp with time zone,
        "AuditHash" character varying(64),
        CONSTRAINT "PK_partner_risk_assessments" PRIMARY KEY ("AssessmentId"),
        CONSTRAINT "FK_partner_risk_assessments_partners_PartnerId" FOREIGN KEY ("PartnerId") REFERENCES partners ("PartnerId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_payment_status_view_uetr" ON settlement.payment_status_view (uetr);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_application_audit_events_ApplicationId" ON bank_application_audit_events ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_application_audit_events_EventType" ON bank_application_audit_events ("EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_application_documents_ApplicationId" ON bank_application_documents ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_application_state_transitions_ApplicationId" ON bank_application_state_transitions ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE UNIQUE INDEX "IX_bank_applications_IdempotencyKey" ON bank_applications ("IdempotencyKey");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_applications_JurisdictionCountry" ON bank_applications ("JurisdictionCountry");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_applications_Status" ON bank_applications ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_bank_applications_SubmittedByEmail" ON bank_applications ("SubmittedByEmail");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_config_map_entries_Status" ON config_map_entries ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_config_map_entries_TenantId" ON config_map_entries ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_config_map_entries_TenantId_ConfigType_ConfigKey" ON config_map_entries ("TenantId", "ConfigType", "ConfigKey");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_application_audit_events_ApplicationId" ON entity_application_audit_events ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_application_documents_ApplicationId" ON entity_application_documents ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_application_state_transitions_ApplicationId" ON entity_application_state_transitions ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_compliance_mappings_EntityId" ON entity_compliance_mappings ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_config_versions_EntityId" ON entity_config_versions ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_credentials_EntityId" ON entity_credentials ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_governance_policies_EntityId" ON entity_governance_policies ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_integrations_EntityId" ON entity_integrations ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_risk_assessments_EntityId" ON entity_risk_assessments ("EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_entity_verification_results_ApplicationId" ON entity_verification_results ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_module_registrations_ModuleType" ON module_registrations ("ModuleType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_module_registrations_Status" ON module_registrations ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_module_registrations_TenantId" ON module_registrations ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_application_audit_events_ApplicationId" ON partner_application_audit_events ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_application_documents_ApplicationId" ON partner_application_documents ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_application_state_transitions_ApplicationId" ON partner_application_state_transitions ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_compliance_mappings_PartnerId" ON partner_compliance_mappings ("PartnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_credentials_PartnerId" ON partner_credentials ("PartnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_integrations_PartnerId" ON partner_integrations ("PartnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_maturity_scores_PartnerId" ON partner_maturity_scores ("PartnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_risk_assessments_PartnerId" ON partner_risk_assessments ("PartnerId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_partner_verification_results_ApplicationId" ON partner_verification_results ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_platform_audit_trail_EntityType_EntityId" ON platform_audit_trail ("EntityType", "EntityId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_platform_audit_trail_EventType" ON platform_audit_trail ("EventType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_platform_audit_trail_OccurredAt" ON platform_audit_trail ("OccurredAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_platform_audit_trail_TenantId" ON platform_audit_trail ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_maturity_scores_RailId" ON rail_maturity_scores ("RailId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_maturity_scores_TenantId" ON rail_maturity_scores ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_maturity_scores_TenantId_RailId_ScoredAt" ON rail_maturity_scores ("TenantId", "RailId", "ScoredAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_provisions_RailType" ON rail_provisions ("RailType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_provisions_Status" ON rail_provisions ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_rail_provisions_TenantId" ON rail_provisions ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_report_artifacts_SubscriptionId" ON report_artifacts ("SubscriptionId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_report_artifacts_TenantId" ON report_artifacts ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_report_subscriptions_ReportType" ON report_subscriptions ("ReportType");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_report_subscriptions_Status" ON report_subscriptions ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_report_subscriptions_TenantId" ON report_subscriptions ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sentinel_chat_conversations_Persona" ON sentinel_chat_conversations ("Persona");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sentinel_chat_conversations_Status" ON sentinel_chat_conversations ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sentinel_chat_conversations_TenantId" ON sentinel_chat_conversations ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sentinel_chat_messages_ConversationId" ON sentinel_chat_messages ("ConversationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_settlement_configurations_RailId" ON settlement_configurations ("RailId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_settlement_configurations_TenantId" ON settlement_configurations ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt" ON sre_metrics_snapshots ("TenantId", "ServiceName", "RecordedAt");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sre_slo_definitions_ServiceName" ON sre_slo_definitions ("ServiceName");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sre_slo_definitions_Status" ON sre_slo_definitions ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_sre_slo_definitions_TenantId" ON sre_slo_definitions ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_tenant_credentials_AdminEmail" ON tenant_credentials ("AdminEmail");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_tenant_credentials_Status" ON tenant_credentials ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_tenant_credentials_TenantId" ON tenant_credentials ("TenantId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE UNIQUE INDEX "IX_tenant_provisions_ApplicationId" ON tenant_provisions ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE UNIQUE INDEX "IX_tenant_provisions_BankSlug" ON tenant_provisions ("BankSlug");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    CREATE INDEX "IX_tenant_provisions_Status" ON tenant_provisions ("Status");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214203719_SyncAllPendingModelChanges') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214203719_SyncAllPendingModelChanges', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260214214728_EFSyncUpdate') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260214214728_EFSyncUpdate', '9.0.0');
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
        IF NOT EXISTS(SELECT 1 FROM pg_namespace WHERE nspname = 'reconciliation') THEN
            CREATE SCHEMA reconciliation;
        END IF;
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_cross_integration_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "TargetService" character varying(128) NOT NULL,
        "Operation" character varying(64) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "RequestPayload" jsonb,
        "ResponsePayload" jsonb,
        "ErrorMessage" character varying(512),
        "RetryCount" integer NOT NULL,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        CONSTRAINT "PK_bank_onboarding_cross_integration_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_onboarding_cross_integration_events_bank_applications_~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_lick_signatures (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "LickVariant" character varying(128) NOT NULL,
        "Signature" character varying(512) NOT NULL,
        "SignedData" character varying(256) NOT NULL,
        "AuthorizedBy" character varying(256) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "OperationId" character varying(128),
        "KeyDomain" character varying(64),
        "GeneratedAt" timestamp with time zone NOT NULL,
        "ValidatedAt" timestamp with time zone,
        "ExpiredAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        CONSTRAINT "PK_bank_onboarding_lick_signatures" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_onboarding_lick_signatures_bank_applications_Applicati~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_monitoring_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64),
        "EventType" character varying(64) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "Message" character varying(512) NOT NULL,
        "MetricsData" jsonb,
        "Source" character varying(128),
        "AlertSent" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_onboarding_monitoring_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_orchestration_steps (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "WorkflowId" character varying(128) NOT NULL,
        "StepName" character varying(64) NOT NULL,
        "StepOrder" integer NOT NULL,
        "Status" character varying(32) NOT NULL,
        "ExecutedBy" character varying(256),
        "StepData" jsonb,
        "ErrorMessage" character varying(512),
        "StartedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_onboarding_orchestration_steps" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_onboarding_orchestration_steps_bank_applications_Appli~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_uv_checks (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "UvVariant" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "Details" character varying(1024),
        "RiskContribution" numeric(5,2) NOT NULL,
        "DataSource" character varying(256),
        "CheckedBy" character varying(128),
        "CheckedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_bank_onboarding_uv_checks" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_onboarding_uv_checks_bank_applications_ApplicationId" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE bank_onboarding_validation_gates (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "GateName" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "CheckResults" jsonb,
        "TotalChecks" integer NOT NULL,
        "PassedChecks" integer NOT NULL,
        "FailedChecks" integer NOT NULL,
        "ExecutedBy" character varying(256),
        "ExecutedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_bank_onboarding_validation_gates" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_bank_onboarding_validation_gates_bank_applications_Applicat~" FOREIGN KEY ("ApplicationId") REFERENCES bank_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_cross_integration_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityType" character varying(32) NOT NULL,
        "TargetService" character varying(128) NOT NULL,
        "Operation" character varying(64) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "RequestPayload" jsonb,
        "ResponsePayload" jsonb,
        "ErrorMessage" character varying(512),
        "RetryCount" integer NOT NULL,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        CONSTRAINT "PK_nation_onboarding_cross_integration_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_lick_signatures (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityType" character varying(32) NOT NULL,
        "LickVariant" character varying(128) NOT NULL,
        "Signature" character varying(512) NOT NULL,
        "SignedData" character varying(256) NOT NULL,
        "AuthorizedBy" character varying(256) NOT NULL,
        "ApprovalChain" character varying(32),
        "Status" character varying(32) NOT NULL,
        "OperationId" character varying(128),
        "KeyDomain" character varying(64),
        "DualControlRequired" boolean NOT NULL,
        "GovernmentApprover" character varying(256),
        "RoyalApprover" character varying(256),
        "GeneratedAt" timestamp with time zone NOT NULL,
        "ValidatedAt" timestamp with time zone,
        "ExpiredAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        CONSTRAINT "PK_nation_onboarding_lick_signatures" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_monitoring_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64),
        "EntityType" character varying(32),
        "EventType" character varying(64) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "Message" character varying(512) NOT NULL,
        "MetricsData" jsonb,
        "Source" character varying(128),
        "AlertSent" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_onboarding_monitoring_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_orchestration_steps (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityType" character varying(32) NOT NULL,
        "WorkflowId" character varying(128) NOT NULL,
        "StepName" character varying(64) NOT NULL,
        "StepOrder" integer NOT NULL,
        "Status" character varying(32) NOT NULL,
        "ExecutedBy" character varying(256),
        "StepData" jsonb,
        "ErrorMessage" character varying(512),
        "StartedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_onboarding_orchestration_steps" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_uv_checks (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityType" character varying(32) NOT NULL,
        "UvVariant" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "Details" character varying(1024),
        "RiskContribution" numeric(5,2) NOT NULL,
        "DataSource" character varying(256),
        "CheckedBy" character varying(128),
        "CheckedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_nation_onboarding_uv_checks" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE nation_onboarding_validation_gates (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "EntityType" character varying(32) NOT NULL,
        "GateName" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "CheckResults" jsonb,
        "TotalChecks" integer NOT NULL,
        "PassedChecks" integer NOT NULL,
        "FailedChecks" integer NOT NULL,
        "ExecutedBy" character varying(256),
        "ExecutedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_nation_onboarding_validation_gates" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_cross_integration_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64),
        "TargetService" character varying(128) NOT NULL,
        "Operation" character varying(64) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "RequestPayload" jsonb,
        "ResponsePayload" jsonb,
        "ErrorMessage" character varying(512),
        "Platform" character varying(64),
        "RetryCount" integer NOT NULL,
        "InitiatedAt" timestamp with time zone NOT NULL,
        "CompletedAt" timestamp with time zone,
        CONSTRAINT "PK_partner_cross_integration_events" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_cross_integration_events_partner_applications_Appli~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_lick_signatures (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64),
        "LickVariant" character varying(128) NOT NULL,
        "Signature" character varying(512) NOT NULL,
        "SignedData" character varying(256) NOT NULL,
        "AuthorizedBy" character varying(256) NOT NULL,
        "Status" character varying(32) NOT NULL,
        "OperationId" character varying(128),
        "KeyDomain" character varying(64),
        "Platform" character varying(64),
        "GeneratedAt" timestamp with time zone NOT NULL,
        "ValidatedAt" timestamp with time zone,
        "ExpiredAt" timestamp with time zone,
        "RevokedAt" timestamp with time zone,
        CONSTRAINT "PK_partner_lick_signatures" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_lick_signatures_partner_applications_ApplicationId" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_monitoring_events (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64),
        "PartnerId" character varying(64),
        "EventType" character varying(64) NOT NULL,
        "Severity" character varying(32) NOT NULL,
        "Message" character varying(512) NOT NULL,
        "MetricsData" jsonb,
        "Source" character varying(128),
        "Platform" character varying(64),
        "AlertSent" boolean NOT NULL,
        "OccurredAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_monitoring_events" PRIMARY KEY ("Id")
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_orchestration_steps (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64),
        "WorkflowId" character varying(128) NOT NULL,
        "StepName" character varying(64) NOT NULL,
        "StepOrder" integer NOT NULL,
        "Status" character varying(32) NOT NULL,
        "ExecutedBy" character varying(256),
        "StepData" jsonb,
        "ErrorMessage" character varying(512),
        "Platform" character varying(64),
        "StartedAt" timestamp with time zone,
        "CompletedAt" timestamp with time zone,
        "CreatedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_orchestration_steps" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_orchestration_steps_partner_applications_Applicatio~" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_uv_checks (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64),
        "UvVariant" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "Details" character varying(1024),
        "RiskContribution" numeric(5,2) NOT NULL,
        "DataSource" character varying(256),
        "CheckedBy" character varying(128),
        "Platform" character varying(64),
        "CheckedAt" timestamp with time zone NOT NULL,
        "ExpiresAt" timestamp with time zone,
        CONSTRAINT "PK_partner_uv_checks" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_uv_checks_partner_applications_ApplicationId" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE partner_validation_gates (
        "Id" bigint GENERATED BY DEFAULT AS IDENTITY,
        "ApplicationId" character varying(64) NOT NULL,
        "PartnerId" character varying(64),
        "GateName" character varying(64) NOT NULL,
        "Result" character varying(32) NOT NULL,
        "CheckResults" jsonb,
        "TotalChecks" integer NOT NULL,
        "PassedChecks" integer NOT NULL,
        "FailedChecks" integer NOT NULL,
        "ExecutedBy" character varying(256),
        "Platform" character varying(64),
        "ExecutedAt" timestamp with time zone NOT NULL,
        CONSTRAINT "PK_partner_validation_gates" PRIMARY KEY ("Id"),
        CONSTRAINT "FK_partner_validation_gates_partner_applications_ApplicationId" FOREIGN KEY ("ApplicationId") REFERENCES partner_applications ("ApplicationId") ON DELETE CASCADE
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE TABLE reconciliation.sa_reconciliation_runs (
        id uuid NOT NULL,
        directive_id character varying(100) NOT NULL,
        status character varying(50) NOT NULL,
        correlation_id character varying(100),
        requested_by character varying(200) NOT NULL,
        extraction_id character varying(100),
        reconciliation_id character varying(100),
        enforcement_id character varying(100),
        clarification_id character varying(100),
        evidence_pack_id character varying(100),
        total_transactions integer NOT NULL,
        total_reconciled integer NOT NULL,
        total_enforced integer NOT NULL,
        total_compliance_held integer NOT NULL,
        total_spendable integer NOT NULL,
        all_phases_succeeded boolean NOT NULL,
        evidence_hash character varying(128),
        lick_signature character varying(256),
        result_json jsonb,
        created_at timestamp with time zone NOT NULL,
        completed_at timestamp with time zone,
        updated_at timestamp with time zone,
        CONSTRAINT "PK_sa_reconciliation_runs" PRIMARY KEY (id)
    );
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_bank_onboarding_cross_integration_events_ApplicationId" ON bank_onboarding_cross_integration_events ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_bank_onboarding_lick_signatures_ApplicationId" ON bank_onboarding_lick_signatures ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_bank_onboarding_orchestration_steps_ApplicationId" ON bank_onboarding_orchestration_steps ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_bank_onboarding_uv_checks_ApplicationId" ON bank_onboarding_uv_checks ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_bank_onboarding_validation_gates_ApplicationId" ON bank_onboarding_validation_gates ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_partner_cross_integration_events_ApplicationId" ON partner_cross_integration_events ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_partner_lick_signatures_ApplicationId" ON partner_lick_signatures ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_partner_orchestration_steps_ApplicationId" ON partner_orchestration_steps ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_partner_uv_checks_ApplicationId" ON partner_uv_checks ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_partner_validation_gates_ApplicationId" ON partner_validation_gates ("ApplicationId");
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_sa_reconciliation_runs_created_at" ON reconciliation.sa_reconciliation_runs (created_at);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE UNIQUE INDEX "IX_sa_reconciliation_runs_directive_id" ON reconciliation.sa_reconciliation_runs (directive_id);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    CREATE INDEX "IX_sa_reconciliation_runs_status" ON reconciliation.sa_reconciliation_runs (status);
    END IF;
END $EF$;

DO $EF$
BEGIN
    IF NOT EXISTS(SELECT 1 FROM "__EFMigrationsHistory" WHERE "MigrationId" = '20260217034413_WorldExpertEnhancement') THEN
    INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
    VALUES ('20260217034413_WorldExpertEnhancement', '9.0.0');
    END IF;
END $EF$;
COMMIT;

