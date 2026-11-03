-- ============================================================================
-- OmegaPrime KUAO — Agent Capability + Permission Registry — MSSQL schema
-- (Azure SQL / SQL Server). Depends on 110_omegaprime_mission_registry.sql.
--
-- Wave 002 of the KoreNet OmegaPrime program (directive §4.2 Agent Capability
-- Registry). Creates:
--
--   agents.Registry — the versioned inventory of agent abilities, permission
--                     ceilings and endpoints the 'delegate' work type matches
--                     against. MaxRisk is a CEILING: an agent may only be
--                     delegated missions whose risk rank does not exceed it.
--
--   agents.Outcomes — append-only evaluation/verification outcomes written by
--                     the 'evaluate' and 'verify_external' work types. This is
--                     the raw material for the §16 learning loop.
--
-- Doctrine (AGENTS.md):
--   * registration records capability claims; it never grants authority —
--     authority still flows through approval-gated mission transitions
--   * append-only outcomes — never UPDATE/DELETE outcome rows
--   * no financial state is created or altered by this script
--   * idempotent — every CREATE is guarded; re-running is a no-op
-- ============================================================================

SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'agents')
    EXEC(N'CREATE SCHEMA [agents]');   -- no AUTHORIZATION clause: the workload
    -- identity authenticates via AAD group and cannot resolve [dbo] as owner
GO

-- ----------------------------------------------------------------------------
-- Agent registry — capability + permission ceiling per agent
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'agents.Registry', N'U') IS NULL
CREATE TABLE agents.Registry (
    AgentId                 NVARCHAR(64)   NOT NULL,
    DisplayName             NVARCHAR(256)  NOT NULL,
    AgentKind               NVARCHAR(32)   NOT NULL DEFAULT N'fleet',  -- fleet | worker | external
    CapabilityTags          NVARCHAR(MAX)  NULL,        -- JSON array of tags
    AuthorityTier           NVARCHAR(32)   NOT NULL DEFAULT N'operator', -- observer | operator | orchestrator
    MaxRisk                 NVARCHAR(16)   NOT NULL DEFAULT N'LOW',    -- LOW | MEDIUM | HIGH | CRITICAL | FINANCIAL | GOVERNANCE
    Endpoint                NVARCHAR(512)  NULL,        -- SB topic / MCP server / REST
    PolicyVersion           NVARCHAR(32)   NULL,
    Status                  NVARCHAR(16)   NOT NULL DEFAULT N'ACTIVE', -- ACTIVE | SUSPENDED | RETIRED
    Version                 INT            NOT NULL DEFAULT 1,
    RegisteredAt            DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    LastSeenAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    UpdatedAt               DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_AgentRegistry PRIMARY KEY (AgentId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_AgentRegistry_Status' AND object_id=OBJECT_ID(N'agents.Registry'))
    CREATE INDEX IX_AgentRegistry_Status ON agents.Registry (Status);
GO

-- ----------------------------------------------------------------------------
-- Outcomes — append-only evaluation/verification scores (feeding §16 learning)
-- ----------------------------------------------------------------------------
IF OBJECT_ID(N'agents.Outcomes', N'U') IS NULL
CREATE TABLE agents.Outcomes (
    OutcomeId               BIGINT IDENTITY(1,1) NOT NULL,
    MissionId               NVARCHAR(64)   NOT NULL,
    OutcomeKind             NVARCHAR(64)   NOT NULL,    -- evaluation | verification
    Scores                  NVARCHAR(MAX)  NULL,        -- JSON
    CorrelationId           NVARCHAR(128)  NOT NULL,
    RecordedAt              DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_AgentOutcomes PRIMARY KEY (OutcomeId),
    CONSTRAINT FK_Outcomes_Mission FOREIGN KEY (MissionId)
        REFERENCES missions.Missions (MissionId)
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name=N'IX_Outcomes_Mission' AND object_id=OBJECT_ID(N'agents.Outcomes'))
    CREATE INDEX IX_Outcomes_Mission ON agents.Outcomes (MissionId);
GO

-- ----------------------------------------------------------------------------
-- Seed — the omegaprime kernel worker pool registers itself as a delegateable
-- agent. Fleet agents are registered via POST /api/v1/agents by their owning
-- control planes; their capability claims are seeded conservatively elsewhere.
-- ----------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1 FROM agents.Registry WHERE AgentId = N'omegaprime-worker')
BEGIN
    INSERT INTO agents.Registry
        (AgentId, DisplayName, AgentKind, CapabilityTags, AuthorityTier,
         MaxRisk, Endpoint, PolicyVersion)
    VALUES (N'omegaprime-worker', N'OmegaPrime Kernel Worker Pool',
            N'worker',
            N'["engineering","infrastructure","operational","discovery"]',
            N'operator', N'MEDIUM',
            N'prime://kernel/work-items', N'kuao-wave-002');
END
GO
