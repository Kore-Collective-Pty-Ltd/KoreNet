-- 157_simulation.sql — Simulation Lab (counterfactual / what-if engine) schema (Azure SQL / T-SQL).
--
-- Backing store for Tools/mcp-simulation-server (schema SIM_SCHEMA, default
-- `sim_lab`). Ported from Tools/mcp-simulation-server/sql/schema.sql
-- (PostgreSQL). Idempotent: every object is guarded; safe to re-run. Never
-- applied by the porting worker — apply through the approved SQL migration
-- process only.
--
-- GOVERNANCE: deterministic computation only. No financial execution — a
-- simulation NEVER moves value; it projects hypothetical numeric outcomes.
-- Exact decimals are stored as JSON strings (scaled-BigInt fixed point in the
-- server), never as FLOAT.
--
-- PostgreSQL -> T-SQL mapping: uuid -> UNIQUEIDENTIFIER (NEWID()),
-- jsonb -> NVARCHAR(MAX) + ISJSON check, timestamptz -> DATETIME2 (UTC via
-- SYSUTCDATETIME(); matches the previously deployed T-SQL definition),
-- text keys -> BIN2 collation (case-sensitive like PostgreSQL),
-- BEFORE UPDATE touch trigger -> AFTER UPDATE trigger.

IF SCHEMA_ID(N'sim_lab') IS NULL
    EXEC(N'CREATE SCHEMA sim_lab');
GO

IF OBJECT_ID(N'sim_lab.scenarios', N'U') IS NULL
CREATE TABLE sim_lab.scenarios (
    scenario_id    UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_scenarios_scenario_id DEFAULT NEWID(),
    name           NVARCHAR(450) COLLATE Latin1_General_100_BIN2 NOT NULL,
    description    NVARCHAR(MAX)    NOT NULL CONSTRAINT df_scenarios_description DEFAULT N'',
    -- initial_state: { "<var>": "<exact-decimal-string>", ... }
    initial_state  NVARCHAR(MAX)    NOT NULL CONSTRAINT df_scenarios_initial_state DEFAULT N'{}'
                     CONSTRAINT ck_scenarios_initial_state_json CHECK (ISJSON(initial_state) = 1),
    -- steps: [ { "op": "add|sub|mul|div|set|min|max|clamp", "var": "...", "value": "...", "lo": "...", "hi": "..." }, ... ]
    steps          NVARCHAR(MAX)    NOT NULL CONSTRAINT df_scenarios_steps DEFAULT N'[]'
                     CONSTRAINT ck_scenarios_steps_json CHECK (ISJSON(steps) = 1),
    agent_id       NVARCHAR(256)    NOT NULL,
    created_at     DATETIME2        NOT NULL CONSTRAINT df_scenarios_created_at DEFAULT SYSUTCDATETIME(),
    updated_at     DATETIME2        NOT NULL CONSTRAINT df_scenarios_updated_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_scenarios PRIMARY KEY (scenario_id),
    CONSTRAINT uq_scenarios_name UNIQUE (name)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_scenarios_name' AND object_id = OBJECT_ID(N'sim_lab.scenarios'))
    CREATE INDEX ix_scenarios_name ON sim_lab.scenarios (name);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_scenarios_updated' AND object_id = OBJECT_ID(N'sim_lab.scenarios'))
    CREATE INDEX ix_scenarios_updated ON sim_lab.scenarios (updated_at DESC);
GO

IF OBJECT_ID(N'sim_lab.runs', N'U') IS NULL
CREATE TABLE sim_lab.runs (
    run_id         UNIQUEIDENTIFIER NOT NULL CONSTRAINT df_runs_run_id DEFAULT NEWID(),
    scenario_id    UNIQUEIDENTIFIER NOT NULL,
    final_state    NVARCHAR(MAX)    NOT NULL CONSTRAINT df_runs_final_state DEFAULT N'{}'
                     CONSTRAINT ck_runs_final_state_json CHECK (ISJSON(final_state) = 1),
    trace          NVARCHAR(MAX)    NOT NULL CONSTRAINT df_runs_trace DEFAULT N'[]'   -- per-step { op, var, before, after }
                     CONSTRAINT ck_runs_trace_json CHECK (ISJSON(trace) = 1),
    step_count     INT              NOT NULL CONSTRAINT df_runs_step_count DEFAULT 0,
    scale          INT              NOT NULL CONSTRAINT df_runs_scale DEFAULT 18,     -- fixed-point fractional digits
    agent_id       NVARCHAR(256)    NOT NULL,
    correlation_id NVARCHAR(128)    NOT NULL,
    created_at     DATETIME2        NOT NULL CONSTRAINT df_runs_created_at DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_runs PRIMARY KEY (run_id),
    CONSTRAINT fk_runs_scenario FOREIGN KEY (scenario_id) REFERENCES sim_lab.scenarios (scenario_id) ON DELETE CASCADE
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_runs_scenario' AND object_id = OBJECT_ID(N'sim_lab.runs'))
    CREATE INDEX ix_runs_scenario ON sim_lab.runs (scenario_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_runs_time' AND object_id = OBJECT_ID(N'sim_lab.runs'))
    CREATE INDEX ix_runs_time ON sim_lab.runs (created_at DESC);
GO

-- updated_at touch (PostgreSQL trg_scenarios_touch BEFORE UPDATE equivalent).
-- RECURSIVE_TRIGGERS is OFF by default and the nest-level guard makes the inner
-- UPDATE safe. The server uses OUTPUT ... INTO (bare OUTPUT is rejected on
-- tables with an enabled UPDATE trigger).
CREATE OR ALTER TRIGGER sim_lab.trg_scenarios_touch
ON sim_lab.scenarios
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF TRIGGER_NESTLEVEL(@@PROCID) > 1 RETURN;
    UPDATE s SET updated_at = SYSUTCDATETIME()
    FROM sim_lab.scenarios AS s
    INNER JOIN inserted AS i ON s.scenario_id = i.scenario_id;
END;
GO
