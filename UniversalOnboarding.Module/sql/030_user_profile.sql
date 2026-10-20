-- =====================================================================
-- 030 — User onboarding domain layer (§21)
-- onboarding.user_profiles — one profile per USER-kind application.
-- Covers: employee | administrator | officer | director | contractor |
--         authorised_representative | customer.
-- Standards: uniqueidentifier PK, datetime2 UTC, nvarchar, rowversion
-- optimistic concurrency, unique + check constraints, temporal history
-- on the mutable access record (roles/privileged flags are material
-- security state — every change must be time-travellable).
-- =====================================================================
SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'onboarding')
    EXEC ('CREATE SCHEMA onboarding AUTHORIZATION dbo');
GO

IF OBJECT_ID('onboarding.user_profiles', 'U') IS NULL
BEGIN
    CREATE TABLE onboarding.user_profiles (
        profile_id              uniqueidentifier NOT NULL CONSTRAINT PK_user_profiles PRIMARY KEY DEFAULT NEWID(),
        onboarding_id           nvarchar(64)   NOT NULL,
        user_type               nvarchar(32)   NOT NULL
                                CONSTRAINT CK_user_profiles_type CHECK (user_type IN ('employee','administrator','officer','director','contractor','authorised_representative','customer')),
        display_name            nvarchar(256)  NOT NULL,
        upn                     nvarchar(256)  NOT NULL,
        kore_id_ref             nvarchar(64)   NOT NULL CONSTRAINT DF_user_profiles_koreid DEFAULT '',
        roles_json              nvarchar(max)  NOT NULL CONSTRAINT DF_user_profiles_roles DEFAULT '[]',
        groups_json             nvarchar(max)  NOT NULL CONSTRAINT DF_user_profiles_groups DEFAULT '[]',
        mfa_required            bit            NOT NULL CONSTRAINT DF_user_profiles_mfa DEFAULT 0,
        passkey_enrolled        bit            NOT NULL CONSTRAINT DF_user_profiles_passkey DEFAULT 0,
        signing_authority       bit            NOT NULL CONSTRAINT DF_user_profiles_signing DEFAULT 0,
        approval_authority      bit            NOT NULL CONSTRAINT DF_user_profiles_approval DEFAULT 0,
        transaction_limit_minor bigint         NOT NULL CONSTRAINT DF_user_profiles_limit DEFAULT 0
                                CONSTRAINT CK_user_profiles_limit CHECK (transaction_limit_minor >= 0),
        currency                nvarchar(8)    NOT NULL CONSTRAINT DF_user_profiles_ccy DEFAULT 'ZAR',
        privileged_access       bit            NOT NULL CONSTRAINT DF_user_profiles_priv DEFAULT 0,
        sod_conflicts_json      nvarchar(max)  NOT NULL CONSTRAINT DF_user_profiles_sod DEFAULT '[]',
        training_assigned       bit            NOT NULL CONSTRAINT DF_user_profiles_training DEFAULT 0,
        created_at              datetime2      NOT NULL CONSTRAINT DF_user_profiles_created DEFAULT SYSUTCDATETIME(),
        updated_at              datetime2      NOT NULL CONSTRAINT DF_user_profiles_updated DEFAULT SYSUTCDATETIME(),
        valid_from              datetime2 GENERATED ALWAYS AS ROW START NOT NULL,
        valid_to                datetime2 GENERATED ALWAYS AS ROW END   NOT NULL,
        row_version             rowversion     NOT NULL,
        CONSTRAINT UQ_user_profiles_onboarding UNIQUE (onboarding_id),
        -- Fail closed at the storage layer: privileged access can never
        -- persist with mfa_required = 0.
        CONSTRAINT CK_user_profiles_priv_mfa CHECK (privileged_access = 0 OR mfa_required = 1),
        PERIOD FOR SYSTEM_TIME (valid_from, valid_to)
    ) WITH (SYSTEM_VERSIONING = ON (HISTORY_TABLE = onboarding.user_profiles_history));

    CREATE INDEX IX_user_profiles_type ON onboarding.user_profiles (user_type);
    CREATE INDEX IX_user_profiles_upn ON onboarding.user_profiles (upn);
    CREATE INDEX IX_user_profiles_koreid ON onboarding.user_profiles (kore_id_ref);
END
GO
