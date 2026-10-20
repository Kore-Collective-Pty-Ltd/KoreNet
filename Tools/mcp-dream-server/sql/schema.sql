-- KoreNet Dream/Training — schema (Azure SQL / T-SQL)
-- Backing store for the Dream/Training MCP server. Operates on the Knowledge
-- Memory Fabric (memory_fabric.memories) and records its evolution cycles here.
--
-- GOVERNANCE: knowledge maintenance only. No financial execution. Every cycle
-- is recorded here (append-only audit) and emits an event.
--
-- Enhancements: #10 recursive vector-memory evolution, #27 dream-state
-- retraining, #28 knowledge compression, #29 knowledge distillation,
-- #31 continuous learning, #38 evolutionary intelligence.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'dream_fabric')
    EXEC(N'CREATE SCHEMA dream_fabric');
GO

IF OBJECT_ID(N'dream_fabric.cycles', N'U') IS NULL
CREATE TABLE dream_fabric.cycles (
    cycle_id        UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    cycle_type      NVARCHAR(64) NOT NULL
                      CHECK (cycle_type IN ('consolidation', 'decay', 'reinforce-access', 'distillation', 'full')),
    params          NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    stats           NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    affected        BIGINT NOT NULL DEFAULT 0,
    agent_id        NVARCHAR(256) NOT NULL,
    correlation_id  NVARCHAR(256) NOT NULL,
    causation_id    NVARCHAR(256) NULL,
    started_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    finished_at     DATETIME2 NULL,
    CONSTRAINT pk_cycles PRIMARY KEY (cycle_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cycles_type' AND object_id = OBJECT_ID(N'dream_fabric.cycles'))
    CREATE INDEX ix_cycles_type ON dream_fabric.cycles (cycle_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cycles_time' AND object_id = OBJECT_ID(N'dream_fabric.cycles'))
    CREATE INDEX ix_cycles_time ON dream_fabric.cycles (started_at DESC);
GO
