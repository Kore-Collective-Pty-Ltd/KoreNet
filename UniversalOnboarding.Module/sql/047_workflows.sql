-- ==========================================================================
-- 047_workflows.sql — durable workflow runs + checkpoints (§34–§36)
-- onboarding.workflow_runs: host-agnostic run handle.
-- onboarding.workflow_checkpoints: durable step log — written BEFORE each
-- step executes; replay rebuilds run state from this table alone.
-- ==========================================================================

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'onboarding' AND t.name = 'workflow_runs')
BEGIN
    CREATE TABLE onboarding.workflow_runs (
        run_id              uniqueidentifier NOT NULL
            CONSTRAINT PK_workflow_runs PRIMARY KEY DEFAULT NEWID(),
        onboarding_id       nvarchar(64)     NOT NULL,
        host                nvarchar(32)     NOT NULL
            CONSTRAINT CK_workflow_runs_host CHECK (host IN ('inprocess', 'durable-functions')),
        state               nvarchar(24)     NOT NULL
            CONSTRAINT CK_workflow_runs_state
            CHECK (state IN ('RUNNING','WAITING_SIGNAL','COMPLETED','FAULTED','TERMINATED')),
        current_step        nvarchar(64)     NOT NULL CONSTRAINT DF_workflow_step DEFAULT '',
        external_instance_id nvarchar(128)   NULL,
        correlation_id      nvarchar(64)     NOT NULL,
        created_by          nvarchar(128)    NOT NULL,
        created_at          datetime2        NOT NULL
            CONSTRAINT DF_workflow_created DEFAULT SYSUTCDATETIME(),
        updated_at          datetime2        NOT NULL
            CONSTRAINT DF_workflow_updated DEFAULT SYSUTCDATETIME(),
        fault_reason        nvarchar(1000)   NULL,
        row_version         rowversion       NOT NULL
    );

    CREATE INDEX IX_workflow_runs_onboarding ON onboarding.workflow_runs (onboarding_id);
    CREATE INDEX IX_workflow_runs_state      ON onboarding.workflow_runs (state);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'onboarding' AND t.name = 'workflow_checkpoints')
BEGIN
    CREATE TABLE onboarding.workflow_checkpoints (
        checkpoint_id   bigint            IDENTITY(1,1)
            CONSTRAINT PK_workflow_checkpoints PRIMARY KEY,
        run_id          uniqueidentifier  NOT NULL,
        seq             int               NOT NULL,
        signal          nvarchar(128)     NOT NULL,
        result_state    nvarchar(64)      NOT NULL,
        outcome         nvarchar(16)      NOT NULL
            CONSTRAINT CK_workflow_cp_outcome CHECK (outcome IN ('OK','FAILED')),
        error           nvarchar(1000)    NULL,
        occurred_at     datetime2         NOT NULL
            CONSTRAINT DF_workflow_cp_occurred DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_workflow_cp_run_seq UNIQUE (run_id, seq)
    );
END
GO
