# KSSCP Registry MSSQL Handoff

CorrelationId: e6d7a352-4977-4d63-a8c3-260f42e6600e

The existing `IKsscpRegistry<T>` and registry-factory contracts are reused.
`MssqlKsscpRegistry` uses existing `KoreDb` SQL connectivity; it does not depend
on the legacy PostgreSQL-named adapter or create schema during service requests.
The parameterless runtime DI entrypoint requires
`KSSCP_SQL_WRITER_CONNECTION_STRING` and `KSSCP_SQL_TENANT_ID`.
Tests explicitly inject `InMemoryKsscpRegistryFactory`.

## Functions Host Binding

The Functions host now calls `KsscpRegistryStoreConfiguration.Create` with the
host environment. With no provider configured, `KSSCP_REGISTRY_STORE` defaults
to `sqlserver`; its dedicated SQL writer and nonempty tenant UUID are required.
Unknown providers fail rather than selecting memory. Explicitly specified
alternate stores retain their existing factories and require their own complete
configuration; JSON-file storage requires an explicit absolute path rather
than a temporary-directory default.

Memory registries require both `KSSCP_REGISTRY_STORE=memory` and a Development
host environment. A Development host without that provider still defaults to
SQL. Outside Development, missing `KSSCP_EVENTS_BUS_CONNECTION` blocks host
construction; there is no memory event-sink fallback. A configured event topic
must be nonempty (the existing default is `ksscp-events`). Service Bus clients
are registered through DI so the host owns disposal.

These startup checks validate configuration selection, not SQL connectivity,
schema deployment, Service Bus delivery, RBAC, secret hydration or readiness
for live migrations. No startup DDL, deployment, production data mutation or
authority flip is performed by this change.

For local configuration tests, build `src/KoreNet.Ksscp.Functions` and set
`KSSCP_TEST_FUNCTIONS_HOST_DLL` to its built assembly's absolute path. Run the
KSSCP tests with `FullyQualifiedName~FunctionsHostConfigurationTests` using
.NET 10. The five subprocess tests clear inherited KSSCP settings and verify
production failures and explicit development-memory behavior without launching
an Azure Functions host or connecting to Azure. They skip when the built local
assembly is not explicitly selected; skips do not attest host behavior.

Azure SQL registry fixtures require their existing explicit cloud-test opt-in.
All callers now use the gated Fact/Theory attributes, and fixture creation
checks opt-in again before opening a connection. Run the offline suite with
`KORENET_RUN_AZURE_SQL_TESTS` and `KORENET_SQL_TEST_SERVER` unset. Candidate
validation for the approved host change: host build succeeded; five local
startup checks passed; the offline core/host run reported 102 passed and 22
integration tests skipped. Skips do not verify cloud schema or data access.
An earlier unguarded broader run was stopped; its test-resource side effects
were not independently verified and no cloud cleanup was attempted.

### Read-Only Test Resource Reconciliation

Azure SQL metadata inspection on 2026-10-12 found these candidate test databases
on `korenet-sql-san-prod`, resource group `korenetprod-southafricanorth`,
subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03`:

| Database | Reported Status | Reported Creation Time |
| --- | --- | --- |
| `KsscpRegistryTest_9239228128fa43dca472efac9cff6723` | Online | 2026-10-12T05:08:11.407+00:00 |
| `KsscpRegistryTest_6b929c1a0b9944ba8fa4dad61602f839` | Online | 2026-10-12T03:30:26.39+00:00 |

Source: Azure SQL `sql_db_get` for the verified server/resource group. Exact
resource Activity Log queries over the preceding 24 hours returned empty lists.
These observations establish matching resource metadata only. A name prefix,
creation time or empty activity result does not establish which test process or
session created either database. Attribution to the stopped run remains
unresolved; database contents, active use and ownership were not inspected.
No resource was deleted, altered or cleaned up. Any proposed cleanup requires
independent ownership/use evidence and its applicable authorization.

### Approved Single-Test Rerun

After explicit owner approval, only
`Sql_readiness_checks_real_schema_and_expected_database` was rerun against
`korenet-sql-san-prod.database.windows.net`. The test passed: one test,
zero failures and no skips, independently checked in its TRX result.
Structured receipts identify its own database as
`KsscpRegistryTest_37226f96b6e648a4968cb8b4df1b3a67`: creation completed at
`2026-10-12T07:46:28.4675292+00:00` and its drop command succeeded at
`2026-10-12T07:46:48.7295651+00:00`.

Read-only Azure SQL inventory afterward did not list that new database and
continued to list the two pre-existing candidates above. The test did not
target those existing databases or `KoreNetProd`. This rerun verifies the
fixture's schema-readiness checks and its own cleanup, not a production schema
migration, application rollout or authority flip. The earlier Azure CLI
credential timeout did not recur; its underlying cause is not established by
one successful rerun. Older test-resource attribution remains unresolved.

Writes are tenant-scoped, serializable and idempotent by operation ID, and append
the exact serialized payload to revision history. A record returned by a read
carries its observed version. `PutVersionedAsync` accepts an explicit version
for callers constructing a replacement object; blind replacement of an existing
record is rejected. Event emission follows commit. An event transport failure
does not mean the SQL write was undone: retry with the same operation ID and
payload rather than issuing an uncorrelated replacement.

`Migrations/20261012_registry_sql_v1.sql` is an idempotent schema artifact and
was not executed. It uses tenant-scoped binary identifier comparison. A separate
approved source export/import must preserve original registry names, IDs, raw
payloads, issuance/revocation fields and historical audit evidence; never infer a
tenant from a registry ID. Compare record counts and exact payload hashes before
cutover. There is no automatic importer or authority declaration change.

Keep source backups and immutable SQL revision history. An approved rollback
should restore a historical raw payload as a new expected-version operation,
not delete history, drop tables, change trust grants or fabricate finality.
Automated KSSCP import/reconciliation/rollback tooling remains a prerequisite.

Run the offline project using a .NET 10-capable executable:

```powershell
& 'C:/Program Files/dotnet/dotnet.exe' test src/KoreNet.Ksscp.Tests/KoreNet.Ksscp.Tests.csproj --no-restore --verbosity minimal
```

Measured: 54 passed, 0 failed, 0 skipped. This proves compilation, factory
selection, input rejection and existing domain behavior. It does not validate
the T-SQL against a live server, tenant grants, migration or cross-process races.