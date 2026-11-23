-- =====================================================================
-- Fragment 029 — Bank onboarding profile + integration provenance
-- Universal Onboarding Factory — MSSQL / Azure SQL ONLY.
-- Covers §18 (bank profile capture) and §59 (integration provenance).
-- Standards: uniqueidentifier PKs, datetime2 UTC, nvarchar, rowversion,
-- unique constraints, CHECK constraints.
-- =====================================================================
SET NOCOUNT ON;
GO

-- Schemas are created by 001_universal_onboarding_mssql.sql; guard for
-- standalone fragment execution.
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'onboarding')
    EXEC('CREATE SCHEMA onboarding AUTHORIZATION dbo');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'registry')
    EXEC('CREATE SCHEMA registry AUTHORIZATION dbo');
GO

-- ---------- onboarding.bank_profiles ----------
-- One row per onboarding application. Legal identity, licence, regulator,
-- BIC/LEI, clearing + RTGS identifiers, correspondent/nostro/vostro
-- topology, branches, currencies, products, and named contacts.
IF OBJECT_ID('onboarding.bank_profiles', 'U') IS NULL
BEGIN
    CREATE TABLE onboarding.bank_profiles (
        profile_id              uniqueidentifier NOT NULL CONSTRAINT PK_bank_profiles PRIMARY KEY DEFAULT NEWID(),
        onboarding_id           nvarchar(64)   NOT NULL,
        legal_name              nvarchar(256)  NOT NULL CONSTRAINT DF_bp_legal DEFAULT '',
        licence_number          nvarchar(128)  NOT NULL,
        regulator               nvarchar(256)  NOT NULL,
        bic                     nvarchar(11)   NOT NULL,
        lei                     nvarchar(20)   NOT NULL CONSTRAINT DF_bp_lei DEFAULT '',
        jurisdictions_json      nvarchar(max)  NOT NULL CONSTRAINT DF_bp_juris DEFAULT '[]',
        clearing_ids_json       nvarchar(max)  NOT NULL CONSTRAINT DF_bp_clearing DEFAULT '[]',
        rtgs_memberships_json   nvarchar(max)  NOT NULL CONSTRAINT DF_bp_rtgs DEFAULT '[]',
        correspondents_json     nvarchar(max)  NOT NULL CONSTRAINT DF_bp_corr DEFAULT '[]',
        nostro_accounts_json    nvarchar(max)  NOT NULL CONSTRAINT DF_bp_nostro DEFAULT '[]',
        vostro_accounts_json    nvarchar(max)  NOT NULL CONSTRAINT DF_bp_vostro DEFAULT '[]',
        branches_json           nvarchar(max)  NOT NULL CONSTRAINT DF_bp_branches DEFAULT '[]',
        currencies_json         nvarchar(max)  NOT NULL CONSTRAINT DF_bp_ccy DEFAULT '[]',
        products_json           nvarchar(max)  NOT NULL CONSTRAINT DF_bp_products DEFAULT '[]',
        contacts_json           nvarchar(max)  NOT NULL CONSTRAINT DF_bp_contacts DEFAULT '{}',
        created_at              datetime2      NOT NULL CONSTRAINT DF_bp_created DEFAULT SYSUTCDATETIME(),
        updated_at              datetime2      NOT NULL CONSTRAINT DF_bp_updated DEFAULT SYSUTCDATETIME(),
        row_version             rowversion     NOT NULL,
        CONSTRAINT UQ_bank_profiles_onboarding UNIQUE (onboarding_id),
        CONSTRAINT CK_bp_bic_len CHECK (LEN(bic) IN (8, 11)),
        CONSTRAINT CK_bp_lei_len CHECK (lei = '' OR LEN(lei) = 20)
    );
END
GO

-- ---------- registry.integration_provenance ----------
-- §59: every integration records owner, hosting location, endpoint, auth
-- method, environment, provenance classification, authoritative party,
-- verification method and verification date. Authority is NEVER inferred
-- from naming — it is attested here. PRODUCTION requires verified_at.
IF OBJECT_ID('registry.integration_provenance', 'U') IS NULL
BEGIN
    CREATE TABLE registry.integration_provenance (
        provenance_id         uniqueidentifier NOT NULL CONSTRAINT PK_integration_provenance PRIMARY KEY DEFAULT NEWID(),
        onboarding_id         nvarchar(64)   NOT NULL,
        integration_key       nvarchar(128)  NOT NULL,
        owner                 nvarchar(256)  NOT NULL CONSTRAINT DF_ip_owner DEFAULT '',
        hosting_location      nvarchar(256)  NOT NULL CONSTRAINT DF_ip_host DEFAULT '',
        endpoint              nvarchar(512)  NOT NULL CONSTRAINT DF_ip_endpoint DEFAULT '',
        auth_method           nvarchar(128)  NOT NULL CONSTRAINT DF_ip_auth DEFAULT '',
        environment           nvarchar(32)   NOT NULL CONSTRAINT DF_ip_env DEFAULT '',
        provenance            nvarchar(32)   NOT NULL
                              CONSTRAINT CK_ip_provenance CHECK (provenance IN
                                  ('BANK_HOSTED','KORENET_HOSTED','THIRD_PARTY_HOSTED','TEST','SIMULATED','PRODUCTION')),
        authoritative_party   nvarchar(256)  NOT NULL CONSTRAINT DF_ip_authparty DEFAULT '',
        verification_method   nvarchar(128)  NOT NULL CONSTRAINT DF_ip_vermethod DEFAULT '',
        verified_at           datetime2      NULL,
        created_at            datetime2      NOT NULL CONSTRAINT DF_ip_created DEFAULT SYSUTCDATETIME(),
        updated_at            datetime2      NOT NULL CONSTRAINT DF_ip_updated DEFAULT SYSUTCDATETIME(),
        row_version           rowversion     NOT NULL,
        CONSTRAINT UQ_integration_provenance_key UNIQUE (onboarding_id, integration_key),
        -- Fail closed at the database boundary too: PRODUCTION claims must be verified.
        CONSTRAINT CK_ip_production_verified CHECK (provenance <> 'PRODUCTION' OR verified_at IS NOT NULL)
    );
    CREATE INDEX IX_integration_provenance_onboarding
        ON registry.integration_provenance (onboarding_id, provenance);
END
GO
