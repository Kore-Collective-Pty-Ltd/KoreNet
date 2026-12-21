# KoreNet config-drift investigation - akskoreneet

Investigation date: 2026-12-02. Cluster context: `akskoreneet`. Requested report: `bc95c662` dated 2026-12-01.

## Executive verdict

The reported posture (**0 healthy / 195 reconcile-stale / 205 unmanaged / 0 drifted**) is real output shape, but it is **not valid evidence of actual source-to-runtime configuration drift** and cannot currently be remediated into `sourceRuntimeDrift == 0` by labelling resources. The measurement pipeline is structurally fail-closed in a way that makes healthy resources impossible:

1. The producer hard-codes `last_reconciled_days_ago: None` and `reconcile_sla_days: None` for every resource, so every resource not classified unmanaged is necessarily `RECONCILE_STALE`.
2. The producer hard-truncates the inventory to 400 deployments. The cluster currently has **2,249 Deployments**, so the report covers only **17.79%** of Deployments and excludes all `korenet`, `korenet-validators`, `korenet-copilot`, `kube-system`, `kip-system`, and most other namespaces.
3. `desired.image` and `actual.image` are the same copied live value. They cannot drift. `desired.replicas` is live `spec.replicas`, while `actual.replicas` is live `status.readyReplicas`; therefore replica drift conflates rollout/availability with source drift.
4. `UNMANAGED` takes precedence over `DRIFTED` in the scoring engine, so even the one replica mismatch observed in the snapshot did not appear in `drifted_count`.
5. The report service is running with `persistence:false`, and the domain snapshot registry stores only the latest snapshot per domain. I could not retrieve historical report `bc95c662` or reconstruct its exact per-resource composition.

A fresh live report captured during this investigation (`49d73b47-1a0c-43d4-b242-f4cb8c04c8ff`, generated `2026-12-02T10:21:55.185894Z`) shows **0 healthy / 196 reconcile-stale / 204 unmanaged / 0 drifted**. The one-count difference from the supplied 2026-12-01 totals cannot be attributed retrospectively because historical reports are not persisted.

## What produces the report

Data path:

1. CronJob `default/intel-metrics-snapshot-producer` runs every 15 minutes (`deploy/k8s/intel-metrics-producer/cronjob.yaml`, CronJob at line 732, schedule at line 790). Live status at investigation time: last schedule `2026-12-02T10:30:00Z`, last success `2026-12-02T10:16:54Z`.
2. The embedded producer script (`Scripts/intel_metrics_producer.py`, same logic in live ConfigMap receipt) lists cluster Deployments, builds `configdrift`, and PUTs it to `/api/v1/configdrift/snapshot` on the FastAPI snapshot registry. Last successful live job log includes `configdrift: PUT attempt 1 -> 200` with correlation `9a66d376-56f7-4acc-a965-287402081591`.
3. `korenet_infrastructure/api/intel_snapshot_router.py` stores payloads verbatim in the `domain_snapshots` table and serves the latest payload. See lines 10-18 (registry contract), 37-45 (`configdrift` domain), 155-204 (PUT persistence), 234-239 (route registration). Schema is `domain_snapshots(domain PRIMARY KEY, captured_at, updated_by, payload)` in `korenet_infrastructure/persistence/sql_database.py:2343-2348`; because `domain` is the key, this is latest-only, not history.
4. `omega20-config-drift-intelligence` GETs that registry path using `cfg/upstream.py` (`SNAPSHOT_PATH` at line 18, fetch at lines 68-109), scores it, and returns `/api/v1/configdrift/report` (`cfg/app.py:154-189`).
5. MCP tool `cfg_getReport` is only a read-only wrapper around that GET (`Tools/mcp-config-drift-intelligence-server/src/index.ts:145-150`).

The optional signed-report SQL sink exists (`services/omega20/config-drift-intelligence/sql/001_report_store.sql`, table `dbo.config_drift_cfg_report`), but the live service readiness response is:

```json
{"status":"ready","service":"omega20-config-drift-intelligence","version":"1.0.0","lick_signing":true,"persistence":false,"event_bus":false,"auth_enforced":false}
```

Therefore signed reports are **not currently persisted**.

## Concrete meaning of the buckets

Scoring is in `services/omega20/config-drift-intelligence/cfg/drift.py`:

- `UNMANAGED`: `managed_by` is one of `manual`, `none`, `unmanaged`, or empty (`drift.py:94`; defaults in `cfg/config.py:152-161`). The producer derives `managed_by` from the Kubernetes label `app.kubernetes.io/managed-by`, falling back to a Helm annotation, otherwise `manual` (`Scripts/intel_metrics_producer.py:557-561`). In the live report, `managed_by` exactly equaled that label for all 400 rows. This is therefore a metadata-label classification, not proof of actual GitOps/IaC ownership.
- `RECONCILE_STALE`: not unmanaged, no field drift, and either no reconcile record or reconcile age/SLA ratio >= 1 (`drift.py:80-92,130-139`). Here every input has `last_reconciled_days_ago=None`, so every managed resource is stale by construction.
- `DRIFTED`: any desired/actual flattened field mismatch (`drift.py:96-126`). The only input fields are `replicas` and `image`; image is copied identically into desired and actual, and replicas compares spec desired to ready replicas actual.
- State precedence is `UNMANAGED` first, then `DRIFTED`, then `RECONCILE_STALE` (`drift.py:108-141`). In the raw snapshot, `default/korebank-ledger` had desired/spec replicas `3` and actual/ready replicas `2` at capture time, but because it was `managed_by: manual`, it remained in the unmanaged bucket and did not increment `drifted_count`.

## Exact live bucket composition

Fresh live report `49d73b47-1a0c-43d4-b242-f4cb8c04c8ff`:

| Bucket | Count | Kinds | Namespaces | managed_by values |
|---|---:|---|---|---|
| healthy | 0 | - | - | - |
| reconcile-stale | 196 | 196 DEPLOYMENT | default 190; cert-manager 3; app-routing-system 1; arc-systems 1; benjii-prime-staging 1 | Helm 194; aks-app-routing-operator 1; master-quantum-sovereign 1 |
| unmanaged | 204 | 204 DEPLOYMENT | default 189; argocd 6; bitcoin-core 5; bitcoin-supersonic 4 | manual 204 |
| drifted | 0 | - | - | - |

Full resource names are in Appendix A/B below and in machine-readable receipts:

- `C:/tmp/drift-receipts/live-bucket-breakdown.csv`
- `C:/tmp/drift-receipts/bucket-unmanaged.txt`
- `C:/tmp/drift-receipts/bucket-reconcile-stale.txt`
- `C:/tmp/drift-receipts/bucket-summary.json`

## Cluster coverage defect

The producer emits `resources[:400]` (`Scripts/intel_metrics_producer.py:578-581`). Current cluster-wide Deployment count is 2,249. Coverage by namespace:

| namespace | cluster Deployments | in report | excluded |
|---|---:|---:|---:|
| `app-routing-system` | 1 | 1 | 0 |
| `arc-systems` | 1 | 1 | 0 |
| `argocd` | 6 | 6 | 0 |
| `benjii-prime-staging` | 1 | 1 | 0 |
| `bitcoin-core` | 5 | 5 | 0 |
| `bitcoin-supersonic` | 4 | 4 | 0 |
| `cert-manager` | 3 | 3 | 0 |
| `default` | 706 | 379 | 327 |
| `dragon-crown` | 2 | 0 | 2 |
| `ethereum-core` | 4 | 0 | 4 |
| `ingress-nginx` | 1 | 0 | 1 |
| `kip-monitoring` | 2 | 0 | 2 |
| `kip-sentinel` | 1 | 0 | 1 |
| `kip-system` | 3 | 0 | 3 |
| `kore-continuity` | 1 | 0 | 1 |
| `kore-gateway` | 1 | 0 | 1 |
| `kore-settlement` | 1 | 0 | 1 |
| `kore-system` | 3 | 0 | 3 |
| `korebtc` | 1 | 0 | 1 |
| `koreid-deals` | 1 | 0 | 1 |
| `korenet` | 681 | 0 | 681 |
| `korenet-autoheal` | 1 | 0 | 1 |
| `korenet-bridges` | 18 | 0 | 18 |
| `korenet-copilot` | 89 | 0 | 89 |
| `korenet-life` | 12 | 0 | 12 |
| `korenet-public` | 1 | 0 | 1 |
| `korenet-umbrella` | 3 | 0 | 3 |
| `korenet-validators` | 661 | 0 | 661 |
| `korenow` | 1 | 0 | 1 |
| `koresafe-wallets` | 12 | 0 | 12 |
| `kube-system` | 13 | 0 | 13 |
| `kubernetes-dashboard` | 5 | 0 | 5 |
| `satellite-network` | 1 | 0 | 1 |
| `sentinel` | 2 | 0 | 2 |
| `universal-core` | 1 | 0 | 1 |

The report's first row is `app-routing-system/nginx` and last row is `default/korepipeline`; rows are alphabetically ordered and stop inside `default`. This means the report is not a complete production drift inventory.

## GitOps/controller findings

There is real ArgoCD machinery present, but the report does not measure it correctly:

- 7 ArgoCD Applications exist. At capture: 5 `Synced`, 1 `OutOfSync` (`kip-platform`), 1 `Unknown` (`korenet-akskoreneet`); 6 `Healthy`, 1 `Degraded` (`kip-lick`).
- `korenet-akskoreneet` is the main umbrella app. It has `reconciledAt=2026-12-02T10:20:37Z`, automated self-heal enabled, and 1,424 resources in status, including 342 Deployments (340 in namespace `korenet`). None of those `korenet` resources appear in the config-drift report because of the 400-row truncation.
- Its sync status is `Unknown` because ArgoCD cannot calculate the desired-vs-live diff. The comparison error is duplicate env keys in the rendered `universal-settlement` container. Receipt: `C:/tmp/drift-receipts/argocd-comparison-error.txt`.

## Remediation performed

### Source remediation completed (not deployed)

I edited the git worktree only; **no production Kubernetes object was mutated**.

- File edited: `C:/Users/BryanMaiden/korenet-777-release/Infrastructure/helm/korenet-umbrella/values-appset.yaml`
- Change: removed the second identical duplicate block of 16 `universal-settlement` env entries. The first copy remains. This was 37 deleted lines; diff receipt is `C:/tmp/drift-receipts/values-appset-duplicate-env-fix.diff`.
- Validation:
  - `yaml.safe_load` succeeded; `universal-settlement` values env now has 143 entries and 0 duplicate keys.
  - `helm template` with the same value files/parameters as the ArgoCD app exited 0; output receipt `C:/tmp/drift-receipts/helm-template-after-fix.yaml` (149,430 lines).
  - Rendered `universal-settlement` container has 164 env entries and 0 duplicate keys.
  - `git diff --check` passed.

Remediation count: **1 source defect fixed in the worktree; 0 production resources mutated; 0 production resources deleted; 0 money-moving operations performed.**

This fix must still be committed/reviewed and allowed to flow through the normal GitOps/release gate before ArgoCD can use it. I did not deploy it.

### Why no production labels/annotations were changed

I did not find an obviously safe production metadata-only subset satisfying the constraints:

- The six `argocd` control-plane Deployments are non-financial infrastructure, but no ArgoCD Application or Helm release currently owns them. Adding `app.kubernetes.io/managed-by` would only make the metric look better; it would not register them with a controller.
- Twelve unmanaged report rows had same-named Helm releases, but inspection showed most releases did not actually contain those same-named live Deployments. The one exact rendered match found was `default/dex-dashboard`, which is trading/financial-adjacent and therefore outside the permitted clearly-non-financial subset.
- Adding a label cannot remediate reconcile staleness anyway, because the producer ignores all reconcile metadata and hard-codes null.

## What remains - concrete remediation plan

### Phase 1 - make measurement truthful (prerequisite to any go-live evidence)

1. Commit/review/deploy the `values-appset.yaml` duplicate-env fix through the normal gated path, then verify `korenet-akskoreneet` leaves `ComparisonError`/`Unknown` and reaches a computable sync state.
2. Rework `Scripts/intel_metrics_producer.py` and the embedded live ConfigMap generation path:
   - remove or shard the `resources[:400]` cap so every Deployment is represented;
   - derive `managed_by` from authoritative controller evidence (`argocd.argoproj.io/tracking-id`, Application resource ownership, Helm release membership), not merely the standard label;
   - derive `last_reconciled_days_ago` from ArgoCD `reconciledAt`/per-resource sync state for GitOps resources and Helm release timestamps where Helm is authoritative; leave null for genuinely manual resources;
   - stop treating `status.readyReplicas` as config actual. Compare independent desired source state (ArgoCD rendered desired / Helm manifest / IaC artifact) with live `spec` state. Keep availability/ready replicas in health reporting, not config drift;
   - stop copying live container images into both desired and actual;
   - either cover all supported kinds or explicitly scope/report the inventory as Deployments-only.
3. Enable signed report persistence (`KORENET_SQL_CONNECTION_STRING` and schema deployment for `dbo.config_drift_cfg_report`) and turn auth enforcement back on. Preserve report IDs so future report composition is auditable.
4. Decide whether `sourceRuntimeDrift` means drifted-resource count or a hash comparison. The 7.7.7 receipt contract requires integer `sourceRuntimeDrift: 0` plus `runtimeDigest` (`release/korenet-777/README.md:37-45,57-63`). That evidence must be generated from complete desired-vs-runtime comparison, not the current bucket counts.

### Phase 2 - restore GitOps control

1. Fix `korenet-akskoreneet` first. After the duplicate-env source fix lands, inspect the next operation state; then address any real diff surfaced.
2. Triage `kip-platform` (`OutOfSync`) and `kip-lick` (`Degraded`) read-only, then sync through normal ArgoCD governance.
3. Import genuinely orphaned infrastructure into declarative source rather than labelling it:
   - first wave: `argocd/*`, `cert-manager/*`, `app-routing-system/nginx`, `arc-systems/arc-controller-gha-rs-controller`, `kube-system` once included in inventory;
   - second wave: non-financial platform/observability deployments in `default`;
   - final wave: payment/ledger/vault/bank/crypto/card workloads, each with PNR and owner-approved change windows.
4. Implement/register the three proposed config-drift runbooks in the runbook executor. The IDs currently appear only in the intelligence service/tests, not in `Tools/runbook-executor`, so the generated proposals are not executable.

### Phase 3 - evidence for go-live

Only after phases 1-2:

1. Generate a complete inventory report with all 2,249+ resources or an explicitly scoped go-live subset matching the 7.7.7 manifest.
2. Require zero desired-vs-live field differences (not merely zero `DRIFTED` after unmanaged masking).
3. Require controller ownership evidence for every in-scope resource and a reconcile timestamp within SLA.
4. Store the signed report in SQL and reference its immutable `report_id` plus `runtimeDigest` in the 7.7.7 receipt.

## Receipts produced

- `C:/tmp/drift-receipts/live-report.json` - complete fresh scored report, SHA256 `a693991fef6a2278ab170b69f310f34f6d3c6a363ebbc1cb931fe3f9dde60837`
- `C:/tmp/drift-receipts/upstream-snapshot-raw.json` - raw registry snapshot, SHA256 `07c5194978badf1374488909d96ab2b79a22a9c117b5bbcd4e904f4573a46536`
- `C:/tmp/drift-receipts/intel_metrics_producer.live.py` - exact live producer script extracted from ConfigMap, SHA256 `8276011d59f354d559acc3b3599f150a96298f725ab0e9d884de2b72ead164fc`
- `C:/tmp/drift-receipts/all-deployments.json` - cluster-wide Deployment inventory used for coverage analysis
- `C:/tmp/drift-receipts/argocd-applications.json` - ArgoCD Applications readout
- `C:/tmp/drift-receipts/argocd-korenet-akskoreneet-resources.json` - main app resource inventory
- `C:/tmp/drift-receipts/argocd-comparison-error.txt` - duplicate-env comparison error
- `C:/tmp/drift-receipts/intel-producer-cronjob.json`, `intel-producer-last-log.txt` - producer schedule/status/log evidence
- `C:/tmp/drift-receipts/cfg-readyz.json`, `cfg-cm.yaml`, `cfg-deploy.json` - config-drift service posture
- `C:/tmp/drift-receipts/coverage-summary.json` - namespace coverage table
- `C:/tmp/drift-receipts/values-appset-duplicate-env-fix.diff` - source remediation diff
- `C:/tmp/drift-receipts/helm-template-after-fix.yaml` and `.err` - post-fix render evidence

## Appendix A - UNMANAGED bucket, exact rows (204)

| namespace | kind | name | managed_by | reason |
|---|---|---|---|---|
| `argocd` | `DEPLOYMENT` | `argocd-applicationset-controller` | `manual` | not under IaC control (managed_by='manual') |
| `argocd` | `DEPLOYMENT` | `argocd-dex-server` | `manual` | not under IaC control (managed_by='manual') |
| `argocd` | `DEPLOYMENT` | `argocd-notifications-controller` | `manual` | not under IaC control (managed_by='manual') |
| `argocd` | `DEPLOYMENT` | `argocd-redis` | `manual` | not under IaC control (managed_by='manual') |
| `argocd` | `DEPLOYMENT` | `argocd-repo-server` | `manual` | not under IaC control (managed_by='manual') |
| `argocd` | `DEPLOYMENT` | `argocd-server` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-core` | `DEPLOYMENT` | `korechain-validator` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-core` | `DEPLOYMENT` | `koreid` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-core` | `DEPLOYMENT` | `korepulse` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-core` | `DEPLOYMENT` | `korevalues` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-core` | `DEPLOYMENT` | `stripehook` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-supersonic` | `DEPLOYMENT` | `korechain-validator` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-supersonic` | `DEPLOYMENT` | `korepulse` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-supersonic` | `DEPLOYMENT` | `korevalues` | `manual` | not under IaC control (managed_by='manual') |
| `bitcoin-supersonic` | `DEPLOYMENT` | `stripehook` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `adcb-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `adcb-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `admin-backend` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `admin-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `african-ai-engine` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `aile-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `alchemy-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `apex-elite-console` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `apikoremesh` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `arena` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `arming-control-plane` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `atomicswap` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `auth-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `azure-eventgrid-integration` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bangladesh-bank-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bangladesh-bank-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bank-acceptance-fabric` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bank-acceptance-factory` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bank-core-gateway` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bank-of-ceylon-london-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bank-of-ceylon-london-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `banking-module` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `banking-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `benjii-controlplane` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `benjii-install` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bitcoin-service` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `blockchain-monitor-grpc` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bni-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bni-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bochk-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `bochk-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `boj-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `boj-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `btc` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `btc-rpc` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `business-suite-api` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `business-suite-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `capital-one-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `capital-one-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `card-processor` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `card-token-vault` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `cardcorrespondence` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `cardorchestrator` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-eswatini-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-eswatini-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-oman-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-oman-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-uae-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `central-bank-uae-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `charles-schwab-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `charles-schwab-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `citibank-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `citibank-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `clearbank-europe-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `clearbank-europe-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `common-fabric` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `compliance` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `continental-bridge` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `corridor` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `credential-lifecycle` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `crm-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `customer-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `de-nederlandse-bank-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `de-nederlandse-bank-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `deutsche-bank-deutdeff-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `deutsche-bank-deutdeff-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `deutsche-bundesbank-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `deutsche-bundesbank-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `dev-bank-maldives-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `dev-bank-maldives-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `dex-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `ecb-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `ecb-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `ecostress-lab` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `elite-bank` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `email-service` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `emperor-satoshi` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `escrow-webhook` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `eternal-dragon` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `ethereum-beacon` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `etherscan` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `event-compliance-monitor` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `exchangeliquidity` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `explorer` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `external-integrations` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `external-integrations-diagnostics` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `fabric-data` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `fastapi` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `federal-reserve-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `federal-reserve-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `finalisation-orchestrator` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `financialdataproviders` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `first-abu-dhabi-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `first-abu-dhabi-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `flashloan` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `frontend` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `gadget` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `gadget-portal` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `gbcc-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `gbcc-transaction-flow` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `genesisblock07` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `global-bank-commerce-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `global-bank-commerce-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `globalmesh` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `golden-age-system` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `goldman-sachs-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `goldman-sachs-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `governance-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `hamilton-reserve-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `hamilton-reserve-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `hsbc-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `hsbc-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `http-stub` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `hummingbird` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `idbi-agent-node` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `idbi-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `ifich` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `inspectorgadget-web` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `investec-pb` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `inward-collector` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `inward-confirmation-ingestor` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `irr-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `isdo` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `jaeger` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `jpmorgan-ledger-sync-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kalef` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kalef-worker` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kcm1-frontend` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kcm1-trading-frontend` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kesf` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `keymanager` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kip-dashboard` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kore-aegis` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kore-diplomat` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kore-orch` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kore-praetor` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `kore-veritas` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreacademy` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreaudit` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korebank-ledger` | `manual` | not under IaC control (managed_by='manual'); 1 field(s) differ from any provided baseline |
| `default` | `DEPLOYMENT` | `korebilling` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korebridge` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecard-issuing` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecardgateway` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecert` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korechain-rpc` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korechain-rpc-kore` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korechain-settlement` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korechain-validator` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecollateral` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecollect` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korecustody` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korefees` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korefx-treasury` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koregl` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korehq` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korehq-backend` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreid` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreid-bank-settlement-control` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreid-platform` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreinside` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreinsure` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreiso` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korekyc` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korekyc-register-sync` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korelend-platform` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korelimit` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreliquidity-intel` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenation` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-activation` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-api` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-approvals` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-azuresql-host` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-blockchain-server` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-fastapi` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-infrastructure-fastapi` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-ledgertruth` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-ops` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-posting` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-prime` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenet-superadmin-http` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenext` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korenow` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreone-chip` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `koreorch` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korepassport` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korepay-orchestrator` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korepaymentmirror` | `manual` | not under IaC control (managed_by='manual') |
| `default` | `DEPLOYMENT` | `korepipeline` | `manual` | not under IaC control (managed_by='manual') |

## Appendix B - RECONCILE_STALE bucket, exact rows (196)

| namespace | kind | name | managed_by | reason |
|---|---|---|---|---|
| `app-routing-system` | `DEPLOYMENT` | `nginx` | `aks-app-routing-operator` | no reconcile on record |
| `arc-systems` | `DEPLOYMENT` | `arc-controller-gha-rs-controller` | `Helm` | no reconcile on record |
| `benjii-prime-staging` | `DEPLOYMENT` | `benjii-prime` | `Helm` | no reconcile on record |
| `cert-manager` | `DEPLOYMENT` | `cert-manager` | `Helm` | no reconcile on record |
| `cert-manager` | `DEPLOYMENT` | `cert-manager-cainjector` | `Helm` | no reconcile on record |
| `cert-manager` | `DEPLOYMENT` | `cert-manager-webhook` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `acquisition-bond` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `admin` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `afri-commodity-nexus` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `afri-token` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `africa-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `alie` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `approved-payments` | `master-quantum-sovereign` | no reconcile on record |
| `default` | `DEPLOYMENT` | `artifact-writer` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `atomic-settlement` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `auth` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `autoheal-monitoring` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `azureaifoundry` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `azureeventgrid-integration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `balkc-ledger` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bank-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bank-onboarding` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bank-onboarding-enhanced` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `banking` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `benjii` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `benjii-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `benjii-prime` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bitcoin-node` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bitcoinservice` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `blockchainmonitor` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `blockchainswiftbridge` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bonds` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bridge-bsc-polygon` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bridge-eth-btc` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bridge-tron-eth` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `bullion-backed-carbon` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `carbon-credits` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `cardportal` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `cardprocessor` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `cardtokenvault` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `certifications` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `command-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `community-projects-tax` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `compliance-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `configmap-governance` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `controlcenter` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `controlcenter-frontend` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `crypto` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `cryptohost-cryptohost-service` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `cryptohostservice` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `deploy-job` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `devinai-integration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `diamond-certification` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `digitalbridge` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `emirates-islamic-bank-module` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `energy-credits` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `enterprise-orchestration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `escrow` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `ethereum-node` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `exchange-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `extensions` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `fiatbridge` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `flashmint` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `form-43-101` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `frontend-server` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `frontliners` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `fux-token` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `fx` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `gbcc` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `genesis-reconcile` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `gfv-tokens` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `globalmesh-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `globalpassport` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `gold-tourism` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `governance` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `grafana-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `grandmaster` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `green-bonds` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `gssc` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `help-token` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `inspectorgadget` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `integrations` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `international-receptors` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `iot-rfid-tracking` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `itt` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `itt-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `jpm` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `jpm-primeval-source` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `jurist` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kcsa` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `keymanagement` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kip` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kma` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-callback-unifier` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-gateway-v2` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-ledger-oracle` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-liquidity-turbine` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-regulator-hologram` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `kore-jpm-visibility-godmode` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreai-integration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korecard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korecardorchestrator` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korechain-api` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korechain-broadcaster` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korechain-listener` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korechain-validators` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koredex` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreexchange` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korefleet` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreglobal` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreguard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreiso20022` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreledger` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koremesh` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-accounts-orchestrator` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-admin-portal` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-akskoreneet-koredoctor` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-api-client` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-atomic-settlement-service` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-azureaifoundry` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-banks` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-benjii-allocation` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-benjii-commandcenter` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-binance` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-bitcoinservice` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-bridge-deployment` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-cardprocessor` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-cardtokenvault` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-chain-deployment` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-controlcenter-frontend` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-corridor-management` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-cryptohost` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-data` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-enterprise-orchestration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-escrow` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-extensions` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-fabric-data` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-fx` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-globalmesh` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-gssc` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-integrations` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-jpm-genesis` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-kcsa` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-kore-reconcile` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korechain-listener` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korechain-orchestration` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koredoctor` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koreid` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koremesh` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korenet-api` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korenet-api-client` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korenet-msteams` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koreorchestrator` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korepulse` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koretradex` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-koretunnel` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korevalues` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-korevaultdao` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-ledger-core` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-lick` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-liquiditycard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-monitoring` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-onofframp` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-paymentreconciliation` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-payments-sa` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-quantumhandshake` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-qv13-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-qv13-mcp-quantum-v13` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-qv13-quantum-v13-router` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-razorpay` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-rrr` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-sa-payment-visibility` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-sentinel` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-sentinel-enforce` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-sentinel-persona` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-settlement-authority` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-settlement-clearing` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-smartcontract` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-sovereign-core` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-spot-commodity-exchange` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-stablecoin` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-superadmin-dashboard` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-togglemanagement` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-tokenization` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-topology` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-transaction-gate` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-treasury-assert` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-ucc` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-ull` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-v13-api` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-validation` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-vip-portal` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korenet-workflow-job` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `koreorchestrator` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korepay` | `Helm` | no reconcile on record |
| `default` | `DEPLOYMENT` | `korepayx` | `Helm` | no reconcile on record |
