# GitOps / ArgoCD Drift Report — AKS `akskoreneet`

**Date:** 2026-11-26
**Cluster:** AKS `akskoreneet` (kubectl context configured)
**Scope:** READ-ONLY investigation of live kubectl emergency patches applied Nov 20–26 (~700 deployments across `korenet`, `default`, `korenet-copilot`, `korenet-validators`) vs ArgoCD GitOps sources.
**Repo reference:** `C:\Users\BryanMaiden\KoreNet-main`, pinned app revision `e2a979ab0b5c12a72c78968b2fd043b21e4e3d27` (note: local checkout is on branch `fix/vault-withdrawal-service-token` @ `b39e8bba`; GitOps comparisons below were made against the **pinned revision**, not the working tree).

---

## 1. ArgoCD Application Inventory

| App | Sync | Health | Source (repo / path @ revision) | Destination |
|---|---|---|---|---|
| `korenet-akskoreneet` | **Synced** | Healthy | `github.com/Kore-Collective-Pty-Ltd/KoreNet.git` → `Infrastructure/helm/korenet-umbrella` (Helm, 7 valueFiles: values.yaml, values-prod.yaml, values-prod-tls.yaml, values-prod-endpoints.yaml, values-eastus.yaml, values-appset.yaml, values-adopt.yaml; 54 helm parameters) @ `e2a979a` | ns `korenet` |
| `kip-korechain` | **OutOfSync** | Healthy | `kip/korechain` @ `main` (`e347681`) | ns `kip-system` |
| `kip-lick` | Synced | Healthy | `kip/lick` @ `main` | ns `kip-system` |
| `kip-platform` | Synced | Healthy | `kip/manifests` (jsonnet, recursive) @ `main` | ns `kip-system` |
| `kip-sentinel` | Synced | Healthy | `kip/sentinel/manifests` @ `main` | ns `kip-system` |
| `kip-ull` | Synced | Healthy | `kip/ull` @ `main` | ns `kip-system` |
| `kip-vaults` | Synced | Healthy | `kip/vaults` @ `main` | ns `kip-system` |

**Critical structural fact:** the only app touching the patched namespaces is `korenet-akskoreneet`, and its destination is **only `korenet`**. `default`, `korenet-copilot`, and `korenet-validators` have **no ArgoCD application at all** — every patch there is unmanaged and cannot be reverted by any sync.

### `korenet-akskoreneet` ignoreDifferences (why it shows Synced despite drift)

```yaml
ignoreDifferences:
- kind: Secret            jsonPointers: [/data]                       # secret key drift IGNORED
- kind: Deployment        jqPathExpressions: [
    .spec.template.spec.containers[].env,
    .spec.template.spec.containers[].envFrom,
    .spec.template.spec.containers[].livenessProbe,
    .spec.template.spec.containers[].readinessProbe,
    .spec.template.spec.nodeSelector]
- kind: Deployment        jqPathExpressions: [containers[].image, initContainers[].image]
- kind: StatefulSet       jqPathExpressions: [env, envFrom, nodeSelector]
- kind: StatefulSet       jsonPointers: [/spec/volumeClaimTemplates, /spec/podManagementPolicy, /spec/updateStrategy]
- kind: Certificate       jsonPointers: [/spec/duration, /spec/renewBefore]
- kind: CronJob           jqPathExpressions: [.spec.jobTemplate.spec.template.spec.nodeSelector]
```

→ **All container env/envFrom drift on Deployments/StatefulSets and all Secret `/data` drift are invisible to ArgoCD.** Volumes, ConfigMap data, Ingress, and CronJob spec (beyond nodeSelector) are **NOT** ignored.

### `kip-korechain` OutOfSync root cause

Live `Deployment/kip-system/korechain-api` carries **21 env vars not present in `kip/korechain/korechain-deployment.yaml`** (live-only mode flags):

```
ALPHAOMEGA_ENABLED, APEX_SOVEREIGN_MODE, ENHANCED_INTEGRATION, ENTERPRISE_MODE,
EXPERT_MODE, GRANDMASTER_MODE, LICK_VARIANT_OMEGA_ULTRA_PRIME_INFINITY_ENABLED,
MILITARY_MODE, MILITARY_SOVEREIGN_MODE, OMEGA777_ENABLED,
OMEGA_ULTRA_PRIME_INFINITY_ENABLED, OMNIVERSAL_WORKLOAD_EXPERT, ORCHESTRATED_MODE,
ORCHESTRATION_LEVEL=Military, PRIMEVAL_MODE, PRIMEVAL_SOVEREIGN_MODE,
QUANTUM_GLOBAL_AUDIT, QUANTUM_GLOBAL_AUDIT_ENABLED, QUANTUM_MODE,
SOVEREIGN_APEX_MODE, WORLD_MODE
```

This app has **no ignoreDifferences** → `argocd app sync kip-korechain` **will remove these env vars** and restart the pod. Other 8 resources in the app are Synced.

---

## 2. Managed vs Unmanaged Patched Resources

Workloads (Deployments + StatefulSets) in the 4 patched namespaces: **2,102 total**.

| Category | Count |
|---|---|
| ArgoCD-tracked (all in `korenet` ns, app `korenet-akskoreneet`) | **340** |
| Untracked (no `argocd.argoproj.io/tracking-id`) | **1,762** |
| Tracked AND carrying live patch env markers | **325** |
| Untracked AND carrying patch env markers | **883** |

By namespace: `korenet` = 340 tracked / 387 untracked; `default` = 0 tracked / 626; `korenet-copilot` = 0 / 88; `korenet-validators` = 0 / 661.

Distinctive live-only patch markers found:

| Marker | Live count | ArgoCD-managed? | In GitOps source @ e2a979a? |
|---|---|---|---|
| `Teams__ApprovalPersistence__ExpectedDatabase=KoreNetProd` | **301** workloads | 163 tracked (env-ignored), 138 untracked | **NO** — only in stale `rendered.yaml` artifact and `deploy/modular-api/korenet-workers-deploy.yaml` (not an ArgoCD source path) |
| `PNR_GOLIVE_STATE_PATH` + `pnr-golive-state` volume | 10 workloads | 2 tracked (`korenet/universal-settlement` — **codified** via `values-appset.yaml` `pnrStatePersistence.enabled=true`; `korenet-akskoreneet-korenet-api` has env but NO volume), 8 untracked | Partially — only `universal-settlement` |
| `KORENET_MSSQL_SP_CONNECTION_STRING` env | 3 (`kore-aegis`, `kore-praetor`, `kore-veritas` in `default`) | No (default ns unmanaged) | **NO** |
| `ConnectionStrings__*` envs → korenet-postgres-conn / korenet-sql-connection / korenet-secrets | ~1,207 workloads (widespread; mostly baseline chart env) | mixed | Mostly yes via chart `env:` + `secretKeyRef`; spot-checks match |
| `GBCC_ENDPOINT` / `KORECHAIN_ENDPOINT` (:8080 variants) | 315 / 876 workloads | mixed | Chart values exist but use `:80` service ports; live `:8080` overrides are **live-only** on many |
| `CRYPTOWITHDRAWAL_ENDPOINT`, `BITCOIN_SERVICE_URL` (credit-settlement) | 1 / 3 | credit-settlement tracked (env-ignored) | **NO** (not in `charts/credit-settlement/values.yaml`) |
| `BITCOIN_SERVICE_URL` (fabric-data, `default`) | 1 (+ `korenet-fabric-data` dup) | No | **NO** — absent from entire umbrella chart |
| `GRAPH_NOTIFICATION_URL` (mcp-graph, `korenet-copilot`) | 1 | No | Exists only in `deploy/k8s/mcp-graph/*` — not an ArgoCD source |
| `mcp-graph-notify` Ingress (`graph-notify.korenet.cloud`) | 1 | No | Not in `deploy/k8s/mcp-ingresses.yaml` at pinned rev (only mcp-eventbus/graph/korenet/runbook-executor/atomic-settlement/control-plane) |
| `sb-drainer-script` ConfigMap (`korenet-copilot`) | 1 | No | Not found in repo at pinned rev (only docs mention "drainer") |
| `omegafinal-stage-a-verdict-script` ConfigMap (`korenet-copilot`) | 1 | No | CronJob manifest exists at `deploy/k8s/mcp-runbook-executor/omegafinal-stage-a-verdict-cronjob.yaml` but that path is not an ArgoCD source |
| `migration-runner` CronJob + `migration-runner-config` CM (`korenet`) | 1 + 1 | **No** (only `Deployment/korenet-akskoreneet-migration-runner` is tracked; the chart's deployment envFroms `korenet-topology-hydration`/`korenet-uv-hydration`, NOT `migration-runner-config`) | **NO** |

### Secrets

| Secret | Namespace | Tracked? | Live-only keys |
|---|---|---|---|
| `korenet-secrets` | `korenet` | **YES** (`korenet-akskoreneet:/Secret:korenet/korenet-secrets`, `/data` ignored) | `KORENET_MSSQL_SP_CONNECTION_STRING` (+ possibly others — 235 keys live) |
| `korenet-postgres-conn` | `korenet` | No | `ConnectionStrings__SentinelDb_Npgsql` (7 keys live) |
| `korenet-secrets` | `default` | No | `KORENET_MSSQL_SP_CONNECTION_STRING` (294 keys) |
| `korenet-postgres-conn` | `default` | No | `ConnectionStrings__FabricDb/KoreNetDb/SentinelDb` (4 keys) |
| `korenet-secrets`, `korenet-sql-connection` | `korenet-copilot`, `korenet-validators` | No | namespace-local copies |

### PVCs (state that MUST persist)

`pnr-golive-state` / `*-pnr-state` / `universal-settlement-state-rwx` PVCs are Bound in `default` and `korenet` (RWX azurefile). Note: `korenet/korenet-akskoreneet-korenet-api-pnr-state` PVC exists (58d) but the tracked deployment does **not** currently mount `pnr-golive-state` — env points at `/app/state/pnr/golive-state.json` which lands on `emptyDir`/`tmp` unless another mount covers it. **State on emptyDir is lost on pod restart.**

---

## 3. Per-Resource Verdicts & Required Actions

### A. `kip-korechain` — OutOfSync NOW
- **`Deployment/korechain-api`**: managed, OutOfSync. 21 live-only env flags. **Action: add the 21 env vars to `kip/korechain/korechain-deployment.yaml`** (or accept and add an `ignoreDifferences` entry for `.spec.template.spec.containers[].env`), otherwise next sync strips them.

### B. `korenet` ns — tracked resources with live-only env (ignored drift; persists today, fragile)
- **163 tracked Deployments/StatefulSets** carrying `Teams__ApprovalPersistence__ExpectedDatabase=KoreNetProd` (+ the wider ~325 tracked workloads with patch envs). **Action: codify in helm** — add to chart values/env for each subchart (or a shared `extraEnv` in `values-appset.yaml`), because the env-ignore is accidental protection, not design. If `ignoreDifferences` is ever tightened, all 163 revert simultaneously.
- **`Deployment/credit-settlement`** (tracked): live `GBCC_ENDPOINT=http://gbcc.korenet.svc:8080`, `KORECHAIN_ENDPOINT=http://korechain-api.korenet.svc:8080` vs git `:80`; plus live-only `CRYPTOWITHDRAWAL_ENDPOINT=http://cryptohostservice.korenet.svc:80` and `BITCOIN_SERVICE_URL=http://bitcoinservice.korenet.svc:80`. **Action: update `charts/credit-settlement/values.yaml` env block to the :8080 values and add the two missing endpoints.**
- **`Deployment/korenet-akskoreneet-migration-runner`** (tracked): check env drift is ignored; the *CronJob* `migration-runner` + CM `migration-runner-config` are untracked → **import into GitOps** (`deploy/k8s/` has no CronJob source; consider adding `migration-runner` CronJob + configmap templates to the umbrella chart or a new app). Live CM currently: `ENABLE_EF_MIGRATIONS=true`, `DRY_RUN=false`, `EF_MIGRATION_NAME=` (empty), `REDIS_HOST=korenet-redis.redis.cache.windows.net:6380` (SSL). ⚠️ Brief expected `ENABLE_EF_MIGRATIONS=false` — **actual live value is `true`**; verify intent.
- **`Secret/korenet-secrets`** (tracked, `/data` ignored): live-only key `KORENET_MSSQL_SP_CONNECTION_STRING`. **Action: add key to the secret template/ExternalSecret in chart**, or document as permanent ignored drift.
- **PNR on tracked workloads**: `universal-settlement` fully codified ✅. `korenet-akskoreneet-korenet-api` has the env but no volume — either remove env or add `pnrStatePersistence`-style volume to `charts/korenet-api` if state persistence is wanted (currently state lands on ephemeral `tmp`/`var-log` emptyDir → **data loss risk on restart**).

### C. Unmanaged namespaces (`default`, `korenet-copilot`, `korenet-validators`) — zero GitOps coverage
Everything below is invisible to ArgoCD and persists indefinitely, but is **not codified** — a namespace rebuild or `kubectl replace` loses it:

- ~883 untracked workloads with patch envs (`Teams__ApprovalPersistence__ExpectedDatabase`, `GBCC_ENDPOINT`, `KORECHAIN_ENDPOINT`, `ConnectionStrings__*`).
- `default/korenet-api`, `default/korenet-korenet-api`, `default/universal-settlement`, `korenet/korenet-api*`, `korenet/koreops-pnr` etc. with `PNR_GOLIVE_STATE_PATH` + `pnr-golive-state` volume.
- `default/kore-aegis`, `kore-praetor`, `kore-veritas` env `KORENET_MSSQL_SP_CONNECTION_STRING`.
- `default/fabric-data` + `korenet-fabric-data` `BITCOIN_SERVICE_URL`.
- Secrets `korenet-postgres-conn` (`ConnectionStrings__SentinelDb_Npgsql`), `korenet-sql-connection`, `korenet-secrets` copies in all 3 unmanaged ns.
- `korenet-copilot`: `mcp-graph` deploy (`GRAPH_NOTIFICATION_URL`), `mcp-graph-notify` Ingress, `sb-drainer-script` CM, `omegafinal-stage-a-verdict-script` CM.
- `migration-runner` CronJob + `migration-runner-config` CM (`korenet` ns — technically inside the app's destination ns but untracked).

**Action: either (a) adopt into GitOps** — create ArgoCD Applications for `default`, `korenet-copilot`, `korenet-validators` (or extend `korenet-akskoreneet` destinations) pointing at new manifests under `deploy/k8s/` or new umbrella subcharts; or **(b) formally accept drift** and snapshot current live state (`kubectl get -o yaml` exports) as the de-facto source of record.

---

## 4. Top Risks if a Sync Runs Today

1. **`argocd app sync kip-korechain`** → strips 21 env mode-flags from `korechain-api` → pod restart with reduced capability set. **Highest immediate risk.**
2. **`argocd app sync korenet-akskoreneet`** → env/secret drift is ignored so env patches survive; BUT any drift in **volumes, ConfigMaps, Ingress, or non-ignored fields WILL be reverted**. Specifically:
   - If any tracked deployment gained a non-env patch (volume, probe change outside ignored paths), it will be removed.
   - `migration-runner` Deployment is tracked — its image tag `77.7.9` and spec come from chart; the unmanaged CronJob is unaffected.
   - Helm parameter changes (image tags in app spec) will roll pods — normal.
3. **PNR state loss**: `korenet-akskoreneet-korenet-api` env points to `/app/state/pnr/golive-state.json` but pod has no PVC mount → every restart wipes PNR go-live state on that deployment. `universal-settlement` is safe (codified PVC). The 8 unmanaged PNR deployments are safe only while their PVCs stay Bound.
4. **`ENABLE_EF_MIGRATIONS=true` + `DRY_RUN=false`** on the unmanaged migration-runner CronJob (schedule `0 2 * * *`) — live migrations run nightly against secrets-sourced connection strings; confirm this is intended (brief expected `false`).
5. **Secret key deletions**: `/data` is ignored so keys persist, but if the Secret is ever deleted/recreated by git (e.g., chart rename), live-only keys (`KORENET_MSSQL_SP_CONNECTION_STRING`, `SentinelDb_Npgsql`) are lost → dependent pods (`kore-aegis`, `kore-praetor`, `kore-veritas`) fail on restart.
6. **Namespace rebuild** of `default`/`korenet-copilot`/`korenet-validators` → ~880 patched workloads, all copilot scripts/ingresses, and all secret copies lost; no GitOps path to restore.

## 5. Exact env vars / keys to add to GitOps sources

**`kip/korechain/korechain-deployment.yaml`** (Deployment env): the 21 flags listed in §1B.

**Umbrella chart (`Infrastructure/helm/korenet-umbrella`) @ future revision:**
- Shared/subchart env: `Teams__ApprovalPersistence__ExpectedDatabase=KoreNetProd` (301 workloads' worth).
- `charts/credit-settlement/values.yaml`: change `GBCC_ENDPOINT` → `http://gbcc.korenet.svc:8080`, `KORECHAIN_ENDPOINT` → `http://korechain-api.korenet.svc:8080`; add `CRYPTOWITHDRAWAL_ENDPOINT=http://cryptohostservice.korenet.svc:80`, `BITCOIN_SERVICE_URL=http://bitcoinservice.korenet.svc:80`.
- `charts/fabric-data`: add `BITCOIN_SERVICE_URL=http://bitcoinservice.korenet.svc:80`.
- `charts/korenet-api`: add `PNR_GOLIVE_STATE_PATH=/app/state/pnr/golive-state.json` + `pnr-golive-state` PVC volume (mirror `universal-settlement`'s `pnrStatePersistence` block, or extend it to korenet-api).
- `values-appset.yaml` `universal-settlement` block: already correct ✅.
- Secret template for `korenet-secrets`: add `KORENET_MSSQL_SP_CONNECTION_STRING`.
- New chart/app for: `migration-runner` CronJob + `migration-runner-config` CM (`ENABLE_EF_MIGRATIONS`, `DRY_RUN`, `EF_MIGRATION_NAME`, `REDIS_HOST/PORT/SSL`, `AZURE_SERVICEBUS_*`, `HEALTH_PORT`, `METRICS_PORT`).

**New manifests needed for unmanaged namespaces** (no chart exists): `korenet-postgres-conn` Secret (`ConnectionStrings__SentinelDb_Npgsql`), `korenet-secrets`/`korenet-sql-connection` per-ns copies, `mcp-graph` deployment env `GRAPH_NOTIFICATION_URL`, `mcp-graph-notify` Ingress, `sb-drainer-script` + `omegafinal-stage-a-verdict-script` ConfigMaps.

---

*Generated by read-only investigation. No cluster or repo files were modified (this report excepted). Not committed.*
