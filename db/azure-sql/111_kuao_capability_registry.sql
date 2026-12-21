-- ============================================================================
-- KUAO Wave 002 — Agent Capability Registry + Mission Outcomes — MSSQL schema
-- (Azure SQL / SQL Server). Target: korenet-sql-san-prod / KoreNetProd.
--
-- Extends the prime.* schema created by 110_omegaprime_mission_registry.sql:
--
--   prime.AgentCapabilities — directive §4.1/§4.2: a versioned, auditable
--                 inventory of what each fleet agent/worker can execute.
--                 Rows describe ELIGIBILITY for delegation only; they never
--                 grant authority and never widen an agent's existing gates.
--
--   prime.MissionOutcomes   — directive §3 learning feedback: append-only
--                 outcome records (PASS/FAIL/PARTIAL + score + metrics) used
--                 by KUAO outcome verification and continuous optimization.
--
-- Doctrine (AGENTS.md / shadow-mode-governance):
--   * append-only outcomes — never UPDATE/DELETE MissionOutcomes rows
--   * no financial state is created or altered by this script
--   * idempotent — every CREATE is guarded; re-running is a no-op
-- ============================================================================

SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'prime')
    EXEC(N'CREATE SCHEMA [prime] AUTHORIZATION [dbo]');
GO

-- ----------------------------------------------------------------------------
-- Agent capability registry (§4.2) — skills, supported workTypes, autonomy
-- ceiling (A0–A5 per the program register), jurisdiction and permissions.
-- MaxAutonomy is a POLICY CEILING consulted during delegation, not an
-- authorisation: a fleet agent still cannot exceed its own manifest scope.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.AgentCapabilities', N'U') IS NULL
CREATE TABLE prime.AgentCapabilities (
    AgentId                 NVARCHAR(128)  NOT NULL,   -- fleet shortName or workerId
    DisplayName             NVARCHAR(256)  NOT NULL,
    AgentKind               NVARCHAR(64)   NOT NULL DEFAULT N'fleet-agent', -- fleet-agent | worker | fleet | human
    Skills                  NVARCHAR(MAX)  NULL,        -- JSON array of skill tags
    WorkTypes               NVARCHAR(MAX)  NULL,        -- JSON array of kernel workTypes
    MaxAutonomy             NVARCHAR(4)    NOT NULL DEFAULT N'A2',           -- A0..A5 ceiling
    Jurisdiction            NVARCHAR(64)   NULL,
    Permissions             NVARCHAR(MAX)  NULL,        -- JSON: allowed topics/tools/scopes
    Status                  NVARCHAR(32)   NOT NULL DEFAULT N'ACTIVE',      -- ACTIVE | SUSPENDED | RETIRED
    RegisteredAt            DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_AgentCapabilities PRIMARY KEY (AgentId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_AgentCapabilities_Status' AND object_id=OBJECT_ID(N'prime.AgentCapabilities'))
    CREATE INDEX IX_AgentCapabilities_Status ON prime.AgentCapabilities (Status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_AgentCapabilities_Kind' AND object_id=OBJECT_ID(N'prime.AgentCapabilities'))
    CREATE INDEX IX_AgentCapabilities_Kind   ON prime.AgentCapabilities (AgentKind);
GO

-- ----------------------------------------------------------------------------
-- Mission outcomes (§3 learning feedback) — append-only. One row per recorded
-- verdict: verify_outcome handlers, human reviewers and fleet agents all land
-- here. score is a 0..1 normalised effectiveness measure; MetricsJson carries
-- reliability/latency/cost evidence for §4.7 performance optimization.
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'prime.MissionOutcomes', N'U') IS NULL
CREATE TABLE prime.MissionOutcomes (
    OutcomeId               BIGINT IDENTITY(1,1) NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    Outcome                 NVARCHAR(32)   NOT NULL,    -- PASS | FAIL | PARTIAL
    Score                   DECIMAL(5,4)   NULL,        -- 0.0000 .. 1.0000
    MetricsJson             NVARCHAR(MAX)  NULL,        -- JSON evidence
    AgentId                 NVARCHAR(128)  NULL,        -- executor being scored
    RecordedBy              NVARCHAR(256)  NOT NULL,
    CorrelationId           NVARCHAR(128)  NOT NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_MissionOutcomes PRIMARY KEY (OutcomeId),
    CONSTRAINT FK_Outcomes_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_MissionOutcomes_Mission' AND object_id=OBJECT_ID(N'prime.MissionOutcomes'))
    CREATE INDEX IX_MissionOutcomes_Mission ON prime.MissionOutcomes (MissionId);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_MissionOutcomes_Agent' AND object_id=OBJECT_ID(N'prime.MissionOutcomes'))
    CREATE INDEX IX_MissionOutcomes_Agent   ON prime.MissionOutcomes (AgentId);
GO
