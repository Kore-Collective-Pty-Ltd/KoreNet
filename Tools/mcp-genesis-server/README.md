# KoreNet MCP Genesis Server — Genesis Block 07

Canonical **truth anchoring** for the KoreNet Sovereign Intelligence stack. Maintains
an append-only **SHA-256 hash chain** that anchors the provenance and integrity of
fleet knowledge — memory roots, snapshots, decisions and arbitrary knowledge
subjects. Any downstream tampering is detectable by re-walking the chain.

Backed by **Azure SQL / SQL Server**, using the configured SQL connection or
**Microsoft Entra Workload Identity**. PostgreSQL is not a runtime fallback.

## Governance posture (MACHINE LAW)

- **Knowledge/trust chain, not a value ledger.** No financial execution, no minting,
  burning, bridging, or settlement. It anchors *truth about* state, never value.
- **Immutable + append-only.** Anchors and snapshots are never updated or deleted;
  each anchor is its own audit record. The database enforces this with
  `INSTEAD OF UPDATE, DELETE` triggers that `THROW` (`db/azure-sql/158_genesis.sql`).
- **Serialized appends.** Chain writes take a transaction-scoped SQL application lock so block
  heights and `prev_hash` linkage are strictly ordered under concurrency.
- **Fails closed** if the chain is not seeded, on invalid input, or unreachable DB.
- **Event law**: every anchor/snapshot emits `correlationId` / `causationId` /
  `timestampUtc` / `eventType`.

## Chain model

```
block 0 (genesis, seeded by db/azure-sql/158_genesis.sql)
  └─ content_hash = sha256("0|genesis|GENESIS_BLOCK_07|<payloadHash>|<prevHash>")
block N
  └─ content_hash = sha256("<N>|<type>|<subjectRef>|<payloadHash>|<prevHash>")
     prev_hash = content_hash of block N-1
```

The server's `anchorContentHash()` uses the **exact same canonical string** as the
SQL genesis seed, so `genesis_verifyChain` can recompute and validate every block.

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `genesis_anchor` | WRITE (immutable) | Append a truth anchor (knowledge / memory-root / snapshot / decision / provenance) |
| `genesis_verifyChain` | READ | Recompute hashes + verify `prev_hash` linkage; report first break (#98) |
| `genesis_getAnchor` | READ | Fetch by `anchorId` or `blockHeight` |
| `genesis_listAnchors` | READ | Browse anchors by type / subject |
| `genesis_snapshot` | WRITE | Take a sovereign state snapshot pinned to the chain head (#94) |
| `genesis_getProvenance` | READ | Full anchor trail for a subject (#95) |
| `genesis_getRoot` | READ | Evidence-chain root/head/count plus actual SQL server/database/schema; not EVM Genesis completeness (#92) |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `GENESIS_SQL_CONNECTION_STRING` / `KORENET_SQL_CONNECTION_STRING` / `SQL_CONNECTION_STRING` | — | SQL connection string precedence; supply through approved references, never print values |
| `SQL_SERVER` / `SQL_DATABASE` | — | Explicit Azure SQL identity when using Workload Identity without a connection string |
| `SQL_PORT` | `1433` | SQL Server port |
| `GENESIS_STATEMENT_TIMEOUT_MS` | `15000` | SQL request timeout |
| `GENESIS_POOL_MAX` | `5` | Maximum SQL pool connections |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `GENESIS_EVENT_TOPIC` | — | Optional topic for anchor/snapshot events |
| `GENESIS_SCHEMA` | `genesis_block` | Storage schema |
| `GENESIS_CHAIN_LOCK_KEY` | `70707` | SQL application-lock resource serializing appends |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |
| `HEALTH_PORT` | `8080` | Health port |

## Provisioning

Apply the T-SQL migration `db/azure-sql/158_genesis.sql` (idempotent; seeds or
verifies block 0 and installs the append-only triggers) through the approved SQL
migration process, using the explicit target server/database and authorized
operator identity. `sql/schema.sql` is the legacy PostgreSQL DDL kept only for
the retired `Tools/sovereign-brain-layer.migration.sql` (psql) aggregator — do
not apply it to Azure SQL.
Do not run a PostgreSQL migration or recreate an existing seeded chain.

## Evidence-chain identity

`genesis_getRoot` preserves `root`, `head` and `totalAnchors`, and additionally
returns `chainScope: "evidence-anchor-hash-chain"`, `isEvmChainState: false`
and `storage` with the actual SQL server, database and selected schema.
The server obtains database identity from a read-only SQL query, not from a
guessed connection-string label. Failed identity/count reads return errors;
they never become a success-shaped empty store.

An anchor height of zero means this selected evidence store has only its seed.
It says nothing about EVM block zero, monetary deployments in blocks 1-5,
reserve initialization or SQL migration completeness. Schemas such as
`genesis_block` and `brain_genesis_block` are separate stores; do not silently
combine them or repoint one because its count differs. Use chain-ID and
block-zero-hash-bound RPC checks for actual monetary-chain verification.

## Build & run

```sh
npm install && npm run build
MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#3 Genesis MCP** and the Genesis Block 07 framework
(#91–#99). It pins the Memory MCP's immutable audit anchors to canonical truth,
and the Dream/Training MCP verifies chain integrity before replay.

## HTTP response diagnostics

HTTP mode uses a request-scoped, stateless MCP transport with finite JSON
responses. Any replica can handle any POST without an affinity cookie or
`Mcp-Session-Id`. GET and DELETE return 405 with `Allow: POST`; there is no
long-lived event stream or session to resume. Existing clients should reconnect
after rollout. Stdio mode, tool contracts, database transactions and ingress
security configuration are unchanged. Stateless transport does not add write
idempotency or make retrying an interrupted write safe.

`npm run test:transport` builds the server and tests it with the real MCP SDK
over loopback HTTP without database or Azure credentials. It alternates every
SDK request between two real server processes without cookies or session IDs,
checking discovery, correlated errors, finite JSON responses, stale session
header handling, correlation sanitization and an interrupted real POST response.

HTTP responses include `X-Correlation-Id`. A valid tool-argument correlation ID
takes precedence over the request header; otherwise a new UUID is generated.
`MCP_HTTP_RESPONSE_FINISHED` records server-side completion, not client receipt.
`MCP_HTTP_RESPONSE_INTERRUPTED` reports unfinished non-GET responses through the
existing infrastructure error route. The shared lifecycle observer also supports
LOW `MCP_HTTP_EVENT_STREAM_CLOSED` diagnostics, but stateless HTTP mode does not
open GET streams. Request bodies, credentials
and session identifiers are not included in these diagnostic records.

Reconcile an interrupted write before retrying: a lost response does not mean
the operation failed. This repair does not change ingress affinity, TLS,
authentication, database selection or financial state. A remote SDK comparison
reproduced HTTP 404 `Session not found` without cookie preservation, while the
same read-only flow succeeded when `KORENET_AFFINITY` was retained. The new
transport removes dependence on that cookie. This does not establish that every
past interruption had the same cause; live verification after rollout is still
required. The existing
brain-layer build workflow runs these tests for the Genesis matrix entry before
Azure login and image publication.
