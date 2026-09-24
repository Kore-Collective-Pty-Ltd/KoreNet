-- KoreNet Dream/Training — schema
-- Backing store for the Dream/Training MCP server. Operates on the Knowledge
-- Memory Fabric (memory_fabric.memories) and records its evolution cycles here.
--
-- GOVERNANCE: knowledge maintenance only. No financial execution. Every cycle
-- is recorded here (append-only audit) and emits an event.
--
-- Enhancements: #10 recursive vector-memory evolution, #27 dream-state
-- retraining, #28 knowledge compression, #29 knowledge distillation,
-- #31 continuous learning, #38 evolutionary intelligence.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS dream_fabric;

CREATE TABLE IF NOT EXISTS dream_fabric.cycles (
    cycle_id        uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    cycle_type      text NOT NULL
                      CHECK (cycle_type IN ('consolidation', 'decay', 'reinforce-access', 'distillation', 'full')),
    params          jsonb NOT NULL DEFAULT '{}'::jsonb,
    stats           jsonb NOT NULL DEFAULT '{}'::jsonb,
    affected        bigint NOT NULL DEFAULT 0,
    agent_id        text NOT NULL,
    correlation_id  text NOT NULL,
    causation_id    text,
    started_at      timestamptz NOT NULL DEFAULT now(),
    finished_at     timestamptz
);

CREATE INDEX IF NOT EXISTS ix_cycles_type ON dream_fabric.cycles (cycle_type);
CREATE INDEX IF NOT EXISTS ix_cycles_time ON dream_fabric.cycles (started_at DESC);
