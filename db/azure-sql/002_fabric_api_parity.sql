-- KoreNet Azure SQL — KoreNet.API ADO-path schema parity (PostgreSQL korenet_fabric port).
--
-- SCOPE: tables and dbo synonyms required by the provider-switched direct-ADO
-- paths in KoreNet.API (IDbConnectionSource). These tables are NOT EF-owned;
-- they mirror the PostgreSQL korenet_fabric schema that the API's raw SQL was
-- written against:
--   PG public.X        -> fabric.X   (matching the existing port convention)
--   PG settlement.X    -> settlement.X
--   PG railsync.X      -> railsync.X
--
-- Unqualified references in shared SQL text resolve through dbo synonyms so
-- the same statements run on both providers (public search_path vs dbo).
-- "payments" is intentionally NOT a synonym: KipPaymentService self-provisions
-- dbo.payments and CREATE TABLE cannot run through a synonym.
--
-- Idempotent: safe to re-run.

SET NOCOUNT ON;
SET XACT_ABORT ON;

/* ---------- settlement.payment (PG settlement.payment) ---------- */
IF OBJECT_ID(N'settlement.payment', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.payment (
        id                    uniqueidentifier NOT NULL CONSTRAINT PK_settlement_payment PRIMARY KEY,
        kore_id               uniqueidentifier NOT NULL,
        rail                  nvarchar(20)     NOT NULL,
        amount                decimal(20,2)    NOT NULL,
        currency              nvarchar(3)      NOT NULL,
        created_at            datetime2        NOT NULL,
        updated_at            datetime2        NULL,
        current_state         nvarchar(50)     NOT NULL,
        visibility_state      nvarchar(30)     NOT NULL,
        is_frozen             bit              NOT NULL,
        frozen_at             datetime2        NULL,
        freeze_reason         nvarchar(500)    NULL,
        instruction_id        nvarchar(100)    NULL,
        end_to_end_id         nvarchar(100)    NULL,
        uetr                  uniqueidentifier NULL,
        fedwire_ref           nvarchar(50)     NULL,
        sender_institution    nvarchar(255)    NULL,
        receiver_institution  nvarchar(255)    NULL,
        sender_account_ref    nvarchar(255)    NULL,
        receiver_account_ref  nvarchar(255)    NULL,
        source_vault_id       nvarchar(100)    NULL,
        target_vault_id       nvarchar(100)    NULL,
        beneficiary_name      nvarchar(255)    NULL,
        beneficiary_account   nvarchar(100)    NULL,
        description           nvarchar(500)    NULL,
        metadata_json         nvarchar(max)    NULL,
        correlation_id        uniqueidentifier NULL,
        row_version           varbinary(max)   NULL
    );
    CREATE INDEX IX_settlement_payment_uetr   ON settlement.payment (uetr)   WHERE uetr IS NOT NULL;
    CREATE INDEX IX_settlement_payment_koreid ON settlement.payment (kore_id);
END

/* ---------- settlement.bank_ack (PG settlement.bank_ack) ---------- */
IF OBJECT_ID(N'settlement.bank_ack', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.bank_ack (
        id                  uniqueidentifier NOT NULL CONSTRAINT PK_settlement_bank_ack PRIMARY KEY,
        payment_id          uniqueidentifier NOT NULL,
        bank_role           nvarchar(30)     NOT NULL,
        bank_name           nvarchar(255)    NOT NULL,
        swift               nvarchar(11)     NULL,
        ack_status          nvarchar(30)     NOT NULL,
        ack_ref             nvarchar(100)    NULL,
        ack_at              datetime2        NOT NULL,
        raw_payload_hash    nvarchar(64)     NULL,
        message_type        nvarchar(50)     NULL,
        reason_code         nvarchar(50)     NULL,
        reason_description  nvarchar(500)    NULL,
        metadata_json       nvarchar(max)    NULL,
        created_at          datetime2        NOT NULL,
        created_by          nvarchar(100)    NULL
    );
    CREATE INDEX IX_settlement_bank_ack_payment ON settlement.bank_ack (payment_id);
END

/* ---------- settlement.inward_confirmations (PG settlement.inward_confirmations) ---------- */
IF OBJECT_ID(N'settlement.inward_confirmations', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_confirmations (
        id                  uniqueidentifier NOT NULL CONSTRAINT DF_setl_inwconf_id DEFAULT NEWID()
                            CONSTRAINT PK_settlement_inward_confirmations PRIMARY KEY,
        uetr                nvarchar(64)     NOT NULL,
        source              nvarchar(16)     NOT NULL,
        bank_reference      nvarchar(140)    NOT NULL,
        swift               nvarchar(15)     NULL,
        bank_name           nvarchar(200)    NULL,
        bank_role           nvarchar(32)     NOT NULL CONSTRAINT DF_setl_inwconf_role DEFAULT 'unknown',
        amount              decimal(38,4)    NULL,
        currency            nvarchar(3)      NULL,
        ack_status          nvarchar(32)     NULL,
        value_date          nvarchar(32)     NULL,
        related_reference   nvarchar(140)    NULL,
        raw_payload_hash    nvarchar(64)     NULL,
        captured_at         datetime2        NOT NULL CONSTRAINT DF_setl_inwconf_captured DEFAULT SYSUTCDATETIME(),
        evidence_ref        nvarchar(200)    NULL,
        created_at          datetime2        NOT NULL CONSTRAINT DF_setl_inwconf_created DEFAULT SYSUTCDATETIME(),
        raw_payload         nvarchar(max)    NULL
    );
    CREATE INDEX IX_settlement_inwconf_uetr ON settlement.inward_confirmations (uetr);
END

/* ---------- railsync.canonical_payment (PG railsync.canonical_payment) ---------- */
IF OBJECT_ID(N'railsync.canonical_payment', N'U') IS NULL
BEGIN
    CREATE TABLE railsync.canonical_payment (
        id                        uniqueidentifier NOT NULL CONSTRAINT PK_railsync_canonical_payment PRIMARY KEY,
        kore_id                   nvarchar(100)    NOT NULL,
        uetr                      nvarchar(36)     NULL,
        direction                 nvarchar(20)     NOT NULL,
        corridor                  nvarchar(20)     NOT NULL,
        expected_gross_amount     decimal(20,4)    NOT NULL,
        expected_net_amount       decimal(20,4)    NOT NULL,
        currency                  nvarchar(10)     NOT NULL,
        payer_identifier          nvarchar(200)    NULL,
        payer_name                nvarchar(200)    NULL,
        payer_account             nvarchar(100)    NULL,
        payer_bic                 nvarchar(11)     NULL,
        payee_identifier          nvarchar(200)    NULL,
        payee_name                nvarchar(200)    NULL,
        payee_account             nvarchar(100)    NULL,
        payee_bic                 nvarchar(11)     NULL,
        sending_account           nvarchar(100)    NULL,
        receiving_account         nvarchar(100)    NULL,
        created_at                datetime2        NOT NULL,
        value_date_expected       datetime2        NULL,
        value_date_actual         datetime2        NULL,
        classification            nvarchar(50)     NOT NULL,
        booking_instruction_id    nvarchar(100)    NULL,
        risk_flags                nvarchar(500)    NULL,
        finality_state            nvarchar(50)     NOT NULL,
        economic_finality         bit              NOT NULL,
        rail_sync_state           nvarchar(50)     NOT NULL,
        source_rail               nvarchar(50)     NULL,
        fee_type                  nvarchar(10)     NULL,
        total_fees                decimal(18,4)    NULL,
        nostro_account_id         nvarchar(100)    NULL,
        gl_account_id             nvarchar(100)    NULL,
        subledger_account_id      nvarchar(100)    NULL,
        nostro_posted             bit              NOT NULL CONSTRAINT DF_rcp_nostro DEFAULT 0,
        gl_posted                 bit              NOT NULL CONSTRAINT DF_rcp_gl DEFAULT 0,
        subledger_posted          bit              NOT NULL CONSTRAINT DF_rcp_subledger DEFAULT 0,
        last_reconciled_at        datetime2        NULL,
        reconciliation_status     nvarchar(50)     NULL,
        updated_at                datetime2        NOT NULL,
        metadata_json             nvarchar(max)    NULL
    );
    CREATE INDEX IX_rcp_kore_id ON railsync.canonical_payment (kore_id);
    CREATE INDEX IX_rcp_uetr    ON railsync.canonical_payment (uetr) WHERE uetr IS NOT NULL;
END

/* ---------- fabric.event_store (event sourcing; no PG DDL, code-derived) ---------- */
IF OBJECT_ID(N'fabric.event_store', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.event_store (
        event_id      nvarchar(100) NOT NULL CONSTRAINT PK_fabric_event_store PRIMARY KEY,
        aggregate_id  nvarchar(200) NOT NULL,
        event_type    nvarchar(200) NOT NULL,
        event_data    nvarchar(max) NOT NULL,
        [timestamp]   datetime2     NOT NULL,
        version       int           NOT NULL
    );
    CREATE INDEX IX_event_store_agg  ON fabric.event_store (aggregate_id, version);
    CREATE INDEX IX_event_store_type ON fabric.event_store (event_type, [timestamp]);
END

/* ---------- fabric.governance_audit_records (KoreNet.Governance audit) ---------- */
IF OBJECT_ID(N'fabric.governance_audit_records', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.governance_audit_records (
        id                          bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_gov_audit PRIMARY KEY,
        evaluation_id               nvarchar(64)  NOT NULL,
        transaction_id              nvarchar(100) NOT NULL,
        correlation_id              nvarchar(100) NOT NULL,
        operation_type              nvarchar(64)  NOT NULL,
        decision                    int           NOT NULL,
        allowed                     bit           NOT NULL,
        reason_code                 nvarchar(128) NOT NULL,
        severity                    int           NOT NULL,
        banking_layer_results_json  nvarchar(max) NOT NULL,
        omega_layer_results_json    nvarchar(max) NOT NULL,
        conditions_json             nvarchar(max) NOT NULL,
        transaction_context_json    nvarchar(max) NOT NULL,
        payload_hash                nvarchar(128) NOT NULL,
        merkle_root                 nvarchar(128) NULL,
        evaluation_duration_ms      float         NOT NULL,
        currency                    nvarchar(8)   NOT NULL,
        amount                      decimal(38,4) NOT NULL,
        is_revalidation             bit           NOT NULL,
        actor_user_id               nvarchar(128) NULL,
        actor_service_id            nvarchar(128) NULL,
        evaluated_by                nvarchar(128) NOT NULL,
        evaluated_at_utc            datetimeoffset NOT NULL,
        created_at_utc              datetimeoffset NOT NULL,
        CONSTRAINT UQ_gov_audit_eval UNIQUE (evaluation_id)
    );
END

/* ---------- fabric.sentinel_* (sentinel JSON-document stores) ---------- */
IF OBJECT_ID(N'fabric.sentinel_anomalies', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.sentinel_anomalies (
        id            int IDENTITY(1,1) NOT NULL CONSTRAINT PK_sentinel_anomalies PRIMARY KEY,
        anomaly_id    nvarchar(64)      NOT NULL,
        epoch_id      nvarchar(64)      NULL,
        vault_id      nvarchar(100)     NULL,
        anomaly_type  nvarchar(50)      NOT NULL,
        severity      nvarchar(30)      NOT NULL,
        status        nvarchar(30)      NOT NULL,
        description   nvarchar(1000)    NULL,
        detected_at   datetime2         NOT NULL,
        evidence_json nvarchar(max)     NULL,
        CONSTRAINT UQ_sentinel_anomaly UNIQUE (anomaly_id)
    );
    CREATE INDEX IX_sentinel_anom_status ON fabric.sentinel_anomalies (status);
END

IF OBJECT_ID(N'fabric.sentinel_pending_transactions', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.sentinel_pending_transactions (
        id            int IDENTITY(1,1) NOT NULL CONSTRAINT PK_sentinel_pending PRIMARY KEY,
        vault_id      nvarchar(100)     NOT NULL,
        epoch_id      nvarchar(64)      NOT NULL,
        evidence_json nvarchar(max)     NOT NULL
    );
    CREATE INDEX IX_sentinel_pending_vault ON fabric.sentinel_pending_transactions (vault_id, epoch_id);
END

IF OBJECT_ID(N'fabric.sentinel_transaction_states', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.sentinel_transaction_states (
        transaction_id nvarchar(100) NOT NULL CONSTRAINT PK_sentinel_txstates PRIMARY KEY,
        state_json     nvarchar(max) NOT NULL
    );
END

IF OBJECT_ID(N'fabric.sentinel_lock_states', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.sentinel_lock_states (
        transaction_id nvarchar(100) NOT NULL,
        vault_id       nvarchar(100) NOT NULL,
        state_json     nvarchar(max) NOT NULL,
        CONSTRAINT PK_sentinel_lockstates PRIMARY KEY (transaction_id, vault_id)
    );
END

IF OBJECT_ID(N'fabric.sentinel_balance_states', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.sentinel_balance_states (
        id           int IDENTITY(1,1) NOT NULL CONSTRAINT PK_sentinel_balance PRIMARY KEY,
        vault_id     nvarchar(100)     NOT NULL,
        recorded_at  datetime2         NOT NULL,
        state_json   nvarchar(max)     NOT NULL
    );
    CREATE INDEX IX_sentinel_balance_vault ON fabric.sentinel_balance_states (vault_id, recorded_at DESC);
END

/* ---------- fabric.insurance_* (PG public.insurance_*) ---------- */
IF OBJECT_ID(N'fabric.systemic_insurance_funds', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.systemic_insurance_funds (
        Id                   uniqueidentifier NOT NULL CONSTRAINT PK_sys_ins_funds PRIMARY KEY,
        Name                 nvarchar(256)    NOT NULL,
        Code                 nvarchar(16)     NOT NULL,
        LegalEntityId        nvarchar(max)    NOT NULL,
        TotalFundValue       decimal(38,4)    NOT NULL,
        AvailableFundValue   decimal(38,4)    NOT NULL,
        CommittedFundValue   decimal(38,4)    NOT NULL,
        PaidOutValue         decimal(38,4)    NOT NULL,
        BaseCurrency         nvarchar(max)    NOT NULL,
        TargetFundRatio      decimal(38,8)    NOT NULL,
        CurrentFundRatio     decimal(38,8)    NOT NULL,
        MinimumFundRatio     decimal(38,8)    NOT NULL,
        IsActive             bit              NOT NULL,
        DirectorId           nvarchar(max)    NOT NULL,
        DirectorName         nvarchar(max)    NOT NULL,
        EstablishedAtUtc     datetime2        NOT NULL,
        CreatedBy            nvarchar(max)    NOT NULL,
        CreatedAtUtc         datetime2        NOT NULL,
        ModifiedAtUtc        datetime2        NOT NULL
    );
END

IF OBJECT_ID(N'fabric.insurance_coverages', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.insurance_coverages (
        Id                          uniqueidentifier NOT NULL CONSTRAINT PK_ins_coverages PRIMARY KEY,
        InsuranceFundId             uniqueidentifier NOT NULL,
        CoverageCode                nvarchar(64)     NOT NULL,
        CoverageName                nvarchar(max)    NOT NULL,
        Type                        int              NOT NULL,
        Description                 nvarchar(max)    NOT NULL,
        MaximumCoveragePerEntity    decimal(38,4)    NOT NULL,
        MaximumCoveragePerEvent     decimal(38,4)    NOT NULL,
        AggregateLimit              decimal(38,4)    NOT NULL,
        Currency                    nvarchar(max)    NOT NULL,
        Deductible                  decimal(38,4)    NULL,
        CoInsurancePercentage       decimal(38,4)    NULL,
        EligibleEntities            nvarchar(max)    NOT NULL,  -- PG text[] held as JSON array
        ExcludedEvents              nvarchar(max)    NOT NULL,  -- PG text[] held as JSON array
        EffectiveDateUtc            datetime2        NOT NULL,
        ExpiryDateUtc               datetime2        NULL,
        IsActive                    bit              NOT NULL,
        CoverageHash                nvarchar(128)    NOT NULL,
        LickSignature               nvarchar(max)    NOT NULL,
        CreatedAtUtc                datetime2        NOT NULL,
        ModifiedAtUtc               datetime2        NOT NULL
    );
END

IF OBJECT_ID(N'fabric.insurance_claims', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.insurance_claims (
        Id                  uniqueidentifier NOT NULL CONSTRAINT PK_ins_claims PRIMARY KEY,
        InsuranceFundId     uniqueidentifier NOT NULL,
        CoverageId          uniqueidentifier NOT NULL,
        ClaimNumber         nvarchar(64)     NOT NULL,
        ClaimantId          nvarchar(max)    NOT NULL,
        ClaimantName        nvarchar(max)    NOT NULL,
        ClaimantType        nvarchar(max)    NOT NULL,
        CoverageType        int              NOT NULL,
        EventDescription    nvarchar(max)    NOT NULL,
        EventDateUtc        datetime2        NOT NULL,
        ClaimedAmount       decimal(38,4)    NOT NULL,
        ApprovedAmount      decimal(38,4)    NULL,
        PaidAmount          decimal(38,4)    NULL,
        Currency            nvarchar(max)    NOT NULL,
        ClaimStatus         nvarchar(max)    NOT NULL,
        FiledAtUtc          datetime2        NOT NULL,
        AcknowledgedAtUtc   datetime2        NULL,
        AssessedAtUtc       datetime2        NULL,
        ApprovedAtUtc       datetime2        NULL,
        PaidAtUtc           datetime2        NULL,
        RejectedAtUtc       datetime2        NULL,
        AssessorId          nvarchar(max)    NULL,
        AssessorName        nvarchar(max)    NULL,
        AssessmentNotes     nvarchar(max)    NULL,
        RejectionReason     nvarchar(max)    NULL,
        WaterfallId         uniqueidentifier NULL,
        ClaimHash           nvarchar(128)    NOT NULL,
        LickSignature       nvarchar(max)    NOT NULL,
        CreatedAtUtc        datetime2        NOT NULL,
        ModifiedAtUtc       datetime2        NOT NULL
    );
    CREATE INDEX IX_ins_claims_fund ON fabric.insurance_claims (InsuranceFundId);
END

IF OBJECT_ID(N'fabric.claim_documents', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.claim_documents (
        Id               uniqueidentifier NOT NULL CONSTRAINT PK_claim_documents PRIMARY KEY,
        ClaimId          uniqueidentifier NOT NULL,
        DocumentType     nvarchar(max)    NOT NULL,
        Description      nvarchar(max)    NOT NULL,
        StorageReference nvarchar(max)    NOT NULL,
        DocumentHash     nvarchar(max)    NOT NULL,
        UploadedAtUtc    datetime2        NOT NULL,
        UploadedBy       nvarchar(max)    NOT NULL
    );
    CREATE INDEX IX_claim_docs_claim ON fabric.claim_documents (ClaimId);
END

/* ---------- fabric.treasury_vault_* (PG public.treasury_vault_*) ---------- */
IF OBJECT_ID(N'fabric.treasury_vault_entitlements', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.treasury_vault_entitlements (
        tenant_id      nvarchar(128)  NOT NULL,
        principal_id   nvarchar(128)  NOT NULL,
        vault_id       nvarchar(100)  NOT NULL,
        currency       nvarchar(10)   NOT NULL,
        max_amount     decimal(18,2)  NOT NULL,
        is_active      bit            NOT NULL CONSTRAINT DF_tve_active DEFAULT 1,
        granted_by     nvarchar(200)  NOT NULL,
        granted_at_utc datetime2      NOT NULL CONSTRAINT DF_tve_granted DEFAULT SYSUTCDATETIME(),
        expires_at_utc datetime2      NULL,
        evidence_ref   nvarchar(max)  NOT NULL CONSTRAINT DF_tve_evidence DEFAULT '',
        CONSTRAINT PK_treasury_vault_entitlements PRIMARY KEY (tenant_id, principal_id, vault_id, currency)
    );
END

IF OBJECT_ID(N'fabric.treasury_vault_beneficiaries', N'U') IS NULL
BEGIN
    CREATE TABLE fabric.treasury_vault_beneficiaries (
        tenant_id            nvarchar(128)  NOT NULL,
        vault_id             nvarchar(100)  NOT NULL,
        beneficiary_account  nvarchar(128)  NOT NULL,
        currency             nvarchar(10)   NOT NULL,
        beneficiary_name     nvarchar(400)  NOT NULL CONSTRAINT DF_tvb_name DEFAULT '',
        purpose              nvarchar(max)  NOT NULL CONSTRAINT DF_tvb_purpose DEFAULT '',
        is_active            bit            NOT NULL CONSTRAINT DF_tvb_active DEFAULT 1,
        approved_by          nvarchar(128)  NOT NULL,
        approved_at_utc      datetime2      NOT NULL CONSTRAINT DF_tvb_approved DEFAULT SYSUTCDATETIME(),
        expires_at_utc       datetime2      NULL,
        evidence_ref         nvarchar(max)  NOT NULL CONSTRAINT DF_tvb_evidence DEFAULT '',
        CONSTRAINT PK_treasury_vault_beneficiaries PRIMARY KEY (tenant_id, vault_id, beneficiary_account, currency)
    );
END

/* ---------- dbo.payments (KipPaymentService self-provisioned shape) ---------- */
IF OBJECT_ID(N'dbo.payments', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.payments (
        id                     int IDENTITY(1,1) CONSTRAINT PK_dbo_payments PRIMARY KEY,
        payment_id             varchar(100)      UNIQUE,
        source_account         varchar(200)      NULL,
        beneficiary_name       varchar(200)      NULL,
        beneficiary_account    varchar(200)      NULL,
        amount                 decimal(20,2)     NULL,
        currency               varchar(10)       NULL,
        status                 varchar(50)       NULL,
        created_at             datetime2         NULL CONSTRAINT DF_dbo_payments_created DEFAULT SYSUTCDATETIME(),
        updated_at             datetime2         NULL CONSTRAINT DF_dbo_payments_updated DEFAULT SYSUTCDATETIME(),
        metadata               nvarchar(max)     NULL,
        stp1_id                varchar(100)      NULL,
        stp1_status            varchar(50)       NULL,
        stp1_certificate_hash  varchar(256)      NULL,
        ipfs_cid               varchar(200)      NULL,
        ipfs_archive_id        varchar(100)      NULL,
        ipfs_blockchain_anchor varchar(256)      NULL
    );
END

/* ---------- dbo synonyms -> fabric.* (unqualified ADO references) ----------
   Shared SQL text written against PG `public.<name>` resolves through the
   default schema on SQL Server; synonyms map those names to the ported
   fabric.* tables without per-statement branching. */
DECLARE @synonyms TABLE (alias sysname NOT NULL, target nvarchar(200) NOT NULL);
INSERT INTO @synonyms (alias, target) VALUES
    (N'linked_bank_accounts',              N'fabric.linked_bank_accounts'),
    (N'fx_rates',                          N'fabric.fx_rates'),
    (N'CardRecords',                       N'fabric.CardRecords'),
    (N'settlement_transactions',           N'fabric.settlement_transactions'),
    (N'canonical_payment_rail_sync_state', N'fabric.canonical_payment_rail_sync_state'),
    (N'audit_trail',                       N'fabric.audit_trail'),
    (N'event_store',                       N'fabric.event_store'),
    (N'governance_audit_records',          N'fabric.governance_audit_records'),
    (N'sentinel_anomalies',                N'fabric.sentinel_anomalies'),
    (N'sentinel_pending_transactions',     N'fabric.sentinel_pending_transactions'),
    (N'sentinel_transaction_states',       N'fabric.sentinel_transaction_states'),
    (N'sentinel_lock_states',              N'fabric.sentinel_lock_states'),
    (N'sentinel_balance_states',           N'fabric.sentinel_balance_states'),
    (N'insurance_claims',                  N'fabric.insurance_claims'),
    (N'insurance_coverages',               N'fabric.insurance_coverages'),
    (N'systemic_insurance_funds',          N'fabric.systemic_insurance_funds'),
    (N'claim_documents',                   N'fabric.claim_documents'),
    (N'treasury_vault_entitlements',       N'fabric.treasury_vault_entitlements'),
    (N'treasury_vault_beneficiaries',      N'fabric.treasury_vault_beneficiaries'),
    (N'nostro_accounts',                   N'fabric.nostro_accounts'),
    (N'nostro_transactions',               N'fabric.nostro_transactions'),
    (N'nostro_ledger',                     N'fabric.nostro_ledger'),
    (N'nostro_payment_authorizations',     N'fabric.nostro_payment_authorizations'),
    (N'nostro_audit_logs',                 N'fabric.nostro_audit_logs'),
    (N'settlement_positions',              N'fabric.settlement_positions'),
    (N'Transactions',                      N'fabric.transactions'),
    (N'Vaults',                            N'fabric.Vaults'),
    (N'card_transactions',                 N'fabric.card_transactions'),
    (N'mirror_nostro_sync',                N'fabric.mirror_nostro_sync');

DECLARE @alias sysname, @target nvarchar(200), @sql nvarchar(max);
DECLARE c CURSOR LOCAL FAST_FORWARD FOR SELECT alias, target FROM @synonyms;
OPEN c;
FETCH NEXT FROM c INTO @alias, @target;
WHILE @@FETCH_STATUS = 0
BEGIN
    IF NOT EXISTS (SELECT 1 FROM sys.synonyms WHERE name = @alias AND schema_id = SCHEMA_ID(N'dbo'))
       AND NOT EXISTS (SELECT 1 FROM sys.tables WHERE name = @alias AND schema_id = SCHEMA_ID(N'dbo'))
    BEGIN
        SET @sql = N'CREATE SYNONYM dbo.' + QUOTENAME(@alias) + N' FOR ' + @target + N';';
        EXEC sys.sp_executesql @sql;
    END
    FETCH NEXT FROM c INTO @alias, @target;
END
CLOSE c;
DEALLOCATE c;
