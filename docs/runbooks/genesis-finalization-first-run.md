# Genesis Global Finalization — First Live Run Runbook (G-P1-008)

> Status: code path proven end-to-end in shadow (see `KoreNet.GenesisFinalization.Tests`).
> This runbook covers the operational trigger that produces the first row in
> `genesis_core.genesis_runs`. Triggering it is a state-changing operation on the
> production estate — it writes real `genesis_*` rows (institutions, signatories,
> accounts, vaults, corridors, toggles, ledger merge/sync records, audit, reports).
> It moves no money and touches no bank rail, but it is NOT a dry run.

## What the chain is

- Host: `src/KoreNet.LedgerTruth` (composition root for Pre-Genesis Readiness,
  Genesis Finalization, Post-Genesis Verification). Deployed as the
  `ledger-truth` Helm release (`korenetsacr.azurecr.io/ledger-truth:77.7.7`,
  ingress `ledger-truth.korenet.cloud`).
- Module: `src/modules/KoreNet.GenesisFinalization` — `GenesisOrchestrator`
  runs 18 section executors (S01–S18) and persists a `GenesisRun` plus one
  `GenesisSectionResult` per section to `genesis_core.*`.
- Trigger endpoint (manual, no scheduler invokes it):
  `POST /api/genesis/finalization/execute`

## Preconditions (verify before triggering)

1. `kubectl -n korenet get deploy ledger-truth` — pods Ready, image is
   `korenetsacr.azurecr.io/ledger-truth` (NOT `korenet-api`; the umbrella
   values override supplies the correct repository — confirm the live image).
2. `GET https://ledger-truth.korenet.cloud/health` returns healthy.
3. Connection string: the module resolves `ConnectionStrings:GenesisDb`,
   falling back to `DefaultConnection`, then `FabricSqlDb`. The ledger-truth
   chart sets `ConnectionStrings__FabricSqlDb` from `korenet-secrets /
   database-connection-string` — confirm the secret key exists.
4. Schema: `genesis_core`, `genesis_finalization`, `genesis_ledger`,
   `genesis_topology`, `genesis_remediation`, `genesis_audit`,
   `genesis_reports` must exist with EF migration
   `20261004230919_SqlServerBaseline` applied (history table
   `genesis_core.__EFMigrationsHistory`).
   **Known gap:** no `DbMigratorHostedService<GenesisDbContext>` is registered
   in any host — migrations are NOT auto-applied. Gap evidence shows
   `genesis_core.genesis_runs` exists (0 rows), so the schema is believed
   applied; re-verify with:
   `SELECT COUNT(*) FROM genesis_core.genesis_runs;`
   If the table is missing, apply the baseline migration out-of-band
   (`dotnet ef database update` against the GenesisDbContext with the
   production connection string, or the estate's SQL migration path) before
   step 5 — otherwise the first `SaveChangesAsync` throws and the run never
   persists.
5. Evidence source: S13–S15 read `[fabric].[ShadowLedgerEntries]` on the same
   database via `ShadowLedgerEvidenceProvider`. If unreachable they fail
   closed (honest `CompletedWithExceptions`), which is acceptable evidence —
   but confirm the table exists to get a `CompletedSuccess` run.

## Trigger

```bash
curl -sS -X POST \
  "https://ledger-truth.korenet.cloud/api/genesis/finalization/execute?tenantId=<tenant-guid>&correlationId=genesis-first-run-$(date -u +%Y%m%d%H%M%S)" \
  -H "Content-Type: application/json"
```

Partial rehearsal alternative (writes only the requested sections):

```bash
curl -sS -X POST \
  "https://ledger-truth.korenet.cloud/api/genesis/finalization/execute/partial?tenantId=<tenant-guid>&correlationId=genesis-partial-$(date -u +%Y%m%d%H%M%S)" \
  -H "Content-Type: application/json" \
  -d '[1,2,3]'
```

## Verify

- `GET /api/genesis/finalization/status` — latest run, per-section statuses.
- `GET /api/genesis/finalization/status/{runId}` — full detail incl. DetailJson.
- `GET /api/genesis/finalization/report/{runId}` — S18 report payloads.
- `GET /api/genesis/finalization/audit/{runId}` — audit trail.
- SQL: `SELECT * FROM genesis_core.genesis_runs ORDER BY started_at DESC;`
  and `SELECT section, status, error_count FROM genesis_core.genesis_section_results WHERE run_id = '<id>';`

Expected honest outcomes:

- `CompletedSuccess` (18/18 completed) when shadow-ledger evidence is intact.
- `CompletedWithExceptions` with S13 `Failed` (`ledger_evidence_unavailable`
  or `ledger_chain_broken`) and S14–S18 `Skipped` when evidence is
  unreachable — this still satisfies "a full genesis run persists section
  results and fails closed where evidence is unreachable."

## Shadow proof (no cluster, no DB)

```bash
cd src/modules/KoreNet.GenesisFinalization/KoreNet.GenesisFinalization.Tests
dotnet test
```

Runs the real `GenesisOrchestrator` + all 18 real executors +
`GenesisReportGenerator` against in-memory stores:

- full run with healthy evidence → 18/18 Completed, run + section results +
  audit + report persisted;
- unreachable evidence → S13 fails closed, S14–S18 Skipped, counts kept
  separate (CompletedSections=12, FailedSections=1);
- partial run executes only requested sections;
- second full run is idempotent (STANLIB not duplicated).

## Residual / out of scope for this runbook

- The catalog's second validation — "bypassed phases counted separately from
  completed phases in all 71 orchestrators" — concerns the Python orchestrator
  fleet under `korenet_infrastructure/` (GodMode/sovereign orchestrators), a
  separate, non-uniform codebase. Not mechanically safe to bulk-transform;
  tracked as residual scope of G-P1-008.
- The genesis execute endpoint is served on a publicly ingested host with no
  authn/authz attributes in `GenesisController` — review ingress/authz
  posture before exposing beyond the cluster (flagged to owner; not changed
  here per governance rules on auth surface changes).
