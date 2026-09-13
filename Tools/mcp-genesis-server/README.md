# KoreNet MCP Genesis Server — Genesis Block 07

Canonical **truth anchoring** for the KoreNet Sovereign Intelligence stack. Maintains
an append-only **SHA-256 hash chain** that anchors the provenance and integrity of
fleet knowledge — memory roots, snapshots, decisions and arbitrary knowledge
subjects. Any downstream tampering is detectable by re-walking the chain.

Backed by **PostgreSQL**, authenticated with **Microsoft Entra Workload Identity**.

## Governance posture (MACHINE LAW)

- **Knowledge/trust chain, not a value ledger.** No financial execution, no minting,
  burning, bridging, or settlement. It anchors *truth about* state, never value.
- **Immutable + append-only.** Anchors and snapshots are never updated or deleted;
  each anchor is its own audit record.
- **Serialized appends.** Chain writes take a transaction advisory lock so block
  heights and `prev_hash` linkage are strictly ordered under concurrency.
- **Fails closed** if the chain is not seeded, on invalid input, or unreachable DB.
- **Event law**: every anchor/snapshot emits `correlationId` / `causationId` /
  `timestampUtc` / `eventType`.

## Chain model

```
block 0 (genesis, seeded by schema.sql)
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
| `genesis_getRoot` | READ | Genesis root + current head + total anchors (#92) |

## Configuration

| Env | Default | Purpose |
|---|---|---|
| `GENESIS_PG_CONNECTION_STRING` / `POSTGRES_CONNECTION_STRING` | — | Connection string (else Workload Identity via `PGHOST/PGDATABASE/PGUSER`) |
| `POSTGRES_AAD_SCOPE` | `https://ossrdbms-aad.database.windows.net/.default` | Entra token scope |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `GENESIS_EVENT_TOPIC` | — | Optional topic for anchor/snapshot events |
| `GENESIS_SCHEMA` | `genesis_block` | Storage schema |
| `GENESIS_CHAIN_LOCK_KEY` | `70707` | Advisory-lock key serializing appends |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |
| `HEALTH_PORT` | `8080` | Health port |

## Provisioning

```sh
psql "$GENESIS_PG_CONNECTION_STRING" -f sql/schema.sql   # seeds block 0
```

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
