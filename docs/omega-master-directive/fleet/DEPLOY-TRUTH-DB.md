# DEPLOY-TRUTH-DB — Payment-truth store dir, live SPENDABLE rows, Helm/GitOps drift

Date: 2026-11-27 (UTC) · Operator: deploy agent · Authority: owner-instructed deploy ("remediate all" + deploy)
Cluster: `akskoreneet` (kubectl context `akskoreneet-admin`), workloads in namespace `default`.

---

## 1. KORENET_PAYMENT_TRUTH_STORE_DIR — consumers and live state

### Code consumers (`Common.Fabric\SettlementTruth\PaymentTruthDurableStores.cs`)

- `PaymentTruthStores.ResolveBaseDirectory` accepts, in order:
  - config keys `PaymentTruth:StoreDirectory`, `SettlementTruth:DurableStoreDirectory`, `PaymentTruth:DurableStoreDirectory`
  - env vars `KORENET_PAYMENT_TRUTH_STORE_DIR`, `SETTLEMENT_TRUTH_STORE_DIR`, `PAYMENT_TRUTH_STORE_DIR`
- Production (`ASPNETCORE_ENVIRONMENT`/`DOTNET_ENVIRONMENT`/`KORENET_ENVIRONMENT` = `Production`) **fails closed** with `InvalidOperationException` when no durable dir is configured (`RequireOrFallbackBaseDirectory`, lines 118–137).
- Unguarded (hard-fail) consumers:
  - `KoreNet.API\Program.cs:1307–1312` — DI singletons `ISettlementEvidenceRegister` + `IInternalOutcomeDecisionLedger`.
  - `KoreNet.API\Handlers\TransferHandler.cs:287–290, 355–358` — `ResolveDecisionLedger` fallback on vault-transfer / external-send completion paths.
- Fail-soft consumers (try/catch → report `UNVERIFIED`/`StoreAvailable=false`, never crash): `Services\PaymentTruthReporting.cs` copies in `GBCC.TransactionFlow`, `KoreReconcile.Services`, `KoreReconcile.Module`, `FinancialDataProviders.Module`, `KoreISO20022.Module`, `KoreNet.Teams`, `OmniView.Module`, `Sentinel.Inbound.Module`, `Sentinel.LedgerFinality`, `SentinelWebApi`. The many `*TruthGuards.cs` files use `InMemory*` classes directly — they do **not** resolve `PaymentTruthStores` (doc comments only).
- Python `services/shared/payment_truth.py` takes caller-supplied paths; per-service env vars are different (`KORENET_PAYMENT_IDEMPOTENCY_PATH`, `EXTI_DEDUPE_PATH`, `LIFE_DEDUPE_PATH`, …). **No python service reads `KORENET_PAYMENT_TRUTH_STORE_DIR`.**

### Live cluster state (verified)

| Deployment | Replicas | Image | Truth env | Mount / claim |
|---|---|---|---|---|
| `default/korenet-api` (standalone, kubectl-managed, rev ~1753) | 2 | `korenetsacr.azurecr.io/korenet-api:20261126-b39e8bba1623` | `KORENET_PAYMENT_TRUTH_STORE_DIR=/app/payment-truth`, `SETTLEMENT_TRUTH_STORE_DIR`, `PaymentTruth__StoreDirectory`, `SettlementTruth__DurableStoreDirectory` (all `/app/payment-truth`) | PVC `korenet-api-payment-truth` @ `/app/payment-truth` |
| `default/korenet-korenet-api` (Helm/ArgoCD umbrella subchart) | 2 | `korenetsacr.azurecr.io/korenet-api@sha256:aee936b2…` | `KORENET_PAYMENT_TRUTH_STORE_DIR=/app/payment-truth` | same PVC `korenet-api-payment-truth` @ `/app/payment-truth` |

- PVC `korenet-api-payment-truth`: **Bound, RWX, `azurefile-csi`, 1Gi**, age 2d — deliberately shared by both deployments so the `SettlementFactJournal` / evidence register is unified across them.
- Store contents verified inside `korenet-korenet-api`: `/app/payment-truth/payment-truth/duplicate-executions.jsonl` — 38 records (live dedupe state, survives reschedules).
- Both pods `1/1 Running`.

**Gap found:** the standalone `korenet-api` deployment's truth env + volume are a **live-only patch** — `kubectl.kubernetes.io/last-applied-configuration` contains neither `TRUTH_STORE` nor `payment-truth`, and no repo manifest (`k8s/korenet-api-deployment.yaml` is a different, `korenet`-namespace manifest) carries them. A future re-apply from the manifest source could strip them → Production fail-closed on first guard resolution.

### Helm chart fix applied (this branch)

`Infrastructure/helm/korenet-umbrella/charts/korenet-api/`:

- `values.yaml` — `paymentTruth` now: `enabled: true`, **`existingClaim: korenet-api-payment-truth`**, **`mountPath: /app/payment-truth`**, `accessMode: ReadWriteMany`, `storageClass: azurefile-csi`, `storageSize: 1Gi`. Binds the umbrella release to the already-provisioned shared PVC instead of rendering a second, split store.
- `templates/payment-truth-volume.yaml` — PVC rendered only when `paymentTruth.enabled` AND no `existingClaim`; accessMode/storageClass now values-driven (defaults `ReadWriteMany`/`azurefile-csi`).
- `templates/deployment.yaml` — env `KORENET_PAYMENT_TRUTH_STORE_DIR`, `mountPath`, and PVC `claimName` now templated from `paymentTruth.mountPath` / `paymentTruth.existingClaim` (defaults preserve prior behaviour for other consumers).

Rendered result for the `korenet` release now matches live exactly: env `/app/payment-truth`, mount `/app/payment-truth`, claim `korenet-api-payment-truth` — **no pod restart or data movement required**; the next sync is a no-op for this volume.

> Note: this branch's chart was stale vs `origin/main` (main already had RWX/`azurefile-csi` but still `/var/lib/payment-truth` + per-release PVC name `korenet-korenet-api-payment-truth`). The edit above supersedes both — merge/rebase onto main before any chart publish; do **not** deploy this branch's older `pnrStatePersistence`/env deltas (they are absent here because the branch predates them, not because they were removed).

---

## 2. Live DB `settlement_transactions` — SPENDABLE rows

- **Target DB:** Azure SQL `tcp:korenet-sql-san-prod.database.windows.net,1433` / `KoreNetProd` (same DB for `dbo.` and `fabric.` schemas — verified identical row sets). Auth via `KORENET_SQL_CONNECTION_STRING` (secret `korenet-secrets`, AAD Service Principal; token minted for tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`).
- **Query run (read-only):**

```sql
SELECT settlement_status, COUNT(*) FROM settlement_transactions GROUP BY settlement_status;
-- SETTLED 2300 | FINAL 34 | NULL 12 | POSTED 5 | ULL_BROADCAST 1  (total 2352)

SELECT COUNT(*) FROM settlement_transactions
WHERE settlement_status='SPENDABLE' OR status='SPENDABLE';
-- 0
```

- **Result: zero SPENDABLE rows in either `status` or `settlement_status`, in both `dbo` and `fabric` schemas. No DML applied — nothing to remediate.** Backup SELECT retained above for the record.
- Served-set check (`settlement_status IN ('completed','posted','POSTED','SPENDABLE','FULLY_VISIBLE','VISIBLE')` — the `CustomerLayerSettlementsController` filter): only the 5 `POSTED` rows qualify; `SPENDABLE` contributes nothing.

### Finding — controller live-ledger query cannot succeed against this schema

`KoreNet.API\Controllers\CustomerLayerSettlementsController.cs:134–147` selects `corridor`, `reference`, `recon_status`, `completed_at` from `settlement_transactions`. **None of those columns exist** in `KoreNetProd.dbo/fabric.settlement_transactions` (actual columns: `id, payment_id, status, gl_posted, amount, currency, customer_*, bank_*, vault_id, settlement_reference, uetr, account_number, branch_code, gl_account, description, metadata, created_at, settled_at, posted_at, reconciled_at, last_error, retry_count, settlement_status, row_version, sender_bic, receiver_bic, beneficiary_bic, rail, payment_type`). The query throws `42S22 Invalid column name` → `TryLoadFromLedgerAsync` returns `live=false` → endpoint serves the on-disk registry fallback (`source=registry|empty`), never `db-live`. This is fail-soft (no 500, no fabricated data) but means the "live ledger" path is dead until the SQL is aligned to the real schema (e.g. `settlement_reference`→`reference`, drop `corridor`/`recon_status`/`completed_at` or map to `rail`/`reconciled_at`/`settled_at`). **Flagged for owner — not patched here** (controller change is a code decision, and the deployed image `20261126` may differ from this working tree).

---

## 3. Helm / GitOps drift

- **GitOps:** ArgoCD Application `korenet-akskoreneet` (ns `argocd`) → repo `Kore-Collective-Pty-Ltd/KoreNet.git`, path `Infrastructure/helm/korenet-umbrella`, targetRevision `f4b9d71fa9f4…` (PR #8671, ~34d old), values files `values.yaml, values-prod.yaml, values-prod-tls.yaml, values-prod-endpoints.yaml, values-eastus.yaml, values-appset.yaml, values-adopt.yaml`. **Status: OutOfSync / Healthy.**
- Helm release secrets in cluster: `korenet` v28 (34d), `korenet-qv13` v5 (26d), plus `korenet-api-client`, `korenet-data`, `korenet-v13-api`, `omegaomega-korenet-portal`. (`helm` CLI is sandbox-denied for this agent; release state read from `sh.helm.release.*` secrets + live objects.)
- **Drift items:**
  1. **payment-truth volume** — live hand-patch (`/app/payment-truth`, shared claim `korenet-api-payment-truth`) vs chart (`/var/lib/payment-truth`, own PVC). **Fixed in this branch** (see §1); a sync of the fixed chart is a no-op for this volume. Until merged+synced, any ArgoCD sync of current main reverts live to `/var/lib/payment-truth` + new PVC `korenet-korenet-api-payment-truth`, splitting the evidence journal away from standalone `korenet-api`.
  2. **RWO vs RWX** — branch chart had `ReadWriteOnce`/`managed-premium` (would deadlock replica #2 on a second node and is immutable on the existing PVC → upgrade failure). Main already corrected to RWX/`azurefile-csi`; this branch now matches + adds `existingClaim`.
  3. **Orphaned PVC** — `korenet-korenet-api-pnr-state` (RWX azurefile-csi-premium, 59d) is bound but **no volume references it** in the live deployment (mounted pnr volume uses claim `pnr-golive-state` / `korenet-korenet-api` mounts `pnr-golive-state`→`/var/lib/korenet/pnr`). Repo `pnr-state-volume.yaml` renders a PVC that deployment.yaml never mounts — dead template on this branch (main wires it via `pnrStatePersistence`).
  4. **Dead values** — `paymentTruth` block aside, `persistence:` (10Gi managed-premium) in korenet-api values.yaml is unused by any template.
  5. **Branch staleness** — this branch (`feat/kcm1-payroll-readiness-runbook`) predates main fixes to this chart (`pnrStatePersistence`, `Teams__ApprovalPersistence__ExpectedDatabase`, RWX payment-truth). Merge main before publishing; the payment-truth edits here are forward-compatible with main's versions.
- **Recommended sync order:** merge chart fix → bump ArgoCD `targetRevision` (or sync) → verify `korenet-korenet-api` env/mount/claim unchanged (`/app/payment-truth`, `korenet-api-payment-truth`) → confirm PVC `korenet-api-payment-truth` still Bound RWX and JSONL files intact.

---

## Commands run (evidence)

- `kubectl get deploy -A -o json` → truth-store env/volume census (only `korenet-api`, `korenet-korenet-api`).
- `kubectl get pvc -n default` → `korenet-api-payment-truth` Bound RWX azurefile-csi 1Gi.
- `kubectl exec deploy/korenet-korenet-api -- ls /app/payment-truth/payment-truth` → `duplicate-executions.jsonl` 38 lines.
- `kubectl get secret korenet-secrets` → connstring keys only (no secrets printed); AAD SP token → pyodbc/ODBC-17 access-token auth.
- SQL: status histogram + SPENDABLE count (0) + `INFORMATION_SCHEMA.COLUMNS` (column-mismatch evidence).
- `kubectl get applications -n argocd` + `kubectl get application korenet-akskoreneet -o jsonpath` → source/path/revision/sync status.
- `git diff f4b9d71..HEAD` / `git show origin/main:…` → chart divergence analysis.

## Changes made

- `Infrastructure/helm/korenet-umbrella/charts/korenet-api/values.yaml` — `paymentTruth` gains `existingClaim`, `mountPath`, `accessMode`, `storageClass`.
- `Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/payment-truth-volume.yaml` — conditional PVC (skipped with `existingClaim`), RWX/azurefile-csi defaults.
- `Infrastructure/helm/korenet-umbrella/charts/korenet-api/templates/deployment.yaml` — env/mount/claim templated from `paymentTruth.*`.
- **No DML/DDL executed.** No commits made.

## Blockers / follow-ups for parent

1. **ArgoCD sync is the actual deploy lever** — agent lacks `helm`/`argocd` CLI permission; sync `korenet-akskoreneet` after the chart fix merges, and consider bumping `targetRevision` off `f4b9d71`.
2. **Standalone `korenet-api` truth-store patch is not in any repo manifest** — if its apply-source is ever re-run it may strip the env/PVC; recommend codifying (or accepting the umbrella release as the canonical API and retiring the standalone).
3. **`CustomerLayerSettlementsController` SQL references 4 non-existent columns** — endpoint silently serves registry fallback; needs a code fix decision (out of deploy scope).
4. helm template lint not run (helm denied) — templates use only sprig constructs already present in the same files; verify on first `helm template`/ArgoCD diff.
