-- KoreNet Multi-Agent Coordinator — schema
-- Backing store for the Coordinator MCP server (fleet cognition).
-- Azure SQL / SQL Server (T-SQL).
--
-- GOVERNANCE: coordination state only. No financial execution. Tasks NEVER
-- represent money movement; they are work-coordination records. Events emitted
-- for every mutation.
--
-- Enhancements: #45 fleet collective memory, #54 distributed consensus,
-- #56 agent swarm coordination, #57 context-aware routing, #58 global
-- awareness map, #59 multi-agent cognition, #68 function mesh, #69
-- self-organizing workflows, #6 load-aware broker.
--
-- sqlcmd-compatible: apply with
--   sqlcmd -S <server> -d KoreNetProd -G -i schema.sql
--
-- Array/JSON columns are stored as NVARCHAR(MAX) JSON text; the server parses
-- them via OPENJSON/JSON.parse at the application layer.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'coord_mesh')
    EXEC(N'CREATE SCHEMA coord_mesh');
GO

-- Capability directory (#57)
IF OBJECT_ID(N'coord_mesh.agents', N'U') IS NULL
CREATE TABLE coord_mesh.agents (
    agent_id        NVARCHAR(128) NOT NULL,
    role            NVARCHAR(64) NOT NULL DEFAULT 'worker',
    capabilities    NVARCHAR(MAX) NOT NULL DEFAULT N'[]' CHECK (ISJSON(capabilities) = 1),
    status          NVARCHAR(16) NOT NULL DEFAULT 'online' CHECK (status IN ('online', 'busy', 'draining', 'offline')),
    max_concurrency INT NOT NULL DEFAULT 4 CHECK (max_concurrency >= 0),
    metadata        NVARCHAR(MAX) NOT NULL DEFAULT N'{}' CHECK (ISJSON(metadata) = 1),
    registered_at   DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    last_seen_at    DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_agents PRIMARY KEY (agent_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_agents_status' AND object_id = OBJECT_ID(N'coord_mesh.agents'))
    CREATE INDEX ix_agents_status ON coord_mesh.agents (status);
GO
-- NB: the former GIN index on capabilities has no NVARCHAR(MAX) equivalent;
-- capability containment is evaluated via OPENJSON at query time.

-- Coordination task board (#56/#68/#69)
IF OBJECT_ID(N'coord_mesh.tasks', N'U') IS NULL
CREATE TABLE coord_mesh.tasks (
    task_id                UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    title                  NVARCHAR(256) NOT NULL,
    description            NVARCHAR(MAX) NOT NULL DEFAULT N'',
    required_capabilities  NVARCHAR(MAX) NOT NULL DEFAULT N'[]' CHECK (ISJSON(required_capabilities) = 1),
    priority               INT NOT NULL DEFAULT 5 CHECK (priority BETWEEN 1 AND 10),
    status                 NVARCHAR(16) NOT NULL DEFAULT 'pending'
                             CHECK (status IN ('pending', 'claimed', 'in-progress', 'done', 'failed', 'cancelled')),
    assignee               NVARCHAR(128) NULL REFERENCES coord_mesh.agents(agent_id) ON DELETE SET NULL,
    result                 NVARCHAR(MAX) NULL,
    created_by             NVARCHAR(128) NOT NULL,
    correlation_id         NVARCHAR(64) NOT NULL,
    created_at             DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    updated_at             DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    claimed_at             DATETIME2 NULL,
    finished_at            DATETIME2 NULL,
    CONSTRAINT pk_tasks PRIMARY KEY (task_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_tasks_status' AND object_id = OBJECT_ID(N'coord_mesh.tasks'))
    CREATE INDEX ix_tasks_status   ON coord_mesh.tasks (status);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_tasks_assignee' AND object_id = OBJECT_ID(N'coord_mesh.tasks'))
    CREATE INDEX ix_tasks_assignee ON coord_mesh.tasks (assignee);
GO
-- NB: the former GIN index on required_capabilities has no NVARCHAR(MAX)
-- equivalent; capability subset checks run via OPENJSON at query time.

-- Collective decision quorum (#54)
IF OBJECT_ID(N'coord_mesh.proposals', N'U') IS NULL
CREATE TABLE coord_mesh.proposals (
    proposal_id     UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
    topic           NVARCHAR(512) NOT NULL,
    options         NVARCHAR(MAX) NOT NULL CHECK (ISJSON(options) = 1),  -- JSON array; >=2 options enforced by coord_openProposal
    quorum          INT NOT NULL DEFAULT 3 CHECK (quorum >= 1),
    status          NVARCHAR(16) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'decided', 'rejected', 'expired')),
    decision        NVARCHAR(256) NULL,
    created_by      NVARCHAR(128) NOT NULL,
    correlation_id  NVARCHAR(64) NOT NULL,
    deadline        DATETIME2 NULL,
    created_at      DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    decided_at      DATETIME2 NULL,
    CONSTRAINT pk_proposals PRIMARY KEY (proposal_id)
);
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_proposals_status' AND object_id = OBJECT_ID(N'coord_mesh.proposals'))
    CREATE INDEX ix_proposals_status ON coord_mesh.proposals (status);
GO

IF OBJECT_ID(N'coord_mesh.votes', N'U') IS NULL
CREATE TABLE coord_mesh.votes (
    proposal_id     UNIQUEIDENTIFIER NOT NULL REFERENCES coord_mesh.proposals(proposal_id) ON DELETE CASCADE,
    agent_id        NVARCHAR(128) NOT NULL,
    choice          NVARCHAR(256) NOT NULL,
    weight          INT NOT NULL DEFAULT 1 CHECK (weight >= 1),
    correlation_id  NVARCHAR(64) NOT NULL,
    voted_at        DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT pk_votes PRIMARY KEY (proposal_id, agent_id)
);
GO

-- updated_at maintenance: formerly a plpgsql BEFORE UPDATE trigger.
CREATE OR ALTER TRIGGER coord_mesh.trg_tasks_touch
ON coord_mesh.tasks
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    UPDATE t SET updated_at = SYSUTCDATETIME()
    FROM coord_mesh.tasks t
    INNER JOIN inserted i ON t.task_id = i.task_id;
END
GO
