# DEPRECATED — staged, not removed

**Work order:** WO-2026-1004 (PD-1 owner decision: MSSQL-only target
architecture, 2026-10-04; parity gate satisfied 2026-10-05).

This root-level project is the **duplicate** of
`src/KoreNet.Persistence.Postgres` (see PD-2). Its canonical replacement is
`src/KoreNet.Persistence.SqlServer` — a parity-reviewed mirror that applied
17 real `dotnet ef`-generated SQL Server baselines to managed Azure SQL in
the WS-10 rehearsal (see `config/registry/persistence-divergence.v1.yaml`
`workOrderCloseout`).

**Removal is owner-gated.** This marker stages the intent; nothing is
deleted here. Removal requires the owner's explicit cutover order after
the Fabric.Data seed-migration disposition and production data-migration
work order are resolved (see `carriedIntoCutover` in the register).
