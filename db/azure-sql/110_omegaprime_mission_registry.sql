-- ============================================================================
-- OmegaPrime — Prime Continuity Kernel + Mission Registry — MSSQL schema
-- (Azure SQL / SQL Server). Target: korenet-sql-san-prod / KoreNetProd.
--
-- Wave 001 of the KoreNet OmegaPrime program. This DDL CREATES two schemas:
--
--   missions.*  — OmegaPrime Mission Registry: authoritative, durable mission
--                 records, lifecycle state machine, approvals, evidence and
--                 append-only state history.
--
--   prime.*     — Prime Continuity Kernel: durable work queue, worker leases
--                 with fencing tokens, checkpoints, retry/dead-letter and an
--                 append-only audit trail. This is the persistence layer that
--                 lets engineering work survive the death of the process (or
--                 the interactive session) that created it.
--
-- Doctrine (AGENTS.md / shadow-mode-governance):
--   * append-only history/audit — never UPDATE/DELETE audit or history rows
--   * no financial state is created or altered by this script
--   * idempotent — every CREATE is guarded; re-running is a no-op
--   * the registry records approvals; it never grants authority by itself
-- ============================================================================

SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'missions')
    EXEC(N'CREATE SCHEMA [missions] AUTHORIZATION [dbo]');
GO
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'prime')
    EXEC(N'CREATE SCHEMA [prime] AUTHORIZATION [dbo]');
GO

-- ----------------------------------------------------------------------------
-- Programs — top-level containers (e.g. KORENET-OMEGAPRIME)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.Programs', N'U') IS NULL
CREATE TABLE missions.Programs (
    ProgramId               NVARCHAR(64)   NOT NULL,
    ProgramName             NVARCHAR(256)  NOT NULL,
    Description             NVARCHAR(MAX)  NULL,
    AccountableOwner        NVARCHAR(256)  NOT NULL,
    Status                  NVARCHAR(32)   NOT NULL DEFAULT N'ACTIVE',
    CreatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Programs PRIMARY KEY (ProgramId)
);
GO

-- ----------------------------------------------------------------------------
-- Missions — the authoritative durable mission record (directive §4.2)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.Missions', N'U') IS NULL
CREATE TABLE missions.Missions (
    MissionId               NVARCHAR(64)   NOT NULL,
    ProgramId               NVARCHAR(64)   NOT NULL,
    ParentMissionId         NVARCHAR(64)   NULL,
    MissionType             NVARCHAR(64)   NOT NULL,          -- engineering | infrastructure | training | certification | operational | arena | life | discovery
    MissionName             NVARCHAR(256)  NOT NULL,
    Description             NVARCHAR(MAX)  NULL,
    RequestedBy             NVARCHAR(256)  NOT NULL,
    AccountableOwner        NVARCHAR(256)  NOT NULL,
    AssignedAgent           NVARCHAR(128)  NULL,
    AssignedFleet           NVARCHAR(128)  NULL,
    Priority                INT            NOT NULL DEFAULT 50,
    RiskClassification      NVARCHAR(32)   NOT NULL DEFAULT N'LOW',   -- LOW | MEDIUM | HIGH | CRITICAL | FINANCIAL | GOVERNANCE
    Jurisdiction            NVARCHAR(64)   NULL,
    CurrentState            NVARCHAR(MAX)  NULL,              -- free-text observed state
    DesiredState            NVARCHAR(MAX)  NULL,              -- free-text target state
    ExecutionPlan           NVARCHAR(MAX)  NULL,              -- JSON
    AcceptanceCriteria      NVARCHAR(MAX)  NULL,              -- JSON
    ApprovalRequirements    NVARCHAR(MAX)  NULL,              -- JSON: who must approve which transitions
    Budget                  DECIMAL(18,4)  NULL,
    ResourceLimits          NVARCHAR(MAX)  NULL,              -- JSON: quotas, cost ceilings
    [Checkpoint]            NVARCHAR(MAX)  NULL,              -- latest durable checkpoint snapshot (JSON)
    CertificationRequirements NVARCHAR(MAX) NULL,             -- JSON
    ExecutionStatus         NVARCHAR(40)   NOT NULL DEFAULT N'PROPOSED',
    CreatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    StartedAt               DATETIME2(7)   NULL,
    UpdatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CompletedAt             DATETIME2(7)   NULL,
    VerifiedAt              DATETIME2(7)   NULL,
    CONSTRAINT PK_Missions PRIMARY KEY (MissionId),
    CONSTRAINT FK_Missions_Program FOREIGN KEY (ProgramId)
        REFERENCES missions.Programs (ProgramId),
    CONSTRAINT FK_Missions_Parent FOREIGN KEY (ParentMissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Missions_Program' AND object_id=OBJECT_ID(N'missions.Missions'))
    CREATE INDEX IX_Missions_Program   ON missions.Missions (ProgramId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Missions_Status' AND object_id=OBJECT_ID(N'missions.Missions'))
    CREATE INDEX IX_Missions_Status    ON missions.Missions (ExecutionStatus);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Missions_Owner' AND object_id=OBJECT_ID(N'missions.Missions'))
    CREATE INDEX IX_Missions_Owner     ON missions.Missions (AccountableOwner);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Missions_Assigned' AND object_id=OBJECT_ID(N'missions.Missions'))
    CREATE INDEX IX_Missions_Assigned  ON missions.Missions (AssignedAgent);
GO

-- ----------------------------------------------------------------------------
-- Mission dependencies (many-to-many, replaces a JSON blob on the row)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.MissionDependencies', N'U') IS NULL
CREATE TABLE missions.MissionDependencies (
    MissionId               NVARCHAR(64)   NOT NULL,
    DependsOnMissionId      NVARCHAR(64)   NOT NULL,
    CreatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_MissionDependencies PRIMARY KEY (MissionId, DependsOnMissionId),
    CONSTRAINT FK_Dep_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId),
    CONSTRAINT FK_Dep_DependsOn FOREIGN KEY (DependsOnMissionId)
        REFERENCES missions.Missions (MissionId)
);
GO

-- ----------------------------------------------------------------------------
-- Lifecycle state machine — transitions are data, so policy is auditable and
-- extensible without code changes.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.AllowedTransitions', N'U') IS NULL
CREATE TABLE missions.AllowedTransitions (
    FromStatus              NVARCHAR(40)   NOT NULL,
    ToStatus                NVARCHAR(40)   NOT NULL,
    RequiresApproval        BIT            NOT NULL DEFAULT 0,
    CONSTRAINT PK_AllowedTransitions PRIMARY KEY (FromStatus, ToStatus)
);
GO

IF NOT EXISTS (SELECT 1 FROM missions.AllowedTransitions)
BEGIN
    INSERT INTO missions.AllowedTransitions (FromStatus, ToStatus, RequiresApproval) VALUES
    (N'PROPOSED',    N'VALIDATED',    0),
    (N'PROPOSED',    N'CANCELLED',    0),
    (N'VALIDATED',   N'APPROVED',     1),   -- approval is the gate
    (N'VALIDATED',   N'CANCELLED',    0),
    (N'APPROVED',    N'QUEUED',       0),
    (N'QUEUED',      N'ASSIGNED',     0),
    (N'ASSIGNED',    N'EXECUTING',    0),
    (N'EXECUTING',   N'TESTING',      0),
    (N'EXECUTING',   N'BLOCKED',      0),
    (N'EXECUTING',   N'FAILED',       0),
    (N'EXECUTING',   N'PAUSED',       0),
    (N'EXECUTING',   N'AWAITING_EXTERNAL_DEPENDENCY', 0),
    (N'TESTING',     N'VERIFIED',     0),
    (N'TESTING',     N'FAILED',       0),
    (N'TESTING',     N'BLOCKED',      0),
    (N'VERIFIED',    N'COMPLETED',    0),
    (N'FAILED',      N'QUEUED',       0),   -- retry path re-enters the queue
    (N'FAILED',      N'ROLLED_BACK',  1),   -- rollback is a recorded decision
    (N'BLOCKED',     N'QUEUED',       1),   -- unblocking requires authorization
    (N'BLOCKED',     N'CANCELLED',    1),
    (N'PAUSED',      N'EXECUTING',    0),
    (N'PAUSED',      N'CANCELLED',    0),
    (N'AWAITING_EXTERNAL_DEPENDENCY', N'EXECUTING', 0),
    (N'AWAITING_EXTERNAL_DEPENDENCY', N'BLOCKED',   0),
    (N'ANY',         N'AWAITING_APPROVAL',  0),
    (N'AWAITING_APPROVAL', N'APPROVED',     1),
    (N'AWAITING_APPROVAL', N'CANCELLED',    0);
END
GO

-- ----------------------------------------------------------------------------
-- Append-only state history — every transition lands here. Never updated.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.MissionStateHistory', N'U') IS NULL
CREATE TABLE missions.MissionStateHistory (
    StateHistoryId          BIGINT IDENTITY(1,1) NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    FromStatus              NVARCHAR(40)   NULL,
    ToStatus                NVARCHAR(40)   NOT NULL,
    Actor                   NVARCHAR(256)  NOT NULL,
    Reason                  NVARCHAR(1024) NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_MissionStateHistory PRIMARY KEY (StateHistoryId),
    CONSTRAINT FK_History_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_MissionHistory_Mission' AND object_id=OBJECT_ID(N'missions.MissionStateHistory'))
    CREATE INDEX IX_MissionHistory_Mission ON missions.MissionStateHistory (MissionId);
GO

-- ----------------------------------------------------------------------------
-- Approvals — append-only. An approval row records WHO authorized WHAT; it does
-- not itself confer authority (the human/runbook gate does).
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.MissionApprovals', N'U') IS NULL
CREATE TABLE missions.MissionApprovals (
    ApprovalId              BIGINT IDENTITY(1,1) NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    ApprovedBy              NVARCHAR(256)  NOT NULL,
    ApprovalReference       NVARCHAR(256)  NOT NULL,   -- runbook id, PNR ref, ticket, signed envelope hash
    Scope                   NVARCHAR(256)  NULL,       -- what the approval covers
    CorrelationId           NVARCHAR(128)  NOT NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_MissionApprovals PRIMARY KEY (ApprovalId),
    CONSTRAINT FK_Approvals_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO

-- ----------------------------------------------------------------------------
-- Evidence / incident / case references — append-only pointers to proof.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.MissionReferences', N'U') IS NULL
CREATE TABLE missions.MissionReferences (
    ReferenceId             BIGINT IDENTITY(1,1) NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    ReferenceKind           NVARCHAR(32)   NOT NULL,   -- EVIDENCE | INCIDENT | CASE
    ReferenceUri            NVARCHAR(1024) NOT NULL,
    Description             NVARCHAR(1024) NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_MissionReferences PRIMARY KEY (ReferenceId),
    CONSTRAINT FK_Refs_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_MissionRefs_Mission' AND object_id=OBJECT_ID(N'missions.MissionReferences'))
    CREATE INDEX IX_MissionRefs_Mission ON missions.MissionReferences (MissionId, ReferenceKind);
GO

-- ============================================================================
-- PRIME CONTINUITY KERNEL
-- ============================================================================

-- ----------------------------------------------------------------------------
-- Work items — the durable queue. Lease columns live on the row so lease
-- acquisition is a single atomic UPDATE ... OUTPUT (no separate lock table).
-- IdempotencyKey is unique: re-enqueueing the same logical work returns the
-- existing row — this is the duplicate-execution guard.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.WorkItems', N'U') IS NULL
CREATE TABLE prime.WorkItems (
    WorkItemId              NVARCHAR(64)   NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    WorkType                NVARCHAR(64)   NOT NULL,   -- handler key: diagnostics | verify | artifact | build | deploy-proposal | ...
    Payload                 NVARCHAR(MAX)  NOT NULL,   -- JSON
    IdempotencyKey          NVARCHAR(256)  NOT NULL,
    Status                  NVARCHAR(32)   NOT NULL DEFAULT N'QUEUED', -- QUEUED|LEASED|COMPLETED|FAILED|DEAD_LETTERED|CANCELLED
    Priority                INT            NOT NULL DEFAULT 50,
    Attempts                INT            NOT NULL DEFAULT 0,
    MaxAttempts             INT            NOT NULL DEFAULT 5,
    LeaseOwner              NVARCHAR(128)  NULL,
    LeaseExpiresAt          DATETIME2(7)   NULL,
    FencingToken            BIGINT         NOT NULL DEFAULT 0,   -- monotonic; stale workers are rejected
    Result                  NVARCHAR(MAX)  NULL,
    LastError               NVARCHAR(MAX)  NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    CreatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CompletedAt             DATETIME2(7)   NULL,
    CONSTRAINT PK_WorkItems PRIMARY KEY (WorkItemId),
    CONSTRAINT UQ_WorkItems_Idempotency UNIQUE (IdempotencyKey),
    CONSTRAINT FK_WorkItems_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_WorkItems_Status_Priority' AND object_id=OBJECT_ID(N'prime.WorkItems'))
    CREATE INDEX IX_WorkItems_Status_Priority ON prime.WorkItems (Status, Priority, CreatedAt);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_WorkItems_Mission' AND object_id=OBJECT_ID(N'prime.WorkItems'))
    CREATE INDEX IX_WorkItems_Mission         ON prime.WorkItems (MissionId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_WorkItems_Lease' AND object_id=OBJECT_ID(N'prime.WorkItems'))
    CREATE INDEX IX_WorkItems_Lease           ON prime.WorkItems (Status, LeaseExpiresAt);
GO

-- ----------------------------------------------------------------------------
-- Workers — registered executors with heartbeats. A dead worker is one whose
-- heartbeat is older than its lease window; the recovery sweep requeues its
-- items.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.Workers', N'U') IS NULL
CREATE TABLE prime.Workers (
    WorkerId                NVARCHAR(128)  NOT NULL,
    WorkerKind              NVARCHAR(64)   NOT NULL DEFAULT N'engineering',
    Host                    NVARCHAR(256)  NULL,
    Version                 NVARCHAR(64)   NULL,
    CapabilityTags          NVARCHAR(MAX)  NULL,        -- JSON array
    Status                  NVARCHAR(32)   NOT NULL DEFAULT N'ACTIVE',
    RegisteredAt            DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    LastHeartbeatAt         DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Workers PRIMARY KEY (WorkerId)
);
GO

-- ----------------------------------------------------------------------------
-- Checkpoints — append-only per (WorkItemId, Seq). Latest row wins; a restarted
-- worker resumes from the highest Seq.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.Checkpoints', N'U') IS NULL
CREATE TABLE prime.Checkpoints (
    CheckpointId            BIGINT IDENTITY(1,1) NOT NULL,
    WorkItemId              NVARCHAR(64)   NOT NULL,
    Seq                     BIGINT         NOT NULL,
    StateJson               NVARCHAR(MAX)  NOT NULL,
    WrittenBy               NVARCHAR(128)  NOT NULL,
    FencingToken            BIGINT         NOT NULL,   -- rejects writes from stale leases
    WrittenAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Checkpoints PRIMARY KEY (CheckpointId),
    CONSTRAINT UQ_Checkpoints_Item_Seq UNIQUE (WorkItemId, Seq),
    CONSTRAINT FK_Checkpoints_WorkItem FOREIGN KEY (WorkItemId)
        REFERENCES prime.WorkItems (WorkItemId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Checkpoints_Item' AND object_id=OBJECT_ID(N'prime.Checkpoints'))
    CREATE INDEX IX_Checkpoints_Item ON prime.Checkpoints (WorkItemId, Seq DESC);
GO

-- ----------------------------------------------------------------------------
-- Dead letters — terminal failures holding the full item snapshot for triage.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.DeadLetters', N'U') IS NULL
CREATE TABLE prime.DeadLetters (
    DeadLetterId            BIGINT IDENTITY(1,1) NOT NULL,
    WorkItemId              NVARCHAR(64)   NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    WorkType                NVARCHAR(64)   NOT NULL,
    Payload                 NVARCHAR(MAX)  NOT NULL,
    Attempts                INT            NOT NULL,
    LastError               NVARCHAR(MAX)  NULL,
    Reason                  NVARCHAR(256)  NOT NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    DeadLetteredAt          DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    RequeuedAt              DATETIME2(7)   NULL,       -- set if an operator replays it
    CONSTRAINT PK_DeadLetters PRIMARY KEY (DeadLetterId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_DeadLetters_Mission' AND object_id=OBJECT_ID(N'prime.DeadLetters'))
    CREATE INDEX IX_DeadLetters_Mission ON prime.DeadLetters (MissionId);
GO

-- ----------------------------------------------------------------------------
-- Audit events — append-only kernel+registry audit trail (NO_EVENT_NO_ACTION).
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.AuditEvents', N'U') IS NULL
CREATE TABLE prime.AuditEvents (
    AuditEventId            BIGINT IDENTITY(1,1) NOT NULL,
    EventType               NVARCHAR(128)  NOT NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    CausationId             NVARCHAR(128)  NULL,
    Actor                   NVARCHAR(256)  NOT NULL,
    MissionId               NVARCHAR(64)   NULL,
    WorkItemId              NVARCHAR(64)   NULL,
    Payload                 NVARCHAR(MAX)  NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_AuditEvents PRIMARY KEY (AuditEventId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Audit_Correlation' AND object_id=OBJECT_ID(N'prime.AuditEvents'))
    CREATE INDEX IX_Audit_Correlation ON prime.AuditEvents (CorrelationId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Audit_Mission' AND object_id=OBJECT_ID(N'prime.AuditEvents'))
    CREATE INDEX IX_Audit_Mission     ON prime.AuditEvents (MissionId);
GO

-- ----------------------------------------------------------------------------
-- Global program status — the read shape General Benjii / dashboards query.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'missions.v_GlobalProgramStatus', N'V') IS NULL
EXEC(N'
CREATE VIEW missions.v_GlobalProgramStatus
AS
SELECT
    p.ProgramId,
    p.ProgramName,
    COUNT_BIG(m.MissionId)                                          AS TotalMissions,
    SUM(CASE WHEN m.ExecutionStatus IN (N''EXECUTING'',N''TESTING'',N''ASSIGNED'',N''QUEUED'')
             THEN 1 ELSE 0 END)                                     AS ActiveMissions,
    SUM(CASE WHEN m.ExecutionStatus = N''COMPLETED''  THEN 1 ELSE 0 END) AS CompletedMissions,
    SUM(CASE WHEN m.ExecutionStatus = N''BLOCKED''    THEN 1 ELSE 0 END) AS BlockedMissions,
    SUM(CASE WHEN m.ExecutionStatus = N''FAILED''     THEN 1 ELSE 0 END) AS FailedMissions,
    SUM(CASE WHEN m.ExecutionStatus IN (N''PROPOSED'',N''VALIDATED'',N''APPROVED'',N''AWAITING_APPROVAL'')
             THEN 1 ELSE 0 END)                                     AS PendingMissions,
    MAX(m.UpdatedAt)                                                AS LastUpdatedAt
FROM missions.Programs p
LEFT JOIN missions.Missions m ON m.ProgramId = p.ProgramId
GROUP BY p.ProgramId, p.ProgramName');
GO

-- ============================================================================
-- SEED — KORENET-OMEGAPRIME program + the wave plan as durable missions.
-- Every remaining implementation requirement of the directive is registered
-- here so it survives this session and is owned by the registry, not by chat.
-- ============================================================================

IF NOT EXISTS (SELECT 1 FROM missions.Programs WHERE ProgramId = N'OMEGAPRIME')
BEGIN
    INSERT INTO missions.Programs (ProgramId, ProgramName, Description, AccountableOwner)
    VALUES (N'OMEGAPRIME', N'KoreNet OmegaPrime — Eternal Evolution',
            N'Unified implementation, orchestration, autonomous engineering, agent fleet expansion, Arena, L.I.F.E. and sovereign certification program.',
            N'GENERAL-BENJII-ORIGINAL');
END
GO

DECLARE @seed TABLE (MissionId NVARCHAR(64), MissionName NVARCHAR(256), MissionType NVARCHAR(64),
                     Priority INT, Wave INT);
INSERT INTO @seed VALUES
 (N'OMP-W001', N'Prime Continuity Kernel + Mission Registry',               N'infrastructure', 10, 1),
 (N'OMP-W002', N'KoreNet Prime engineering orchestration + Bryan Fury / HardKore integration', N'engineering', 20, 2),
 (N'OMP-W003', N'Universal Agent Fleet Control Plane',                      N'infrastructure', 30, 3),
 (N'OMP-W004', N'General Benjii Original verification + Presence SDK',      N'engineering',    40, 4),
 (N'OMP-W005', N'Universal Operations & Treasury Operations SDK',           N'engineering',    50, 5),
 (N'OMP-W006', N'KoreNode Intelligence Engine',                             N'infrastructure', 60, 6),
 (N'OMP-W007', N'Bank evidence + settlement recovery + transaction flight recorder', N'engineering', 70, 7),
 (N'OMP-W008', N'Agent Foundry + Skills Foundry',                           N'engineering',    80, 8),
 (N'OMP-W009', N'Arena intelligence, simulation and production gateway',    N'arena',          90, 9),
 (N'OMP-W010', N'L.I.F.E. specialist fleet + beneficiary workflows',        N'life',          100, 10),
 (N'OMP-W011', N'Collective Intelligence Fabric + Digital Twin + predictive ops', N'engineering', 110, 11),
 (N'OMP-W012', N'Financial + sovereign/jurisdictional intelligence fleets', N'engineering',   120, 12),
 (N'OMP-W013', N'Kore Academy training + competency evaluation',            N'training',      130, 13),
 (N'OMP-W014', N'Sovereign Agent Certification Authority',                  N'certification', 140, 14),
 (N'OMP-W015', N'OmegaFinal / OmegaFull convergence',                       N'infrastructure',150, 15),
 (N'OMP-W016', N'Continuous evolution activation',                          N'operational',   160, 16);

INSERT INTO missions.Missions (MissionId, ProgramId, MissionType, MissionName,
                               RequestedBy, AccountableOwner, Priority,
                               RiskClassification, ExecutionStatus)
SELECT s.MissionId, N'OMEGAPRIME', s.MissionType, s.MissionName,
       N'DEVIN-OMEGAPRIME-DIRECTIVE', N'GENERAL-BENJII-ORIGINAL', s.Priority,
       N'LOW', N'PROPOSED'
FROM @seed s
WHERE NOT EXISTS (SELECT 1 FROM missions.Missions m WHERE m.MissionId = s.MissionId);
GO

-- Wave ordering as durable dependencies (W002 depends on W001, etc.)
DECLARE @dep TABLE (MissionId NVARCHAR(64), DependsOn NVARCHAR(64));
INSERT INTO @dep VALUES
 (N'OMP-W002',N'OMP-W001'),(N'OMP-W003',N'OMP-W002'),(N'OMP-W004',N'OMP-W003'),
 (N'OMP-W005',N'OMP-W003'),(N'OMP-W006',N'OMP-W003'),(N'OMP-W007',N'OMP-W005'),
 (N'OMP-W008',N'OMP-W002'),(N'OMP-W009',N'OMP-W003'),(N'OMP-W010',N'OMP-W005'),
 (N'OMP-W011',N'OMP-W008'),(N'OMP-W012',N'OMP-W005'),(N'OMP-W013',N'OMP-W009'),
 (N'OMP-W014',N'OMP-W013'),(N'OMP-W015',N'OMP-W014'),(N'OMP-W016',N'OMP-W015');

INSERT INTO missions.MissionDependencies (MissionId, DependsOnMissionId)
SELECT d.MissionId, d.DependsOn
FROM @dep d
WHERE NOT EXISTS (
    SELECT 1 FROM missions.MissionDependencies x
    WHERE x.MissionId = d.MissionId AND x.DependsOnMissionId = d.DependsOn);
GO
