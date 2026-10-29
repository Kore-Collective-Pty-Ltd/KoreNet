-- omega-cascade-store.sql
-- Durable store for KoreNet.OmegaEngine/Cascades (ICascadeStore -> SqlCascadeStore).
-- Idempotent: safe to run repeatedly.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'omega_cascade')
    EXEC('CREATE SCHEMA omega_cascade');
GO

IF OBJECT_ID('omega_cascade.events', 'U') IS NULL
BEGIN
    -- One row per submitted CascadeEvent; PK enforces event-level idempotency.
    CREATE TABLE omega_cascade.events
    (
        event_id    NVARCHAR(128)   NOT NULL CONSTRAINT PK_omega_cascade_events PRIMARY KEY,
        recorded_at DATETIMEOFFSET  NOT NULL
    );
END
GO

IF OBJECT_ID('omega_cascade.runs', 'U') IS NULL
BEGIN
    -- Latest CascadeRun per event (MERGE-updated as the run progresses).
    CREATE TABLE omega_cascade.runs
    (
        event_id    NVARCHAR(128)   NOT NULL CONSTRAINT PK_omega_cascade_runs PRIMARY KEY,
        run_id      NVARCHAR(160)   NOT NULL,
        family      NVARCHAR(64)    NOT NULL,
        status      NVARCHAR(32)    NOT NULL,
        stages_json NVARCHAR(MAX)   NOT NULL,
        updated_at  DATETIMEOFFSET  NOT NULL
    );
END
GO

IF OBJECT_ID('omega_cascade.audit', 'U') IS NULL
BEGIN
    -- Append-only audit trail; ordered by identity column for replay.
    CREATE TABLE omega_cascade.audit
    (
        id       BIGINT           IDENTITY(1,1) CONSTRAINT PK_omega_cascade_audit PRIMARY KEY,
        event_id NVARCHAR(128)   NOT NULL,
        stage_id NVARCHAR(128)   NOT NULL,
        action   NVARCHAR(64)    NOT NULL,
        detail   NVARCHAR(MAX)   NULL,
        at       DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_cascade_audit_event ON omega_cascade.audit (event_id, id);
END
GO

IF OBJECT_ID('omega_cascade.dead_letters', 'U') IS NULL
BEGIN
    -- Dead-lettered events/stages for recovery replay (section 13).
    CREATE TABLE omega_cascade.dead_letters
    (
        id         BIGINT           IDENTITY(1,1) CONSTRAINT PK_omega_cascade_dead_letters PRIMARY KEY,
        event_id   NVARCHAR(128)   NOT NULL,
        stage_id   NVARCHAR(128)   NOT NULL,
        reason     NVARCHAR(MAX)   NOT NULL,
        event_json NVARCHAR(MAX)   NOT NULL,
        stage_json NVARCHAR(MAX)   NOT NULL,
        at         DATETIMEOFFSET  NOT NULL
    );

    CREATE INDEX IX_omega_cascade_dead_letters_event ON omega_cascade.dead_letters (event_id);
END
GO
