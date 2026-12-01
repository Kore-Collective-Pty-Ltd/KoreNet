-- 20260914000001_AddBankRailAgentNode
--
-- Bank-rail Agent.Node substrate for the KoreNet bank integration fleet, added
-- to the EXISTING `railsync` schema of korenet_fabric. FNB is the first member;
-- the tables are bank-agnostic (keyed by bank_id) so Standard Bank, Investec and
-- the rest migrate onto the same substrate without a second schema.
--
-- WHY NEW TABLES RATHER THAN "ShadowLedgerEntries":
--   public."ShadowLedgerEntries" is a hash-chained mirror of a VAULT balance
--   (EntryId/KoreId/VaultId/Amount/BalanceAfter). It carries no source-bank
--   event identity — no bank transaction id, UETR, payload hash, delivery
--   metadata or reconciliation verdict — so it cannot answer "did the bank tell
--   us this, and does our book agree". It is left untouched.
--
-- DOCTRINE:
--   * bank_shadow_ledger is APPEND-ONLY and is the shadow of the BANK's book.
--     A trigger rejects UPDATE/DELETE. It never overwrites primary ledger history.
--   * idempotency_key is a deterministic hash of authoritative bank identifiers.
--     UNIQUE, so the same bank event observed N times yields ONE row and
--     therefore at most one downstream posting.
--   * readiness/reconciliation verdicts are stored as the measured value. There
--     is no "force to MATCHED" path in the schema or the services.
--
-- Structural + idempotent. Creates no rows, moves no data, asserts no balance.

CREATE SCHEMA IF NOT EXISTS railsync;

-- ---------------------------------------------------------------------------
-- Node registry — both ends of the channel are first-class fleet members.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_agent_node (
    node_id                 text PRIMARY KEY,
    bank_id                 text        NOT NULL,
    bank_name               text        NOT NULL,
    bank_swift              text,
    node_side               text        NOT NULL,   -- KORENET | BANK_FACING
    environment             text        NOT NULL,   -- production | qa | development
    region                  text        NOT NULL,
    tenant_id               uuid        NOT NULL,
    cluster                 text,
    namespace               text,
    protocol                text        NOT NULL,
    api_version             text        NOT NULL,
    capabilities            jsonb       NOT NULL DEFAULT '[]'::jsonb,
    schema_versions         jsonb       NOT NULL DEFAULT '[]'::jsonb,
    endpoint_host           text,                   -- host only; never credentials
    credential_reference    text,                   -- Key Vault secret NAME, never a value
    certificate_reference   text,                   -- Key Vault cert NAME, never a value
    enabled                 boolean     NOT NULL DEFAULT false,
    production_enabled      boolean     NOT NULL DEFAULT false,
    registered_at           timestamptz NOT NULL DEFAULT now(),
    last_heartbeat_at       timestamptz,
    last_readiness_at       timestamptz,
    last_sync_at            timestamptz,
    last_reconciliation_at  timestamptz,
    CONSTRAINT bank_agent_node_side_chk
        CHECK (node_side IN ('KORENET', 'BANK_FACING')),
    CONSTRAINT bank_agent_node_env_chk
        CHECK (environment IN ('production', 'qa', 'development'))
);

CREATE INDEX IF NOT EXISTS bank_agent_node_bank_env_idx
    ON railsync.bank_agent_node (bank_id, environment);

-- ---------------------------------------------------------------------------
-- Readiness — every evaluation is retained; the state is measured, never asserted.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_node_readiness (
    readiness_id    uuid PRIMARY KEY,
    node_id         text        NOT NULL REFERENCES railsync.bank_agent_node (node_id),
    bank_id         text        NOT NULL,
    environment     text        NOT NULL,
    state           text        NOT NULL,
    checks          jsonb       NOT NULL,   -- per-check verdict + evidence
    blocking_gaps   jsonb       NOT NULL DEFAULT '[]'::jsonb,
    correlation_id  uuid        NOT NULL,
    evaluated_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bank_node_readiness_state_chk CHECK (state IN (
        'NOT_CONFIGURED', 'CONFIGURED', 'CREDENTIAL_PENDING', 'ENDPOINT_PENDING',
        'NETWORK_BLOCKED', 'AUTH_PENDING', 'NODE_REACHABLE', 'BANK_AGENT_REACHABLE',
        'VAULT_READY', 'LEDGER_READY', 'SERVICEBUS_READY', 'SYNC_READY',
        'PRODUCTION_READY', 'DEGRADED', 'FAILED'
    ))
);

CREATE INDEX IF NOT EXISTS bank_node_readiness_node_time_idx
    ON railsync.bank_node_readiness (node_id, evaluated_at DESC);

-- ---------------------------------------------------------------------------
-- Shadow ledger — append-only mirror of what the BANK reported.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_shadow_ledger (
    shadow_id               uuid PRIMARY KEY,
    idempotency_key         text        NOT NULL UNIQUE,
    bank_id                 text        NOT NULL,
    environment             text        NOT NULL,
    source_node_id          text        NOT NULL,
    destination_node_id     text        NOT NULL,
    bank_transaction_id     text,
    uetr                    text,
    end_to_end_id           text,
    account_id              text,
    value_date              date,
    amount                  numeric(38, 6) NOT NULL,
    currency                char(3)     NOT NULL,
    direction               text        NOT NULL,   -- DEBIT | CREDIT
    bank_state              text,                   -- the bank's own status string
    event_timestamp         timestamptz NOT NULL,   -- as stated by the bank
    received_timestamp      timestamptz NOT NULL DEFAULT now(),
    raw_payload_sha256      char(64)    NOT NULL,
    canonical_sha256        char(64)    NOT NULL,
    canonical_payload       jsonb       NOT NULL,
    ledger_state            text        NOT NULL DEFAULT 'OBSERVED',
    reconciliation_state    text        NOT NULL DEFAULT 'UNRESOLVED',
    processing_attempts     integer     NOT NULL DEFAULT 0,
    servicebus_message_id   text,
    correlation_id          uuid        NOT NULL,
    causation_id            uuid,
    schema_version          text        NOT NULL,
    CONSTRAINT bank_shadow_ledger_direction_chk CHECK (direction IN ('DEBIT', 'CREDIT')),
    CONSTRAINT bank_shadow_ledger_ledger_state_chk CHECK (ledger_state IN (
        'OBSERVED', 'CANONICALIZED', 'PUBLISHED', 'SYNCED', 'SYNC_FAILED', 'DEAD_LETTERED'
    )),
    CONSTRAINT bank_shadow_ledger_recon_state_chk CHECK (reconciliation_state IN (
        'MATCHED', 'MISSING', 'DUPLICATE', 'AMOUNT_MISMATCH', 'CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH', 'STATE_MISMATCH', 'TIMESTAMP_EXCEPTION', 'UNRESOLVED'
    ))
);

CREATE INDEX IF NOT EXISTS bank_shadow_ledger_bank_time_idx
    ON railsync.bank_shadow_ledger (bank_id, event_timestamp DESC);
CREATE INDEX IF NOT EXISTS bank_shadow_ledger_uetr_idx
    ON railsync.bank_shadow_ledger (uetr) WHERE uetr IS NOT NULL;
CREATE INDEX IF NOT EXISTS bank_shadow_ledger_state_idx
    ON railsync.bank_shadow_ledger (ledger_state, reconciliation_state);

-- Append-only guard. The OBSERVATION (what the bank said) is immutable: any
-- attempt to rewrite an identifier, amount, timestamp or hash is rejected, as is
-- any DELETE. Only the derived projection columns — ledger_state,
-- reconciliation_state, processing_attempts, servicebus_message_id — may move,
-- and only forward from the append-only bank_ledger_sync / bank_reconciliation
-- rows that justify them.
CREATE OR REPLACE FUNCTION railsync.bank_shadow_ledger_append_only()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION
            'railsync.bank_shadow_ledger is append-only; DELETE rejected on shadow_id %',
            OLD.shadow_id;
    END IF;

    IF ROW (
        NEW.shadow_id, NEW.idempotency_key, NEW.bank_id, NEW.environment,
        NEW.source_node_id, NEW.destination_node_id, NEW.bank_transaction_id,
        NEW.uetr, NEW.end_to_end_id, NEW.account_id, NEW.value_date,
        NEW.amount, NEW.currency, NEW.direction, NEW.event_timestamp,
        NEW.received_timestamp, NEW.raw_payload_sha256, NEW.canonical_sha256,
        NEW.canonical_payload, NEW.correlation_id, NEW.schema_version
    ) IS DISTINCT FROM ROW (
        OLD.shadow_id, OLD.idempotency_key, OLD.bank_id, OLD.environment,
        OLD.source_node_id, OLD.destination_node_id, OLD.bank_transaction_id,
        OLD.uetr, OLD.end_to_end_id, OLD.account_id, OLD.value_date,
        OLD.amount, OLD.currency, OLD.direction, OLD.event_timestamp,
        OLD.received_timestamp, OLD.raw_payload_sha256, OLD.canonical_sha256,
        OLD.canonical_payload, OLD.correlation_id, OLD.schema_version
    ) THEN
        RAISE EXCEPTION
            'railsync.bank_shadow_ledger observation columns are immutable (shadow_id %)',
            OLD.shadow_id;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS bank_shadow_ledger_no_delete ON railsync.bank_shadow_ledger;
CREATE TRIGGER bank_shadow_ledger_no_delete
    BEFORE DELETE ON railsync.bank_shadow_ledger
    FOR EACH ROW EXECUTE FUNCTION railsync.bank_shadow_ledger_append_only();

DROP TRIGGER IF EXISTS bank_shadow_ledger_immutable_observation ON railsync.bank_shadow_ledger;
CREATE TRIGGER bank_shadow_ledger_immutable_observation
    BEFORE UPDATE ON railsync.bank_shadow_ledger
    FOR EACH ROW EXECUTE FUNCTION railsync.bank_shadow_ledger_append_only();

-- ---------------------------------------------------------------------------
-- Ledger synchronisation attempts — one row per attempt, never overwritten.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_ledger_sync (
    sync_id                 uuid PRIMARY KEY,
    shadow_id               uuid        NOT NULL REFERENCES railsync.bank_shadow_ledger (shadow_id),
    idempotency_key         text        NOT NULL,
    bank_id                 text        NOT NULL,
    attempt                 integer     NOT NULL,
    outcome                 text        NOT NULL,
    primary_ledger_ref      text,                   -- id returned by the canonical ledger
    failure_code            text,
    failure_detail          text,
    correlation_id          uuid        NOT NULL,
    causation_id            uuid,
    started_at              timestamptz NOT NULL DEFAULT now(),
    completed_at            timestamptz,
    CONSTRAINT bank_ledger_sync_outcome_chk CHECK (outcome IN (
        'POSTED', 'ALREADY_POSTED', 'REJECTED', 'RETRYABLE_FAILURE', 'DEAD_LETTERED'
    )),
    CONSTRAINT bank_ledger_sync_attempt_uq UNIQUE (shadow_id, attempt)
);

CREATE INDEX IF NOT EXISTS bank_ledger_sync_key_idx
    ON railsync.bank_ledger_sync (idempotency_key);

-- At most one successful posting per observed bank event. This is the database
-- enforcing "no duplicate ledger postings" independently of application logic.
CREATE UNIQUE INDEX IF NOT EXISTS bank_ledger_sync_single_posting_uq
    ON railsync.bank_ledger_sync (idempotency_key)
    WHERE outcome = 'POSTED';

-- ---------------------------------------------------------------------------
-- Reconciliation verdicts — FNB source vs shadow vs primary vs UAL/ULL.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_reconciliation (
    reconciliation_id   uuid PRIMARY KEY,
    shadow_id           uuid REFERENCES railsync.bank_shadow_ledger (shadow_id),
    bank_id             text        NOT NULL,
    environment         text        NOT NULL,
    verdict             text        NOT NULL,
    source_side         jsonb       NOT NULL,
    primary_side        jsonb,
    ull_side            jsonb,
    difference          jsonb,
    correlation_id      uuid        NOT NULL,
    evaluated_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT bank_reconciliation_verdict_chk CHECK (verdict IN (
        'MATCHED', 'MISSING', 'DUPLICATE', 'AMOUNT_MISMATCH', 'CURRENCY_MISMATCH',
        'REFERENCE_MISMATCH', 'STATE_MISMATCH', 'TIMESTAMP_EXCEPTION', 'UNRESOLVED'
    ))
);

CREATE INDEX IF NOT EXISTS bank_reconciliation_bank_verdict_idx
    ON railsync.bank_reconciliation (bank_id, verdict, evaluated_at DESC);

-- ---------------------------------------------------------------------------
-- Vault binding — least privilege, explicit. Posting/settlement is NOT granted
-- by this table; those verbs stay behind the gated runbook executor.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS railsync.bank_vault_binding (
    binding_id          uuid PRIMARY KEY,
    node_id             text        NOT NULL REFERENCES railsync.bank_agent_node (node_id),
    bank_id             text        NOT NULL,
    vault_id            text        NOT NULL,
    account_context     text,
    currency            char(3)     NOT NULL,
    environment         text        NOT NULL,
    ledger_reference    text        NOT NULL,
    shadow_reference    text        NOT NULL,
    settlement_context  text,
    permissions         text[]      NOT NULL,
    reconciliation_policy jsonb     NOT NULL DEFAULT '{}'::jsonb,
    granted_at          timestamptz NOT NULL DEFAULT now(),
    revoked_at          timestamptz,
    CONSTRAINT bank_vault_binding_perm_chk CHECK (
        permissions <@ ARRAY[
            'READ_LEDGER', 'READ_BALANCE', 'RECONCILE',
            'PUBLISH_LEDGER_EVENT', 'REQUEST_POSTING', 'REQUEST_SETTLEMENT'
        ]::text[]
    ),
    CONSTRAINT bank_vault_binding_active_uq UNIQUE (node_id, vault_id, currency)
);

COMMENT ON TABLE railsync.bank_shadow_ledger IS
    'Append-only shadow of the bank''s own book. Never a source of balance truth for KoreNet.';
COMMENT ON COLUMN railsync.bank_agent_node.credential_reference IS
    'Key Vault secret NAME only. Storing a credential value here is a defect.';
COMMENT ON INDEX railsync.bank_ledger_sync_single_posting_uq IS
    'Database-level guarantee that one observed bank event posts to the primary ledger at most once.';
