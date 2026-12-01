-- KoreNet Simulation Lab — schema
-- Backing store for the Simulation MCP server (counterfactual / what-if engine).
--
-- GOVERNANCE: deterministic computation only. No financial execution — a
-- simulation NEVER moves value; it projects hypothetical numeric outcomes.
-- Scenarios + runs are stored for replay/audit; every run emits an event.
--
-- Enhancements: #37 counterfactual simulator, #36 emergent reasoning (scenario
-- composition), #35 autonomous planning (scenario evaluation) — all shadow-mode.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS sim_lab;

CREATE TABLE IF NOT EXISTS sim_lab.scenarios (
    scenario_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name           text NOT NULL UNIQUE,
    description    text NOT NULL DEFAULT '',
    -- initial_state: { "<var>": "<exact-decimal-string>", ... }
    initial_state  jsonb NOT NULL DEFAULT '{}'::jsonb,
    -- steps: [ { "op": "add|sub|mul|div|set|min|max|clamp", "var": "...", "value": "...", "lo": "...", "hi": "..." }, ... ]
    steps          jsonb NOT NULL DEFAULT '[]'::jsonb,
    agent_id       text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_scenarios_name ON sim_lab.scenarios (name);

CREATE TABLE IF NOT EXISTS sim_lab.runs (
    run_id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_id    uuid NOT NULL REFERENCES sim_lab.scenarios(scenario_id) ON DELETE CASCADE,
    final_state    jsonb NOT NULL DEFAULT '{}'::jsonb,
    trace          jsonb NOT NULL DEFAULT '[]'::jsonb,   -- per-step { op, var, before, after }
    step_count     integer NOT NULL DEFAULT 0,
    scale          integer NOT NULL DEFAULT 18,          -- fixed-point fractional digits
    agent_id       text NOT NULL,
    correlation_id text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_runs_scenario ON sim_lab.runs (scenario_id);
CREATE INDEX IF NOT EXISTS ix_runs_time     ON sim_lab.runs (created_at DESC);

CREATE OR REPLACE FUNCTION sim_lab.touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_scenarios_touch ON sim_lab.scenarios;
CREATE TRIGGER trg_scenarios_touch BEFORE UPDATE ON sim_lab.scenarios FOR EACH ROW EXECUTE FUNCTION sim_lab.touch_updated_at();
