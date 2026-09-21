# KoreNet Ledger Graph Schema

## Nodes
- **Account**
  - account_id: string (PK)
  - account_type: string
  - account_name: string
  - currency: string
  - status: string
  - balance_cents: int64
  - available_balance_cents: int64
  - pending_balance_cents: int64
- **Transaction**
  - transaction_id: string (PK)
  - occurred_at: datetime
  - entry_count: int64
  - currencies: string[]
- **Posting**
  - entry_id: string (PK)
  - transaction_id: string?
  - account_id: string
  - entry_type: string
  - amount_cents: int64
  - currency: string
  - balance_after_cents: int64
  - occurred_at: datetime

## Edges (Directed)
- (Transaction)-[:HAS_POSTING]->(Posting)
- (Posting)-[:POSTED_TO]->(Account)

## Constraints
- Unique Account.account_id
- Unique Transaction.transaction_id
- Unique Posting.entry_id
- Edge uniqueness for (Transaction, Posting) and (Posting, Account)

## SQL Materialization
- See `/db/migrations/2026_02_21_ledger_graph_materialization.sql` for implementation.
- PostgreSQL is the canonical graph source. The migration fails closed unless
  `ledger.ledger_accounts` and `ledger.ledger_entries` exist.
- Bank, Ledger, Corridor, and counterparty projections are not emitted because
  the verified source relations do not expose those relationships.
- Owner, Vault, KoreID, free-form metadata, description, and reference fields
  are intentionally excluded from graph output.
- Node and edge UUIDs are deterministic for a natural key, so repeated exports
  of unchanged records are byte-stable.

## PostgreSQL Export
- Install and build with `npm ci && npm run build` in `/Tools/graph-export`.
- Supply connection details through the standard node-postgres `PGHOST`,
  `PGPORT`, `PGUSER`, `PGPASSWORD`, and `PGDATABASE` environment variables.
- Run `node dist/export-ledger-graph.js <outDir> [accountId] [fromUtc] [toUtc]`.
- The exporter starts a `READ ONLY` transaction, binds all filter values as SQL
  parameters, and rejects incomplete or inverted time windows.
- Output is five JSONL files covering Account, Transaction, Posting,
  `HAS_POSTING`, and `POSTED_TO` projections.

## Optional Adapters
- Neo4j / Cosmos DB (Gremlin) export: use deterministic edge/node keys and emit
  JSONL per account ID or UTC time window.
