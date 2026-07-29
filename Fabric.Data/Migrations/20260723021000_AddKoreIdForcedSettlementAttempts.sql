<<<<<<< HEAD
CREATE SCHEMA IF NOT EXISTS koreid_control;

CREATE TABLE IF NOT EXISTS koreid_control.forced_settlement_attempts (
    attempt_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    correlation_id varchar(64) NOT NULL UNIQUE,
    idempotency_key varchar(128) NOT NULL,
    kore_id varchar(128) NOT NULL,
    requested_by varchar(256) NOT NULL,
    bank_name varchar(256) NOT NULL,
    bank_request_reference varchar(256) NOT NULL,
    settlement_rail varchar(128) NOT NULL,
    operator_notes text NOT NULL,
    sovereign_override boolean NOT NULL DEFAULT false,
    status varchar(32) NOT NULL,
    requested_at_utc timestamptz NOT NULL,
    created_at_utc timestamptz NOT NULL DEFAULT (NOW() AT TIME ZONE 'utc'),
    completed_at_utc timestamptz NULL,
    result_json jsonb NULL
);

CREATE INDEX IF NOT EXISTS ix_forced_settlement_attempts_idempotency
    ON koreid_control.forced_settlement_attempts (idempotency_key);

CREATE UNIQUE INDEX IF NOT EXISTS ux_forced_settlement_attempts_idempotency
    ON koreid_control.forced_settlement_attempts (idempotency_key);

CREATE INDEX IF NOT EXISTS ix_forced_settlement_attempts_kore_id_created
    ON koreid_control.forced_settlement_attempts (kore_id, created_at_utc DESC);
=======
CREATE SCHEMA IF NOT EXISTS koreid_control;

CREATE TABLE IF NOT EXISTS koreid_control.forced_settlement_attempts (
    attempt_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    correlation_id varchar(64) NOT NULL UNIQUE,
    idempotency_key varchar(128) NOT NULL,
    kore_id varchar(128) NOT NULL,
    requested_by varchar(256) NOT NULL,
    bank_name varchar(256) NOT NULL,
    bank_request_reference varchar(256) NOT NULL,
    settlement_rail varchar(128) NOT NULL,
    operator_notes text NOT NULL,
    sovereign_override boolean NOT NULL DEFAULT false,
    status varchar(32) NOT NULL,
    requested_at_utc timestamptz NOT NULL,
    created_at_utc timestamptz NOT NULL DEFAULT (NOW() AT TIME ZONE 'utc'),
    completed_at_utc timestamptz NULL,
    result_json jsonb NULL
);

CREATE INDEX IF NOT EXISTS ix_forced_settlement_attempts_idempotency
    ON koreid_control.forced_settlement_attempts (idempotency_key);

CREATE INDEX IF NOT EXISTS ix_forced_settlement_attempts_kore_id_created
    ON koreid_control.forced_settlement_attempts (kore_id, created_at_utc DESC);
>>>>>>> origin/main
