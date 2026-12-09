-- 153_coordinator.sql — KoreNet Multi-Agent Coordinator (Tools/mcp-coordinator-server).
--
-- Azure SQL port of the former PostgreSQL coord_mesh schema. Idempotent; safe
-- to re-run. Not applied by the porting change — apply through the governed
-- migration path.
--
-- GOVERNANCE: coordination state only. No financial execution. Tasks NEVER
-- represent money movement; they are work-coordination records. The server
-- emits an event for every mutation.
--
-- Port notes:
--   * Schema is brain_coord_mesh (brain-layer domain prefix used by
--     010_consolidated.sql); override at runtime with COORD_SCHEMA.
--   * text[] columns (capabilities, required_capabilities, options) are JSON
--     arrays in NVARCHAR(MAX) with ISJSON checks; jsonb -> NVARCHAR(MAX) JSON.
--     GIN indexes have no Azure SQL equivalent; capability matching is done
--     with OPENJSON in the server.
--   * Text keys use a case-sensitive collation to keep PostgreSQL equality and
--     uniqueness semantics.
--   * The PostgreSQL BEFORE UPDATE touch trigger is NOT recreated: the server
--     uses OUTPUT without INTO, which SQL Server forbids on tables with enabled
--     triggers (Msg 334). Every UPDATE issued by the server sets updated_at.
--   * Atomic claiming uses UPDATE TOP (1) ... WITH (UPDLOCK, READPAST, ROWLOCK)
--     backed by IX_coord_tasks_claim.
--   * Quorum voting keeps PRIMARY KEY (proposal_id, agent_id) on votes.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'brain_coord_mesh')
    EXEC('CREATE SCHEMA [brain_coord_mesh]');
GO

-- Capability directory (#57)
IF OBJECT_ID(N'brain_coord_mesh.agents', 'U') IS NULL
CREATE TABLE [brain_coord_mesh].[agents] (
    [agent_id]        NVARCHAR(128) COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [role]            NVARCHAR(64)  NOT NULL CONSTRAINT [DF_coord_agents_role] DEFAULT (N'worker'),
    [capabilities]    NVARCHAR(MAX) NOT NULL CONSTRAINT [DF_coord_agents_capabilities] DEFAULT (N'[]'),
    [status]          NVARCHAR(16)  NOT NULL CONSTRAINT [DF_coord_agents_status] DEFAULT (N'online'),
    [max_concurrency] INT           NOT NULL CONSTRAINT [DF_coord_agents_max_concurrency] DEFAULT (4),
    [metadata]        NVARCHAR(MAX) NOT NULL CONSTRAINT [DF_coord_agents_metadata] DEFAULT (N'{}'),
    [registered_at]   DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_agents_registered_at] DEFAULT (SYSDATETIMEOFFSET()),
    [last_seen_at]    DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_agents_last_seen_at] DEFAULT (SYSDATETIMEOFFSET()),
    CONSTRAINT [PK_coord_agents] PRIMARY KEY ([agent_id]),
    CONSTRAINT [CK_coord_agents_status] CHECK ([status] IN (N'online', N'busy', N'draining', N'offline')),
    CONSTRAINT [CK_coord_agents_max_concurrency] CHECK ([max_concurrency] >= 0),
    CONSTRAINT [CK_coord_agents_capabilities_json] CHECK (ISJSON([capabilities]) = 1 AND LEFT(LTRIM([capabilities]), 1) = N'['),
    CONSTRAINT [CK_coord_agents_metadata_json] CHECK (ISJSON([metadata]) = 1)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_coord_agents_status' AND object_id = OBJECT_ID(N'brain_coord_mesh.agents'))
    CREATE INDEX [IX_coord_agents_status] ON [brain_coord_mesh].[agents] ([status], [last_seen_at] DESC);
GO

-- Coordination task board (#56/#68/#69)
IF OBJECT_ID(N'brain_coord_mesh.tasks', 'U') IS NULL
CREATE TABLE [brain_coord_mesh].[tasks] (
    [task_id]               UNIQUEIDENTIFIER NOT NULL CONSTRAINT [DF_coord_tasks_task_id] DEFAULT (NEWID()),
    [title]                 NVARCHAR(256) NOT NULL,
    [description]           NVARCHAR(MAX) NOT NULL CONSTRAINT [DF_coord_tasks_description] DEFAULT (N''),
    [required_capabilities] NVARCHAR(MAX) NOT NULL CONSTRAINT [DF_coord_tasks_required_capabilities] DEFAULT (N'[]'),
    [priority]              INT           NOT NULL CONSTRAINT [DF_coord_tasks_priority] DEFAULT (5),
    [status]                NVARCHAR(16)  NOT NULL CONSTRAINT [DF_coord_tasks_status] DEFAULT (N'pending'),
    [assignee]              NVARCHAR(128) COLLATE Latin1_General_100_CS_AS_SC NULL,
    [result]                NVARCHAR(MAX) NULL,
    [created_by]            NVARCHAR(128) NOT NULL,
    [correlation_id]        NVARCHAR(128) NOT NULL,
    [created_at]            DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_tasks_created_at] DEFAULT (SYSDATETIMEOFFSET()),
    [updated_at]            DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_tasks_updated_at] DEFAULT (SYSDATETIMEOFFSET()),
    [claimed_at]            DATETIMEOFFSET(6) NULL,
    [finished_at]           DATETIMEOFFSET(6) NULL,
    CONSTRAINT [PK_coord_tasks] PRIMARY KEY ([task_id]),
    CONSTRAINT [FK_coord_tasks_assignee] FOREIGN KEY ([assignee]) REFERENCES [brain_coord_mesh].[agents] ([agent_id]) ON DELETE SET NULL,
    CONSTRAINT [CK_coord_tasks_priority] CHECK ([priority] BETWEEN 1 AND 10),
    CONSTRAINT [CK_coord_tasks_status] CHECK ([status] IN (N'pending', N'claimed', N'in-progress', N'done', N'failed', N'cancelled')),
    CONSTRAINT [CK_coord_tasks_required_capabilities_json] CHECK (ISJSON([required_capabilities]) = 1 AND LEFT(LTRIM([required_capabilities]), 1) = N'['),
    CONSTRAINT [CK_coord_tasks_result_json] CHECK ([result] IS NULL OR ISJSON([result]) = 1)
);
GO

-- Claim path: status = 'pending' ORDER BY priority DESC, created_at ASC.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_coord_tasks_claim' AND object_id = OBJECT_ID(N'brain_coord_mesh.tasks'))
    CREATE INDEX [IX_coord_tasks_claim] ON [brain_coord_mesh].[tasks] ([status], [priority] DESC, [created_at] ASC);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_coord_tasks_assignee' AND object_id = OBJECT_ID(N'brain_coord_mesh.tasks'))
    CREATE INDEX [IX_coord_tasks_assignee] ON [brain_coord_mesh].[tasks] ([assignee], [status]);
GO

-- Collective decision quorum (#54)
IF OBJECT_ID(N'brain_coord_mesh.proposals', 'U') IS NULL
CREATE TABLE [brain_coord_mesh].[proposals] (
    [proposal_id]    UNIQUEIDENTIFIER NOT NULL CONSTRAINT [DF_coord_proposals_proposal_id] DEFAULT (NEWID()),
    [topic]          NVARCHAR(512) NOT NULL,
    [options]        NVARCHAR(MAX) COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [quorum]         INT           NOT NULL CONSTRAINT [DF_coord_proposals_quorum] DEFAULT (3),
    [status]         NVARCHAR(16)  NOT NULL CONSTRAINT [DF_coord_proposals_status] DEFAULT (N'open'),
    [decision]       NVARCHAR(256) COLLATE Latin1_General_100_CS_AS_SC NULL,
    [created_by]     NVARCHAR(128) NOT NULL,
    [correlation_id] NVARCHAR(128) NOT NULL,
    [deadline]       DATETIMEOFFSET(6) NULL,
    [created_at]     DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_proposals_created_at] DEFAULT (SYSDATETIMEOFFSET()),
    [decided_at]     DATETIMEOFFSET(6) NULL,
    CONSTRAINT [PK_coord_proposals] PRIMARY KEY ([proposal_id]),
    -- array_length(options, 1) >= 2: a JSON array with at least two elements.
    CONSTRAINT [CK_coord_proposals_options] CHECK (ISJSON([options]) = 1 AND LEFT(LTRIM([options]), 1) = N'[' AND JSON_VALUE([options], N'$[1]') IS NOT NULL),
    CONSTRAINT [CK_coord_proposals_quorum] CHECK ([quorum] >= 1),
    CONSTRAINT [CK_coord_proposals_status] CHECK ([status] IN (N'open', N'decided', N'rejected', N'expired'))
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'IX_coord_proposals_status' AND object_id = OBJECT_ID(N'brain_coord_mesh.proposals'))
    CREATE INDEX [IX_coord_proposals_status] ON [brain_coord_mesh].[proposals] ([status]);
GO

IF OBJECT_ID(N'brain_coord_mesh.votes', 'U') IS NULL
CREATE TABLE [brain_coord_mesh].[votes] (
    [proposal_id]    UNIQUEIDENTIFIER NOT NULL,
    [agent_id]       NVARCHAR(128) COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [choice]         NVARCHAR(256) COLLATE Latin1_General_100_CS_AS_SC NOT NULL,
    [weight]         INT           NOT NULL CONSTRAINT [DF_coord_votes_weight] DEFAULT (1),
    [correlation_id] NVARCHAR(128) NOT NULL,
    [voted_at]       DATETIMEOFFSET(6) NOT NULL CONSTRAINT [DF_coord_votes_voted_at] DEFAULT (SYSDATETIMEOFFSET()),
    -- One vote per agent per proposal (idempotent re-vote updates in place).
    CONSTRAINT [PK_coord_votes] PRIMARY KEY ([proposal_id], [agent_id]),
    CONSTRAINT [FK_coord_votes_proposal] FOREIGN KEY ([proposal_id]) REFERENCES [brain_coord_mesh].[proposals] ([proposal_id]) ON DELETE CASCADE,
    CONSTRAINT [CK_coord_votes_weight] CHECK ([weight] >= 1)
);
GO
