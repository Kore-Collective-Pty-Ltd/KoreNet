-- KoreNet Multi-Agent Coordinator — schema
-- Backing store for the Coordinator MCP server (fleet cognition).
--
-- GOVERNANCE: coordination state only. No financial execution. Tasks NEVER
-- represent money movement; they are work-coordination records. Events emitted
-- for every mutation.
--
-- Enhancements: #45 fleet collective memory, #54 distributed consensus,
-- #56 agent swarm coordination, #57 context-aware routing, #58 global
-- awareness map, #59 multi-agent cognition, #68 function mesh, #69
-- self-organizing workflows, #6 load-aware broker.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS coord_mesh;

-- Capability directory (#57)
CREATE TABLE IF NOT EXISTS coord_mesh.agents (
    agent_id        text PRIMARY KEY,
    role            text NOT NULL DEFAULT 'worker',
    capabilities    text[] NOT NULL DEFAULT '{}',
    status          text NOT NULL DEFAULT 'online' CHECK (status IN ('online', 'busy', 'draining', 'offline')),
    max_concurrency integer NOT NULL DEFAULT 4 CHECK (max_concurrency >= 0),
    metadata        jsonb NOT NULL DEFAULT '{}'::jsonb,
    registered_at   timestamptz NOT NULL DEFAULT now(),
    last_seen_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_agents_status ON coord_mesh.agents (status);
CREATE INDEX IF NOT EXISTS ix_agents_caps   ON coord_mesh.agents USING gin (capabilities);

-- Coordination task board (#56/#68/#69)
CREATE TABLE IF NOT EXISTS coord_mesh.tasks (
    task_id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title                  text NOT NULL,
    description            text NOT NULL DEFAULT '',
    required_capabilities  text[] NOT NULL DEFAULT '{}',
    priority               integer NOT NULL DEFAULT 5 CHECK (priority BETWEEN 1 AND 10),
    status                 text NOT NULL DEFAULT 'pending'
                             CHECK (status IN ('pending', 'claimed', 'in-progress', 'done', 'failed', 'cancelled')),
    assignee               text REFERENCES coord_mesh.agents(agent_id) ON DELETE SET NULL,
    result                 jsonb,
    created_by             text NOT NULL,
    correlation_id         text NOT NULL,
    created_at             timestamptz NOT NULL DEFAULT now(),
    updated_at             timestamptz NOT NULL DEFAULT now(),
    claimed_at             timestamptz,
    finished_at            timestamptz
);
CREATE INDEX IF NOT EXISTS ix_tasks_status   ON coord_mesh.tasks (status);
CREATE INDEX IF NOT EXISTS ix_tasks_assignee ON coord_mesh.tasks (assignee);
CREATE INDEX IF NOT EXISTS ix_tasks_caps     ON coord_mesh.tasks USING gin (required_capabilities);

-- Collective decision quorum (#54)
CREATE TABLE IF NOT EXISTS coord_mesh.proposals (
    proposal_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    topic           text NOT NULL,
    options         text[] NOT NULL CHECK (array_length(options, 1) >= 2),
    quorum          integer NOT NULL DEFAULT 3 CHECK (quorum >= 1),
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'decided', 'rejected', 'expired')),
    decision        text,
    created_by      text NOT NULL,
    correlation_id  text NOT NULL,
    deadline        timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    decided_at      timestamptz
);
CREATE INDEX IF NOT EXISTS ix_proposals_status ON coord_mesh.proposals (status);

CREATE TABLE IF NOT EXISTS coord_mesh.votes (
    proposal_id     uuid NOT NULL REFERENCES coord_mesh.proposals(proposal_id) ON DELETE CASCADE,
    agent_id        text NOT NULL,
    choice          text NOT NULL,
    weight          integer NOT NULL DEFAULT 1 CHECK (weight >= 1),
    correlation_id  text NOT NULL,
    voted_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (proposal_id, agent_id)
);

CREATE OR REPLACE FUNCTION coord_mesh.touch_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END;
$$ LANGUAGE plpgsql;
DROP TRIGGER IF EXISTS trg_tasks_touch ON coord_mesh.tasks;
CREATE TRIGGER trg_tasks_touch BEFORE UPDATE ON coord_mesh.tasks FOR EACH ROW EXECUTE FUNCTION coord_mesh.touch_updated_at();
