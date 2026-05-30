# KIP in-cluster PostgreSQL ? korenetprog consolidation

## Goal

Single production PostgreSQL authority: **`korenetprog.postgres.database.azure.com`** (`korenetprod`, Canada Central).

Remove in-cluster `postgres-primary`, `pgbouncer`, and PoC postgres sidecars from KIP manifests.

## What moves where

| Source (legacy) | Target on korenetprog |
|-----------------|------------------------|
| `kip-system` / DB `korenet` (in-cluster) | DB **`korenet`** (merge) or **`korenet_fabric`** (if ULL uses fabric — default for fleet) |
| `kip-ull` / DB `ull` (PoC sidecar) | **`korenet_fabric`** or retire if empty |
| `kip-korechain` / DB `korechain` (PoC sidecar) | **`korenet_fabric`** — production KoreChain already uses `ConnectionStrings__FabricDb` |

`korenetprog` already hosts `korenet`, `korenet_fabric`, `korenet_persistence`, and 40+ module databases.

## Execution order

1. **Migrate** (operator, maintenance window):
   ```powershell
   cd C:\Code\KoreNetFinal\KoreNet
   .\Scripts\infra\migrate_kip_incluster_pg_to_korenetprog.ps1 -Context akskoreneet
   ```
2. **Apply** updated ULL manifest (no in-cluster PG):
   ```bash
   kubectl apply -f kip/ull/ull-deployment.yaml
   ```
3. **Roll** ULL and verify `/health/ready`.
4. **Decommission** in-cluster postgres/pgbouncer:
   ```powershell
   .\Scripts\infra\decommission_kip_incluster_postgres.ps1 -Context akskoreneet
   ```
<<<<<<< HEAD
5. Confirm `korenet-secrets` / `gfo36-pappas-exec-env` use full KV `pg-connection-string` (168+ chars) with **Host=korenetprog.postgres.database.azure.com** (not `pgbouncer` / in-cluster DNS).

   ```powershell
   cd C:\Code\KoreNetFinal\KoreNet
   python Scripts/infra/patch_pg_secrets_korenetprog.py              # dry-run
   python Scripts/infra/patch_pg_secrets_korenetprog.py --apply --update-keyvault
   ```

## Code enforcement

`korenet_infrastructure.persistence.sync_ledger_schema.normalize_pg_connection_string()` rewrites legacy hosts (`pgbouncer`, `postgres-primary`, `korenet-onboarding-pg`, private `10.x` IPs) to **korenetprog** before every `psycopg2_connect` / `asyncpg_connect` and in `KoreNetPGDatabase`.
=======
5. Confirm `korenet-secrets` / `gfo36-pappas-exec-env` use full KV `pg-connection-string` (168+ chars).
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

## Helm

`Infrastructure/helm/KoreNet-umbrella/values.yaml` already has `postgresql.enabled: false`. No umbrella subchart deploys in-cluster Postgres for KoreNet prod.

KIP Helm chart (`charts/kip`) uses `korenet-secrets` ? `postgres-connection-string` / `ConnectionStrings__FabricDb` — **no change required** beyond cluster secret hygiene.

## Rollback

Keep PVC snapshot or `pg_dump` artifact from migration script until ULL and KoreChain health checks pass for 24h.
