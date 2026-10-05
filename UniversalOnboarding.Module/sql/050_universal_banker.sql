SET NOCOUNT ON;
SET XACT_ABORT ON;
IF SCHEMA_ID(N'onboarding') IS NULL
    THROW 51000, 'Apply the Universal Onboarding base schema first.', 1;
BEGIN TRANSACTION;
DECLARE @lock_result int;
EXEC @lock_result = sys.sp_getapplock @Resource = N'UniversalBankerMigration050',
    @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 10000;
IF @lock_result < 0
    THROW 51001, 'Universal Banker migration lock unavailable.', 1;

IF OBJECT_ID(N'onboarding.banker_credentials', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_credentials (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_credentials PRIMARY KEY,
        TenantId nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        KoreId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Designation nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Status nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        AssessmentEvidenceRef nvarchar(512) NOT NULL,
        ValidFrom datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT CK_banker_credentials_designation CHECK (Designation IN ('KCUB','IKUB','KCUB-TL')),
        CONSTRAINT CK_banker_credentials_status CHECK (Status IN ('Pending','Certified','Suspended','Expired','Revoked')),
        CONSTRAINT CK_banker_credentials_dates CHECK (ValidFrom < ExpiresAt)
    );
    CREATE INDEX IX_banker_credentials_subject ON onboarding.banker_credentials (TenantId, KoreId, Designation);
END;

IF OBJECT_ID(N'onboarding.banker_licences', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_licences (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_licences PRIMARY KEY,
        TenantId nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        KoreId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Status nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        RevalidationEvidenceRef nvarchar(512) NOT NULL,
        ValidFrom datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT UQ_banker_licence_subject UNIQUE (TenantId, KoreId),
        CONSTRAINT CK_banker_licence_status CHECK (Status IN ('Eligible','Active','Restricted','Suspended','Expired','Revoked')),
        CONSTRAINT CK_banker_licence_dates CHECK (ValidFrom < ExpiresAt)
    );
END;

IF OBJECT_ID(N'onboarding.banker_competencies', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_competencies (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_competencies PRIMARY KEY,
        CredentialId uniqueidentifier NOT NULL,
        Endorsement nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Proficiency int NOT NULL,
        ValidatedAt datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        EvidenceRef nvarchar(512) NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_banker_competency_credential FOREIGN KEY (CredentialId) REFERENCES onboarding.banker_credentials (Id),
        CONSTRAINT UQ_banker_competency UNIQUE (CredentialId, Endorsement),
        CONSTRAINT CK_banker_proficiency CHECK (Proficiency BETWEEN 0 AND 6),
        CONSTRAINT CK_banker_competency_dates CHECK (ValidatedAt < ExpiresAt)
    );
END;

IF OBJECT_ID(N'onboarding.banker_missions', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_missions (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_missions PRIMARY KEY,
        TenantId nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        IncidentRef nvarchar(128) NOT NULL,
        CommanderKoreId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        State nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Objective nvarchar(1024) NOT NULL,
        ApprovalEvidenceRef nvarchar(512) NOT NULL,
        StartsAt datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT UQ_banker_mission_tenant UNIQUE (Id, TenantId),
        CONSTRAINT CK_banker_mission_state CHECK (State IN ('Requested','Assessed','Approved','Mobilising','Active','Contained','Recovery','Monitoring','Closed','Post-Incident Review')),
        CONSTRAINT CK_banker_mission_dates CHECK (StartsAt < ExpiresAt)
    );
END;

IF OBJECT_ID(N'onboarding.banker_mandates', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_mandates (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_mandates PRIMARY KEY,
        TenantId nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        KoreId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        InstitutionRef nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Jurisdiction nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Role nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Purpose nvarchar(1024) NOT NULL,
        Status nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        ApprovalEvidenceRef nvarchar(512) NOT NULL,
        MissionId uniqueidentifier NULL,
        StartsAt datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_banker_mandate_mission FOREIGN KEY (MissionId, TenantId) REFERENCES onboarding.banker_missions (Id, TenantId),
        CONSTRAINT CK_banker_mandate_status CHECK (Status IN ('Requested','Active','Suspended','Expired','Revoked')),
        CONSTRAINT CK_banker_mandate_dates CHECK (StartsAt < ExpiresAt)
    );
    CREATE INDEX IX_banker_mandate_subject ON onboarding.banker_mandates (TenantId, KoreId, InstitutionRef);
END;

IF OBJECT_ID(N'onboarding.banker_mandate_scopes', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_mandate_scopes (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_scopes PRIMARY KEY,
        MandateId uniqueidentifier NOT NULL,
        System nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Action nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Environment nvarchar(32) COLLATE Latin1_General_100_BIN2 NOT NULL,
        AccessMode nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Currency nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        FinancialLimit decimal(28,8) NOT NULL,
        Prohibited bit NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_banker_scope_mandate FOREIGN KEY (MandateId) REFERENCES onboarding.banker_mandates (Id),
        CONSTRAINT CK_banker_scope_limit CHECK (FinancialLimit >= 0),
        CONSTRAINT CK_banker_scope_mode CHECK (AccessMode IN ('Read','Write')),
        CONSTRAINT UQ_banker_scope UNIQUE (MandateId, System, Action, Environment, AccessMode, Currency, Prohibited)
    );
END;

IF OBJECT_ID(N'onboarding.banker_institution_acceptances', N'U') IS NULL
BEGIN
    CREATE TABLE onboarding.banker_institution_acceptances (
        Id uniqueidentifier NOT NULL CONSTRAINT PK_banker_acceptances PRIMARY KEY,
        TenantId nvarchar(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        KoreId nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        InstitutionRef nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        Status nvarchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        ApprovalEvidenceRef nvarchar(512) NOT NULL,
        StartsAt datetime2 NOT NULL,
        ExpiresAt datetime2 NOT NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT UQ_banker_acceptance UNIQUE (TenantId, KoreId, InstitutionRef),
        CONSTRAINT CK_banker_acceptance_status CHECK (Status IN ('Pre-approved','Approved','Restricted','Temporary','Suspended','Rejected')),
        CONSTRAINT CK_banker_acceptance_dates CHECK (StartsAt < ExpiresAt)
    );
END;
COMMIT TRANSACTION;