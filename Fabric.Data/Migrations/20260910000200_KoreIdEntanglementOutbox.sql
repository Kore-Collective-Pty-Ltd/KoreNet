IF OBJECT_ID(N'koreid.entanglement_outbox', 'U') IS NULL
CREATE TABLE koreid.entanglement_outbox (
    tenant_id uniqueidentifier NOT NULL,
    pairing_id nvarchar(450) NOT NULL,
    event_type nvarchar(200) NOT NULL,
    event_id nvarchar(200) NOT NULL,
    created_at_utc datetime2 NOT NULL,
    published_at_utc datetime2,
    next_attempt_at_utc datetime2 NOT NULL DEFAULT sysutcdatetime(),
    lease_id uniqueidentifier,
    lease_until_utc datetime2,
    attempts int NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error_code nvarchar(200),
    PRIMARY KEY (tenant_id, pairing_id, event_type),
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, pairing_id, event_type)
        REFERENCES koreid.entanglement_audit (tenant_id, pairing_id, event_type)
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_koreid_entanglement_outbox_pending'
    AND object_id = OBJECT_ID(N'koreid.entanglement_outbox'))
CREATE INDEX ix_koreid_entanglement_outbox_pending
    ON koreid.entanglement_outbox (tenant_id, next_attempt_at_utc, created_at_utc)
    WHERE published_at_utc IS NULL;

INSERT INTO koreid.entanglement_outbox (tenant_id, pairing_id, event_type, event_id, created_at_utc)
SELECT a.tenant_id, a.pairing_id, a.event_type, JSON_VALUE(a.evidence, '$.KoreId'), a.occurred_at_utc
FROM koreid.entanglement_audit a
WHERE COALESCE(JSON_VALUE(a.evidence, '$.KoreId'), '') <> ''
  AND NOT EXISTS (
      SELECT 1 FROM koreid.entanglement_outbox o
      WHERE o.tenant_id = a.tenant_id AND o.pairing_id = a.pairing_id AND o.event_type = a.event_type);
