# DEPRECATED — staged, not removed

**Work order:** WO-2026-1004 (PD-1 owner decision: MSSQL-only target
architecture, 2026-10-04; parity gate satisfied 2026-10-05).

All 13 EF consumers were retargeted to `src/KoreNet.Persistence.SqlServer`
(WS-07). The replacement substrate is a parity-reviewed mirror of this
project — same outbox/idempotency/tenancy/interceptor surface, T-SQL
dialect — and applied 17 SQL Server baselines to managed Azure SQL in the
WS-10 rehearsal (see `config/registry/persistence-divergence.v1.yaml`
`workOrderCloseout`).

Known remaining compile-time consumer: `tests/GenesisLedgerEvidence.Tests`
link-includes `Abstractions/*.cs` and `SnakeCaseNamingConvention.cs` —
retarget those link-includes to the SqlServer substrate before removal.

**Removal is owner-gated.** This marker stages the intent; nothing is
deleted here. Quarantined PostgreSQL migration lineage under
`src/modules/*/Migrations/PostgreSql/` and `src/KoreNet.Data/Migrations/
PostgreSql/` is PRESERVED for transition applyability until data cutover
is evidenced — it is not covered by this marker's removal scope.
