# Ten-lane SQL conversion handoff

## Scope

Owner-requested parallel conversion used ten disjoint service ownership lanes.
Changes are local source/configuration/test work, not production data migration,
credential provisioning or deployment. Shared source was not assigned to delegates.
Concurrent work outside the lane directories was preserved.

| Lane | Owner | Local result and limitations |
| --- | --- | --- |
| 1 | Tier-one trading | Workspace SQL port; lane reported 31 store/LocalDB, 49 app/store and 2 packaging checks passed. External deployment binding and historical transfer remain pending. |
| 2 | Bank dashboard | Read-only SQL queries, exact Decimal handling and SQL image/configuration; lane reported 36 tests passed. Upstream schema and SELECT-only access unverified. |
| 3 | SWIFT gpi oracle | Parameterized T-SQL read paths and ODBC packaging; lane reported 22 tests passed. Live schema, permissions and evidence transport unverified. |
| 4 | FNB node | Shadow evidence/read-side SQL adapters, schema and manifests; lane reported 283 tests passed including static SQL parsing. SQL round trips, concurrency and actual source parity remain unverified. |
| 5 | Database service | Fixed-operation SQL adapter; lane reported 12 tests passed. Full schema, auth/tenant and Fabric runtime contracts require review; legacy integration fixtures remain. |
| 6 | Chat backfill | SQL read source with serialized embedding/provenance preservation; lane reported 22 offline tests passed. Source table provisioning and SELECT-only access pending. No vector similarity support implied. |
| 7 | Inward confirmation | Tenant-scoped SQL evidence/audit storage; initial lane result had two telemetry expectation failures. Main-agent rerun after matching the existing allowlisted statement metadata: 131 tests passed. Native migration/locking and authenticated read exposure remain release gates. |
| 8 | CRM | Partial import-source port only: five explicit SQL source settings and 55 static reads. Follow-up lane reported 28 tests passed. Main destination, startup schema/seeds, payroll writer and crypto reader remain PostgreSQL. |
| 9 | Event archiver | SQL archive writes before acknowledgement, exact binary evidence and conflict handling; lane reported 40 tests passed. Native schema/identity/concurrency and image build unverified. |
| 10 | Chip and confirmation reconciler | SQL event persistence and read adapter; lane reported 35 chip and 100 reconciler tests passed. Production isolation, upstream schema and driver round trips remain unverified. |

Lane-reported results are not one independently executed full-estate suite and
must not be summed as an estate readiness metric. The main agent independently
reproduced and repaired the inward suite, inspected the CRM boundary, and ran a
CRLF-aware whitespace check across all ten ownership scopes.

## Remaining CRM boundary

Direct connector inspection confirms asyncpg pool sites in
`services/crm-portal/app.py` for `_init_pool`, the payroll Fabric writer and crypto
reconciliation reader. The five-source import reader is SQL-backed but destination
writes are not. The import-port document describes its exact schema and configuration
contract. It explicitly requires owner review of distinct `public.Vaults` and
`public.vaults` naming, precision/scale and source-to-destination equivalence.

Do not merge those differently cased entities silently, invent approved SQL schemas,
reuse read credentials for writes, execute financial seed allocations, or claim
CRM is fully converted. Actual historical source records were not retrieved during
this work. Source destination precision issues and live authentication/tenant
enforcement require separately verified implementation and acceptance.

## Release gates

Nine lane implementations and the partial CRM port are not proof of live connectivity
or source-data equivalence. Before rollout: validate actual SQL database identities,
static migrations and runtime queries, schema mappings, numeric/timestamp precision,
key sets and hashes, tenant isolation and least privilege; build immutable images;
verify acknowledgement/audit/error transport; establish rollback evidence; and use
the registered deployment/migration executor with exact operator confirmation and
passing PNR preflight. No deployment or runbook execution occurred in this batch.