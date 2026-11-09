# Retired: PostgreSQL provisioning modules

Retired 2026-10-25 under epic #7978 (no PostgreSQL — Azure SQL is authoritative).

- `essl-postgres/` — ESSL PostgreSQL Terraform module
- `postgresql-flexible/` — Azure PG Flexible Server module
- `postgresql-flexible.tf` — the root caller (deployed `postgresql_fabric`)
- `migration-scripts/` — PG dump/validate/rollback shell scripts
- `../azure-postgresql-migration/` — full migration toolkit (runbook, scripts, terraform)
- `docs/retired/azure-postgresql-migration/` — its runbook docs

Live PG servers these managed are decommissioned under issue #7987.
The ESSL networking module's `postgres_private_dns_zone_id` output and the
`pg_admin_*` variables remain until terraform state is cleaned — tracked in #7987.
