BEGIN;

CREATE SCHEMA IF NOT EXISTS korenet_graph;

-- Node table
CREATE TABLE IF NOT EXISTS korenet_graph.graph_nodes (
  node_id      uuid PRIMARY KEY,
  node_type    text NOT NULL, -- BANK/LEDGER/ACCOUNT/TX/POSTING/CORRIDOR
  natural_key  text NOT NULL, -- e.g., BIC, ledger_id, account_id, tx_id
  props        jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_graph_nodes_type_key
  ON korenet_graph.graph_nodes(node_type, natural_key);
-- Edge table
CREATE TABLE IF NOT EXISTS korenet_graph.graph_edges (
  edge_id      uuid PRIMARY KEY,
  edge_type    text NOT NULL, -- HAS_LEDGER/HAS_ACCOUNT/HAS_POSTING/POSTED_TO/FLOWS_OVER/...
  from_type    text NOT NULL,
  from_key     text NOT NULL,
  to_type      text NOT NULL,
BEGIN;

CREATE SCHEMA IF NOT EXISTS korenet_graph;

-- Node table
CREATE TABLE IF NOT EXISTS korenet_graph.graph_nodes (
  node_id      uuid PRIMARY KEY,
  node_type    text NOT NULL, -- BANK/LEDGER/ACCOUNT/TX/POSTING/CORRIDOR
  natural_key  text NOT NULL, -- e.g., BIC, ledger_id, account_id, tx_id
  props        jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_graph_nodes_type_key
  ON korenet_graph.graph_nodes(node_type, natural_key);

-- Edge table
CREATE TABLE IF NOT EXISTS korenet_graph.graph_edges (
  edge_id      uuid PRIMARY KEY,
  edge_type    text NOT NULL, -- HAS_LEDGER/HAS_ACCOUNT/HAS_POSTING/POSTED_TO/FLOWS_OVER/...
  from_type    text NOT NULL,
  from_key     text NOT NULL,
  to_type      text NOT NULL,
  to_key       text NOT NULL,
  props        jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_graph_edges_from
  ON korenet_graph.graph_edges(from_type, from_key, edge_type);

CREATE INDEX IF NOT EXISTS ix_graph_edges_to
  ON korenet_graph.graph_edges(to_type, to_key, edge_type);

-- Materialization views (don’t mutate; emit canonical nodes/edges from existing tables)
-- Adapt these SELECTs if your canonical table names differ.

CREATE OR REPLACE VIEW korenet_graph.v_nodes_bank AS
SELECT
  gen_random_uuid() AS node_id,
  'BANK'::text AS node_type,
  upper(b.bank_bic)::text AS natural_key,
  jsonb_build_object('bank_bic', upper(b.bank_bic), 'name', b.name, 'country', b.country) AS props
FROM public.banks b;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_account AS
SELECT
  gen_random_uuid() AS node_id,
  'ACCOUNT'::text AS node_type,
  a.account_id::text AS natural_key,
  jsonb_build_object(
    'account_id', a.account_id,
    'bank_bic', upper(a.bank_bic),
    'currency', a.currency,
    'role', a.role,
    'status', a.status,
    'current_balance', a.current_balance
  ) AS props
FROM public.ledger_accounts a;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_tx AS
SELECT
  gen_random_uuid() AS node_id,
  'TX'::text AS node_type,
  t.tx_id::text AS natural_key,
  jsonb_build_object(
    'tx_id', t.tx_id,
    'bank_bic', upper(t.bank_bic),
    'occurred_at', t.occurred_at,
    'tx_hash', t.tx_hash,
    'signature_valid', COALESCE(t.signature_valid,true)
  ) AS props
FROM public.ledger_transactions t;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_posting AS
SELECT
  gen_random_uuid() AS node_id,
  'POSTING'::text AS node_type,
  p.posting_id::text AS natural_key,
  jsonb_build_object(
    'posting_id', p.posting_id,
    'tx_id', p.tx_id,
    'account_id', p.account_id,
    'drcr', p.drcr,
    'amount', p.amount
  ) AS props
FROM public.ledger_postings p;

-- Edges
CREATE OR REPLACE VIEW korenet_graph.v_edges_tx_posting AS
SELECT
  gen_random_uuid() AS edge_id,
  'HAS_POSTING'::text AS edge_type,
  'TX'::text AS from_type,
  t.tx_id::text AS from_key,
  'POSTING'::text AS to_type,
  p.posting_id::text AS to_key,
  jsonb_build_object('bank_bic', upper(t.bank_bic)) AS props
FROM public.ledger_transactions t
JOIN public.ledger_postings p ON p.tx_id = t.tx_id;

CREATE OR REPLACE VIEW korenet_graph.v_edges_posting_account AS
SELECT
  gen_random_uuid() AS edge_id,
  'POSTED_TO'::text AS edge_type,
  'POSTING'::text AS from_type,
  p.posting_id::text AS from_key,
  'ACCOUNT'::text AS to_type,
  p.account_id::text AS to_key,
  jsonb_build_object('drcr', p.drcr, 'amount', p.amount) AS props
FROM public.ledger_postings p;

COMMIT;
  props        jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_graph_edges_from
  ON korenet_graph.graph_edges(from_type, from_key, edge_type);

CREATE INDEX IF NOT EXISTS ix_graph_edges_to
  ON korenet_graph.graph_edges(to_type, to_key, edge_type);

-- Materialization views (don’t mutate; emit canonical nodes/edges from existing tables)
-- Adapt these SELECTs if your canonical table names differ.

CREATE OR REPLACE VIEW korenet_graph.v_nodes_bank AS
SELECT
  gen_random_uuid() AS node_id,
  'BANK'::text AS node_type,
  upper(b.bank_bic)::text AS natural_key,
  jsonb_build_object('bank_bic', upper(b.bank_bic), 'name', b.name, 'country', b.country) AS props
FROM public.banks b;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_account AS
SELECT
  gen_random_uuid() AS node_id,
  'ACCOUNT'::text AS node_type,
  a.account_id::text AS natural_key,
  jsonb_build_object(
    'account_id', a.account_id,
    'bank_bic', upper(a.bank_bic),
    'currency', a.currency,
    'role', a.role,
    'status', a.status,
    'current_balance', a.current_balance
  ) AS props
FROM public.ledger_accounts a;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_tx AS
SELECT
  gen_random_uuid() AS node_id,
  'TX'::text AS node_type,
  t.tx_id::text AS natural_key,
  jsonb_build_object(
    'tx_id', t.tx_id,
    'bank_bic', upper(t.bank_bic),
    'occurred_at', t.occurred_at,
    'tx_hash', t.tx_hash,
    'signature_valid', COALESCE(t.signature_valid,true)
  ) AS props
FROM public.ledger_transactions t;

CREATE OR REPLACE VIEW korenet_graph.v_nodes_posting AS
SELECT
  gen_random_uuid() AS node_id,
  'POSTING'::text AS node_type,
  p.posting_id::text AS natural_key,
  jsonb_build_object(
    'posting_id', p.posting_id,
    'tx_id', p.tx_id,
    'account_id', p.account_id,
    'drcr', p.drcr,
    'amount', p.amount
  ) AS props
FROM public.ledger_postings p;

-- Edges
CREATE OR REPLACE VIEW korenet_graph.v_edges_tx_posting AS
SELECT
  gen_random_uuid() AS edge_id,
  'HAS_POSTING'::text AS edge_type,
  'TX'::text AS from_type,
  t.tx_id::text AS from_key,
  'POSTING'::text AS to_type,
  p.posting_id::text AS to_key,
  jsonb_build_object('bank_bic', upper(t.bank_bic)) AS props
FROM public.ledger_transactions t
JOIN public.ledger_postings p ON p.tx_id = t.tx_id;

CREATE OR REPLACE VIEW korenet_graph.v_edges_posting_account AS
SELECT
  gen_random_uuid() AS edge_id,
  'POSTED_TO'::text AS edge_type,
  'POSTING'::text AS from_type,
  p.posting_id::text AS from_key,
  'ACCOUNT'::text AS to_type,
  p.account_id::text AS to_key,
  jsonb_build_object('drcr', p.drcr, 'amount', p.amount) AS props
FROM public.ledger_postings p;

COMMIT;
