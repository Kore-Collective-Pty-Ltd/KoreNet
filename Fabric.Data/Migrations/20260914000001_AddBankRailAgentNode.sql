-- 20260914000001_AddBankRailAgentNode
--
-- Bank-rail Agent.Node substrate for the KoreNet bank integration fleet, added
-- to the EXISTING `railsync` schema of KoreNetProd. FNB is the first member;
-- the tables are bank-agnostic (keyed by bank_id) so Standard Bank, Investec and
-- the rest migrate onto the same substrate without a second schema.
--
-- WHY NEW TABLES RATHER THAN "ShadowLedgerEntries":
--   dbo."ShadowLedgerEntries" is a hash-chained mirror of a VAULT balance
--   (EntryId/KoreId/VaultId/Amount/BalanceAfter). It carries no source-bank
--   event identity — no bank transaction id, UETR, payload hash, delivery
--   metadata or reconciliation verdict — so it cannot answer "did the bank tell
--   us this, and does our book agree". It is left untouched.
--
-- DOCTRINE:
--   * bank_shadow_ledger is APPEND-ONLY and is the shadow of the BANK's book.
--     A trigger rejects UPDATE/DELETE. It never overwrites primary ledger history.
--   * idempotency_key is a deterministic hash of authoritative bank identifiers.
--     UNIQUE, so the same bank event observed N times yields ONE row and
--     therefore at most one downstream posting.
--   * readiness/reconciliation verdicts are stored as the measured value. There
--     is no "force to MATCHED" path in the schema or the services.
--
-- Structural + idempotent. Creates no rows, moves no data, asserts no balance.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'railsync')
    EXEC (N'CREATE SCHEMA railsync');

-- ---------------------------------------------------------------------------
-- Node registry — both ends of the channel are first-class fleet members.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_agent_node', 'U') IS NULL
CREATE TABLE railsync.bank_agent_node (
    node_id                 nvarchar(140) PRIMARY KEY,
    bank_id                 nvarchar(64)  NOT NULL,
    bank_name               nvarchar(200) NOT NULL,
    bank_swift              nvarchar(11),
    node_side               nvarchar(20)  NOT NULL,   -- KORENET | BANK_FACING
    environment             nvarchar(20)  NOT NULL,   -- production | qa | development
    region                  nvarchar(50)  NOT NULL,
    tenant_id               uniqueidentifier NOT NULL,
    cluster                 nvarchar(100),
    namespace               nvarchar(100),
    protocol                nvarchar(50)  NOT NULL,
    api_version             nvarchar(20)  NOT NULL,
    capabilities            nvarchar(max) NOT NULL DEFAULT '[]' CHECK (ISJSON(capabilities) = 1),
    schema_versions         nvarchar(max) NOT NULL DEFAULT '[]' CHECK (ISJSON(schema_versions) = 1),
    endpoint_host           nvarchar(200),            -- host only; never credentials
    credential_reference    nvarchar(200),            -- Key Vault secret NAME, never a value
    certificate_reference   nvarchar(200),            -- Key Vault cert NAME, never a value
    enabled                 bit         NOT NULL DEFAULT 0,
    production_enabled      bit         NOT NULL DEFAULT 0,
    registered_at           datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    last_heartbeat_at       datetimeoffset,
    last_readiness_at       datetimeoffset,
    last_sync_at            datetimeoffset,
    last_reconciliation_at  datetimeoffset,
    CONSTRAINT bank_agent_node_side_chk
        CHECK (node_side IN ('KORENET', 'BANK_FACING')),
    CONSTRAINT bank_agent_node_env_chk
        CHECK (environment IN ('production', 'qa', 'development'))
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_agent_node_bank_env_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_agent_node'))
CREATE INDEX bank_agent_node_bank_env_idx
    ON railsync.bank_agent_node (bank_id, environment);

-- ---------------------------------------------------------------------------
-- Readiness — every evaluation is retained; the state is measured, never asserted.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_node_readiness', 'U') IS NULL
CREATE TABLE railsync.bank_node_readiness (
    readiness_id    uniqueidentifier PRIMARY KEY,
    node_id         nvarchar(140) NOT NULL REFERENCES railsync.bank_agent_node (node_id),
    bank_id         nvarchar(64)  NOT NULL,
    environment     nvarchar(20)  NOT NULL,
    state           nvarchar(30)  NOT NULL,
    checks          nvarchar(max) NOT NULL CHECK (ISJSON(checks) = 1),  -- per-check verdict + evidence
    blocking_gaps   nvarchar(max) NOT NULL DEFAULT '[]' CHECK (ISJSON(blocking_gaps) = 1),
    correlation_id  uniqueidentifier NOT NULL,
    evaluated_at    datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    CONSTRAINT bank_node_readiness_state_chk CHECK (state IN (
        'NOT_CONFIGURED', 'CONFIGURED', 'CREDENTIAL_PENDING', 'ENDPOINT_PENDING',
        'NETWORK_BLOCKED', 'AUTH_PENDING', 'NODE_REACHABLE', 'BANK_AGENT_REACHABLE',
        'VAULT_READY', 'LEDGER_READY', 'SERVICEBUS_READY', 'SYNC_READY',
        'PRODUCTION_READY', 'DEGRADED', 'FAILED'
    ))
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_node_readiness_node_time_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_node_readiness'))
CREATE INDEX bank_node_readiness_node_time_idx
    ON railsync.bank_node_readiness (node_id, evaluated_at DESC);

-- ---------------------------------------------------------------------------
-- Shadow ledger — append-only mirror of what the BANK reported.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_shadow_ledger', 'U') IS NULL
CREATE TABLE railsync.bank_shadow_ledger (
    shadow_id               uniqueidentifier PRIMARY KEY,
    idempotency_key         nvarchar(450) NOT NULL UNIQUE,
    bank_id                 nvarchar(64)  NOT NULL,
    environment             nvarchar(20)  NOT NULL,
    source_node_id          nvarchar(140) NOT NULL,
    destination_node_id     nvarchar(140) NOT NULL,
    bank_transaction_id     nvarchar(140),
    uetr                    nvarchar(36),
    end_to_end_id           nvarchar(140),
    account_id              nvarchar(140),
    value_date              date,
    amount                  numeric(38, 6) NOT NULL,
    currency                char(3)     NOT NULL,
    direction               nvarchar(10)  NOT NULL,   -- DEBIT | CREDIT
    bank_state              nvarchar(50),             -- the bank's own status string
    event_timestamp         datetimeoffset NOT NULL,  -- as stated by the bank
    received_timestamp      datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    raw_payload_sha256      char(64)    NOT NULL,
    canonical_sha256        char(64)    NOT NULL,
    canonical_payload       nvarchar(max) NOT NULL CHECK (ISJSON(canonical_payload) = 1),
    ledger_state            nvarchar(20)  NOT NULL DEFAULT 'OBSERVED',
    reconciliation_state    nvarchar(30)  NOT NULL DEFAULT 'UNRESOLVED',
    processing_attempts     int         NOT NULL DEFAULT 0,
    servicebus_message_id   nvarchar(200),
    correlation_id          uniqueidentifier NOT NULL,
    causation_id            uniqueidentifier,
    schema_version          nvarchar(20)  NOT NULL,
    CONSTRAINT bank_shadow_ledger_direction_chk CHECK (direction IN ('DEBIT', 'CREDIT')),
    CONSTRAINT bank_shadow_ledger_ledger_state_chk CHECK (ledger_state IN (
        'OBSERVED', 'CANONICALIZED', 'PUBLISHED', 'SYNCED', 'SYNC_FAILED', 'DEAD_LETTERED'
    )),
    CONSTRAINT bank_shadow_ledger_recon_state_chk CHECK (reconciliation_state IN (
        'MATCHED', 'MISSING', 'DUPLICATE', 'AMOUNT_MISMATCH', 'CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH', 'STATE_MISMATCH', 'TIMESTAMP_EXCEPTION', 'UNRESOLVED'
    ))
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_shadow_ledger_bank_time_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_shadow_ledger'))
CREATE INDEX bank_shadow_ledger_bank_time_idx
    ON railsync.bank_shadow_ledger (bank_id, event_timestamp DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_shadow_ledger_uetr_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_shadow_ledger'))
CREATE INDEX bank_shadow_ledger_uetr_idx
    ON railsync.bank_shadow_ledger (uetr) WHERE uetr IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_shadow_ledger_state_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_shadow_ledger'))
CREATE INDEX bank_shadow_ledger_state_idx
    ON railsync.bank_shadow_ledger (ledger_state, reconciliation_state);
GO

-- Append-only guard. The OBSERVATION (what the bank said) is immutable: any
-- attempt to rewrite an identifier, amount, timestamp or hash is rejected, as is
-- any DELETE. Only the derived projection columns — ledger_state,
-- reconciliation_state, processing_attempts, servicebus_message_id — may move,
-- and only forward from the append-only bank_ledger_sync / bank_reconciliation
-- rows that justify them.
CREATE OR ALTER TRIGGER railsync.bank_shadow_ledger_no_delete
    ON railsync.bank_shadow_ledger AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;
    ROLLBACK TRANSACTION;
    THROW 50020, 'railsync.bank_shadow_ledger is append-only; DELETE rejected', 1;
END;
GO

CREATE OR ALTER TRIGGER railsync.bank_shadow_ledger_immutable_observation
    ON railsync.bank_shadow_ledger AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1
        FROM inserted i JOIN deleted d ON i.shadow_id = d.shadow_id
        WHERE i.idempotency_key <> d.idempotency_key
           OR i.bank_id <> d.bank_id
           OR i.environment <> d.environment
           OR i.source_node_id <> d.source_node_id
           OR i.destination_node_id <> d.destination_node_id
           OR ISNULL(i.bank_transaction_id, '') <> ISNULL(d.bank_transaction_id, '')
           OR ISNULL(i.uetr, '') <> ISNULL(d.uetr, '')
           OR ISNULL(i.end_to_end_id, '') <> ISNULL(d.end_to_end_id, '')
           OR ISNULL(i.account_id, '') <> ISNULL(d.account_id, '')
           OR ISNULL(i.value_date, '1900-01-01') <> ISNULL(d.value_date, '1900-01-01')
           OR i.amount <> d.amount
           OR i.currency <> d.currency
           OR i.direction <> d.direction
           OR i.event_timestamp <> d.event_timestamp
           OR i.received_timestamp <> d.received_timestamp
           OR i.raw_payload_sha256 <> d.raw_payload_sha256
           OR i.canonical_sha256 <> d.canonical_sha256
           OR i.canonical_payload <> d.canonical_payload
           OR i.correlation_id <> d.correlation_id
           OR i.schema_version <> d.schema_version)
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50021, 'railsync.bank_shadow_ledger observation columns are immutable', 1;
    END;
END;
GO

-- ---------------------------------------------------------------------------
-- Ledger synchronisation attempts — one row per attempt, never overwritten.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_ledger_sync', 'U') IS NULL
CREATE TABLE railsync.bank_ledger_sync (
    sync_id                 uniqueidentifier PRIMARY KEY,
    shadow_id               uniqueidentifier NOT NULL REFERENCES railsync.bank_shadow_ledger (shadow_id),
    idempotency_key         nvarchar(450) NOT NULL,
    bank_id                 nvarchar(64)  NOT NULL,
    attempt                 int         NOT NULL,
    outcome                 nvarchar(30)  NOT NULL,
    primary_ledger_ref      nvarchar(140),            -- id returned by the canonical ledger
    failure_code            nvarchar(50),
    failure_detail          nvarchar(max),
    correlation_id          uniqueidentifier NOT NULL,
    causation_id            uniqueidentifier,
    started_at              datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    completed_at            datetimeoffset,
    CONSTRAINT bank_ledger_sync_outcome_chk CHECK (outcome IN (
        'POSTED', 'ALREADY_POSTED', 'REJECTED', 'RETRYABLE_FAILURE', 'DEAD_LETTERED'
    )),
    CONSTRAINT bank_ledger_sync_attempt_uq UNIQUE (shadow_id, attempt)
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_ledger_sync_key_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_ledger_sync'))
CREATE INDEX bank_ledger_sync_key_idx
    ON railsync.bank_ledger_sync (idempotency_key);

-- At most one successful posting per observed bank event. This is the database
-- enforcing "no duplicate ledger postings" independently of application logic.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_ledger_sync_single_posting_uq'
    AND object_id = OBJECT_ID(N'railsync.bank_ledger_sync'))
CREATE UNIQUE INDEX bank_ledger_sync_single_posting_uq
    ON railsync.bank_ledger_sync (idempotency_key)
    WHERE outcome = 'POSTED';

-- ---------------------------------------------------------------------------
-- Reconciliation verdicts — FNB source vs shadow vs primary vs UAL/ULL.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_reconciliation', 'U') IS NULL
CREATE TABLE railsync.bank_reconciliation (
    reconciliation_id   uniqueidentifier PRIMARY KEY,
    shadow_id           uniqueidentifier REFERENCES railsync.bank_shadow_ledger (shadow_id),
    bank_id             nvarchar(64)  NOT NULL,
    environment         nvarchar(20)  NOT NULL,
    verdict             nvarchar(30)  NOT NULL,
    source_side         nvarchar(max) NOT NULL CHECK (ISJSON(source_side) = 1),
    primary_side        nvarchar(max) CHECK (primary_side IS NULL OR ISJSON(primary_side) = 1),
    ull_side            nvarchar(max) CHECK (ull_side IS NULL OR ISJSON(ull_side) = 1),
    difference          nvarchar(max) CHECK (difference IS NULL OR ISJSON(difference) = 1),
    correlation_id      uniqueidentifier NOT NULL,
    evaluated_at        datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    CONSTRAINT bank_reconciliation_verdict_chk CHECK (verdict IN (
        'MATCHED', 'MISSING', 'DUPLICATE', 'AMOUNT_MISMATCH', 'CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH', 'STATE_MISMATCH', 'TIMESTAMP_EXCEPTION', 'UNRESOLVED'
    ))
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'bank_reconciliation_bank_verdict_idx'
    AND object_id = OBJECT_ID(N'railsync.bank_reconciliation'))
CREATE INDEX bank_reconciliation_bank_verdict_idx
    ON railsync.bank_reconciliation (bank_id, verdict, evaluated_at DESC);

-- ---------------------------------------------------------------------------
-- Vault binding — least privilege, explicit. Posting/settlement is NOT granted
-- by this table; those verbs stay behind the gated runbook executor.
-- ---------------------------------------------------------------------------
IF OBJECT_ID(N'railsync.bank_vault_binding', 'U') IS NULL
CREATE TABLE railsync.bank_vault_binding (
    binding_id          uniqueidentifier PRIMARY KEY,
    node_id             nvarchar(140) NOT NULL REFERENCES railsync.bank_agent_node (node_id),
    bank_id             nvarchar(64)  NOT NULL,
    vault_id            nvarchar(140) NOT NULL,
    account_context     nvarchar(200),
    currency            char(3)     NOT NULL,
    environment         nvarchar(20)  NOT NULL,
    ledger_reference    nvarchar(200) NOT NULL,
    shadow_reference    nvarchar(200) NOT NULL,
    settlement_context  nvarchar(200),
    permissions         nvarchar(max) NOT NULL CHECK (ISJSON(permissions) = 1),
    reconciliation_policy nvarchar(max) NOT NULL DEFAULT '{}' CHECK (ISJSON(reconciliation_policy) = 1),
    granted_at          datetimeoffset NOT NULL DEFAULT sysdatetimeoffset(),
    revoked_at          datetimeoffset,
    CONSTRAINT bank_vault_binding_active_uq UNIQUE (node_id, vault_id, currency)
);
GO

-- permissions is a JSON array; every element must be an allowed verb.
CREATE OR ALTER TRIGGER railsync.bank_vault_binding_perm_guard
    ON railsync.bank_vault_binding AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1 FROM inserted i
        CROSS APPLY OPENJSON(i.permissions) p
        WHERE p.value NOT IN (
            'READ_LEDGER', 'READ_BALANCE', 'RECONCILE',
            'PUBLISH_LEDGER_EVENT', 'REQUEST_POSTING', 'REQUEST_SETTLEMENT'))
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50022, 'railsync.bank_vault_binding permissions contain a disallowed verb', 1;
    END;
END;
GO

IF NOT EXISTS (SELECT 1 FROM sys.extended_properties ep
    JOIN sys.tables t ON ep.major_id = t.object_id
    JOIN sys.schemas s ON t.schema_id = s.schema_id
    WHERE ep.name = N'comment' AND ep.minor_id = 0
      AND s.name = N'railsync' AND t.name = N'bank_shadow_ledger')
EXEC sys.sp_addextendedproperty @name = N'comment', @value = N'Append-only shadow of the bank''s own book. Never a source of balance truth for KoreNet.',
    @level0type = N'SCHEMA', @level0name = N'railsync',
    @level1type = N'TABLE',  @level1name = N'bank_shadow_ledger';
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties ep
    JOIN sys.tables t ON ep.major_id = t.object_id
    JOIN sys.columns c ON c.object_id = t.object_id AND c.column_id = ep.minor_id
    JOIN sys.schemas s ON t.schema_id = s.schema_id
    WHERE ep.name = N'comment' AND s.name = N'railsync'
      AND t.name = N'bank_agent_node' AND c.name = N'credential_reference')
EXEC sys.sp_addextendedproperty @name = N'comment', @value = N'Key Vault secret NAME only. Storing a credential value here is a defect.',
    @level0type = N'SCHEMA', @level0name = N'railsync',
    @level1type = N'TABLE',  @level1name = N'bank_agent_node',
    @level2type = N'COLUMN', @level2name = N'credential_reference';
IF NOT EXISTS (SELECT 1 FROM sys.extended_properties ep
    JOIN sys.indexes ix ON ep.major_id = ix.object_id AND ep.minor_id = ix.index_id
    JOIN sys.tables t ON ix.object_id = t.object_id
    JOIN sys.schemas s ON t.schema_id = s.schema_id
    WHERE ep.name = N'comment' AND s.name = N'railsync'
      AND t.name = N'bank_ledger_sync' AND ix.name = N'bank_ledger_sync_single_posting_uq')
EXEC sys.sp_addextendedproperty @name = N'comment', @value = N'Database-level guarantee that one observed bank event posts to the primary ledger at most once.',
    @level0type = N'SCHEMA', @level0name = N'railsync',
    @level1type = N'TABLE',  @level1name = N'bank_ledger_sync',
    @level2type = N'INDEX',  @level2name = N'bank_ledger_sync_single_posting_uq';
