-- KoreID Entanglement Outbox (Azure SQL / SQL Server)
-- T-SQL port of the retired PostgreSQL migration (retired/pg-fabric-migrations/
-- 20260910000200_KoreIdEntanglementOutbox.sql). The KoreID foundation migration
-- runner targets Azure SQL exclusively; the PG original could never execute here.

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
GO

IF OBJECT_ID(N'koreid.entanglement_outbox', 'U') IS NULL
BEGIN
    CREATE TABLE koreid.entanglement_outbox (
        tenant_id           uniqueidentifier NOT NULL,
        pairing_id          nvarchar(256)    NOT NULL,
        event_type          nvarchar(128)    NOT NULL,
        event_id            nvarchar(256)    NOT NULL,
        created_at_utc      datetimeoffset   NOT NULL,
        published_at_utc    datetimeoffset   NULL,
        next_attempt_at_utc datetimeoffset   NOT NULL
            CONSTRAINT DF_koreid_entanglement_outbox_next_attempt DEFAULT SYSUTCDATETIME(),
        lease_id            uniqueidentifier NULL,
        lease_until_utc     datetimeoffset   NULL,
        attempts            int              NOT NULL
            CONSTRAINT DF_koreid_entanglement_outbox_attempts DEFAULT 0,
        last_error_code     nvarchar(256)    NULL,
        CONSTRAINT PK_koreid_entanglement_outbox
            PRIMARY KEY (tenant_id, pairing_id, event_type),
        CONSTRAINT UQ_koreid_entanglement_outbox_event
            UNIQUE (tenant_id, event_id),
        CONSTRAINT FK_koreid_entanglement_outbox_audit
            FOREIGN KEY (tenant_id, pairing_id, event_type)
            REFERENCES koreid.entanglement_audit (tenant_id, pairing_id, event_type),
        CONSTRAINT CK_koreid_entanglement_outbox_attempts
            CHECK (attempts >= 0)
    );

    CREATE INDEX ix_koreid_entanglement_outbox_pending
        ON koreid.entanglement_outbox (tenant_id, next_attempt_at_utc, created_at_utc)
        WHERE published_at_utc IS NULL;
END
GO

-- Backfill unpublished audit events into the outbox (PG ON CONFLICT DO NOTHING
-- -> NOT EXISTS anti-join). Idempotent.
INSERT INTO koreid.entanglement_outbox
    (tenant_id, pairing_id, event_type, event_id, created_at_utc)
SELECT a.tenant_id, a.pairing_id, a.event_type,
       JSON_VALUE(a.evidence, '$.KoreId'), a.occurred_at_utc
FROM koreid.entanglement_audit a
WHERE COALESCE(JSON_VALUE(a.evidence, '$.KoreId'), N'') <> N''
  AND NOT EXISTS (SELECT 1
                  FROM koreid.entanglement_outbox o
                  WHERE o.tenant_id = a.tenant_id
                    AND o.pairing_id = a.pairing_id
                    AND o.event_type = a.event_type);
GO
