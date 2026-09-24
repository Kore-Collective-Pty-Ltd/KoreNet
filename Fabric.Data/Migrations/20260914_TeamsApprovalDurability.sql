BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '120s';

CREATE TABLE IF NOT EXISTS teams.teams_card_nonce (
    nonce_sha256 VARCHAR(64) PRIMARY KEY,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS "IX_teams_card_nonce_expiry" ON teams.teams_card_nonce(expires_at);

CREATE UNIQUE INDEX IF NOT EXISTS "UX_teams_case_correlation_id"
    ON teams.teams_case (correlation_id) WHERE correlation_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS "UX_teams_approval_action_hash"
    ON teams.teams_approval (action_hash);
CREATE UNIQUE INDEX IF NOT EXISTS "UX_teams_approval_decision_actor_normalized"
    ON teams.teams_approval_decision (approval_id, lower(actor_aad_id));
CREATE UNIQUE INDEX IF NOT EXISTS "UX_teams_approval_decision_group_normalized"
    ON teams.teams_approval_decision (approval_id, lower(actor_group));

CREATE TABLE IF NOT EXISTS teams.teams_approval_outbox (
    id UUID PRIMARY KEY REFERENCES teams.teams_audit_log(id),
    correlation_id UUID NOT NULL,
    event_type VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    next_attempt_at TIMESTAMPTZ NOT NULL,
    bus_delivered BOOLEAN NOT NULL DEFAULT false,
    teams_delivered BOOLEAN NOT NULL DEFAULT false,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error VARCHAR(256)
);
CREATE INDEX IF NOT EXISTS "IX_teams_approval_outbox_pending"
    ON teams.teams_approval_outbox(next_attempt_at)
    WHERE NOT bus_delivered OR NOT teams_delivered;

ALTER TABLE teams.teams_approval_outbox ADD COLUMN IF NOT EXISTS is_error BOOLEAN NOT NULL DEFAULT false;

COMMIT;