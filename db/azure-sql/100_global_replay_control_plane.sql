-- ============================================================================
-- Global Replay Control Plane — MSSQL schema (Azure SQL / SQL Server)
-- Target: korenet-sql-san-prod / KoreNetProd
--
-- The KoreNetProd database already carries authoritative domain tables:
--   payments.payment_instructions      -> SettlementInstructions
--   ledger.ledger_entries              -> LedgerEntries
--   ledger.LedgerEvents                -> LedgerEvents (richer shape)
--   settlement.settlement_confirmation -> PaymentConfirmations
--   finality.payment_finality          -> UniversalSettlementFinality
-- This DDL therefore CREATES the missing control-plane tables under replay./
-- qgm./settlement./ledger. and exposes the mandated canonical surface as
-- compatibility views (replay.v_*) — it never alters or overwrites existing
-- financial state. All new evidence tables are append-only by contract.
-- ============================================================================

SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'replay')
    EXEC(N'CREATE SCHEMA [replay] AUTHORIZATION [dbo]');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'qgm')
    EXEC(N'CREATE SCHEMA [qgm] AUTHORIZATION [dbo]');
GO

-- ----------------------------------------------------------------------------
-- Run control
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'replay.GlobalReplayRuns', N'U') IS NULL
CREATE TABLE replay.GlobalReplayRuns (
    GlobalReplayRunId        NVARCHAR(64)   NOT NULL,
    InitiatedAt              DATETIME2(7)   NOT NULL,
    Environment              NVARCHAR(64)   NOT NULL,
    RepositoryCommit         NVARCHAR(64)   NULL,
    DeploymentVersion        NVARCHAR(64)   NULL,
    GenesisBlockVersion      NVARCHAR(64)   NULL,
    CutoffTimestamp          DATETIME2(7)   NOT NULL,
    RequestedScope           NVARCHAR(1024) NOT NULL,
    Operator                 NVARCHAR(256)  NOT NULL,
    Reason                   NVARCHAR(1024) NOT NULL,
    DesiredStateManifestVersion NVARCHAR(64) NULL,
    Status                   NVARCHAR(32)   NOT NULL DEFAULT N'OPEN',
    CompletedAt              DATETIME2(7)   NULL,
    CONSTRAINT PK_GlobalReplayRuns PRIMARY KEY (GlobalReplayRunId)
);
GO

IF OBJECT_ID(N'replay.GlobalReplayCandidates', N'U') IS NULL
CREATE TABLE replay.GlobalReplayCandidates (
    CandidateId              BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NOT NULL,
    DealId                   NVARCHAR(128)  NULL,
    PaymentId                NVARCHAR(128)  NULL,
    SettlementId             NVARCHAR(128)  NULL,
    UETR                     NVARCHAR(64)   NULL,
    CorrelationId            NVARCHAR(128)  NULL,
    ExternalReference        NVARCHAR(256)  NULL,
    Amount                   DECIMAL(38,10) NULL,
    Currency                 NCHAR(3)       NULL,
    Beneficiary              NVARCHAR(256)  NULL,
    ValueDate                DATE           NULL,
    DiscoveredVia            NVARCHAR(64)   NOT NULL,
    SourceArtifactPath       NVARCHAR(1024) NULL,
    SourceArtifactHash       CHAR(64)       NULL,
    Classification           NVARCHAR(40)   NOT NULL DEFAULT N'UNKNOWN',
    ActionDecision           NVARCHAR(40)   NOT NULL DEFAULT N'NONE',
    Quarantined              BIT            NOT NULL DEFAULT 0,
    ClassifiedAt             DATETIME2(7)   NULL,
    CONSTRAINT PK_GlobalReplayCandidates PRIMARY KEY (CandidateId),
    CONSTRAINT FK_Candidates_Run FOREIGN KEY (GlobalReplayRunId)
        REFERENCES replay.GlobalReplayRuns (GlobalReplayRunId)
);
GO
CREATE INDEX IX_Candidates_DealId        ON replay.GlobalReplayCandidates (DealId);
CREATE INDEX IX_Candidates_PaymentId     ON replay.GlobalReplayCandidates (PaymentId);
CREATE INDEX IX_Candidates_SettlementId  ON replay.GlobalReplayCandidates (SettlementId);
CREATE INDEX IX_Candidates_UETR          ON replay.GlobalReplayCandidates (UETR);
CREATE INDEX IX_Candidates_CorrelationId ON replay.GlobalReplayCandidates (CorrelationId);
CREATE INDEX IX_Candidates_ExternalRef   ON replay.GlobalReplayCandidates (ExternalReference);
CREATE INDEX IX_Candidates_Run_Class     ON replay.GlobalReplayCandidates (GlobalReplayRunId, Classification);
GO

-- ----------------------------------------------------------------------------
-- Settlement attempts & state history (new — no existing counterpart)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'settlement.SettlementAttempts', N'U') IS NULL
CREATE TABLE settlement.SettlementAttempts (
    ReplayAttemptId          NVARCHAR(64)   NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NOT NULL,
    OriginalInstructionId    NVARCHAR(128)  NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    NewUETR                  NVARCHAR(64)   NULL,
    OriginalUETR             NVARCHAR(64)   NULL,
    AttemptKind              NVARCHAR(32)   NOT NULL,
    AttemptStatus            NVARCHAR(32)   NOT NULL,
    GateApprovals            NVARCHAR(MAX)  NULL,
    InitiatedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CompletedAt              DATETIME2(7)   NULL,
    CONSTRAINT PK_SettlementAttempts PRIMARY KEY (ReplayAttemptId)
);
GO
CREATE INDEX IX_Attempts_Run   ON settlement.SettlementAttempts (GlobalReplayRunId);
CREATE INDEX IX_Attempts_Instr ON settlement.SettlementAttempts (SettlementInstructionId);
GO

IF OBJECT_ID(N'settlement.SettlementStateHistory', N'U') IS NULL
CREATE TABLE settlement.SettlementStateHistory (   -- append-only
    StateHistoryId           BIGINT IDENTITY(1,1) NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    FromState                NVARCHAR(40)   NULL,
    ToState                  NVARCHAR(40)   NOT NULL,
    EvidenceRef              NVARCHAR(256)  NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_SettlementStateHistory PRIMARY KEY (StateHistoryId)
);
GO
CREATE INDEX IX_StateHistory_Instr ON settlement.SettlementStateHistory (SettlementInstructionId);
GO

-- ----------------------------------------------------------------------------
-- Nostro reconciliation findings (new)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'settlement.NostroReconciliation', N'U') IS NULL
CREATE TABLE settlement.NostroReconciliation (   -- append-only
    NostroReconId            BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NULL,
    NostroReference          NVARCHAR(256)  NULL,
    VostroReference          NVARCHAR(256)  NULL,
    DebitAmount              DECIMAL(38,10) NULL,
    CreditAmount             DECIMAL(38,10) NULL,
    Currency                 NCHAR(3)       NULL,
    ValueDate                DATE           NULL,
    MatchStatus              NVARCHAR(40)   NOT NULL,
    EvidenceRef              NVARCHAR(256)  NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_NostroReconciliation PRIMARY KEY (NostroReconId)
);
GO
CREATE INDEX IX_NostroRecon_Run   ON settlement.NostroReconciliation (GlobalReplayRunId);
CREATE INDEX IX_NostroRecon_Instr ON settlement.NostroReconciliation (SettlementInstructionId);
GO

-- ----------------------------------------------------------------------------
-- Destination evidence (new — provenance-labelled append-only)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'settlement.DestinationEvidence', N'U') IS NULL
CREATE TABLE settlement.DestinationEvidence (   -- append-only
    DestinationEvidenceId    BIGINT IDENTITY(1,1) NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    Provenance               NVARCHAR(40)   NOT NULL,
    EvidenceType             NVARCHAR(64)   NOT NULL,
    DestinationPostingReference NVARCHAR(256) NULL,
    BankPostingReference     NVARCHAR(256)  NULL,
    PaymentConfirmationReference NVARCHAR(256) NULL,
    EvidenceHash             CHAR(64)       NOT NULL,
    SourceArtifactPath       NVARCHAR(1024) NULL,
    OccurredAt               DATETIME2(7)   NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_DestinationEvidence PRIMARY KEY (DestinationEvidenceId)
);
GO
CREATE INDEX IX_DestEvidence_Instr ON settlement.DestinationEvidence (SettlementInstructionId);
GO

-- ----------------------------------------------------------------------------
-- Ledger reconciliation findings (new)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'ledger.LedgerReconciliation', N'U') IS NULL
CREATE TABLE ledger.LedgerReconciliation (   -- append-only
    ReconciliationId         BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NULL,
    LedgerA                  NVARCHAR(64)   NOT NULL,
    LedgerB                  NVARCHAR(64)   NOT NULL,
    Finding                  NVARCHAR(64)   NOT NULL,
    Detail                   NVARCHAR(MAX)  NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_LedgerReconciliation PRIMARY KEY (ReconciliationId)
);
GO
CREATE INDEX IX_LedgerRecon_Run ON ledger.LedgerReconciliation (GlobalReplayRunId);
GO

-- ----------------------------------------------------------------------------
-- QGM anchors — append-only, hash-chained (new)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'qgm.QGMAnchors', N'U') IS NULL
CREATE TABLE qgm.QGMAnchors (   -- append-only; never UPDATE/DELETE
    QGMAnchorId              NVARCHAR(128)  NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    ReplayAttemptId          NVARCHAR(64)   NULL,
    OriginalDealId           NVARCHAR(128)  NULL,
    OriginalPaymentId        NVARCHAR(128)  NULL,
    OriginalSettlementId     NVARCHAR(128)  NULL,
    PreviousAnchorId         NVARCHAR(128)  NULL,
    PreviousAnchorHash       CHAR(64)       NULL,
    SourceLedgerHash         CHAR(64)       NULL,
    DestinationEvidenceHash  CHAR(64)       NULL,
    UniversalSettlementFinalityHash CHAR(64) NULL,
    ReconciliationHash       CHAR(64)       NULL,
    CurrentFinalState        NVARCHAR(40)   NOT NULL,
    AnchorHash               CHAR(64)       NOT NULL,
    AnchoredAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_QGMAnchors PRIMARY KEY (QGMAnchorId)
);
GO
CREATE UNIQUE INDEX UX_QGMAnchors_Hash ON qgm.QGMAnchors (AnchorHash);
CREATE INDEX IX_QGMAnchors_Run         ON qgm.QGMAnchors (GlobalReplayRunId);
GO

IF OBJECT_ID(N'qgm.QGMAnchorLinks', N'U') IS NULL
CREATE TABLE qgm.QGMAnchorLinks (   -- append-only lineage edges
    QGMAnchorLinkId          BIGINT IDENTITY(1,1) NOT NULL,
    QGMAnchorId              NVARCHAR(128)  NOT NULL,
    PreviousAnchorId         NVARCHAR(128)  NOT NULL,
    LinkKind                 NVARCHAR(40)   NOT NULL,
    CreatedAt                DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_QGMAnchorLinks PRIMARY KEY (QGMAnchorLinkId),
    CONSTRAINT FK_AnchorLinks_New FOREIGN KEY (QGMAnchorId)
        REFERENCES qgm.QGMAnchors (QGMAnchorId),
    CONSTRAINT FK_AnchorLinks_Prev FOREIGN KEY (PreviousAnchorId)
        REFERENCES qgm.QGMAnchors (QGMAnchorId)
);
GO
CREATE UNIQUE INDEX UX_AnchorLinks ON qgm.QGMAnchorLinks (QGMAnchorId, PreviousAnchorId, LinkKind);
GO

-- ----------------------------------------------------------------------------
-- Exceptions, idempotency, desired state, deployment & audit evidence
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'replay.ExceptionCases', N'U') IS NULL
CREATE TABLE replay.ExceptionCases (
    ExceptionCaseId          BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NULL,
    Owner                    NVARCHAR(256)  NULL,
    Reason                   NVARCHAR(1024) NOT NULL,
    Evidence                 NVARCHAR(MAX)  NULL,
    RecommendedAction        NVARCHAR(1024) NULL,
    SystemsAffected          NVARCHAR(1024) NULL,
    FinancialExposure        DECIMAL(38,10) NULL,
    ExposureCurrency         NCHAR(3)       NULL,
    NextAction               NVARCHAR(1024) NULL,
    Status                   NVARCHAR(32)   NOT NULL DEFAULT N'OPEN',
    CreatedAt                DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_ExceptionCases PRIMARY KEY (ExceptionCaseId)
);
GO
CREATE INDEX IX_Exceptions_Run ON replay.ExceptionCases (GlobalReplayRunId);
GO

IF OBJECT_ID(N'replay.IdempotencyRegistry', N'U') IS NULL
CREATE TABLE replay.IdempotencyRegistry (
    IdempotencyKey           NVARCHAR(256)  NOT NULL,
    RequestHash              CHAR(64)       NOT NULL,
    SettlementInstructionId  NVARCHAR(128)  NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    FirstSeenAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_IdempotencyRegistry PRIMARY KEY (IdempotencyKey)
);
GO

IF OBJECT_ID(N'replay.DesiredStateManifest', N'U') IS NULL
CREATE TABLE replay.DesiredStateManifest (
    DesiredStateManifestVersion NVARCHAR(64) NOT NULL,
    ComponentKind            NVARCHAR(64)   NOT NULL,
    ComponentName            NVARCHAR(256)  NOT NULL,
    DesiredSpec              NVARCHAR(MAX)  NOT NULL,
    DriftStatus              NVARCHAR(32)   NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_DesiredStateManifest PRIMARY KEY (DesiredStateManifestVersion, ComponentKind, ComponentName)
);
GO

IF OBJECT_ID(N'replay.DeploymentEvidence', N'U') IS NULL
CREATE TABLE replay.DeploymentEvidence (   -- append-only
    DeploymentEvidenceId     BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    RunbookId                NVARCHAR(128)  NULL,
    Wave                     NVARCHAR(32)   NULL,
    Status                   NVARCHAR(32)   NOT NULL,
    EvidenceRef              NVARCHAR(1024) NULL,
    EvidenceHash             CHAR(64)       NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_DeploymentEvidence PRIMARY KEY (DeploymentEvidenceId)
);
GO
CREATE INDEX IX_DeployEvidence_Run ON replay.DeploymentEvidence (GlobalReplayRunId);
GO

IF OBJECT_ID(N'replay.AuditEvidence', N'U') IS NULL
CREATE TABLE replay.AuditEvidence (   -- append-only
    AuditEvidenceId          BIGINT IDENTITY(1,1) NOT NULL,
    GlobalReplayRunId        NVARCHAR(64)   NULL,
    Kind                     NVARCHAR(64)   NOT NULL,
    Reference                NVARCHAR(1024) NOT NULL,
    EvidenceHash             CHAR(64)       NOT NULL,
    RecordedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_AuditEvidence PRIMARY KEY (AuditEvidenceId)
);
GO
CREATE INDEX IX_AuditEvidence_Run ON replay.AuditEvidence (GlobalReplayRunId);
GO

-- ----------------------------------------------------------------------------
-- Canonical mandated surface over existing authoritative tables (read-only views)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'replay.v_SettlementInstructions', N'V') IS NULL
EXEC(N'CREATE VIEW replay.v_SettlementInstructions AS
SELECT CAST(instruction_pk AS NVARCHAR(128)) AS SettlementInstructionId,
       kore_id          AS DealId,
       instruction_id   AS PaymentId,
       NULL             AS SettlementId,
       NULL             AS OriginalInstructionId,
       CAST(uetr AS NVARCHAR(64)) AS UETR,
       correlation_id   AS CorrelationId,
       external_reference AS ExternalReference,
       amount, currency,
       creditor_name    AS Beneficiary,
       value_date       AS ValueDate,
       idempotency_key  AS IdempotencyKey,
       status           AS Status,
       created_at       AS CreatedAt
FROM payments.payment_instructions');
GO

IF OBJECT_ID(N'replay.v_LedgerEntries', N'V') IS NULL
EXEC(N'CREATE VIEW replay.v_LedgerEntries AS
SELECT CAST(entry_id AS NVARCHAR(128)) AS LedgerEntryId,
       account_id    AS LedgerName,
       transaction_id AS SettlementInstructionId,
       kore_id       AS DealId,
       reference_id  AS PaymentId,
       NULL          AS UETR,
       entry_type    AS Direction,
       CAST(amount_cents AS DECIMAL(38,10)) / 100.0 AS Amount,
       currency,
       vault_id      AS AccountRef,
       created_at    AS PostedAt
FROM ledger.ledger_entries');
GO

IF OBJECT_ID(N'replay.v_LedgerEvents', N'V') IS NULL
EXEC(N'CREATE VIEW replay.v_LedgerEvents AS
SELECT LedgerEventId, CorrelationId, UETR, InstructionId, PaymentId,
       SettlementId, ExternalReference, KoreId, EventType, EventTimestamp,
       EvidenceType, EvidenceReference, ReconciliationState, ConfirmationState
FROM ledger.LedgerEvents');
GO

IF OBJECT_ID(N'replay.v_PaymentConfirmations', N'V') IS NULL
EXEC(N'CREATE VIEW replay.v_PaymentConfirmations AS
SELECT id             AS PaymentConfirmationId,
       payment_id     AS SettlementInstructionId,
       status         AS Status,
       clearing_system AS ClearingSystem,
       clearing_ref   AS PaymentConfirmationReference,
       confirmed_at   AS ConfirmedAt,
       source         AS Source,
       raw_payload_hash AS EvidenceHash
FROM settlement.settlement_confirmation');
GO

IF OBJECT_ID(N'replay.v_UniversalSettlementFinality', N'V') IS NULL
EXEC(N'CREATE VIEW replay.v_UniversalSettlementFinality AS
SELECT CAST(id AS NVARCHAR(128)) AS UniversalSettlementFinalityId,
       kore_id         AS DealId,
       uetr            AS UETR,
       current_state   AS FinalityState,
       settlement_reference AS SettlementId,
       interbank_settled, nostro_confirmed, treasury_booked, gl_posted,
       subledger_posted, state_entered_at AS AchievedAt
FROM finality.payment_finality');
GO
