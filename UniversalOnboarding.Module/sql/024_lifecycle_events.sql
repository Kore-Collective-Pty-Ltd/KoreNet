-- =====================================================================
-- Universal Onboarding — Lifecycle Event Outbox (§51)
-- Engine: Microsoft SQL Server 2022+ / Azure SQL Database ONLY.
-- Schema: audit. Canonical lifecycle events land here transactionally with
-- the state change (AuditFabric → LifecycleEvents.ToOutbox); a Service Bus
-- publisher adapter drains pending rows to topic onboarding.lifecycle.v1
-- via LifecycleEventService.ClaimBatchAsync.
-- publish_status: pending | published | failed.
-- =====================================================================
SET NOCOUNT ON;
GO

IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = 'audit')
    EXEC('CREATE SCHEMA audit AUTHORIZATION dbo');
GO

-- ---------- audit.lifecycle_events ----------
CREATE TABLE audit.lifecycle_events (
    id              bigint        IDENTITY(1,1) NOT NULL CONSTRAINT PK_lifecycle_events PRIMARY KEY,
    event_type      nvarchar(64)  NOT NULL,
    onboarding_id   nvarchar(64)  NOT NULL CONSTRAINT DF_le_onboarding DEFAULT '',
    tenant_id       nvarchar(64)  NOT NULL CONSTRAINT DF_le_tenant DEFAULT '',
    correlation_id  nvarchar(64)  NOT NULL,
    payload_json    nvarchar(max) NOT NULL CONSTRAINT DF_le_payload DEFAULT '{}',
    occurred_at     datetime2     NOT NULL CONSTRAINT DF_le_occurred DEFAULT SYSUTCDATETIME(),
    publish_status  nvarchar(16)  NOT NULL CONSTRAINT DF_le_status DEFAULT 'pending'
                    CONSTRAINT CK_le_status CHECK (publish_status IN ('pending','published','failed')),
    published_at    datetime2     NULL,
    attempts        int           NOT NULL CONSTRAINT DF_le_attempts DEFAULT 0
);
-- Drain seam: oldest pending first.
CREATE INDEX IX_lifecycle_events_status_occurred ON audit.lifecycle_events (publish_status, occurred_at);
-- Per-onboarding event trail.
CREATE INDEX IX_lifecycle_events_onboarding ON audit.lifecycle_events (onboarding_id, occurred_at);
GO
