-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

BEGIN;

CREATE SCHEMA IF NOT EXISTS korenet_recon;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'recon_status') THEN
    CREATE TYPE korenet_recon.recon_status AS ENUM ('STARTED','PASSED','FAILED','ABORTED');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'anomaly_severity') THEN
    CREATE TYPE korenet_recon.anomaly_severity AS ENUM ('INFO','LOW','MEDIUM','HIGH','CRITICAL');
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'anomaly_type') THEN
    CREATE TYPE korenet_recon.anomaly_type AS ENUM (
      'DOUBLE_ENTRY_BREAK',
      'ORPHAN_TRANSACTION',
      'BALANCE_MISMATCH',
      'HASH_CHAIN_BREAK',
      'SIGNATURE_INVALID',
      'NEGATIVE_LIQUIDITY',
      'SETTLEMENT_STATE_INCONSISTENT',
      'DUPLICATE_ACCOUNT_CANDIDATE'
    );
  END IF;
END$$;

CREATE TABLE IF NOT EXISTS korenet_recon.reconciliation_runs (
  run_id              uuid PRIMARY KEY,
  bank_bic            text NOT NULL,
  as_of               timestamptz NOT NULL,
  strict              boolean NOT NULL DEFAULT true,
  status              korenet_recon.recon_status NOT NULL,
  started_at          timestamptz NOT NULL DEFAULT now(),
  finished_at         timestamptz NULL,
  totals_json         jsonb NOT NULL DEFAULT '{}'::jsonb,
  notes               text NULL
);

CREATE INDEX IF NOT EXISTS ix_recon_runs_bank_asof
  ON korenet_recon.reconciliation_runs (bank_bic, as_of DESC);

CREATE TABLE IF NOT EXISTS korenet_recon.reconciliation_results (
  result_id           uuid PRIMARY KEY,
  run_id              uuid NOT NULL REFERENCES korenet_recon.reconciliation_runs(run_id) ON DELETE CASCADE,
  bank_bic            text NOT NULL,
  metric_key          text NOT NULL,
  metric_value_num    numeric(38,12) NULL,
  metric_value_text   text NULL,
  metric_value_json   jsonb NULL,
  created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_recon_results_run
  ON korenet_recon.reconciliation_results (run_id);

CREATE INDEX IF NOT EXISTS ix_recon_results_bank_key
  ON korenet_recon.reconciliation_results (bank_bic, metric_key);

CREATE TABLE IF NOT EXISTS korenet_recon.reconciliation_anomalies (
  anomaly_id          uuid PRIMARY KEY,
  run_id              uuid NOT NULL REFERENCES korenet_recon.reconciliation_runs(run_id) ON DELETE CASCADE,
  bank_bic            text NOT NULL,
  severity            korenet_recon.anomaly_severity NOT NULL,
  anomaly_type        korenet_recon.anomaly_type NOT NULL,
  entity_type         text NOT NULL, -- ACCOUNT / TX / POSTING / LEDGER / BANK
  entity_id           uuid NULL,
  entity_ref          text NULL,     -- e.g., external tx ref / hash
  occurred_at         timestamptz NOT NULL DEFAULT now(),
  details_json        jsonb NOT NULL DEFAULT '{}'::jsonb,
  is_open             boolean NOT NULL DEFAULT true,
  closed_at           timestamptz NULL,
  closed_by           text NULL,
  closure_notes       text NULL
);

CREATE INDEX IF NOT EXISTS ix_anom_open_bank_sev
  ON korenet_recon.reconciliation_anomalies (bank_bic, severity)
  WHERE is_open = true;

CREATE INDEX IF NOT EXISTS ix_anom_run
  ON korenet_recon.reconciliation_anomalies (run_id);

CREATE TABLE IF NOT EXISTS korenet_recon.balance_deltas (
  delta_id            uuid PRIMARY KEY,
  run_id              uuid NOT NULL REFERENCES korenet_recon.reconciliation_runs(run_id) ON DELETE CASCADE,
  bank_bic            text NOT NULL,
  account_id          uuid NOT NULL,
  currency            char(3) NOT NULL,
  balance_before      numeric(38,12) NOT NULL,
  balance_after       numeric(38,12) NOT NULL,
  delta               numeric(38,12) NOT NULL,
  computed_at         timestamptz NOT NULL DEFAULT now(),
  proof_json          jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS ix_delta_bank_account
  ON korenet_recon.balance_deltas (bank_bic, account_id, computed_at DESC);


CREATE OR REPLACE VIEW korenet_recon.v_accounts AS
SELECT
  a.account_id,
  a.bank_bic,
  a.currency,
  a.role,
  a.status,
  a.current_balance
FROM public.ledger_accounts a;

CREATE OR REPLACE VIEW korenet_recon.v_transactions AS
SELECT
  t.tx_id,
  t.bank_bic,
  t.occurred_at,
  t.tx_hash,
  COALESCE(t.signature_valid, true) AS signature_valid
FROM public.ledger_transactions t;

CREATE OR REPLACE VIEW korenet_recon.v_postings AS
SELECT
  p.posting_id,
  p.tx_id,
  p.account_id,
  p.drcr,
  p.amount
FROM public.ledger_postings p;

CREATE OR REPLACE FUNCTION korenet_recon.validate_double_entry(
  p_bank_bic text,
  p_from_ts timestamptz,
  p_to_ts   timestamptz
) RETURNS TABLE(tx_id uuid, debit_sum numeric(38,12), credit_sum numeric(38,12)) LANGUAGE sql AS $$
  SELECT
    t.tx_id,
    SUM(CASE WHEN p.drcr = 'D' THEN p.amount ELSE 0 END)::numeric(38,12) AS debit_sum,
    SUM(CASE WHEN p.drcr = 'C' THEN p.amount ELSE 0 END)::numeric(38,12) AS credit_sum
  FROM korenet_recon.v_transactions t
  JOIN korenet_recon.v_postings p ON p.tx_id = t.tx_id
  WHERE t.bank_bic = p_bank_bic
    AND t.occurred_at >= p_from_ts
    AND t.occurred_at <  p_to_ts
    AND p.amount >= 0
  GROUP BY t.tx_id
  HAVING SUM(CASE WHEN p.drcr = 'D' THEN p.amount ELSE 0 END)
       <> SUM(CASE WHEN p.drcr = 'C' THEN p.amount ELSE 0 END);
$$;

CREATE OR REPLACE FUNCTION korenet_recon.detect_orphans(
  p_bank_bic text,
  p_from_ts timestamptz,
  p_to_ts   timestamptz
) RETURNS TABLE(orphan_kind text, tx_id uuid, posting_id uuid) LANGUAGE sql AS $$
  (
    SELECT 'TX_WITHOUT_POSTINGS'::text, t.tx_id, NULL::uuid
    FROM korenet_recon.v_transactions t
    LEFT JOIN korenet_recon.v_postings p ON p.tx_id = t.tx_id
    WHERE t.bank_bic = p_bank_bic
      AND t.occurred_at >= p_from_ts
      AND t.occurred_at <  p_to_ts
    GROUP BY t.tx_id
    HAVING COUNT(p.posting_id) = 0
  )
  UNION ALL
  (
    SELECT 'POSTING_WITHOUT_ACCOUNT'::text, NULL::uuid, p.posting_id
    FROM korenet_recon.v_postings p
    JOIN korenet_recon.v_transactions t ON t.tx_id = p.tx_id
    LEFT JOIN korenet_recon.v_accounts a ON a.account_id = p.account_id
    WHERE t.bank_bic = p_bank_bic
      AND t.occurred_at >= p_from_ts
      AND t.occurred_at <  p_to_ts
      AND a.account_id IS NULL
  );
$$;

CREATE OR REPLACE FUNCTION korenet_recon.rebuild_running_balances(
  p_bank_bic text,
  p_account_id uuid,
  p_from_ts timestamptz
) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
  v_curr char(3);
  v_before numeric(38,12);
  v_calc   numeric(38,12);
  v_json   jsonb;
BEGIN
  SELECT currency, current_balance INTO v_curr, v_before
  FROM korenet_recon.v_accounts
  WHERE bank_bic = p_bank_bic AND account_id = p_account_id;

  IF v_curr IS NULL THEN
    RETURN jsonb_build_object('error','ACCOUNT_NOT_FOUND','account_id',p_account_id);
  END IF;

  -- Calculate net movement since p_from_ts
  SELECT COALESCE(SUM(CASE
           WHEN p.drcr = 'C' THEN p.amount
           WHEN p.drcr = 'D' THEN -p.amount
           ELSE 0
         END), 0)::numeric(38,12)
  INTO v_calc
  FROM korenet_recon.v_postings p
  JOIN korenet_recon.v_transactions t ON t.tx_id = p.tx_id
  WHERE t.bank_bic = p_bank_bic
    AND p.account_id = p_account_id
    AND t.occurred_at >= p_from_ts;

  v_json := jsonb_build_object(
    'bank_bic', p_bank_bic,
    'account_id', p_account_id,
    'currency', v_curr,
    'balance_snapshot', v_before,
    'net_movement_since', v_calc,
    'implied_balance', (v_before + v_calc)
  );
  RETURN v_json;
END;
$$;

CREATE OR REPLACE FUNCTION korenet_recon.run_bank_reconciliation(
  p_bank_bic text,
  p_as_of timestamptz,
  p_strict boolean DEFAULT true
) RETURNS uuid LANGUAGE plpgsql AS $$
DECLARE
  v_run_id uuid := gen_random_uuid();
  v_failed boolean := false;
  v_cnt bigint;
BEGIN
  INSERT INTO korenet_recon.reconciliation_runs(run_id, bank_bic, as_of, strict, status)
  VALUES (v_run_id, upper(p_bank_bic), p_as_of, p_strict, 'STARTED');

  -- 1) Double-entry breaks (last 90 days baseline window; adjust if needed)
  INSERT INTO korenet_recon.reconciliation_anomalies(anomaly_id, run_id, bank_bic, severity, anomaly_type, entity_type, entity_id, details_json)
  SELECT
    gen_random_uuid(), v_run_id, upper(p_bank_bic),
    CASE WHEN p_strict THEN 'CRITICAL' ELSE 'HIGH' END,
    'DOUBLE_ENTRY_BREAK',
    'TX',
    d.tx_id,
    jsonb_build_object('debit_sum', d.debit_sum, 'credit_sum', d.credit_sum)
  FROM korenet_recon.validate_double_entry(upper(p_bank_bic), (p_as_of - interval '90 days'), p_as_of) d;

  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt > 0 AND p_strict THEN v_failed := true; END IF;

  -- 2) Orphans
  INSERT INTO korenet_recon.reconciliation_anomalies(anomaly_id, run_id, bank_bic, severity, anomaly_type, entity_type, entity_id, entity_ref, details_json)
  SELECT
    gen_random_uuid(), v_run_id, upper(p_bank_bic),
    'HIGH',
    'ORPHAN_TRANSACTION',
    CASE WHEN o.orphan_kind = 'TX_WITHOUT_POSTINGS' THEN 'TX' ELSE 'POSTING' END,
    COALESCE(o.tx_id, o.posting_id),
    o.orphan_kind,
    jsonb_build_object('window_from', (p_as_of - interval '90 days'), 'window_to', p_as_of)
  FROM korenet_recon.detect_orphans(upper(p_bank_bic), (p_as_of - interval '90 days'), p_as_of) o;

  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt > 0 AND p_strict THEN v_failed := true; END IF;

  -- 3) Signature validity check
  INSERT INTO korenet_recon.reconciliation_anomalies(anomaly_id, run_id, bank_bic, severity, anomaly_type, entity_type, entity_id, entity_ref, details_json)
  SELECT
    gen_random_uuid(), v_run_id, upper(p_bank_bic),
    CASE WHEN p_strict THEN 'CRITICAL' ELSE 'HIGH' END,
    'SIGNATURE_INVALID',
    'TX',
    t.tx_id,
    t.tx_hash,
    jsonb_build_object('occurred_at', t.occurred_at)
  FROM korenet_recon.v_transactions t
  WHERE t.bank_bic = upper(p_bank_bic)
    AND t.occurred_at < p_as_of
    AND t.signature_valid = false;

  GET DIAGNOSTICS v_cnt = ROW_COUNT;
  IF v_cnt > 0 AND p_strict THEN v_failed := true; END IF;

  -- Metrics
  INSERT INTO korenet_recon.reconciliation_results(result_id, run_id, bank_bic, metric_key, metric_value_num)
  VALUES
    (gen_random_uuid(), v_run_id, upper(p_bank_bic), 'anomalies_open', (SELECT COUNT(*)::numeric(38,12) FROM korenet_recon.reconciliation_anomalies WHERE run_id=v_run_id AND is_open=true)),
    (gen_random_uuid(), v_run_id, upper(p_bank_bic), 'tx_90d', (SELECT COUNT(*)::numeric(38,12) FROM korenet_recon.v_transactions WHERE bank_bic=upper(p_bank_bic) AND occurred_at >= (p_as_of - interval '90 days') AND occurred_at < p_as_of)),
    (gen_random_uuid(), v_run_id, upper(p_bank_bic), 'accounts_total', (SELECT COUNT(*)::numeric(38,12) FROM korenet_recon.v_accounts WHERE bank_bic=upper(p_bank_bic)));

  -- Finalize run
  UPDATE korenet_recon.reconciliation_runs
  SET status = CASE WHEN v_failed THEN 'FAILED' ELSE 'PASSED' END,
      finished_at = now()
  WHERE run_id = v_run_id;

  RETURN v_run_id;
END;
$$;

CREATE OR REPLACE VIEW korenet_recon.v_recon_latest_by_bank AS
SELECT DISTINCT ON (bank_bic)
  bank_bic,
  run_id,
  as_of,
  status,
  started_at,
  finished_at
FROM korenet_recon.reconciliation_runs
ORDER BY bank_bic, as_of DESC;

CREATE OR REPLACE VIEW korenet_recon.v_anomalies_open AS
SELECT
  bank_bic,
  severity,
  anomaly_type,
  entity_type,
  entity_id,
  entity_ref,
  occurred_at,
  details_json
FROM korenet_recon.reconciliation_anomalies
WHERE is_open = true;

CREATE OR REPLACE VIEW korenet_recon.v_balance_deltas AS
SELECT
  bank_bic, account_id, currency,
  balance_before, balance_after, delta,
  computed_at, proof_json
FROM korenet_recon.balance_deltas;

COMMIT;
