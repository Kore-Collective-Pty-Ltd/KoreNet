-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

BEGIN;

CREATE SCHEMA IF NOT EXISTS korenet_graph;

CREATE OR REPLACE FUNCTION korenet_graph.stable_uuid(p_value text)
RETURNS uuid
LANGUAGE sql
IMMUTABLE
STRICT
PARALLEL SAFE
AS $$
  SELECT (
    substr(md5(p_value), 1, 8) || '-' ||
    substr(md5(p_value), 9, 4) || '-' ||
    substr(md5(p_value), 13, 4) || '-' ||
    substr(md5(p_value), 17, 4) || '-' ||
    substr(md5(p_value), 21, 12)
  )::uuid;
$$;

DO $$
DECLARE
  required_relation text;
BEGIN
  FOREACH required_relation IN ARRAY ARRAY[
    'ledger.ledger_accounts',
    'ledger.ledger_entries'
  ]
  LOOP
    IF to_regclass(required_relation) IS NULL THEN
      RAISE EXCEPTION 'LedgerGraph prerequisite relation % is missing', required_relation;
    END IF;
  END LOOP;
END;
$$;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_account AS
SELECT
  korenet_graph.stable_uuid('ACCOUNT|' || a.account_id) AS node_id,
  'ACCOUNT'::text AS node_type,
  a.account_id AS natural_key,
  jsonb_build_object(
    'account_id', a.account_id,
    'account_type', a.account_type,
    'account_name', a.account_name,
    'currency', a.currency,
    'status', a.status,
    'balance_cents', a.balance_cents,
    'available_balance_cents', a.available_balance_cents,
    'pending_balance_cents', a.pending_balance_cents,
    'created_at', a.created_at,
    'updated_at', a.updated_at
  ) AS props
FROM ledger.ledger_accounts a;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_tx AS
SELECT
  korenet_graph.stable_uuid('TX|' || e.transaction_id) AS node_id,
  'TX'::text AS node_type,
  e.transaction_id AS natural_key,
  jsonb_build_object(
    'transaction_id', e.transaction_id,
    'occurred_at', min(e.created_at),
    'entry_count', count(*),
    'currencies', array_agg(DISTINCT e.currency ORDER BY e.currency)
  ) AS props
FROM ledger.ledger_entries e
WHERE e.transaction_id IS NOT NULL
GROUP BY e.transaction_id;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_posting AS
SELECT
  korenet_graph.stable_uuid('POSTING|' || e.entry_id) AS node_id,
  'POSTING'::text AS node_type,
  e.entry_id AS natural_key,
  jsonb_build_object(
    'entry_id', e.entry_id,
    'transaction_id', e.transaction_id,
    'account_id', e.account_id,
    'entry_type', e.entry_type,
    'amount_cents', e.amount_cents,
    'currency', e.currency,
    'balance_after_cents', e.balance_after_cents,
    'occurred_at', e.created_at
  ) AS props
FROM ledger.ledger_entries e;

CREATE OR REPLACE VIEW korenet_graph.v_edges_tx_posting AS
SELECT
  korenet_graph.stable_uuid(
    'TX|' || e.transaction_id || '|HAS_POSTING|POSTING|' || e.entry_id
  ) AS edge_id,
  'HAS_POSTING'::text AS edge_type,
  'TX'::text AS from_type,
  e.transaction_id AS from_key,
  'POSTING'::text AS to_type,
  e.entry_id AS to_key,
  jsonb_build_object(
    'account_id', e.account_id,
    'occurred_at', e.created_at
  ) AS props
FROM ledger.ledger_entries e
WHERE e.transaction_id IS NOT NULL;

CREATE OR REPLACE VIEW korenet_graph.v_edges_posting_account AS
SELECT
  korenet_graph.stable_uuid(
    'POSTING|' || e.entry_id || '|POSTED_TO|ACCOUNT|' || e.account_id
  ) AS edge_id,
  'POSTED_TO'::text AS edge_type,
  'POSTING'::text AS from_type,
  e.entry_id AS from_key,
  'ACCOUNT'::text AS to_type,
  e.account_id AS to_key,
  jsonb_build_object(
    'entry_type', e.entry_type,
    'amount_cents', e.amount_cents,
    'currency', e.currency,
    'account_id', e.account_id,
    'occurred_at', e.created_at
  ) AS props
FROM ledger.ledger_entries e;

COMMIT;
