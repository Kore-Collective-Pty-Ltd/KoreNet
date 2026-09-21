BEGIN;

CREATE SCHEMA ledger_freeze;
REVOKE ALL ON SCHEMA ledger_freeze FROM PUBLIC;

CREATE TABLE ledger_freeze.mappings (
    mapping_id uuid PRIMARY KEY,
    revision bigint NOT NULL CHECK (revision > 0),
    state text NOT NULL CHECK (state IN ('DRAFT','REVIEWED','ACTIVE','SUPERSEDED','REVOKED')),
    tenant_id uuid NOT NULL,
    operational_registry text NOT NULL CHECK (operational_registry = 'public.Vaults'),
    operational_vault_id varchar(100) NOT NULL,
    action text NOT NULL CHECK (action IN ('RELEASE','CORRECT')),
    binding jsonb NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE UNIQUE INDEX one_active_vault_action ON ledger_freeze.mappings
    (operational_registry, operational_vault_id, action) WHERE state = 'ACTIVE';

CREATE TABLE ledger_freeze.mapping_history (
    mapping_id uuid NOT NULL REFERENCES ledger_freeze.mappings(mapping_id),
    revision bigint NOT NULL,
    state text NOT NULL,
    binding jsonb NOT NULL,
    authority_id text NOT NULL,
    acceptance_receipt jsonb NOT NULL,
    correlation_id uuid NOT NULL,
    reason text NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (mapping_id, revision)
);

CREATE TABLE ledger_freeze.operations (
    tenant_id uuid NOT NULL,
    idempotency_sha256 char(64) NOT NULL,
    parameters_sha256 char(64) NOT NULL,
    correlation_id uuid NOT NULL,
    action text NOT NULL,
    result jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, idempotency_sha256)
);

CREATE TABLE ledger_freeze.releases (
    kore_id varchar(50) NOT NULL,
    operational_vault_id varchar(100) NOT NULL,
    freeze_version text NOT NULL,
    mapping_id uuid NOT NULL,
    mapping_revision bigint NOT NULL,
    tenant_id uuid NOT NULL,
    idempotency_sha256 char(64) NOT NULL,
    PRIMARY KEY (kore_id, freeze_version, operational_vault_id),
    FOREIGN KEY (tenant_id, idempotency_sha256)
        REFERENCES ledger_freeze.operations(tenant_id, idempotency_sha256)
);

CREATE TABLE ledger_freeze.corrections (
    correction_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    idempotency_sha256 char(64) NOT NULL,
    mapping_id uuid NOT NULL,
    mapping_revision bigint NOT NULL,
    before_records jsonb NOT NULL,
    correction_evidence jsonb NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY (tenant_id, idempotency_sha256)
        REFERENCES ledger_freeze.operations(tenant_id, idempotency_sha256)
);

CREATE TABLE ledger_freeze.outbox (
    event_id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    correlation_id uuid NOT NULL,
    causation_id uuid NOT NULL,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    timestamp_utc timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE ledger_freeze.outbox_delivery (
    event_id uuid NOT NULL REFERENCES ledger_freeze.outbox(event_id),
    destination text NOT NULL CHECK (destination IN ('EVENTBUS','TEAMS')),
    acknowledged_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (event_id, destination)
);

ALTER TABLE public."LedgerFrozenKoreIds"
    ADD COLUMN "FreezeVersion" bigint GENERATED ALWAYS AS IDENTITY;
CREATE UNIQUE INDEX ledger_freeze_version ON public."LedgerFrozenKoreIds" ("FreezeVersion");

CREATE FUNCTION ledger_freeze.reject_history_change() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Immutable ledger control history' USING ERRCODE = '55000';
END;
$$;

CREATE FUNCTION ledger_freeze.serialize_writer() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'Ledger writer requires read committed isolation' USING ERRCODE = '55000';
    END IF;
    PERFORM pg_advisory_xact_lock(7140777, 1);
    RETURN NULL;
END;
$$;

CREATE FUNCTION ledger_freeze.guard_entry() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Ledger history is append-only; use approved correction evidence' USING ERRCODE = '55000';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public."LedgerFrozenKoreIds" frozen
        WHERE frozen."KoreId" = NEW."KoreId"
          AND NOT EXISTS (
              SELECT 1 FROM ledger_freeze.releases released
              WHERE released.kore_id = frozen."KoreId"
                AND released.freeze_version = frozen."FreezeVersion"::text
                                AND released.operational_vault_id = NEW."VaultId"
          )
    ) THEN
        RAISE EXCEPTION 'KoreID is frozen' USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER ledger_entry_writer_lock BEFORE INSERT OR UPDATE OR DELETE
    ON public."ShadowLedgerEntries" FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.serialize_writer();
CREATE TRIGGER ledger_entry_freeze_guard BEFORE INSERT OR UPDATE OR DELETE
    ON public."ShadowLedgerEntries" FOR EACH ROW EXECUTE FUNCTION ledger_freeze.guard_entry();
CREATE TRIGGER ledger_entry_no_truncate BEFORE TRUNCATE ON public."ShadowLedgerEntries"
    FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER freeze_writer_lock BEFORE INSERT OR UPDATE OR DELETE
    ON public."LedgerFrozenKoreIds" FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.serialize_writer();
CREATE TRIGGER freeze_preserve_history BEFORE UPDATE OR DELETE OR TRUNCATE
    ON public."LedgerFrozenKoreIds" FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER mapping_writer_lock BEFORE INSERT OR UPDATE OR DELETE
    ON ledger_freeze.mappings FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.serialize_writer();
CREATE TRIGGER mapping_history_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.mapping_history FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER operations_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.operations FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER releases_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.releases FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER corrections_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.corrections FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER outbox_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.outbox FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();
CREATE TRIGGER delivery_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON ledger_freeze.outbox_delivery FOR EACH STATEMENT EXECUTE FUNCTION ledger_freeze.reject_history_change();

REVOKE ALL ON ALL TABLES IN SCHEMA ledger_freeze FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA ledger_freeze FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA ledger_freeze FROM PUBLIC;
COMMIT;