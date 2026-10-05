# DEPRECATED — staged, not removed

**Work order:** WO-2026-1004 (PD-1 owner decision: MSSQL-only target;
PD-3: in-cluster PostgreSQL also violates the managed-service policy
`PostgresManagedServicePolicy`).

`deployment.yaml` and `service.yaml` in this directory run PostgreSQL
inside the cluster. Under the MSSQL-only target this workload has no
successor — the replacement is managed Azure SQL, not another in-cluster
database.

**Removal is owner-gated.** This marker stages the intent; the manifests
are untouched. Deletion requires the owner's explicit cutover order and
confirmation no live service still resolves `postgresql` via in-cluster
DNS at removal time.
