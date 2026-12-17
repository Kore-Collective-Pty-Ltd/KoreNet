CREATE TABLE IF NOT EXISTS koreid.entanglement_outbox (
    tenant_id uuid NOT NULL,
    pairing_id text NOT NULL,
    event_type text NOT NULL,
    event_id text NOT NULL,
    created_at_utc timestamptz NOT NULL,
    published_at_utc timestamptz,
    next_attempt_at_utc timestamptz NOT NULL DEFAULT now(),
    lease_id uuid,
    lease_until_utc timestamptz,
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error_code text,
    PRIMARY KEY (tenant_id, pairing_id, event_type),
    UNIQUE (tenant_id, event_id),
    FOREIGN KEY (tenant_id, pairing_id, event_type)
        REFERENCES koreid.entanglement_audit (tenant_id, pairing_id, event_type)
);

CREATE INDEX IF NOT EXISTS ix_koreid_entanglement_outbox_pending
    ON koreid.entanglement_outbox (tenant_id, next_attempt_at_utc, created_at_utc)
    WHERE published_at_utc IS NULL;

INSERT INTO koreid.entanglement_outbox (tenant_id, pairing_id, event_type, event_id, created_at_utc)
SELECT tenant_id, pairing_id, event_type, evidence ->> 'KoreId', occurred_at_utc
FROM koreid.entanglement_audit
WHERE COALESCE(evidence ->> 'KoreId', '') <> ''
ON CONFLICT (tenant_id, pairing_id, event_type) DO NOTHING;