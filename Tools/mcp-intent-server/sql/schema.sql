-- KoreNet Intent — schema
-- Backing store for the Intent MCP server (goal/intent modelling).
--
-- GOVERNANCE: intent modelling only. No financial execution. A declared or
-- predicted intent is NEVER acted upon by this server. Every mutation emits an event.
--
-- Enhancements: #33 goal decomposition, #35 autonomous planning (modelling
-- only), #76 intent sensing, #77 human preference understanding, #79 context
-- gravity engine, #80 persistent mission awareness.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS intent_mesh;

CREATE TABLE IF NOT EXISTS intent_mesh.intents (
    intent_id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    subject            text NOT NULL,                 -- agent id or human principal
    goal               text NOT NULL,
    predicted_actions  jsonb NOT NULL DEFAULT '[]'::jsonb,
    confidence         double precision NOT NULL DEFAULT 0.5 CHECK (confidence >= 0 AND confidence <= 1),
    status             text NOT NULL DEFAULT 'open'
                         CHECK (status IN ('open', 'fulfilled', 'abandoned', 'superseded')),
    context            jsonb NOT NULL DEFAULT '{}'::jsonb,
    parent_id          uuid REFERENCES intent_mesh.intents(intent_id) ON DELETE SET NULL,
    correlation_id     text NOT NULL,
    causation_id       text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    resolved_at        timestamptz
);
CREATE INDEX IF NOT EXISTS ix_intents_subject ON intent_mesh.intents (subject);
CREATE INDEX IF NOT EXISTS ix_intents_status  ON intent_mesh.intents (status);
CREATE INDEX IF NOT EXISTS ix_intents_parent  ON intent_mesh.intents (parent_id);
CREATE INDEX IF NOT EXISTS ix_intents_goal    ON intent_mesh.intents (goal);

CREATE TABLE IF NOT EXISTS intent_mesh.preferences (
    subject      text NOT NULL,
    pref_key     text NOT NULL,
    pref_value   text NOT NULL,
    weight       double precision NOT NULL DEFAULT 1.0 CHECK (weight >= 0),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (subject, pref_key)
);

CREATE OR REPLACE FUNCTION intent_mesh.touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_intents_touch ON intent_mesh.intents;
CREATE TRIGGER trg_intents_touch BEFORE UPDATE ON intent_mesh.intents FOR EACH ROW EXECUTE FUNCTION intent_mesh.touch_updated_at();
