-- ============================================================================
-- Euroclear Registration & KYC Governance — Microsoft SQL Server migration
-- KoreNation NCD portal remediation handoff (2026-11-06), T-SQL edition.
--
--   * 8 required tables, uniqueidentifier PKs, tenant isolation (RLS via
--     SESSION_CONTEXT('app.tenant_id'))
--   * ISIN / CUSIP check-digit validation (scalar UDFs + CHECK constraints)
--   * Four-eyes KYC approval enforced by trigger (2 distinct approvers,
--     never the opener)
--   * Workflow transition validation trigger — REGISTERED/SETTLED cannot be
--     reached without VERIFIED external evidence (fail-closed, in-database)
--   * Immutable submitted terms + registration versioning triggers
--   * Append-only audit (INSTEAD OF UPDATE/DELETE trigger)
--   * Transactional error outbox for Service Bus routing
--
-- Every table also carries a Payload nvarchar(max) JSON column: the typed
-- columns are the enforced control surface; Payload is the full record the
-- portal's GovernanceStore reads/writes.
--
-- Batch-separated with GO — run via migrations/apply_sql_migration.py (which
-- splits batches) or sqlcmd. Idempotent: guarded by IF OBJECT_ID IS NULL.
-- ============================================================================

SET XACT_ABORT ON;
SET NOCOUNT ON;

IF SCHEMA_ID(N'ncd_gov') IS NULL EXEC(N'CREATE SCHEMA ncd_gov');
GO

-- ── Identifier check-digit functions ────────────────────────────────────────

IF OBJECT_ID(N'ncd_gov.isin_check_digit', N'FN') IS NULL
EXEC(N'
CREATE FUNCTION ncd_gov.isin_check_digit(@cn varchar(11))
RETURNS char(1)
AS
BEGIN
    -- ISO 6166 Luhn over expanded digits (letters A=10..Z=35 -> digit pairs).
    IF @cn IS NULL OR LEN(@cn) <> 11 RETURN NULL;
    DECLARE @s varchar(64) = N'''', @i int = 1, @c char(1), @v int;
    WHILE @i <= 11
    BEGIN
        SET @c = UPPER(SUBSTRING(@cn, @i, 1));
        IF @c LIKE ''[0-9]'' SET @s = @s + @c;
        ELSE SET @s = @s + CAST(ASCII(@c) - 55 AS varchar(2));
        SET @i = @i + 1;
    END
    DECLARE @sum int = 0, @alt bit = 0, @d int;
    SET @i = LEN(@s);
    WHILE @i >= 1
    BEGIN
        SET @d = CAST(SUBSTRING(@s, @i, 1) AS int);
        IF @alt = 1 BEGIN SET @d = @d * 2; IF @d > 9 SET @d = @d - 9; END
        SET @sum = @sum + @d;
        SET @alt = 1 - @alt;
        SET @i = @i - 1;
    END
    RETURN CAST((10 - (@sum % 10)) % 10 AS char(1));
END');
GO

IF OBJECT_ID(N'ncd_gov.isin_valid', N'FN') IS NULL
EXEC(N'
CREATE FUNCTION ncd_gov.isin_valid(@isin varchar(12))
RETURNS bit
AS
BEGIN
    IF @isin IS NULL OR LEN(@isin) <> 12 RETURN 0;
    IF @isin NOT LIKE ''[A-Z][A-Z][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][0-9]'' RETURN 0;
    IF ncd_gov.isin_check_digit(SUBSTRING(@isin, 1, 11)) <> SUBSTRING(@isin, 12, 1) RETURN 0;
    RETURN 1;
END');
GO

IF OBJECT_ID(N'ncd_gov.cusip_check_digit', N'FN') IS NULL
EXEC(N'
CREATE FUNCTION ncd_gov.cusip_check_digit(@f8 varchar(8))
RETURNS char(1)
AS
BEGIN
    -- CUSIP mod-10 double-add-double; even positions (1-based) doubled.
    IF @f8 IS NULL OR LEN(@f8) <> 8 RETURN NULL;
    DECLARE @i int = 1, @v int, @sum int = 0, @c char(1);
    WHILE @i <= 8
    BEGIN
        SET @c = UPPER(SUBSTRING(@f8, @i, 1));
        SET @v = CASE
            WHEN @c LIKE ''[0-9]'' THEN CAST(@c AS int)
            WHEN @c = ''*'' THEN 36
            WHEN @c = ''@'' THEN 37
            WHEN @c = ''#'' THEN 38
            ELSE ASCII(@c) - 55 END;
        IF @i % 2 = 0 SET @v = @v * 2;
        SET @sum = @sum + (@v / 10) + (@v % 10);
        SET @i = @i + 1;
    END
    RETURN CAST((10 - (@sum % 10)) % 10 AS char(1));
END');
GO

IF OBJECT_ID(N'ncd_gov.cusip_valid', N'FN') IS NULL
EXEC(N'
CREATE FUNCTION ncd_gov.cusip_valid(@cusip varchar(9))
RETURNS bit
AS
BEGIN
    IF @cusip IS NULL OR LEN(@cusip) <> 9 RETURN 0;
    IF @cusip LIKE ''%[^0-9A-Z*@#]%'' RETURN 0;
    IF SUBSTRING(@cusip, 9, 1) NOT LIKE ''[0-9]'' RETURN 0;
    IF ncd_gov.cusip_check_digit(SUBSTRING(@cusip, 1, 8)) <> SUBSTRING(@cusip, 9, 1) RETURN 0;
    RETURN 1;
END');
GO

-- ── Tables ──────────────────────────────────────────────────────────────────

IF OBJECT_ID(N'ncd_gov.legal_entities', N'U') IS NULL
CREATE TABLE ncd_gov.legal_entities (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    entity_ref      nvarchar(256) NOT NULL,
    legal_name      nvarchar(512) NOT NULL,
    lei             nvarchar(20) NULL,
    incorporation   nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(incorporation)=1),
    registered_addr nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(registered_addr)=1),
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT uq_legal_entities_ref UNIQUE (tenant_id, entity_ref)
);
GO

IF OBJECT_ID(N'ncd_gov.kyc_cases', N'U') IS NULL
CREATE TABLE ncd_gov.kyc_cases (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    registration_id uniqueidentifier NULL,
    party           varchar(32) NOT NULL CHECK (party IN
        ('issuer','holder','beneficial_owner','authorized_signatories',
         'issuing_agent','paying_agent','custodian')),
    entity_ref      nvarchar(256) NOT NULL DEFAULT N'',
    checks          nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(checks)=1),
    status          varchar(32) NOT NULL DEFAULT 'OPEN' CHECK (status IN
        ('OPEN','PENDING_CHECKS','PENDING_SECOND_APPROVAL','APPROVED','REJECTED','EXPIRED')),
    opened_by       nvarchar(256) NOT NULL,
    approvals       nvarchar(max) NOT NULL DEFAULT N'[]' CHECK(ISJSON(approvals)=1),
    expires_at      datetimeoffset(7) NULL,
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID(N'ncd_gov.beneficial_ownership', N'U') IS NULL
CREATE TABLE ncd_gov.beneficial_ownership (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    entity_id       uniqueidentifier NOT NULL
        REFERENCES ncd_gov.legal_entities(id),
    owner_ref       nvarchar(256) NOT NULL,
    owner_kind      varchar(16) NOT NULL CHECK (owner_kind IN ('person','entity')),
    ownership_pct   decimal(7,4) NOT NULL CHECK (ownership_pct >= 0 AND ownership_pct <= 100),
    verified        bit NOT NULL DEFAULT 0,
    verification_ref nvarchar(256) NULL,
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID(N'ncd_gov.euroclear_registrations', N'U') IS NULL
CREATE TABLE ncd_gov.euroclear_registrations (
    id                      uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id               uniqueidentifier NOT NULL,
    ncd_id                  nvarchar(128) NOT NULL,
    instrument_koreid       nvarchar(128) NOT NULL,
    transaction_koreid      nvarchar(128) NOT NULL DEFAULT N'',
    version                 int NOT NULL DEFAULT 1,
    supersedes              uniqueidentifier NULL
        REFERENCES ncd_gov.euroclear_registrations(id),
    registration_destination varchar(32) NOT NULL CHECK (registration_destination IN
        ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI','OTHER_CSD','PUBLIC_BLOCKCHAIN')),
    euroclear_infrastructure varchar(32) NOT NULL DEFAULT '' CHECK (
        euroclear_infrastructure IN ('','EUROCLEAR_TRADITIONAL','EUROCLEAR_DFMI_DSI')),
    status                  varchar(32) NOT NULL DEFAULT 'DRAFT' CHECK (status IN
        ('DRAFT','KYC_REVIEW','READY_FOR_SUBMISSION','SUBMITTED',
         'ELIGIBILITY_PENDING','ELIGIBLE','ISSUANCE_PENDING','REGISTERED',
         'PARTIALLY_SETTLED','SETTLED','SUSPENDED','REJECTED','CANCELLED','MATURED')),
    migration_state         nvarchar(64) NOT NULL DEFAULT N'',
    isin                    varchar(12) NULL,
    common_code             nvarchar(32) NULL,
    cusip                   varchar(9) NULL,
    issuer_csd              nvarchar(256) NULL,
    issuing_agent           nvarchar(256) NULL,
    paying_agent            nvarchar(256) NULL,
    custodian               nvarchar(256) NULL,
    euroclear_participant   nvarchar(256) NULL,
    participant_bic         varchar(11) NULL,
    participant_account_ref nvarchar(128) NULL,
    settlement_method       varchar(8) NULL CHECK (settlement_method IN ('DVP','FOP','DAP')),
    settlement_currency     char(3) NULL,
    external_submission_ref    nvarchar(256) NULL,
    external_confirmation_ref  nvarchar(256) NULL,
    verification_source        nvarchar(64)  NULL,
    securities_settlement_reference nvarchar(256) NULL,
    cash_settlement_reference       nvarchar(256) NULL,
    settled_nominal          decimal(24,2) NULL,
    principal_amount         decimal(24,2) NULL,
    registered_at            datetimeoffset(7) NULL,
    settled_at               datetimeoffset(7) NULL,
    compliance_status        varchar(32) NOT NULL DEFAULT 'PENDING',
    sanctions_alerts_open    bit NOT NULL DEFAULT 0,
    isin_externally_verified bit NOT NULL DEFAULT 0,
    eligibility_status       varchar(32) NOT NULL DEFAULT 'UNCONFIRMED',
    external_confirmation_status varchar(32) NOT NULL DEFAULT 'UNVERIFIED',
    terms_frozen             bit NOT NULL DEFAULT 0,
    submitted_terms          nvarchar(max) NULL CHECK(submitted_terms IS NULL OR ISJSON(submitted_terms)=1),
    claimed                  nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(claimed)=1),
    fields                   nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(fields)=1),
    Payload                  nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT isin_check_digit CHECK (isin IS NULL OR ncd_gov.isin_valid(isin) = 1),
    CONSTRAINT cusip_check_digit CHECK (cusip IS NULL OR ncd_gov.cusip_valid(cusip) = 1),
    CONSTRAINT euroclear_infra_consistency CHECK (
        CASE WHEN registration_destination IN ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI')
                  AND euroclear_infrastructure <> '' THEN 1
             WHEN registration_destination NOT IN ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI')
                  AND euroclear_infrastructure = '' THEN 1
             ELSE 0 END = 1),
    CONSTRAINT euroclear_infra_dest_match CHECK (
        (registration_destination = 'EUROCLEAR_BANK'
           AND euroclear_infrastructure IN ('', 'EUROCLEAR_TRADITIONAL'))
        OR (registration_destination = 'EUROCLEAR_DFMI_DSI'
           AND euroclear_infrastructure = 'EUROCLEAR_DFMI_DSI')
        OR (registration_destination NOT IN ('EUROCLEAR_BANK','EUROCLEAR_DFMI_DSI')))
);
GO

IF OBJECT_ID(N'ncd_gov.euroclear_registration_versions', N'U') IS NULL
CREATE TABLE ncd_gov.euroclear_registration_versions (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    registration_id uniqueidentifier NOT NULL
        REFERENCES ncd_gov.euroclear_registrations(id),
    version         int NOT NULL,
    snapshot        nvarchar(max) NOT NULL CHECK(ISJSON(snapshot)=1),
    amended_by      nvarchar(256) NOT NULL,
    amended_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT uq_reg_version UNIQUE (registration_id, version)
);
GO

IF OBJECT_ID(N'ncd_gov.evidence_items', N'U') IS NULL
CREATE TABLE ncd_gov.evidence_items (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    registration_id uniqueidentifier NOT NULL
        REFERENCES ncd_gov.euroclear_registrations(id),
    evidence_type   varchar(64) NOT NULL,
    reference       nvarchar(512) NOT NULL DEFAULT N'',
    -- Documents live in encrypted object storage; the DB holds pointer + hash.
    storage_uri     nvarchar(1024) NOT NULL DEFAULT N'',
    sha256          char(64) NOT NULL DEFAULT '',
    status          varchar(16) NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN
        ('PENDING','SUBMITTED','VERIFIED','REJECTED','EXPIRED')),
    recorded_by     nvarchar(256) NOT NULL,
    verification_source nvarchar(64) NOT NULL DEFAULT '',
    verified_by     nvarchar(256) NOT NULL DEFAULT '',
    verified_at     datetimeoffset(7) NULL,
    metadata        nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(metadata)=1),
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT evidence_verification_control CHECK (
        status <> 'VERIFIED' OR (
            verification_source <> '' AND verified_by <> '' AND verified_by <> recorded_by
        ))
);
GO

IF OBJECT_ID(N'ncd_gov.settlement_reconciliations', N'U') IS NULL
CREATE TABLE ncd_gov.settlement_reconciliations (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    registration_id uniqueidentifier NOT NULL
        REFERENCES ncd_gov.euroclear_registrations(id),
    securities_settlement_reference nvarchar(256) NOT NULL DEFAULT N'',
    cash_settlement_reference       nvarchar(256) NOT NULL DEFAULT N'',
    settled_nominal    decimal(24,2) NULL,
    expected_nominal   decimal(24,2) NULL,
    custody_position   decimal(24,2) NULL,
    status          varchar(16) NOT NULL CHECK (status IN ('MATCHED','MISMATCHED','PENDING')),
    mismatches      nvarchar(max) NOT NULL DEFAULT N'[]' CHECK(ISJSON(mismatches)=1),
    recorded_by     nvarchar(256) NOT NULL,
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF OBJECT_ID(N'ncd_gov.euroclear_audit_events', N'U') IS NULL
CREATE TABLE ncd_gov.euroclear_audit_events (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    event_id        nvarchar(128) NOT NULL,
    correlation_id  nvarchar(128) NOT NULL,
    event_type      varchar(64) NOT NULL,
    actor           nvarchar(256) NOT NULL,
    registration_id uniqueidentifier NULL,
    outcome         varchar(16) NOT NULL DEFAULT 'OK',
    detail          nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(detail)=1),
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
CREATE NONCLUSTERED INDEX idx_audit_registration
    ON ncd_gov.euroclear_audit_events (registration_id);
CREATE NONCLUSTERED INDEX idx_audit_correlation
    ON ncd_gov.euroclear_audit_events (correlation_id);
GO

IF OBJECT_ID(N'ncd_gov.integration_error_outbox', N'U') IS NULL
CREATE TABLE ncd_gov.integration_error_outbox (
    id              uniqueidentifier NOT NULL PRIMARY KEY DEFAULT NEWID(),
    tenant_id       uniqueidentifier NOT NULL,
    category        varchar(32) NOT NULL CHECK (category IN
        ('payment','settlement','compliance','infrastructure','vault','validation')),
    topic           AS ('korenet-' + category + '-errors') PERSISTED,
    message         nvarchar(1024) NOT NULL,
    actor           nvarchar(256) NOT NULL DEFAULT '',
    registration_id uniqueidentifier NULL,
    correlation_id  nvarchar(128) NOT NULL,
    detail          nvarchar(max) NOT NULL DEFAULT N'{}' CHECK(ISJSON(detail)=1),
    status          varchar(16) NOT NULL DEFAULT 'PENDING' CHECK (status IN
        ('PENDING','DISPATCHED','FAILED')),
    dispatched_at   datetimeoffset(7) NULL,
    Payload         nvarchar(max) NULL CHECK(Payload IS NULL OR ISJSON(Payload)=1),
    created_at      datetimeoffset(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

-- ── Workflow transition validation trigger ──────────────────────────────────
-- Enforces the declared DAG in the database and hard-blocks promotion to
-- REGISTERED / SETTLED(PARTIALLY_SETTLED) without VERIFIED external evidence.
-- Freeze + timestamp derivation is handled here too (nested-trigger guarded).

IF OBJECT_ID(N'ncd_gov.trg_validate_transition', N'TR') IS NULL
EXEC(N'
CREATE TRIGGER ncd_gov.trg_validate_transition
ON ncd_gov.euroclear_registrations
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL() > 1 RETURN;

    -- 1) DAG enforcement.
    IF EXISTS (
        SELECT 1
        FROM inserted i
        JOIN deleted d ON i.id = d.id
        WHERE i.status <> d.status
          AND i.status NOT IN (
            SELECT s.allowed FROM (VALUES
              (''DRAFT'',''KYC_REVIEW''),(''DRAFT'',''CANCELLED''),
              (''KYC_REVIEW'',''READY_FOR_SUBMISSION''),(''KYC_REVIEW'',''DRAFT''),
              (''KYC_REVIEW'',''REJECTED''),(''KYC_REVIEW'',''SUSPENDED''),
              (''READY_FOR_SUBMISSION'',''SUBMITTED''),(''READY_FOR_SUBMISSION'',''KYC_REVIEW''),
              (''READY_FOR_SUBMISSION'',''SUSPENDED''),(''READY_FOR_SUBMISSION'',''CANCELLED''),
              (''SUBMITTED'',''ELIGIBILITY_PENDING''),(''SUBMITTED'',''SUSPENDED''),
              (''SUBMITTED'',''REJECTED''),
              (''ELIGIBILITY_PENDING'',''ELIGIBLE''),(''ELIGIBILITY_PENDING'',''REJECTED''),
              (''ELIGIBILITY_PENDING'',''SUSPENDED''),
              (''ELIGIBLE'',''ISSUANCE_PENDING''),(''ELIGIBLE'',''SUSPENDED''),
              (''ELIGIBLE'',''REJECTED''),
              (''ISSUANCE_PENDING'',''REGISTERED''),(''ISSUANCE_PENDING'',''REJECTED''),
              (''ISSUANCE_PENDING'',''SUSPENDED''),
              (''REGISTERED'',''PARTIALLY_SETTLED''),(''REGISTERED'',''SETTLED''),
              (''REGISTERED'',''SUSPENDED''),(''REGISTERED'',''MATURED''),
              (''PARTIALLY_SETTLED'',''SETTLED''),(''PARTIALLY_SETTLED'',''SUSPENDED''),
              (''SETTLED'',''MATURED''),
              (''SUSPENDED'',''KYC_REVIEW''),(''SUSPENDED'',''CANCELLED''),
              (''REJECTED'',''KYC_REVIEW'')
            ) s(from_status, allowed)
            WHERE s.from_status = d.status))
        THROW 50010, ''illegal registration status transition'', 1;

    -- 2) REGISTERED gate: confirmed eligibility + VERIFIED confirmation +
    --    verified admission (or DFMI issuance) evidence.
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE i.status = ''REGISTERED'' AND d.status <> ''REGISTERED''
          AND (d.eligibility_status <> ''CONFIRMED''
               OR i.external_confirmation_status <> ''VERIFIED''
               OR (i.registration_destination = ''EUROCLEAR_BANK'' AND NOT EXISTS (
                      SELECT 1 FROM ncd_gov.evidence_items e
                      WHERE e.registration_id = i.id AND e.status = ''VERIFIED''
                        AND e.evidence_type = ''EUROCLEAR_ADMISSION_CONFIRMATION''))
               OR (i.registration_destination = ''EUROCLEAR_DFMI_DSI'' AND NOT EXISTS (
                      SELECT 1 FROM ncd_gov.evidence_items e
                      WHERE e.registration_id = i.id AND e.status = ''VERIFIED''
                        AND e.evidence_type IN (''DFMI_ISSUANCE_CONFIRMATION_IF_APPLICABLE'',
                                                ''DFMI_ISSUANCE_CONFIRMATION'')))))
        THROW 50011, ''REGISTERED requires confirmed eligibility and verified admission evidence'', 1;

    -- 3) SETTLED/PARTIALLY_SETTLED gate: verified settlement evidence +
    --    MATCHED reconciliation + DVP cash reference + full nominal.
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE i.status IN (''SETTLED'',''PARTIALLY_SETTLED'')
          AND d.status <> i.status
          AND (NOT EXISTS (SELECT 1 FROM ncd_gov.evidence_items e
                           WHERE e.registration_id = i.id AND e.status = ''VERIFIED''
                             AND e.evidence_type = ''SECURITIES_SETTLEMENT_CONFIRMATION'')
            OR NOT EXISTS (SELECT 1 FROM ncd_gov.evidence_items e
                           WHERE e.registration_id = i.id AND e.status = ''VERIFIED''
                             AND e.evidence_type = ''CUSTODY_POSITION_STATEMENT'')
            OR NOT EXISTS (SELECT 1 FROM ncd_gov.settlement_reconciliations r
                           WHERE r.registration_id = i.id AND r.status = ''MATCHED'')))
        THROW 50012, ''SETTLED requires verified settlement evidence and a MATCHED reconciliation'', 1;

    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE i.status IN (''SETTLED'',''PARTIALLY_SETTLED'')
          AND i.settlement_method = ''DVP''
          AND (i.cash_settlement_reference IS NULL OR i.cash_settlement_reference = ''''))
        THROW 50013, ''DVP settlement requires a cash settlement reference'', 1;

    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE i.status = ''SETTLED'' AND d.status <> ''SETTLED''
          AND (i.settled_nominal IS NULL OR i.principal_amount IS NULL
               OR i.settled_nominal <> i.principal_amount))
        THROW 50014, ''SETTLED requires settled_nominal = principal_amount'', 1;

    -- 4) Immutable submitted terms.
    IF EXISTS (
        SELECT 1 FROM inserted i JOIN deleted d ON i.id = d.id
        WHERE d.terms_frozen = 1
          AND (i.isin <> d.isin OR (i.isin IS NULL) <> (d.isin IS NULL)
            OR i.cusip <> d.cusip OR (i.cusip IS NULL) <> (d.cusip IS NULL)
            OR i.common_code <> d.common_code OR (i.common_code IS NULL) <> (d.common_code IS NULL)
            OR i.principal_amount <> d.principal_amount
               OR (i.principal_amount IS NULL) <> (d.principal_amount IS NULL)
            OR i.settlement_currency <> d.settlement_currency
               OR (i.settlement_currency IS NULL) <> (d.settlement_currency IS NULL)))
        THROW 50015, ''submitted instrument terms are immutable — create a new registration version'', 1;

    -- 5) Derived columns: freeze at SUBMITTED, snapshot terms, timestamps.
    UPDATE r
    SET terms_frozen = 1,
        submitted_terms = COALESCE(r.submitted_terms,
            (SELECT i.isin AS isin, i.cusip AS cusip, i.common_code AS common_code,
                    i.principal_amount AS principal_amount,
                    i.settlement_currency AS settlement_currency
             FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)),
        registered_at = CASE WHEN i.status = ''REGISTERED''
                             THEN COALESCE(i.registered_at, SYSUTCDATETIME())
                             ELSE i.registered_at END,
        settled_at    = CASE WHEN i.status = ''SETTLED''
                             THEN COALESCE(i.settled_at, SYSUTCDATETIME())
                             ELSE i.settled_at END,
        updated_at    = SYSUTCDATETIME()
    FROM ncd_gov.euroclear_registrations r
    JOIN inserted i ON r.id = i.id
    WHERE (i.status IN (''SUBMITTED'',''ELIGIBILITY_PENDING'',''ELIGIBLE'',
                        ''ISSUANCE_PENDING'',''REGISTERED'',''PARTIALLY_SETTLED'',
                        ''SETTLED'',''MATURED'') AND r.terms_frozen = 0)
       OR i.status IN (''REGISTERED'',''SETTLED'');
END');
GO

-- ── Version capture (corrections supersede; history immutable) ──────────────

IF OBJECT_ID(N'ncd_gov.trg_capture_version', N'TR') IS NULL
EXEC(N'
CREATE TRIGGER ncd_gov.trg_capture_version
ON ncd_gov.euroclear_registrations
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;
    INSERT INTO ncd_gov.euroclear_registration_versions
        (tenant_id, registration_id, version, snapshot, amended_by)
    SELECT o.tenant_id, i.id, i.version,
           (SELECT o.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER),
           COALESCE(NULLIF(SESSION_CONTEXT(N''''''''app.actor''''''''), N''''''''''''''''), SUSER_SNAME())
    FROM inserted i
    JOIN ncd_gov.euroclear_registrations o ON o.id = i.supersedes;
END');
GO

-- ── Four-eyes KYC approval trigger ──────────────────────────────────────────

IF OBJECT_ID(N'ncd_gov.trg_kyc_four_eyes', N'TR') IS NULL
EXEC(N'
CREATE TRIGGER ncd_gov.trg_kyc_four_eyes
ON ncd_gov.kyc_cases
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    -- APPROVED requires >= 2 distinct approvers, none of them the opener.
    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE i.status = ''APPROVED''
          AND (SELECT COUNT(DISTINCT a.actor) FROM OPENJSON(i.approvals)
               WITH (actor nvarchar(256) ''$.actor'', decision nvarchar(16) ''$.decision'') a
               WHERE a.decision = ''APPROVED'') < 2)
        THROW 50020, ''KYC approval requires two distinct approvers (four-eyes)'', 1;
    IF EXISTS (
        SELECT 1 FROM inserted i
        WHERE i.status = ''APPROVED''
          AND EXISTS (SELECT 1 FROM OPENJSON(i.approvals)
                      WITH (actor nvarchar(256) ''$.actor'') a
                      WHERE a.actor = i.opened_by))
        THROW 50021, ''four-eyes violation: case opener cannot approve their own case'', 1;
END');
GO

-- ── Append-only audit events ────────────────────────────────────────────────

IF OBJECT_ID(N'ncd_gov.trg_audit_append_only', N'TR') IS NULL
EXEC(N'
CREATE TRIGGER ncd_gov.trg_audit_append_only
ON ncd_gov.euroclear_audit_events
INSTEAD OF UPDATE, DELETE
AS
BEGIN
    THROW 50022, ''euroclear_audit_events is append-only'', 1;
END');
GO

-- ── Row level security (tenant isolation via SESSION_CONTEXT) ───────────────

IF OBJECT_ID(N'ncd_gov.fn_tenant_access', N'IF') IS NULL
EXEC(N'
CREATE FUNCTION ncd_gov.fn_tenant_access(@tid uniqueidentifier)
RETURNS TABLE WITH SCHEMABINDING
AS
RETURN SELECT 1 AS ok
WHERE @tid = TRY_CAST(SESSION_CONTEXT(N''''''''app.tenant_id'''''''') AS uniqueidentifier)
   OR SESSION_CONTEXT(N''''''''app.tenant_id'''''''') IS NULL;');
GO

IF NOT EXISTS (SELECT 1 FROM sys.security_policies WHERE name = N'tenant_policy'
               AND schema_id = SCHEMA_ID(N'ncd_gov'))
EXEC(N'
CREATE SECURITY POLICY ncd_gov.tenant_policy
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.legal_entities,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.kyc_cases,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.beneficial_ownership,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.euroclear_registrations,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.euroclear_registration_versions,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.evidence_items,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.settlement_reconciliations,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.euroclear_audit_events,
ADD FILTER PREDICATE ncd_gov.fn_tenant_access(tenant_id) ON ncd_gov.integration_error_outbox
WITH (STATE = ON, SCHEMABINDING = ON);');
GO
