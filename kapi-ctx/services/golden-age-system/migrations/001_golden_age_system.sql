-- G.A.S. (Golden Age System) — Azure SQL / MSSQL schema baseline.
-- Applied via the reviewed migration pipeline (db/azure-sql). Never
-- auto-applied at service startup. Idempotent guards included.

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'gas')
    EXEC('CREATE SCHEMA gas');
GO

IF OBJECT_ID('gas.receipt', 'U') IS NULL
CREATE TABLE gas.receipt (
    id                       BIGINT IDENTITY(1,1) PRIMARY KEY,
    tenant_id                NVARCHAR(128)  NOT NULL,
    transaction_id           NVARCHAR(128)  NOT NULL,
    correlation_id           NVARCHAR(128)  NOT NULL,
    causation_id             NVARCHAR(128)  NOT NULL,
    stage                    NVARCHAR(16)   NOT NULL,
    receipt_id               NVARCHAR(128)  NOT NULL,
    predecessor_receipt_id   NVARCHAR(128)  NOT NULL DEFAULT '',
    observed_at_utc          DATETIMEOFFSET NOT NULL,
    status                   NVARCHAR(8)    NOT NULL,
    canonical_sha256         CHAR(64)       NOT NULL,
    payload_json             NVARCHAR(MAX)  NOT NULL,
    received_at_utc          DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT uq_gas_receipt_scope UNIQUE (tenant_id, transaction_id, receipt_id),
    CONSTRAINT uq_gas_receipt_stage UNIQUE (tenant_id, transaction_id, stage),
    CONSTRAINT ck_gas_receipt_stage CHECK
        (stage IN ('admit','approve','screen','settle','post','visible','attest'))
);
GO
CREATE NONCLUSTERED INDEX ix_gas_receipt_scope
    ON gas.receipt (tenant_id, transaction_id, received_at_utc);
GO

IF OBJECT_ID('gas.evaluation', 'U') IS NULL
CREATE TABLE gas.evaluation (
    evaluation_id       UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
    tenant_id           NVARCHAR(128)  NOT NULL,
    transaction_id      NVARCHAR(128)  NOT NULL,
    correlation_id      NVARCHAR(128)  NOT NULL,
    causation_id        NVARCHAR(128)  NOT NULL,
    status              NVARCHAR(8)    NOT NULL,
    evidence_coverage   NVARCHAR(16)   NOT NULL,
    report_json         NVARCHAR(MAX)  NOT NULL,
    evaluated_at_utc    DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT ck_gas_evaluation_status CHECK (status IN ('PASS','FAIL'))
);
GO
CREATE NONCLUSTERED INDEX ix_gas_evaluation_scope
    ON gas.evaluation (tenant_id, transaction_id, evaluated_at_utc DESC);
GO

-- Transactional outbox — domain events are written in the same transaction
-- as the state change; the dispatcher drains to Service Bus at-least-once.
IF OBJECT_ID('gas.outbox', 'U') IS NULL
CREATE TABLE gas.outbox (
    outbox_id        BIGINT IDENTITY(1,1) PRIMARY KEY,
    topic            NVARCHAR(256)  NOT NULL,
    event_type       NVARCHAR(128)  NOT NULL,
    payload_json     NVARCHAR(MAX)  NOT NULL,
    correlation_id   NVARCHAR(128)  NOT NULL DEFAULT '',
    created_at_utc   DATETIME2(7)   NOT NULL DEFAULT SYSUTCDATETIME(),
    published_at_utc DATETIME2(7)   NULL,
    attempts         INT            NOT NULL DEFAULT 0
);
GO
CREATE NONCLUSTERED INDEX ix_gas_outbox_pending
    ON gas.outbox (published_at_utc, outbox_id)
    WHERE published_at_utc IS NULL;
GO

IF OBJECT_ID('gas.genesis_state', 'U') IS NULL
CREATE TABLE gas.genesis_state (
    id              INT NOT NULL PRIMARY KEY CHECK (id = 1),
    current_state   NVARCHAR(64) NOT NULL,
    entered_at_utc  DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    evidence_json   NVARCHAR(MAX) NOT NULL DEFAULT '{}'
);
GO

IF OBJECT_ID('gas.genesis_transition', 'U') IS NULL
CREATE TABLE gas.genesis_transition (
    seq              BIGINT IDENTITY(1,1) PRIMARY KEY,
    from_state       NVARCHAR(64) NOT NULL,
    to_state         NVARCHAR(64) NOT NULL,
    attempted_at_utc DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    result           NVARCHAR(16) NOT NULL,
    unmet_json       NVARCHAR(MAX) NOT NULL DEFAULT '[]',
    evidence_json    NVARCHAR(MAX) NOT NULL DEFAULT '{}'
);
GO

IF OBJECT_ID('gas.audit_event', 'U') IS NULL
CREATE TABLE gas.audit_event (
    seq            BIGINT IDENTITY(1,1) PRIMARY KEY,
    event_type     NVARCHAR(128) NOT NULL,
    correlation_id NVARCHAR(128) NOT NULL DEFAULT '',
    payload_json   NVARCHAR(MAX) NOT NULL,
    at_utc         DATETIME2(7)  NOT NULL DEFAULT SYSUTCDATETIME()
);
GO
CREATE NONCLUSTERED INDEX ix_gas_audit_correlation
    ON gas.audit_event (correlation_id, at_utc);
GO

IF OBJECT_ID('gas.gate_result', 'U') IS NULL
CREATE TABLE gas.gate_result (
    seq              BIGINT IDENTITY(1,1) PRIMARY KEY,
    gate_id          NVARCHAR(64) NOT NULL,
    result           NVARCHAR(32) NOT NULL,
    findings_json    NVARCHAR(MAX) NOT NULL DEFAULT '{}',
    evaluated_at_utc DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME()
);
GO
CREATE NONCLUSTERED INDEX ix_gas_gate_result_gate
    ON gas.gate_result (gate_id, evaluated_at_utc DESC);
GO
