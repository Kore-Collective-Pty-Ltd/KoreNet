# Brain Fabric SQL Server Source

The owned `backfill_brain_fabric.py` source reader now uses SQL Server, not
PostgreSQL. Chat runtime behavior and the existing MCP destination are unchanged.
No schema creation, source writes, credential retrieval, or live backfill was
performed as part of this port.

## Configuration and Dependencies

- Supply `KORENET_SQL_CONNECTION_STRING` through the approved operator environment.
  It must explicitly select the SQL Server database containing the migrated source;
  do not copy or reinterpret a PostgreSQL connection string.
- Install `scripts/requirements-backfill.txt` in the operator environment and an
  appropriate Microsoft ODBC Driver for SQL Server. These are operator dependencies;
  the gateway container does not include this script and is unchanged.
- Use an approved SELECT-only identity and the established encrypted SQL Server
  connection policy. The reader requests `readonly=True`, disables autocommit, and
  always rolls back and closes the connection. The driver flag alone is not a
  substitute for server-side permissions.
- The separate legacy file-snapshot reader is unchanged and still invokes Kubernetes.
  `--skip-snapshot` excludes it. Neither that reader nor the MCP target may be invoked
  by offline tests. Dry-run still reads sources and contacts the MCP target; it is
  not an offline test mode.

## Exact Mapping

Required source: `[public].[vectormesh_embeddings]` in the configured SQL Server
database. The existing PostgreSQL `public` schema name is retained explicitly;
there is no automatic fallback to `dbo` or guessed table/column names.

| Source Field | Required SQL Server Representation | Import Mapping |
| --- | --- | --- |
| `id` | Original identifier, losslessly representable as text | String `id`; unchanged import tag suffix |
| `content` | Unicode text, such as `nvarchar(max)` | Unmodified `content`; fail above existing 16,000-character backfill limit |
| `embedding` | Nullable JSON numeric array text, such as `nvarchar(max)` | Decoded `embedding`; null, `[]`, and `[0]` remain distinct |
| `metadata` | Nullable JSON object text, such as `nvarchar(max)` | Null maps to `{}` as before; every object field retained in `sourceMetadata` and top-level metadata |
| `created_at` | Original timestamp with original precision and offset retained by migration | Existing string conversion to `created_at`, then `metadata.createdAt` |

The SELECT is fixed T-SQL with bracketed identifiers and deterministic
`ORDER BY [created_at], [id]`. It has no variable predicates or runtime identifiers,
so there are no values to bind; no source data or configuration is interpolated
into SQL. Any future value predicate must use ODBC `?` bound parameters.

Existing deduplication identifiers stay
`import:korenet_fabric:vectormesh_embeddings:<id>`. Canonical provenance remains
`metadata.source = korenet_fabric.vectormesh_embeddings`, `metadata.id`, and
`metadata.createdAt`; conflicting original fields are preserved in `sourceMetadata`
rather than replacing canonical provenance. Author, KoreID, model, dimensions, and
other provenance fields are not synthesized. Metadata's own `embedding` field is
retained as well as the separate source embedding column.

## Vector Limitations and Unresolved Dependencies

No native SQL vector type, pgvector casts, distance operator, index, dimension,
or similarity-query support is assumed or added. Serialized arrays preserve the
source components using the existing Python JSON numeric representation; this is
an export/import reader, not a vector search implementation. Non-finite,
non-numeric, boolean, nested, or malformed embedding values fail explicitly.
Malformed metadata fails instead of becoming an empty object.

An infrastructure owner must provision and verify the SQL Server source table,
the schema-preserving data migration (including JSON serialization and timestamp
precision), the approved connection binding, SELECT-only access, and the operator
ODBC driver. None of these live dependencies has been verified. The receiving
MCP memory service's storage and embedding support are outside this lane and
unchanged; this port makes no claim that its PostgreSQL target has been migrated.

## Offline Validation

Run only `tests/test_backfill_brain_fabric.py` with pytest. It injects a fake
ODBC module and blocks HTTP and subprocess calls. Coverage includes configuration,
fixed SQL projection, provenance collisions, vector fidelity, invalid-data
rejection, content overflow, SQL-looking content, and failure cleanup. Do not run
the backfill entry point against real data for validation.