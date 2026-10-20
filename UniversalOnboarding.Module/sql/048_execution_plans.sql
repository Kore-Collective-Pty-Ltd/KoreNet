-- ==========================================================================
-- 048_execution_plans.sql — governed execution plans (§42–§43)
-- ops.execution_plans + ops.execution_plan_steps: ordered, gated, evidenced
-- runbook records handed to the Sovereign Control Plane.
-- ==========================================================================

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'ops')
    EXEC('CREATE SCHEMA ops');
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'ops' AND t.name = 'execution_plans')
BEGIN
    CREATE TABLE ops.execution_plans (
        plan_id        uniqueidentifier NOT NULL
            CONSTRAINT PK_execution_plans PRIMARY KEY DEFAULT NEWID(),
        onboarding_id  nvarchar(64)     NOT NULL,
        dsm_id         uniqueidentifier NOT NULL,
        mode           nvarchar(32)     NOT NULL
            CONSTRAINT CK_exec_plans_mode
            CHECK (mode IN ('blue-green','disaster-recovery','rehearsal')),
        state          nvarchar(24)     NOT NULL
            CONSTRAINT CK_exec_plans_state
            CHECK (state IN ('DRAFT','APPROVED','RUNNING','ROLLING_BACK',
                             'ROLLED_BACK','COMPLETED','FAILED')),
        approved_by    nvarchar(128)    NULL,
        approved_at    datetime2        NULL,
        correlation_id nvarchar(64)     NOT NULL,
        created_by     nvarchar(128)    NOT NULL,
        created_at     datetime2        NOT NULL
            CONSTRAINT DF_exec_plans_created DEFAULT SYSUTCDATETIME(),
        updated_at     datetime2        NOT NULL
            CONSTRAINT DF_exec_plans_updated DEFAULT SYSUTCDATETIME(),
        row_version    rowversion       NOT NULL
    );

    CREATE INDEX IX_exec_plans_onboarding ON ops.execution_plans (onboarding_id);
    CREATE INDEX IX_exec_plans_dsm        ON ops.execution_plans (dsm_id);
    CREATE INDEX IX_exec_plans_state      ON ops.execution_plans (state);
END
GO

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'ops' AND t.name = 'execution_plan_steps')
BEGIN
    CREATE TABLE ops.execution_plan_steps (
        step_id          uniqueidentifier NOT NULL
            CONSTRAINT PK_execution_plan_steps PRIMARY KEY DEFAULT NEWID(),
        plan_id          uniqueidentifier NOT NULL,
        seq              int              NOT NULL,
        kind             nvarchar(24)     NOT NULL
            CONSTRAINT CK_exec_steps_kind
            CHECK (kind IN ('deploy','switch','verify','gate','rollback-point','rollback')),
        target           nvarchar(256)    NOT NULL,
        gate_condition   nvarchar(256)    NULL,
        timeout_seconds  int              NOT NULL CONSTRAINT DF_exec_steps_timeout DEFAULT 900,
        evidence_required bit             NOT NULL CONSTRAINT DF_exec_steps_ev DEFAULT 0,
        state            nvarchar(16)     NOT NULL
            CONSTRAINT CK_exec_steps_state
            CHECK (state IN ('PENDING','RUNNING','COMPLETED','FAILED','SKIPPED')),
        evidence_ref     nvarchar(256)    NULL,
        started_at       datetime2        NULL,
        completed_at     datetime2        NULL,
        error            nvarchar(1000)   NULL,
        CONSTRAINT UQ_exec_steps_plan_seq UNIQUE (plan_id, seq)
    );

    CREATE INDEX IX_exec_steps_state ON ops.execution_plan_steps (state);
END
GO
