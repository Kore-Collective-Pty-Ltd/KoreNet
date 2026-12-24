-- KoreNet Simulation Lab — schema (Azure SQL / T-SQL)
-- Backing store for the Simulation MCP server (counterfactual / what-if engine).
--
-- GOVERNANCE: deterministic computation only. No financial execution — a
-- simulation NEVER moves value; it projects hypothetical numeric outcomes.
-- Scenarios + runs are stored for replay/audit; every run emits an event.
--
-- Enhancements: #37 counterfactual simulator, #36 emergent reasoning (scenario
-- composition), #35 autonomous planning (scenario evaluation) — all shadow-mode.

IF SCHEMA_ID(N'sim_lab') IS NULL EXEC(N'CREATE SCHEMA sim_lab');
GO

IF OBJECT_ID(N'sim_lab.scenarios', N'U') IS NULL
CREATE TABLE sim_lab.scenarios (
    scenario_id    UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
    name           NVARCHAR(450) NOT NULL UNIQUE,
    description    NVARCHAR(MAX) NOT NULL DEFAULT N'',
    -- initial_state: { "<var>": "<exact-decimal-string>", ... } (JSON text)
    initial_state  NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    -- steps: [ { "op": "add|sub|mul|div|set|min|max|clamp", "var": "...", "value": "...", "lo": "...", "hi": "..." }, ... ] (JSON text)
    steps          NVARCHAR(MAX) NOT NULL DEFAULT N'[]',
    agent_id       NVARCHAR(256) NOT NULL,
    created_at     DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at     DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_scenarios_name' AND object_id = OBJECT_ID(N'sim_lab.scenarios'))
CREATE INDEX ix_scenarios_name ON sim_lab.scenarios (name);
GO

IF OBJECT_ID(N'sim_lab.runs', N'U') IS NULL
CREATE TABLE sim_lab.runs (
    run_id         UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
    scenario_id    UNIQUEIDENTIFIER NOT NULL REFERENCES sim_lab.scenarios(scenario_id) ON DELETE CASCADE,
    final_state    NVARCHAR(MAX) NOT NULL DEFAULT N'{}',
    trace          NVARCHAR(MAX) NOT NULL DEFAULT N'[]',   -- per-step { op, var, before, after } (JSON text)
    step_count     INT NOT NULL DEFAULT 0,
    scale          INT NOT NULL DEFAULT 18,                -- fixed-point fractional digits
    agent_id       NVARCHAR(256) NOT NULL,
    correlation_id NVARCHAR(128) NOT NULL,
    created_at     DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_runs_scenario' AND object_id = OBJECT_ID(N'sim_lab.runs'))
CREATE INDEX ix_runs_scenario ON sim_lab.runs (scenario_id);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_runs_time' AND object_id = OBJECT_ID(N'sim_lab.runs'))
CREATE INDEX ix_runs_time ON sim_lab.runs (created_at DESC);
GO

-- updated_at touch trigger (AFTER UPDATE equivalent of the former row trigger —
-- direct trigger self-recursion is off by default, so the inner UPDATE is safe).
CREATE OR ALTER TRIGGER sim_lab.trg_scenarios_touch ON sim_lab.scenarios
AFTER UPDATE AS
BEGIN
    SET NOCOUNT ON;
    UPDATE s SET updated_at = SYSUTCDATETIME()
    FROM sim_lab.scenarios s
    INNER JOIN inserted i ON s.scenario_id = i.scenario_id;
END;
GO
