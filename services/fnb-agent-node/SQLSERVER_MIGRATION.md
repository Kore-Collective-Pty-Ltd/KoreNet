# Lane 4: FNB SQL Server migration

This change is source-only. It neither submits bank instructions nor posts to
the canonical ledger. A MATCHED comparison still emits `posted: false`; offline
test records are never bank confirmations. No production access, DDL execution,
data transfer, deployment, commit or push is part of this lane.

## Database and configuration

Both connections must target Azure SQL database `KoreNetProd` on
`korenet-sql-san-prod.database.windows.net` using
`Driver={ODBC Driver 18 for SQL Server}`, encryption and certificate validation.
Supply credentials through the existing secret-projection mechanism, never
inline. PostgreSQL configuration is no longer consumed and has no fallback.

| Purpose | Environment variable | Kubernetes secret key | FNB Key Vault object name |
| --- | --- | --- | --- |
| Evidence persistence | `KORENET_SQL_CONNECTION_STRING` | `korenet-secrets/KORENET_SQL_ODBC_CONNECTION_STRING` | `FNB-AGENT-SQL-CONNECTION-STRING` |
| SELECT-only provenance | `KORENET_SQL_READ_CONNECTION_STRING` | `korenet-secrets/KORENET_SQL_READ_CONNECTION_STRING` | `FNB-AGENT-SQL-READ-CONNECTION-STRING` |

FNB deployments read SQL strings from `korenet-secrets` (`fnb-agent-node-secrets` has no SQL keys); the bank-worker manifest uses
`bank-ledger-sync-secrets`. Missing credentials keep dependency readiness closed.
`FNB_LEDGER_REFERENCE` / `BANK_LEDGER_REFERENCE` default to
`KoreNetProd:ledger.LedgerEntries`; only that reference or `ledger.LedgerEntries`
is accepted. Old `public`/`dbo` references must be changed explicitly. The
canonical objects live under the EF-owned domain schemas in `KoreNetProd`, not
`dbo`.

## SQL mapping

| PostgreSQL source | SQL Server target | Ownership |
| --- | --- | --- |
| `public."LedgerEntries"` | `ledger.LedgerEntries` | External canonical ledger, SELECT only |
| `public.linked_bank_accounts` | `fabric.linked_bank_accounts` | External account evidence, SELECT only |
| `public."Vaults"` | `fabric.Vaults` | External canonical vaults, SELECT only |
| `public."VaultBalances"` | `fabric.VaultBalances` | External balance-row presence, SELECT only |
| `railsync.bank_shadow_ledger` | Same schema/name | Bank observations and derived states |
| `railsync.bank_ledger_sync` | Same schema/name | Append-only attempt evidence |
| `railsync.bank_reconciliation` | Same schema/name | Append-only comparison evidence |
| `railsync.bank_agent_node` | Same schema/name | Node registry |
| `railsync.bank_node_readiness` | Same schema/name | Append-only readiness evidence |
| `railsync.bank_vault_binding` | Same schema/name | Binding evidence, read by this worker |

The external lane must preserve all queried column names, destination identifiers
and UUID values. Identifier columns used with binary collation must be character
columns. Amounts must return exact SQL decimal values, never float. `CreatedAtUtc`
must be an offset-aware SQL timestamp or an explicitly UTC datetime2 column.

`numeric(38,6)` maps to `decimal(38,6)`; excessive scale, overflow and non-finite
amounts are rejected before binding. JSONB and permission arrays map to validated
`nvarchar(max)` JSON; permission membership uses `OPENJSON`. `timestamptz` maps to
`datetimeoffset(6)`; original source offsets and canonical JSON/hash are retained.
Source and canonical hashes must be copied unchanged during any separately
authorized migration, not recomputed from SQL's JSON representation.

## Transaction and schema contract

`migrations/001_sqlserver.sql` is a static, guarded migration with GO batches.
It creates no data rows or canonical tables and is never called at runtime.
It requires SQL Server 2016 SP1+ and compatibility level >=130. Deployment must
use one session with stop-on-error across all batches. Existing target tables
must have the reviewed matching schema; IF OBJECT_ID guards are not an automatic
repair of an incompatible prior schema.

All sessions use SERIALIZABLE isolation, explicit commit/rollback and explicit
connection/cursor close. INSERT duplicate checks hold UPDLOCK/HOLDLOCK range
locks. The unique observation key, unique `(shadow_id, attempt)`, and filtered
single-POSTED index independently reject duplicates. Re-delivery returns the
existing evidence ID; changed bank content remains a conflict. Read sessions
always roll back. A persistence or uncertain commit error is raised, never
converted into successful evidence or an in-memory fallback.

The read credential must be a distinct SELECT-only principal: no direct or
inherited DML, DDL, CONTROL, impersonation or EXECUTE grants. Runtime permission
checks reject discovered database/object write authority. `ApplicationIntent`
alone is not an authorization boundary. The writer should be limited to the
listed evidence operations, including UPDATE only on shadow projection columns;
it needs no canonical-ledger write permission and no schema-management authority.
Principal provisioning and permission review are external cutover prerequisites.

## Offline validation

From repository root:

```powershell
python -m pytest services/fnb-agent-node/tests -q --confcutdir=services/fnb-agent-node -o addopts= -p no:cacheprovider
pwsh -NoProfile -File services/fnb-agent-node/tests/validate_tsql.ps1 -ParserAssembly services/fnb-agent-node/.validation/scriptdom/lib/netstandard2.0/Microsoft.SqlServer.TransactSql.ScriptDom.dll
```

Tests use cursor doubles only, never a server or a real bank account. The optional
ScriptDom test parses migration and runtime SQL strings without executing them.
For it, extract Microsoft.SqlServer.TransactSql.ScriptDom 161.8901.0 from NuGet
under `.validation/scriptdom`. Native parsing proves syntax, not target schema,
permission behavior, lock contention or driver interoperability.

## Unverified prerequisites

Live connection configuration, SELECT-only principal enforcement, canonical SQL
schema/column compatibility, source-data transfer and row/hash comparison,
concurrent database replay, trigger execution, target index availability, SQL
Server ODBC round-trips and the Linux container build remain unverified. The
Dockerfile follows Microsoft's Debian 13 Driver 18 install instructions and
includes unixODBC and libgssapi-krb5-2. No live cutover readiness is claimed.
