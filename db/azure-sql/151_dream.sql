-- 151_dream.sql — KoreNet Dream/Training cycle log on Azure SQL.
--
-- Backing store for Tools/mcp-dream-server. The server operates on the
-- Knowledge Memory Fabric (brain_memory_fabric.memories / memory_audit, see
-- 150_memory_fabric.sql — apply that first) and records its evolution cycles
-- here. Ported from the server-local PostgreSQL schema
-- (Tools/mcp-dream-server/sql/schema.sql, retired; PostgreSQL schema
-- dream_fabric -> Azure SQL schema brain_dream_fabric, alongside
-- brain_memory_fabric).
--
-- GOVERNANCE: knowledge maintenance only. No financial execution. Every cycle
-- is recorded here (append-only audit) and emits an event.
--
-- Enhancements: #10 recursive vector-memory evolution, #27 dream-state
-- retraining, #28 knowledge compression, #29 knowledge distillation,
-- #31 continuous learning, #38 evolutionary intelligence.
--
-- Port notes: uuid -> UNIQUEIDENTIFIER (NEWID()), jsonb -> NVARCHAR(MAX) JSON
-- (ISJSON-checked), timestamptz -> DATETIME2(6) UTC (SYSUTCDATETIME()).
--
-- Permissions: grant the server identity SELECT/INSERT on cycles plus UPDATE of
-- (stats, affected, finished_at) — the server finalises each cycle row it opened.
--
-- Idempotent: safe to re-run.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'brain_dream_fabric')
    EXEC(N'CREATE SCHEMA [brain_dream_fabric]');
GO

IF OBJECT_ID(N'brain_dream_fabric.cycles', N'U') IS NULL
CREATE TABLE brain_dream_fabric.cycles (
    cycle_id        UNIQUEIDENTIFIER NOT NULL CONSTRAINT DF_cycles_cycle_id DEFAULT (NEWID()),
    cycle_type      NVARCHAR(32)     NOT NULL,
    params          NVARCHAR(MAX)    NOT NULL CONSTRAINT DF_cycles_params DEFAULT (N'{}'),
    stats           NVARCHAR(MAX)    NOT NULL CONSTRAINT DF_cycles_stats DEFAULT (N'{}'),
    affected        BIGINT           NOT NULL CONSTRAINT DF_cycles_affected DEFAULT (0),
    agent_id        NVARCHAR(128)    NOT NULL,
    correlation_id  NVARCHAR(128)    NOT NULL,
    causation_id    NVARCHAR(MAX)    NULL,
    started_at      DATETIME2(6)     NOT NULL CONSTRAINT DF_cycles_started_at DEFAULT (SYSUTCDATETIME()),
    finished_at     DATETIME2(6)     NULL,
    CONSTRAINT PK_cycles PRIMARY KEY (cycle_id),
    CONSTRAINT CK_cycles_cycle_type CHECK (cycle_type IN (N'consolidation', N'decay', N'reinforce-access', N'distillation', N'full')),
    CONSTRAINT CK_cycles_params_json CHECK (ISJSON(params) = 1),
    CONSTRAINT CK_cycles_stats_json CHECK (ISJSON(stats) = 1)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_dream_fabric.cycles') AND name = N'ix_cycles_type')
    CREATE INDEX ix_cycles_type ON brain_dream_fabric.cycles (cycle_type);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'brain_dream_fabric.cycles') AND name = N'ix_cycles_time')
    CREATE INDEX ix_cycles_time ON brain_dream_fabric.cycles (started_at DESC);
GO
