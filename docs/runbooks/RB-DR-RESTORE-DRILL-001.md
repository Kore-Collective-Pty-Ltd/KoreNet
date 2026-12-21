# RB-DR-RESTORE-DRILL-001 — Restore, rollback and region-loss failover

> **Status:** OPERATOR RUNBOOK (human-executed). Not registered with the runbook executor
> and not agent-executable. The drill reads production data and writes a copy of it into a
> separate database; that is an owner decision, not an engineering one.
> *(mandatory: production-data copy is an owner-authorised action — role:
> authorized operator; resume automation: only if registered with the executor
> under its own envelope + PNR; until then human-executed.)*
>
> **Current state: NOT EXERCISED.** No restore and no failover has been performed. Nothing
> in this runbook may be read as evidence that recovery works. It is the procedure by which
> that evidence would be produced.

| | |
|---|---|
| Runbook ID | `RB-DR-RESTORE-DRILL-001` |
| Closes | `G-P1-014` (partially — capability and evidence format only) |
| Moves money | No |
| Writes to production | **No.** Reads production, writes only to an isolated drill database. |
| Objectives | [DR-RPO-RTO-DECLARATION](DR-RPO-RTO-DECLARATION.md) — currently undeclared |
| Script | [Scripts/dr/restore_drill.py](../../Scripts/dr/restore_drill.py) |

---

## 0. Read this first

The drill script is **dry-run by default**. Running it without `--execute` produces a plan,
touches nothing, and can never report `PASS` — it reports `NOT_EXERCISED`. That is the
correct output until someone deliberately exercises it.

The script refuses a production target before it plans anything. Five guards must all pass:

| Guard | Refuses when |
|---|---|
| `target-host-is-not-production` | The target host contains `korenetprog`, `korenetprod`, `korenet-prod`, `korenet-postgresql`, `korenet-db`, `prod`, `production` or `live`; **or** it is an `*.postgres.database.azure.com` server whose name does not contain `drill`. Managed servers are treated as production unless explicitly named as drill servers. |
| `target-database-is-not-a-production-database` | The target database name is one of the twelve observed on the production server. |
| `target-database-carries-drill-prefix` | The target database name does not start with `drill_`. A positive marker is harder to satisfy by accident than a deny-list is to evade. |
| `target-is-not-the-source` | Target host, port and database all equal the source. |
| `source-is-a-declared-critical-store` | `--store` is not in the declaration, or the source database does not match it. Stops an undeclared database being drilled and the result presented as coverage. |

A refusal is `CRITICAL`, exits `3`, and emits evidence recording which guard refused. Guards
are evaluated in dry-run too: a plan that targets production is an invalid plan, not merely
an unsafe execution.

Connection strings are passed by **environment variable name**, never as arguments, so they
cannot land in shell history or a process listing. The password is never parsed, logged or
emitted; evidence records `user@host:port/database` only.

---

## 1. Establish the managed backup posture (do this first — it is currently unknown)

The repository does not establish `korenetprog`'s actual backup configuration. Record it
before drilling; an RTO cannot be set against an unknown recovery mechanism.

```powershell
az postgres flexible-server show -g korenetprod -n korenetprog --query "{
  location:location, version:version, storageGb:storage.storageSizeGb,
  retentionDays:backup.backupRetentionDays, geoRedundant:backup.geoRedundantBackup,
  earliestRestore:backup.earliestRestoreDate, haMode:highAvailability.mode,
  haState:highAvailability.state, replicationRole:replicationRole }" -o jsonc
az postgres flexible-server replica list -g korenetprod -n korenetprog -o table
```

Both commands are read-only. Attach the output to the evidence pack. If
`geoRedundantBackup` is `Disabled`, geo-restore is not available and §5 cannot be exercised
at all — that is itself a finding to report rather than a step to skip.

## 2. Provision the isolated target

The target must be a server the guards will accept: **not** the production server, and if it
is an Azure managed server its name must contain `drill`. It must be reachable from wherever
the drill runs and must **not** be reachable from any production workload.

The target database must be empty and named `drill_<store>_<yyyymmdd>` — the `drill_` prefix
is mandatory.

> Provisioning the target is an Azure write and is therefore outside the scope of the
> repository change that introduced this runbook. It is part of executing the drill.

Size check before starting: `korenet_fabric` is ≈355 GB. Provision storage and a maintenance
window accordingly.

## 3. Run the drill

Plan first. This is safe and touches nothing:

```powershell
$env:DR_SOURCE_DSN = "<source connection string>"   # read-only use
$env:DR_TARGET_DSN = "<isolated drill connection string>"
python Scripts/dr/restore_drill.py --store korenet_fabric --correlation-id (New-Guid).Guid
```

Expected: `"mode": "DRY_RUN"`, `"restoreExercised": false`, `"verdict": "NOT_EXERCISED"`,
and every guard `PASS`. If any guard refuses, fix the target — never the guard.

Then execute, with the same correlation id so the plan and the drill correlate:

```powershell
python Scripts/dr/restore_drill.py --store korenet_fabric --execute `
    --correlation-id $corr --evidence-out "docs/runbooks/evidence/dr/$corr.json"
```

The drill:

1. Opens the source `READ ONLY` and counts rows in every base table.
2. `pg_dump --format=custom --no-owner --no-acl` from the source.
3. `pg_restore --exit-on-error` into the isolated target.
4. Re-counts every base table on the target.
5. Reconciles per table, exactly. Any table present on one side only, or differing by a
   single row, yields `NOT_RECONCILED` and exit code `4`.

## 4. Evidence and what it may be used to claim

The evidence document carries `eventType`, `correlationId`, `causationId`, `timestampUtc`,
`source` and `severity`, the endpoint labels, every guard result, the per-table
reconciliation, `measuredDrillRecoverySeconds`, and an explicit `limitations` block.

Read the limitations before quoting the number:

- A logical dump/restore measures recovery of **data content**. It is not the production
  recovery path, which for a managed server is point-in-time or geo restore.
- **RPO is not measured.** The dump is taken at drill time, so data loss is zero by
  construction. Real RPO depends on the managed backup configuration recorded in §1.
- Region-loss failover is not exercised.

`objectiveVerdict` returns `UNDECLARED_CANNOT_ASSERT` while the store's objectives are
`OWNER_DECISION_REQUIRED`. It will not report `MET`.

Attach the evidence to the declaration and set the store's `rtoMinutes` from the measured
figure plus the owner's margin, not before.

## 5. Region-loss failover — procedure, UNEXERCISED

Recorded so it can be rehearsed. **It has not been.**

1. Confirm from §1 that `geoRedundantBackup` is `Enabled`. If it is not, stop: geo-restore
   is unavailable and the gap is a configuration gap, not a rehearsal gap.
2. Geo-restore to the paired region into a **new** server whose name contains `drill`:
   `az postgres flexible-server geo-restore` with `--source-server korenetprog`. This creates
   a new server and does not alter the primary.
3. Measure time-to-available and record it. That figure, not the drill in §3, is the input
   to a production RTO for a region loss.
4. Row-count reconcile the geo-restored server against the primary using the same script
   (`--store <name>`, source = primary, target = the geo-restored server, whose database will
   need to be copied into a `drill_`-prefixed database to satisfy the guards).
5. Repoint nothing. Cutover of `korenetprog` consumers is a separate, gated operation —
   513 Kubernetes secret keys reference the production host and 1570 workloads mount them,
   so a DNS or connection-string cutover is a fleet-wide change, not a database operation.
6. Delete the drill server when the evidence is captured.

**Known blocker for a real failover:** point-in-time and geo restore on Flexible Server
operate at **server** granularity. Recovering `korenet_fabric` alone rewinds all 51
databases on `korenetprog` unless the restore lands on a new server and only the required
database is moved across. Any RTO for a single store must account for that copy step.

## 6. Rollback

The drill has no rollback to perform on production, because it writes nothing to production.
Rolling back the drill is: drop the `drill_`-prefixed database, and delete the drill server
if one was provisioned. Both are confined to the isolated environment by the guards in §0.

Rollback of a *real* recovery — repointing consumers back to the original server — is the
fleet-wide change described in §5 step 5 and is out of scope here.

## 7. Standing limitations of this runbook

- It covers PostgreSQL stores only. Blob, Key Vault, Service Bus and blockchain state have
  no declared objective and no drill.
- It does not test application-level recovery. A restored database with no verified
  application start is a restored database, not a recovered service.
- Event replay is a separate gap (`G-P1-015`) and is a prerequisite for asserting that a
  recovered system converges to the correct state rather than merely the stored one.
