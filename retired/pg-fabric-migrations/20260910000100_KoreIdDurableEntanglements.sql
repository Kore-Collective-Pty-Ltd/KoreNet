CREATE SCHEMA IF NOT EXISTS koreid;

CREATE TABLE IF NOT EXISTS koreid.entanglements (
    tenant_id uuid NOT NULL,
    pairing_id text NOT NULL,
    record jsonb NOT NULL,
    PRIMARY KEY (tenant_id, pairing_id),
    CHECK (record ->> 'PairingId' IS NOT NULL AND record ->> 'PairingId' = pairing_id),
    CHECK (COALESCE(length(record ->> 'KoreIdA'), 0) > 0),
    CHECK (COALESCE(length(record ->> 'KoreIdB'), 0) > 0),
    CHECK (record ->> 'KoreIdA' <> record ->> 'KoreIdB'),
    CHECK (COALESCE(length(record ->> 'Purpose'), 0) > 0),
    CHECK (record ? 'Revoked' AND record -> 'Revoked' IN ('true'::jsonb, 'false'::jsonb)),
    CHECK (record -> 'Revoked' = 'false'::jsonb OR
        (COALESCE(length(record ->> 'RevokedReason'), 0) > 0
         AND record ->> 'RevokedAtUtc' IS NOT NULL))
);

CREATE TABLE IF NOT EXISTS koreid.entanglement_audit (
    tenant_id uuid NOT NULL,
    pairing_id text NOT NULL,
    event_type text NOT NULL,
    occurred_at_utc timestamptz NOT NULL,
    evidence jsonb NOT NULL,
    PRIMARY KEY (tenant_id, pairing_id, event_type),
    FOREIGN KEY (tenant_id, pairing_id) REFERENCES koreid.entanglements (tenant_id, pairing_id),
    CHECK (event_type IN ('KoreIdEntanglement.Created', 'KoreIdEntanglement.Revoked'))
);

CREATE INDEX IF NOT EXISTS ix_koreid_entanglements_entity_a
    ON koreid.entanglements (tenant_id, (record ->> 'KoreIdA'));
CREATE INDEX IF NOT EXISTS ix_koreid_entanglements_entity_b
    ON koreid.entanglements (tenant_id, (record ->> 'KoreIdB'));

CREATE OR REPLACE FUNCTION koreid.guard_entanglement_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'KoreID relationships cannot be deleted; revoke them';
    END IF;
    IF OLD.tenant_id <> NEW.tenant_id OR OLD.pairing_id <> NEW.pairing_id
       OR (OLD.record - ARRAY['Revoked', 'RevokedAtUtc', 'RevokedReason'])
          IS DISTINCT FROM (NEW.record - ARRAY['Revoked', 'RevokedAtUtc', 'RevokedReason']) THEN
        RAISE EXCEPTION 'KoreID relationship identity and binding are immutable';
    END IF;
    IF OLD.record -> 'Revoked' = 'true'::jsonb AND OLD.record IS DISTINCT FROM NEW.record THEN
        RAISE EXCEPTION 'KoreID revocation evidence is permanent';
    END IF;
    IF OLD.record IS DISTINCT FROM NEW.record AND NEW.record -> 'Revoked' <> 'true'::jsonb THEN
        RAISE EXCEPTION 'Only KoreID relationship revocation is permitted';
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION koreid.guard_entanglement_audit()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'KoreID relationship audit records are append-only';
END;
$$;

DROP TRIGGER IF EXISTS koreid_entanglement_mutation_guard ON koreid.entanglements;
CREATE TRIGGER koreid_entanglement_mutation_guard BEFORE UPDATE OR DELETE
    ON koreid.entanglements FOR EACH ROW EXECUTE FUNCTION koreid.guard_entanglement_mutation();
DROP TRIGGER IF EXISTS koreid_entanglement_audit_guard ON koreid.entanglement_audit;
CREATE TRIGGER koreid_entanglement_audit_guard BEFORE UPDATE OR DELETE
    ON koreid.entanglement_audit FOR EACH ROW EXECUTE FUNCTION koreid.guard_entanglement_audit();