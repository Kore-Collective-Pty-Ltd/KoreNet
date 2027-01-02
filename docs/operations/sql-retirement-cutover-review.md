# SQL retirement source consolidation

This change removes the new PostgreSQL references reported by the repository guard. The guard, its allowlist, and its baseline are unchanged. Existing baseline entries are a separate backlog; a passing guard does not certify complete runtime retirement.

Production uses the approved Azure SQL authority and `KoreNetProd`. Local development creates `KoreNetProd` on the local SQL Server fixture. Staging requires an explicitly supplied staging SQL connection and rejects a production host.

The infrastructure templates bind existing SQL resources. They do not migrate data, create database users, release funds, or prove connectivity. Bank tenant Terraform emits a provisioning request with `PENDING_GOVERNED_PROVISIONING`; each shard must contain an authoritative `sql_schema`. No schema names are inferred from bank identifiers.

Before applying changed Terraform to existing state:

1. Export and retain the current state and resource inventory.
2. Reconcile every removed legacy database resource, role, secret, delegation and DNS binding with the approved cutover plan. Preserve the old database and backups until migration and reconciliation are independently accepted.
3. Supply the approved SQL server/resource group and verified per-bank schema mapping. Review a saved plan; do not apply a plan that destroys a database or retires a secret still used by a workload.
4. Execute database provisioning and schema changes through the governed executor, then verify readback under each intended workload identity. A generated request is not execution evidence.

Historical exports and superseded source are retained under `retired/pg-configs` and `retired/pg-infrastructure`. Generated compiler and publish output is removed from version control. This PR does not authorize or perform a production rollout.
