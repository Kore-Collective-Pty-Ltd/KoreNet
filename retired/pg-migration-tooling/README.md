# Retired: PostgreSQL -> SQL Server migration tooling

Retired 2026-10-21 under epic #7978 (owner directive: no PostgreSQL —
Azure SQL `KoreNetProd` on `korenet-sql-san-prod` is authoritative).

- `KoreNet.Data.Migrator` — PG->SQL data mover (pg_dump/psql + SqlClient)
- `KoreNet.Data.Migrator.Tests` — its test suite
- `KoreNet.Data.Reconciler` — cross-engine PG<->SQL row reconciler

Cutover is complete; `KoreNetProd` is authoritative and these tools have
no runtime consumers. Retained for auditability of the migration path.
`KoreReconcile.Data` is NOT retired — it is live reconciliation code
referenced by `KoreNet.API`/`KoreReconcile.Services`.
