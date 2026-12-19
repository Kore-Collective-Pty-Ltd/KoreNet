-- KoreNet Teams Approval Outbox Pending Index (PostgreSQL)
-- Generated: 2026-11-22
-- Description: PostgreSQL twin of 20261122_TeamsApprovalOutboxPendingIndexes.mssql.sql.
-- Partial index over undelivered rows for TeamsApprovalOutboxDispatcher's poll query.

CREATE INDEX IF NOT EXISTS "IX_teams_approval_outbox_undelivered"
    ON teams.teams_approval_outbox (next_attempt_at, id)
    WHERE NOT bus_delivered OR NOT teams_delivered;
