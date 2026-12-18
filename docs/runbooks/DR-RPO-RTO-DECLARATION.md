# DR-RPO-RTO-DECLARATION — Recovery objectives for KoreNet critical stores

> **Status: DRAFT — AWAITING OWNER DECISION.** No RPO or RTO value in this document is
> agreed. Every critical store is recorded as `OWNER_DECISION_REQUIRED`. This document
> declares *which stores need an objective and what evidence is required to set one*;
> it does not set the objectives, because setting them is an owner decision and not an
> engineering one.
>
> **Machine-readable source of record:** [retired/pg-scripts-dr/rpo_rto_declaration.json](../../retired/pg-scripts-dr/rpo_rto_declaration.json)
> The narrative below explains that file. Where they disagree, the JSON governs, because
> that is what the drill script reads.

Closes the declaration half of gap **G-P1-014**. It does not close the exercised-restore
or exercised-failover halves — see [RB-DR-RESTORE-DRILL-001](RB-DR-RESTORE-DRILL-001.md).

---

## 1. What backup capability actually exists today

This section separates *a backup artefact exists in the repository* from *a restore has
been exercised*. Only the former is true.

| Artefact | What it is | What it is not |
|---|---|---|
| `backup-disaster-recovery-v777.yaml` | A ConfigMap plus a Velero install and an `az backup vault create` Job. Declares `RTO_TARGET_HOURS: 4`, `RPO_TARGET_MINUTES: 60`, 7-year retention, `australiaeast` → `australiasoutheast`. | Not a ratified objective and not evidence. It targets namespace `korenet-production` and the Australia East region pair; the live financial estate is the `akskoreneet` cluster and the `korenetprog` PostgreSQL server. Its setup Job pins `mcr.microsoft.com/azure-cli:7.7.7`, which is not a published tag, so the Job as written cannot pull an image. Treat the numbers in it as a **proposal that was never ratified or exercised**. |
| `k8s/backup-job.yaml` | A daily `CronJob` running `pg_dumpall` into a PVC. | Targets host `korenet-db` in namespace `korenet`, not the managed `korenetprog` server that holds the financial databases. Writes to a PVC with no offsite copy, no retention policy, no integrity check and **no restore path at all**. |
| `Infrastructure/azure-postgresql-migration/` | A complete, reviewed `pg_dump`/`pg_restore` and Azure DMS migration toolkit, with a rollback script. | A migration toolkit, not a DR capability. It has no isolation guard, no row-count reconciliation and no evidence format. It was written to move a database once, not to prove recovery repeatedly. |
| `Scripts/migrations/apply-koreid-registry.sh` | Takes a `pg_dump` snapshot before applying. | A per-migration rollback point, scoped to `kore_*` tables. Not a store-level backup. |
| `azure-pipelines-korenet-v777.yml`, stage `BackupValidation` | Applies the manifest above, creates a Velero backup and asserts the newest blob is under an hour old. | Validates that *a backup file was produced*. It never restores it. A backup that has never been restored is an untested assumption about a file. |
| `DeadManSwitch.Module` | Unattended-quiescence and forced-freeze control. | A safety brake, not a recovery capability. It stops activity; it does not restore state. |
| `QuantumSovereignLauncher/`, `SatelliteMesh.Module/` | Out-of-band relay for continuity. | Architecturally real and unexercised. An unexercised continuity path is a plan. |

**Azure-managed backup for `korenetprog` was not verified by this change.** The repository
contains Bicep declaring 35-day geo-redundant retention for *other* servers
(`infra/blockchain-production.bicep`, `infra/fnb-production-hardening.bicep`,
`infra/sovereign-cloud/bicep/modules/postgres.bicep`) and an ARM template declaring 7-day
retention with geo-redundancy **disabled** (`deploy/korenet-api/azure-deploy.json`). None of
these has been shown to govern `korenetprog`. The live retention window, geo-redundancy
state, earliest restore point and high-availability mode of `korenetprog` are therefore
**unestablished**, and recording them is step 1 of the drill runbook.

**Conclusion.** Backup *artefacts* exist. An exercised restore does not. No evidence of a
region-loss failover exists. The honest answer to "is DR tested" remains **no**.

---

## 2. Stores requiring an objective

Sizes and the database inventory are from the read-only survey of 2026-09-07 recorded in
`AFRA_GLOBAL/34_Data/DATA_CATALOGUE.md`.

| Store | Criticality | Size | RPO | RTO | Status |
|---|---|---:|---|---|---|
| `korenet_fabric` | CRITICAL | ≈355 GB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_payments` | CRITICAL | 9.4 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_ledger` | CRITICAL | 9.3 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_ledger_finality` | CRITICAL | 9.3 MB | — | — | **OWNER DECISION REQUIRED** |
| `koreops` | HIGH | 190.4 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_crm` | HIGH | 54.8 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_gssc` | HIGH | 50.0 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_sovereign` | HIGH | 13.1 MB | — | — | **OWNER DECISION REQUIRED** |
| `korenet_persistence` | HIGH | 10.7 MB | — | — | **OWNER DECISION REQUIRED** |

All nine are databases on the single server `korenetprog.postgres.database.azure.com`.

**A further 42 databases on that server have no recovery classification at all.** The
survey counted 51; nine are classified above. Classifying the remainder — deciding which
hold financial state and which are disposable — is an owner decision that has not been
taken.

### 2.1 Concentration finding

`korenet_fabric` holds settlement, vault, nostro, genesis, treasury-recipient and
card-vault-pairing state in one database. Consequences the owner should price into the
decision:

- These domains cannot be recovered independently. A restore is all-or-nothing.
- At ≈355 GB, a logical dump-and-restore is materially slower than the small stores. An
  RTO set from the small databases will not be achievable for this one.
- Point-in-time restore on Azure PostgreSQL Flexible Server restores a **whole server**,
  not a database, so a PITR to recover `korenet_fabric` also rewinds the other 50
  databases unless it is restored to a new server and the database moved across.

### 2.2 What the owner is being asked to decide

For each store:

1. **RPO** — the maximum data loss, in minutes, that the business accepts. This bounds the
   backup configuration, not the other way round. Do not derive it from what the current
   configuration happens to provide.
2. **RTO** — the maximum time to restore service, in minutes. This must be set against a
   **measured** restore. Until the drill in §3 has run at least once for `korenet_fabric`,
   there is no measurement, and any RTO set now is a guess.
3. **Classification of the remaining 42 databases.**

Recording a decision: set `rpoMinutes` and `rtoMinutes`, set `status` to `DECLARED`, and
set the document-level `ratifiedBy` and `ratifiedUtc` in
`retired/pg-scripts-dr/rpo_rto_declaration.json`. A value may not be populated while the status is
`OWNER_DECISION_REQUIRED`; `tests/test_dr_restore_drill.py` asserts this, so an invented
number fails CI rather than becoming folklore.

---

## 3. Until the drill has run

`retired/pg-scripts-dr/restore_drill.py` will not emit a passing verdict without `--execute`, and will
not emit `MET` or `BREACHED` against an objective whose status is not `DECLARED`. It
returns `UNDECLARED_CANNOT_ASSERT` instead. That is deliberate: without a target,
"recovered" has no definition, and a drill that reports success against no target is
theatre.

**DR for KoreNet is UNTESTED.** It stays untested until an owner runs the drill in
[RB-DR-RESTORE-DRILL-001](RB-DR-RESTORE-DRILL-001.md) and the resulting evidence document
is attached to this declaration.
