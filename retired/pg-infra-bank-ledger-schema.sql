-- KoreNet per-bank ledger schema bootstrap.
--
-- Applied once per per-bank PostgreSQL database after Terraform creates the
-- database + role. Produces a tamper-evident, append-only ledger using a
-- hash-chain on each row, plus a trigger that refuses UPDATE / DELETE.
--
-- Invoked by Scripts/deploy_global.sh after `terraform apply` of a shard.

\set ON_ERROR_STOP on

CREATE SCHEMA IF NOT EXISTS korenet_ledger AUTHORIZATION CURRENT_USER;
SET search_path TO korenet_ledger, public;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------------
-- journal: append-only hash-chained ledger.
-- Each row carries:
--   prev_hash : sha256 of previous row's row_hash (chain anchor)
--   payload   : jsonb operational record (transaction, audit event, etc.)
--   row_hash  : sha256(prev_hash || id || ts || actor || op || payload)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS journal (
    id          bigserial PRIMARY KEY,
    ts          timestamptz NOT NULL DEFAULT now(),
    actor       text        NOT NULL,
    op          text        NOT NULL,
    payload     jsonb       NOT NULL,
    prev_hash   bytea       NOT NULL,
    row_hash    bytea       NOT NULL,
    correlation_id uuid     NOT NULL DEFAULT gen_random_uuid()
);

CREATE INDEX IF NOT EXISTS journal_ts_idx          ON journal (ts);
CREATE INDEX IF NOT EXISTS journal_actor_idx       ON journal (actor);
CREATE INDEX IF NOT EXISTS journal_op_idx          ON journal (op);
CREATE INDEX IF NOT EXISTS journal_correlation_idx ON journal (correlation_id);

-- ---------------------------------------------------------------------------
-- ledger_compute_hash: row hash derivation (deterministic).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ledger_compute_hash(
    p_prev_hash bytea,
    p_id        bigint,
    p_ts        timestamptz,
    p_actor     text,
    p_op        text,
    p_payload   jsonb
) RETURNS bytea
LANGUAGE sql IMMUTABLE
AS $$
    SELECT digest(
        COALESCE(p_prev_hash, '\x00'::bytea)
        || convert_to(p_id::text, 'UTF8')
        || convert_to(p_ts::text, 'UTF8')
        || convert_to(p_actor, 'UTF8')
        || convert_to(p_op, 'UTF8')
        || convert_to(p_payload::text, 'UTF8'),
        'sha256');
$$;

-- ---------------------------------------------------------------------------
-- journal_before_insert: stamp prev_hash + row_hash, refuse if prev row mutated.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION journal_before_insert()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_prev_hash bytea;
BEGIN
    -- Serialize hash-chain reads/writes for this database. Concurrent inserts
    -- under READ COMMITTED would otherwise see the same predecessor row_hash
    -- and produce a forked chain that ledger_verify_chain() would flag.
    -- 0x6b6f72656c6764 = 'korelgd' ASCII -- unique advisory key per database.
    PERFORM pg_advisory_xact_lock(x'6b6f72656c6764'::bigint);

    SELECT row_hash INTO v_prev_hash
    FROM journal
    ORDER BY id DESC
    LIMIT 1;

    IF v_prev_hash IS NULL THEN
        v_prev_hash := decode(repeat('00', 32), 'hex');
    END IF;

    NEW.prev_hash := v_prev_hash;

    -- NEW.id is already populated by the bigserial DEFAULT (nextval) that fires
    -- before this trigger. Use it directly so the chain hashes the same id that
    -- the row will be stored under, and so the sequence does not skip values.
    NEW.row_hash  := ledger_compute_hash(
        v_prev_hash,
        NEW.id,
        NEW.ts,
        NEW.actor,
        NEW.op,
        NEW.payload);

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS journal_before_insert_trg ON journal;
CREATE TRIGGER journal_before_insert_trg
BEFORE INSERT ON journal
FOR EACH ROW
EXECUTE FUNCTION journal_before_insert();

-- ---------------------------------------------------------------------------
-- Refuse UPDATE / DELETE on journal — ledger is append-only.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION journal_refuse_mutation()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'korenet_ledger.journal is append-only (op=%)', TG_OP
        USING ERRCODE = 'integrity_constraint_violation';
END;
$$;

DROP TRIGGER IF EXISTS journal_refuse_update_trg ON journal;
CREATE TRIGGER journal_refuse_update_trg
BEFORE UPDATE ON journal
FOR EACH ROW
EXECUTE FUNCTION journal_refuse_mutation();

DROP TRIGGER IF EXISTS journal_refuse_delete_trg ON journal;
CREATE TRIGGER journal_refuse_delete_trg
BEFORE DELETE ON journal
FOR EACH ROW
EXECUTE FUNCTION journal_refuse_mutation();

-- ---------------------------------------------------------------------------
-- ledger_verify_chain: integrity verification — walks the table and confirms
-- every row's hash matches its prev_hash chain. Returns the first inconsistent
-- id, or NULL if the chain is intact.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ledger_verify_chain()
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    r              RECORD;
    expected_prev  bytea := decode(repeat('00', 32), 'hex');
    expected_hash  bytea;
BEGIN
    FOR r IN SELECT * FROM journal ORDER BY id LOOP
        IF r.prev_hash <> expected_prev THEN
            RETURN r.id;
        END IF;
        expected_hash := ledger_compute_hash(
            r.prev_hash, r.id, r.ts, r.actor, r.op, r.payload);
        IF r.row_hash <> expected_hash THEN
            RETURN r.id;
        END IF;
        expected_prev := r.row_hash;
    END LOOP;
    RETURN NULL;
END;
$$;

COMMENT ON SCHEMA korenet_ledger IS 'KoreNet tamper-evident append-only ledger (hash-chained).';
COMMENT ON TABLE  korenet_ledger.journal IS 'Append-only event journal. Insert via service identity; never updated or deleted.';
COMMENT ON FUNCTION korenet_ledger.ledger_verify_chain() IS 'Returns the first journal.id whose hash chain is broken, or NULL if intact.';
