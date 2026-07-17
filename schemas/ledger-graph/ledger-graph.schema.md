# KoreNet Ledger Graph Schema

## Nodes
- **Bank**
  - bank_bic: string (PK)
  - legal_id: string?
  - name: string?
  - country: string?
- **Ledger**
  - ledger_id: uuid (PK)
  - bank_bic: string
  - ledger_type: enum[NOSTRO,VOSTRO,TREASURY,SETTLEMENT,CLEARING,ESCROW,VAULT,FLOAT,RESERVE]
  - currency: string?
- **Account**
  - account_id: uuid (PK)
  - bank_bic: string
  - currency: string
  - role: string
  - status: string
  - current_balance: decimal(38,12)
- **Transaction**
  - tx_id: uuid (PK)
  - bank_bic: string
  - occurred_at: datetime
  - tx_hash: string
  - signature_valid: bool
- **Posting**
  - posting_id: uuid (PK)
  - drcr: enum[D,C]
  - amount: decimal(38,12)
- **Corridor**
  - corridor_id: uuid (PK)
  - from_bic: string
  - to_bic: string
  - rail: string
  - currency: string

## Edges (Directed)
- (Bank)-[:HAS_LEDGER]->(Ledger)
- (Ledger)-[:HAS_ACCOUNT]->(Account)
- (Transaction)-[:HAS_POSTING]->(Posting)
- (Posting)-[:POSTED_TO]->(Account)
- (Transaction)-[:FLOWS_OVER]->(Corridor)
- (Account)-[:COUNTERPARTY_OF]->(Account)  (for nostro/vostro pairs; annotate relationship_id)
- (Bank)-[:CORRESPONDENT_WITH]->(Bank) (corridor-level relationship)

## Constraints
- Unique Bank.bank_bic
- Unique Account.account_id
- Unique Transaction.tx_id
- Unique Posting.posting_id
- Edge uniqueness for (Ledger, Account) and (Tx, Posting)

## SQL Materialization
- See `/db/migrations/2026_02_21_ledger_graph_materialization.sql` for implementation.

## Optional Adapters
- Neo4j / Cosmos DB (Gremlin) export: Use deterministic edge/node keys, emit JSONL per bank_bic.
