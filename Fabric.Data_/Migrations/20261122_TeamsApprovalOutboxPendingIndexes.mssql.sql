-- KoreNet Teams Approval Outbox Pending Indexes (Azure SQL / SQL Server)
-- Generated: 2026-11-22
-- Description: 20261031_AddM365UniversalApprovalSchema created teams.teams_approval_outbox
-- without IX_teams_approval_outbox_pending, so every TeamsApprovalOutboxWorker poll (every
-- 5 s, on every API replica) scanned the whole clustered index. These filtered indexes hold
-- only undelivered rows and match TeamsApprovalOutboxDispatcher's per-flag poll queries.
-- Idempotent; built ONLINE so the outbox stays writable while they are created.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;

IF OBJECT_ID('teams.teams_approval_outbox', 'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_outbox_bus_pending'
                   AND object_id = OBJECT_ID('teams.teams_approval_outbox'))
    CREATE INDEX IX_teams_approval_outbox_bus_pending
        ON teams.teams_approval_outbox (next_attempt_at, id)
        WHERE bus_delivered = 0
        WITH (ONLINE = ON);

IF OBJECT_ID('teams.teams_approval_outbox', 'U') IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_teams_approval_outbox_teams_pending'
                   AND object_id = OBJECT_ID('teams.teams_approval_outbox'))
    CREATE INDEX IX_teams_approval_outbox_teams_pending
        ON teams.teams_approval_outbox (next_attempt_at, id)
        WHERE teams_delivered = 0
        WITH (ONLINE = ON);
