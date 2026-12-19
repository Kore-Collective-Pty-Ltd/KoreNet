-- KoreNet Presence — schema
-- Backing store for the Presence MCP server (real-time fleet awareness).
--
-- GOVERNANCE: awareness state only. No financial execution. Presence rows are
-- upserted; a rolling event log captures transitions. Every mutation emits an event.
--
-- Enhancements: #71 environmental awareness, #72 fleet presence graph,
-- #73 relationship intelligence, #74 real-time situational model,
-- #75 agent consciousness state, #78 attention manager, #80 mission awareness.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS presence_mesh;

CREATE TABLE IF NOT EXISTS presence_mesh.presence (
    agent_id           text PRIMARY KEY,
    state              text NOT NULL DEFAULT 'online' CHECK (state IN ('online', 'away', 'busy', 'offline')),
    activity           text NOT NULL DEFAULT 'idle',
    attention_target   text,
    consciousness      text NOT NULL DEFAULT 'aware' CHECK (consciousness IN ('aware', 'focused', 'reflective', 'dormant')),
    context            jsonb NOT NULL DEFAULT '{}'::jsonb,
    mission            text,
    last_beat_at       timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_presence_state ON presence_mesh.presence (state);
CREATE INDEX IF NOT EXISTS ix_presence_beat  ON presence_mesh.presence (last_beat_at DESC);

-- Rolling transition/environment event log (append-only)
CREATE TABLE IF NOT EXISTS presence_mesh.events (
    event_id        bigserial PRIMARY KEY,
    agent_id        text,
    event_type      text NOT NULL,     -- HEARTBEAT | ATTENTION | ENVIRONMENT | STATE_CHANGE
    detail          jsonb NOT NULL DEFAULT '{}'::jsonb,
    correlation_id  text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_presence_events_agent ON presence_mesh.events (agent_id);
CREATE INDEX IF NOT EXISTS ix_presence_events_time  ON presence_mesh.events (created_at DESC);

CREATE OR REPLACE FUNCTION presence_mesh.touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_presence_touch ON presence_mesh.presence;
CREATE TRIGGER trg_presence_touch BEFORE UPDATE ON presence_mesh.presence FOR EACH ROW EXECUTE FUNCTION presence_mesh.touch_updated_at();
