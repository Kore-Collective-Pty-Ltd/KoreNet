/* ========================================================================
   §57  Integration call journal — audit-grade record of every outbound
        call to KoreID / KoreCRM / Kore Academy. Credentials and payloads
        are never journaled; target URLs and outcomes are.
   ======================================================================== */

CREATE TABLE audit.integration_calls (
    call_id         uniqueidentifier  NOT NULL CONSTRAINT PK_integration_calls PRIMARY KEY DEFAULT NEWID(),
    gateway         nvarchar(32)      NOT NULL,             -- koreid | korecrm | academy
    operation       nvarchar(64)      NOT NULL,             -- verify | resolve | upsert-party | completion | assign
    target_url      nvarchar(512)     NOT NULL,
    correlation_id  nvarchar(64)      NOT NULL,
    onboarding_id   nvarchar(64)      NULL,
    status_code     int               NULL,
    latency_ms      int               NOT NULL,
    outcome         nvarchar(16)      NOT NULL,             -- SUCCESS | ERROR | TIMEOUT | UNCONFIGURED
    error           nvarchar(1000)    NULL,
    occurred_at     datetime2(3)      NOT NULL DEFAULT SYSUTCDATETIME(),
    row_version     rowversion        NOT NULL
);
GO

CREATE INDEX IX_integration_calls_gateway_at    ON audit.integration_calls (gateway, occurred_at DESC);
CREATE INDEX IX_integration_calls_correlation   ON audit.integration_calls (correlation_id);
CREATE INDEX IX_integration_calls_outcome       ON audit.integration_calls (outcome, occurred_at DESC);
GO
