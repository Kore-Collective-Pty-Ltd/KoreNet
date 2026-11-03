-- 030_bridge_arena_ledgerlive.sql
-- OMEGAFINAL convergence: Continental Bridge, Ledger Live Bridge and Arena
-- persistence. Schemas bridge/arena are created here; ledger, payments,
-- reconciliation and operations already exist (001_schemas.sql).
-- Idempotent: safe to re-apply. All tables use IF OBJECT_ID ... IS NULL and
-- IF NOT EXISTS index guards. No seed data — production rows only.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'bridge')
    EXEC('CREATE SCHEMA [bridge]');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'arena')
    EXEC('CREATE SCHEMA [arena]');
GO

-- ===========================================================================
-- LEDGER LIVE BRIDGE
-- ===========================================================================

-- Canonical LedgerEvent store (§7). Column set matches
-- services/payment-confirmation-fabric/pcf/ledger_store_mssql.py exactly.
-- LedgerEventId unique key is the DB-level idempotency contract (2627/2601
-- surfaced as duplicate, never as error).
IF OBJECT_ID(N'ledger.LedgerEvents', 'U') IS NULL
CREATE TABLE [ledger].[LedgerEvents] (
    [LedgerEventId]          nvarchar(128)   NOT NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    [UETR]                   nvarchar(64)    NULL,
    [InstructionId]          nvarchar(128)   NULL,
    [PaymentId]              nvarchar(128)   NULL,
    [SettlementId]           nvarchar(128)   NULL,
    [ExternalReference]      nvarchar(256)   NULL,
    [KoreId]                 nvarchar(128)   NULL,
    [TenantId]               nvarchar(128)   NULL,
    [InstitutionId]          nvarchar(64)    NULL,
    [AccountId]              nvarchar(128)   NULL,
    [LedgerId]               nvarchar(128)   NULL,
    [LedgerType]             nvarchar(64)    NULL,
    [SourceSystem]           nvarchar(128)   NULL,
    [SourceNode]             nvarchar(128)   NULL,
    [SourceAgent]            nvarchar(128)   NULL,
    [SourceJurisdiction]     nvarchar(64)    NULL,
    [EventType]              nvarchar(128)   NOT NULL,
    [DebitCreditIndicator]   nvarchar(8)     NULL,
    [Currency]               nvarchar(8)     NULL,
    [Asset]                  nvarchar(64)    NULL,
    [Amount]                 decimal(38,8)   NULL,
    [BalanceBefore]          decimal(38,8)   NULL,
    [BalanceAfter]           decimal(38,8)   NULL,
    [AvailableBalance]       decimal(38,8)   NULL,
    [BookedBalance]          decimal(38,8)   NULL,
    [ValueDate]              nvarchar(32)    NULL,
    [BookingDate]            nvarchar(32)    NULL,
    [TransactionTimestamp]   nvarchar(64)    NULL,
    [EventTimestamp]         nvarchar(64)    NULL,
    [ReceivedTimestamp]      nvarchar(64)    NULL,
    [SourceAuthorityLevel]   int             NOT NULL DEFAULT (0),
    [ClaimedAuthorityLevel]  int             NULL,
    [AuthorityBasis]         nvarchar(512)   NULL,
    [Channel]                nvarchar(64)    NULL,
    [SourceId]               nvarchar(128)   NULL,
    [EvidenceType]           nvarchar(64)    NULL,
    [EvidenceReference]      nvarchar(512)   NULL,
    [ReconciliationState]    nvarchar(32)    NULL,
    [ConfirmationState]      nvarchar(32)    NULL,
    [SettlementState]        nvarchar(32)    NULL,
    [FinalityState]          nvarchar(32)    NULL,
    [ConfidenceScore]        float           NULL,
    [RawPayloadReference]    nvarchar(512)   NULL,
    [PayloadHash]            nvarchar(128)   NULL,
    [Signature]              nvarchar(512)   NULL,
    [AuditId]                nvarchar(128)   NULL,
    CONSTRAINT [PK_LedgerEvents] PRIMARY KEY ([LedgerEventId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_LedgerEvents_uetr' AND object_id = OBJECT_ID(N'ledger.LedgerEvents'))
CREATE NONCLUSTERED INDEX [ix_LedgerEvents_uetr]
    ON [ledger].[LedgerEvents] ([UETR]) WHERE [UETR] IS NOT NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_LedgerEvents_payment' AND object_id = OBJECT_ID(N'ledger.LedgerEvents'))
CREATE NONCLUSTERED INDEX [ix_LedgerEvents_payment]
    ON [ledger].[LedgerEvents] ([PaymentId]) WHERE [PaymentId] IS NOT NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_LedgerEvents_correlation' AND object_id = OBJECT_ID(N'ledger.LedgerEvents'))
CREATE NONCLUSTERED INDEX [ix_LedgerEvents_correlation]
    ON [ledger].[LedgerEvents] ([CorrelationId]) WHERE [CorrelationId] IS NOT NULL;
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_LedgerEvents_source_time' AND object_id = OBJECT_ID(N'ledger.LedgerEvents'))
CREATE NONCLUSTERED INDEX [ix_LedgerEvents_source_time]
    ON [ledger].[LedgerEvents] ([InstitutionId], [ReceivedTimestamp]);
GO

-- Registered ledger sources (§8 authority model — the registry of what may
-- attest, at which maximum level, under which hosting class).
IF OBJECT_ID(N'ledger.LedgerSources', 'U') IS NULL
CREATE TABLE [ledger].[LedgerSources] (
    [SourceId]               nvarchar(128)   NOT NULL,
    [InstitutionId]          nvarchar(64)    NOT NULL,
    [Channel]                nvarchar(64)    NOT NULL,
    [Hosting]                nvarchar(32)    NOT NULL,  -- KORENET_HOSTED | BANK_HOSTED
    [MaxAuthorityLevel]      int             NOT NULL,
    [ApprovalRef]            nvarchar(128)   NULL,
    [AttestedUntilUtc]       nvarchar(64)    NULL,
    [RegisteredAtUtc]        nvarchar(64)    NOT NULL,
    [RegisteredBy]           nvarchar(256)   NOT NULL,
    CONSTRAINT [PK_LedgerSources] PRIMARY KEY ([SourceId])
);
GO

-- LedgerTruthDecision persistence (§9) — every decision is evidence-linked
-- and supersession-aware.
IF OBJECT_ID(N'ledger.LedgerTruthDecisions', 'U') IS NULL
CREATE TABLE [ledger].[LedgerTruthDecisions] (
    [DecisionId]             nvarchar(128)   NOT NULL,
    [SubjectKey]             nvarchar(256)   NOT NULL,  -- uetr:X | paymentId:Y | ...
    [CurrentState]           nvarchar(64)    NOT NULL,
    [ObservedState]          nvarchar(64)    NULL,
    [AuthoritativeSource]    nvarchar(128)   NULL,
    [AuthorityLevel]         int             NOT NULL,
    [ConfidenceScore]        float           NULL,
    [FinalityState]          nvarchar(32)    NOT NULL,
    [EvidenceSetJson]        nvarchar(max)   NULL,
    [ConflictsJson]          nvarchar(max)   NULL,
    [OutstandingEvidenceJson] nvarchar(max)  NULL,
    [RecommendedAction]      nvarchar(512)   NULL,
    [SupersedesJson]         nvarchar(max)   NULL,
    [DecidedAtUtc]           nvarchar(64)    NOT NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    CONSTRAINT [PK_LedgerTruthDecisions] PRIMARY KEY ([DecisionId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_LedgerTruthDecisions_subject' AND object_id = OBJECT_ID(N'ledger.LedgerTruthDecisions'))
CREATE NONCLUSTERED INDEX [ix_LedgerTruthDecisions_subject]
    ON [ledger].[LedgerTruthDecisions] ([SubjectKey], [DecidedAtUtc]);
GO

IF OBJECT_ID(N'ledger.LedgerConflicts', 'U') IS NULL
CREATE TABLE [ledger].[LedgerConflicts] (
    [ConflictId]             nvarchar(128)   NOT NULL,
    [SubjectKey]             nvarchar(256)   NOT NULL,
    [DecisionId]             nvarchar(128)   NULL,
    [ConflictType]           nvarchar(64)    NOT NULL,
    [EvidenceAJson]          nvarchar(max)   NULL,
    [EvidenceBJson]          nvarchar(max)   NULL,
    [DetectedAtUtc]          nvarchar(64)    NOT NULL,
    [ResolvedAtUtc]          nvarchar(64)    NULL,
    [Resolution]             nvarchar(512)   NULL,
    CONSTRAINT [PK_LedgerConflicts] PRIMARY KEY ([ConflictId]),
    CONSTRAINT [FK_LedgerConflicts_Decision] FOREIGN KEY ([DecisionId])
        REFERENCES [ledger].[LedgerTruthDecisions] ([DecisionId])
);
GO

-- ===========================================================================
-- RECONCILIATION (§10) + NOSTRO (§11)
-- ===========================================================================

IF OBJECT_ID(N'reconciliation.ReconciliationRuns', 'U') IS NULL
CREATE TABLE [reconciliation].[ReconciliationRuns] (
    [RunId]                  nvarchar(128)   NOT NULL,
    [ScopeJson]              nvarchar(max)   NULL,   -- rails/accounts/currencies covered
    [StartedAtUtc]           nvarchar(64)    NOT NULL,
    [CompletedAtUtc]         nvarchar(64)    NULL,
    [Matched]                int             NOT NULL DEFAULT (0),
    [Unmatched]              int             NOT NULL DEFAULT (0),
    [ProposalsRaised]        int             NOT NULL DEFAULT (0),
    [Exceptions]             int             NOT NULL DEFAULT (0),
    [Status]                 nvarchar(32)    NOT NULL,  -- RUNNING|COMPLETED|FAILED
    [TriggeredBy]            nvarchar(256)   NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    CONSTRAINT [PK_ReconciliationRuns] PRIMARY KEY ([RunId])
);
GO

IF OBJECT_ID(N'reconciliation.ReconciliationItems', 'U') IS NULL
CREATE TABLE [reconciliation].[ReconciliationItems] (
    [ItemId]                 nvarchar(128)   NOT NULL,
    [RunId]                  nvarchar(128)   NOT NULL,
    [SubjectKey]             nvarchar(256)   NOT NULL,
    [ExpectedJson]           nvarchar(max)   NULL,
    [ActualJson]             nvarchar(max)   NULL,
    [MatchTier]              nvarchar(32)    NOT NULL,  -- EXACT|DETERMINISTIC|PARTIAL|PROPOSED|MANUAL|UNMATCHED
    [MatchKey]               nvarchar(256)   NULL,
    [VarianceAmount]         decimal(38,8)   NULL,
    [VarianceCurrency]       nvarchar(8)     NULL,
    [State]                  nvarchar(32)    NOT NULL,
    [ReviewedBy]             nvarchar(256)   NULL,
    [ReviewedAtUtc]          nvarchar(64)    NULL,
    CONSTRAINT [PK_ReconciliationItems] PRIMARY KEY ([ItemId]),
    CONSTRAINT [FK_ReconItems_Run] FOREIGN KEY ([RunId])
        REFERENCES [reconciliation].[ReconciliationRuns] ([RunId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_ReconItems_run_state' AND object_id = OBJECT_ID(N'reconciliation.ReconciliationItems'))
CREATE NONCLUSTERED INDEX [ix_ReconItems_run_state]
    ON [reconciliation].[ReconciliationItems] ([RunId], [State]);
GO

IF OBJECT_ID(N'reconciliation.NostroAccounts', 'U') IS NULL
CREATE TABLE [reconciliation].[NostroAccounts] (
    [NostroAccountId]        nvarchar(128)   NOT NULL,
    [InstitutionId]          nvarchar(64)    NOT NULL,
    [AccountId]              nvarchar(128)   NOT NULL,
    [Currency]               nvarchar(8)     NOT NULL,
    [MaterialityThreshold]   decimal(38,8)   NOT NULL DEFAULT (0),
    [OpeningBalance]         decimal(38,8)   NULL,
    [IntradayBalance]        decimal(38,8)   NULL,
    [AvailableBalance]       decimal(38,8)   NULL,
    [ReservedBalance]        decimal(38,8)   NULL,
    [ClosingBalance]         decimal(38,8)   NULL,
    [LastReconciledAtUtc]    nvarchar(64)    NULL,
    [BreakCount]             int             NOT NULL DEFAULT (0),
    CONSTRAINT [PK_NostroAccounts] PRIMARY KEY ([NostroAccountId]),
    CONSTRAINT [UQ_NostroAccounts_acct_ccy] UNIQUE ([InstitutionId], [AccountId], [Currency])
);
GO

IF OBJECT_ID(N'reconciliation.NostroEntries', 'U') IS NULL
CREATE TABLE [reconciliation].[NostroEntries] (
    [NostroEntryId]          nvarchar(128)   NOT NULL,
    [NostroAccountId]        nvarchar(128)   NOT NULL,
    [EntryType]              nvarchar(16)    NOT NULL,   -- EXPECTED|REPORTED
    [DebitCreditIndicator]   nvarchar(8)     NULL,
    [Amount]                 decimal(38,8)   NOT NULL,
    [Currency]               nvarchar(8)     NOT NULL,
    [ValueDate]              nvarchar(32)    NULL,
    [UETR]                   nvarchar(64)    NULL,
    [ExternalReference]      nvarchar(256)   NULL,
    [MatchedEntryId]         nvarchar(128)   NULL,
    [State]                  nvarchar(32)    NOT NULL,   -- PENDING|MATCHED|UNMATCHED|BREAK
    [RecordedAtUtc]          nvarchar(64)    NOT NULL,
    CONSTRAINT [PK_NostroEntries] PRIMARY KEY ([NostroEntryId]),
    CONSTRAINT [FK_NostroEntries_Account] FOREIGN KEY ([NostroAccountId])
        REFERENCES [reconciliation].[NostroAccounts] ([NostroAccountId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_NostroEntries_account_state' AND object_id = OBJECT_ID(N'reconciliation.NostroEntries'))
CREATE NONCLUSTERED INDEX [ix_NostroEntries_account_state]
    ON [reconciliation].[NostroEntries] ([NostroAccountId], [State]);
GO

-- ===========================================================================
-- CONTINENTAL BRIDGE (§3, §4)
-- ===========================================================================

IF OBJECT_ID(N'bridge.BridgeConnectors', 'U') IS NULL
CREATE TABLE [bridge].[BridgeConnectors] (
    [ConnectorId]            nvarchar(128)   NOT NULL,
    [InstitutionId]          nvarchar(64)    NOT NULL,
    [Template]               nvarchar(64)    NULL,      -- COMMERCIAL_BANK|CENTRAL_BANK|RTGS|ACH|...
    [Transport]              nvarchar(64)    NULL,      -- REST|SOAP|ISO20022|SFTP|SERVICE_BUS|...
    [Hosting]                nvarchar(32)    NOT NULL,  -- KORENET_HOSTED|BANK_HOSTED
    [CapabilitiesJson]       nvarchar(max)   NULL,      -- explicit verb declarations
    [HealthState]            nvarchar(32)    NOT NULL DEFAULT ('UNKNOWN'),
    [ReadinessState]         nvarchar(32)    NOT NULL DEFAULT ('UNKNOWN'),
    [LastHeartbeatUtc]       nvarchar(64)    NULL,
    [CircuitState]           nvarchar(16)    NOT NULL DEFAULT ('CLOSED'),
    [RegisteredAtUtc]        nvarchar(64)    NOT NULL,
    CONSTRAINT [PK_BridgeConnectors] PRIMARY KEY ([ConnectorId])
);
GO

IF OBJECT_ID(N'bridge.BridgeEndpoints', 'U') IS NULL
CREATE TABLE [bridge].[BridgeEndpoints] (
    [EndpointId]             nvarchar(128)   NOT NULL,
    [ConnectorId]            nvarchar(128)   NOT NULL,
    [EndpointKind]           nvarchar(64)    NOT NULL,  -- API|FILE_DROP|QUEUE|RPC
    [Address]                nvarchar(512)   NOT NULL,
    [AuthMethod]             nvarchar(64)    NULL,      -- credential class, never the secret
    [TlsPolicy]              nvarchar(64)    NULL,
    CONSTRAINT [PK_BridgeEndpoints] PRIMARY KEY ([EndpointId]),
    CONSTRAINT [FK_BridgeEndpoints_Connector] FOREIGN KEY ([ConnectorId])
        REFERENCES [bridge].[BridgeConnectors] ([ConnectorId])
);
GO

IF OBJECT_ID(N'bridge.BridgeRoutes', 'U') IS NULL
CREATE TABLE [bridge].[BridgeRoutes] (
    [RouteId]                nvarchar(128)   NOT NULL,
    [Name]                   nvarchar(256)   NULL,
    [FromJurisdiction]       nvarchar(64)    NULL,
    [ToJurisdiction]         nvarchar(64)    NULL,
    [Currency]               nvarchar(8)     NULL,
    [Asset]                  nvarchar(64)    NULL,
    [Rail]                   nvarchar(64)    NULL,
    [SettlementMechanism]    nvarchar(64)    NULL,
    [ConnectorIdsJson]       nvarchar(max)   NULL,
    [PolicyPackRef]          nvarchar(128)   NULL,
    [SlaJson]                nvarchar(max)   NULL,
    [Status]                 nvarchar(32)    NOT NULL DEFAULT ('INACTIVE'),
    CONSTRAINT [PK_BridgeRoutes] PRIMARY KEY ([RouteId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_BridgeRoutes_corridor' AND object_id = OBJECT_ID(N'bridge.BridgeRoutes'))
CREATE NONCLUSTERED INDEX [ix_BridgeRoutes_corridor]
    ON [bridge].[BridgeRoutes] ([FromJurisdiction], [ToJurisdiction], [Currency]);
GO

IF OBJECT_ID(N'bridge.BridgeSessions', 'U') IS NULL
CREATE TABLE [bridge].[BridgeSessions] (
    [SessionId]              nvarchar(128)   NOT NULL,
    [ConnectorId]            nvarchar(128)   NOT NULL,
    [OpenedAtUtc]            nvarchar(64)    NOT NULL,
    [ClosedAtUtc]            nvarchar(64)    NULL,
    [State]                  nvarchar(32)    NOT NULL,  -- OPEN|STALE|CLOSED
    [AuthContextJson]        nvarchar(max)   NULL,      -- metadata only, no secrets
    CONSTRAINT [PK_BridgeSessions] PRIMARY KEY ([SessionId]),
    CONSTRAINT [FK_BridgeSessions_Connector] FOREIGN KEY ([ConnectorId])
        REFERENCES [bridge].[BridgeConnectors] ([ConnectorId])
);
GO

-- BridgeTransactions record routing decisions and instruction lifecycle —
-- a decision record, never a payment instruction itself.
IF OBJECT_ID(N'bridge.BridgeTransactions', 'U') IS NULL
CREATE TABLE [bridge].[BridgeTransactions] (
    [BridgeTransactionId]    nvarchar(128)   NOT NULL,
    [CorrelationId]          nvarchar(128)   NOT NULL,
    [UETR]                   nvarchar(64)    NULL,
    [PaymentId]              nvarchar(128)   NULL,
    [InstructionId]          nvarchar(128)   NULL,
    [RouteId]                nvarchar(128)   NULL,
    [DecisionJson]           nvarchar(max)   NULL,      -- policy engine output
    [State]                  nvarchar(32)    NOT NULL,
    [CreatedAtUtc]           nvarchar(64)    NOT NULL,
    [UpdatedAtUtc]           nvarchar(64)    NOT NULL,
    [RowVersion]             timestamp,
    CONSTRAINT [PK_BridgeTransactions] PRIMARY KEY ([BridgeTransactionId]),
    CONSTRAINT [FK_BridgeTransactions_Route] FOREIGN KEY ([RouteId])
        REFERENCES [bridge].[BridgeRoutes] ([RouteId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_BridgeTransactions_uetr' AND object_id = OBJECT_ID(N'bridge.BridgeTransactions'))
CREATE NONCLUSTERED INDEX [ix_BridgeTransactions_uetr]
    ON [bridge].[BridgeTransactions] ([UETR]) WHERE [UETR] IS NOT NULL;
GO

IF OBJECT_ID(N'bridge.BridgeEvents', 'U') IS NULL
CREATE TABLE [bridge].[BridgeEvents] (
    [BridgeEventId]          nvarchar(128)   NOT NULL,
    [EventName]              nvarchar(128)   NOT NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    [CausationId]            nvarchar(128)   NULL,
    [ConnectorId]            nvarchar(128)   NULL,
    [RouteId]                nvarchar(128)   NULL,
    [PayloadJson]            nvarchar(max)   NULL,
    [EmittedAtUtc]           nvarchar(64)    NOT NULL,
    [DeliveryState]          nvarchar(32)    NOT NULL DEFAULT ('PENDING'),
    CONSTRAINT [PK_BridgeEvents] PRIMARY KEY ([BridgeEventId])
);
GO

-- ===========================================================================
-- ARENA (§14–§18)
-- ===========================================================================

-- Hash-chained audit trail; matches arena/audit.py _MssqlSink columns.
IF OBJECT_ID(N'arena.AuditEvents', 'U') IS NULL
CREATE TABLE [arena].[AuditEvents] (
    [AuditId]                nvarchar(128)   NOT NULL,
    [Seq]                    bigint          NOT NULL,
    [TimestampUtc]           nvarchar(64)    NOT NULL,
    [Actor]                  nvarchar(256)   NOT NULL,
    [Action]                 nvarchar(128)   NOT NULL,
    [Target]                 nvarchar(256)   NULL,
    [Reason]                 nvarchar(1024)  NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    [Outcome]                nvarchar(64)    NOT NULL,
    [DetailJson]             nvarchar(max)   NULL,
    [PrevHash]               nvarchar(64)    NOT NULL,
    [Hash]                   nvarchar(64)    NOT NULL,
    CONSTRAINT [PK_ArenaAuditEvents] PRIMARY KEY ([AuditId]),
    CONSTRAINT [UQ_ArenaAuditEvents_hash] UNIQUE ([Hash])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_ArenaAudit_actor_time' AND object_id = OBJECT_ID(N'arena.AuditEvents'))
CREATE NONCLUSTERED INDEX [ix_ArenaAudit_actor_time]
    ON [arena].[AuditEvents] ([Actor], [TimestampUtc]);
GO

-- Operational cases: exceptions, investigations, incidents, governed
-- proposals. Mirrors arena/cases.py lifecycle.
IF OBJECT_ID(N'arena.Cases', 'U') IS NULL
CREATE TABLE [arena].[Cases] (
    [CaseId]                 nvarchar(64)    NOT NULL,
    [Kind]                   nvarchar(32)    NOT NULL,  -- EXCEPTION|INVESTIGATION|INCIDENT|APPROVAL|GOVERNED_PROPOSAL
    [Title]                  nvarchar(512)   NOT NULL,
    [Status]                 nvarchar(48)    NOT NULL,
    [Severity]               nvarchar(16)    NOT NULL DEFAULT ('MEDIUM'),
    [OpenedBy]               nvarchar(256)   NOT NULL,
    [OpenedAtUtc]            nvarchar(64)    NOT NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    [Assignee]               nvarchar(256)   NULL,
    [DetailJson]             nvarchar(max)   NULL,
    [HistoryJson]            nvarchar(max)   NULL,
    CONSTRAINT [PK_ArenaCases] PRIMARY KEY ([CaseId])
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_ArenaCases_kind_status' AND object_id = OBJECT_ID(N'arena.Cases'))
CREATE NONCLUSTERED INDEX [ix_ArenaCases_kind_status]
    ON [arena].[Cases] ([Kind], [Status]);
GO

-- Durable idempotency/dedup register for operational actions (§26 inbox).
IF OBJECT_ID(N'operations.IdempotencyKeys', 'U') IS NULL
CREATE TABLE [operations].[IdempotencyKeys] (
    [IdempotencyKey]         nvarchar(256)   NOT NULL,
    [Scope]                  nvarchar(128)   NOT NULL,
    [FirstSeenUtc]           nvarchar(64)    NOT NULL,
    [Outcome]                nvarchar(32)    NULL,
    [ResultRef]              nvarchar(256)   NULL,
    CONSTRAINT [PK_IdempotencyKeys] PRIMARY KEY ([Scope], [IdempotencyKey])
);
GO

IF OBJECT_ID(N'operations.Exceptions', 'U') IS NULL
CREATE TABLE [operations].[Exceptions] (
    [ExceptionId]            nvarchar(64)    NOT NULL,
    [Kind]                   nvarchar(64)    NOT NULL,  -- NOSTRO_BREAK|PAYMENT_UNMATCHED|...
    [SubjectKey]             nvarchar(256)   NULL,
    [Severity]               nvarchar(16)    NOT NULL,
    [State]                  nvarchar(32)    NOT NULL DEFAULT ('OPEN'),
    [RaisedAtUtc]            nvarchar(64)    NOT NULL,
    [RaisedBy]               nvarchar(256)   NOT NULL,
    [ResolvedAtUtc]          nvarchar(64)    NULL,
    [CorrelationId]          nvarchar(128)   NULL,
    [DetailJson]             nvarchar(max)   NULL,
    CONSTRAINT [PK_OperationsExceptions] PRIMARY KEY ([ExceptionId])
);
GO

IF OBJECT_ID(N'operations.SlaMonitors', 'U') IS NULL
CREATE TABLE [operations].[SlaMonitors] (
    [SlaId]                  nvarchar(128)   NOT NULL,
    [Scope]                  nvarchar(32)    NOT NULL,  -- payment|rail|connector|institution|jurisdiction|currency
    [ScopeKey]               nvarchar(128)   NULL,
    [Name]                   nvarchar(256)   NOT NULL,
    [BudgetSeconds]          int             NOT NULL,
    [Dimension]              nvarchar(64)    NOT NULL,
    [Active]                 bit             NOT NULL DEFAULT (1),
    CONSTRAINT [PK_SlaMonitors] PRIMARY KEY ([SlaId])
);
GO

IF OBJECT_ID(N'operations.SlaBreaches', 'U') IS NULL
CREATE TABLE [operations].[SlaBreaches] (
    [BreachId]               nvarchar(64)    NOT NULL,
    [SlaId]                  nvarchar(128)   NOT NULL,
    [SubjectKey]             nvarchar(256)   NOT NULL,
    [ElapsedSeconds]         int             NOT NULL,
    [BudgetSeconds]          int             NOT NULL,
    [BreachedAtUtc]          nvarchar(64)    NOT NULL,
    [CaseId]                 nvarchar(64)    NULL,
    CONSTRAINT [PK_SlaBreaches] PRIMARY KEY ([BreachId]),
    CONSTRAINT [FK_SlaBreaches_Monitor] FOREIGN KEY ([SlaId])
        REFERENCES [operations].[SlaMonitors] ([SlaId]),
    CONSTRAINT [FK_SlaBreaches_Case] FOREIGN KEY ([CaseId])
        REFERENCES [arena].[Cases] ([CaseId])
);
GO
