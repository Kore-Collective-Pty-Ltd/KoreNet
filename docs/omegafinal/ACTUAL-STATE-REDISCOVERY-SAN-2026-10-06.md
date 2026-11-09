# OMEGAFINAL ACTUAL-STATE REDISCOVERY — SOUTH AFRICA NORTH — 2026-10-06

**DiscoverySnapshotId:** `omegafinal-discovery-20261006-devin-san-r1`
**Discovered at:** 2026-10-06 (UTC) — evidence gathered live via `az`, `kubectl`, `helm` against `aks-korenet-banks-southafricanorth` (RG `rg-korenet-banks-southafricanorth`).
**Scope:** Post-rollout rediscovery of the southafricanorth bank cluster after the
RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001 scoped deployment (option 3 split: helm keeps
its 12-resource core; bulk rendered manifest applied via `kubectl`, matching the
pipeline mechanism in `azure-pipelines.yml`).
**Supersedes/extends:** `ACTUAL-STATE-DISCOVERY-2026-10-02.md` (cluster-scope section only;
the tenant/subscription/estate inventory in that document remains the authoritative baseline).
**Method rule applied:** nothing inferred from code/config alone; UNVERIFIED/NOT_FOUND stated where evidence absent.

---

## 1. Cluster and capacity

| Key | Value | Evidence |
|---|---|---|
| CLUSTER | `aks-korenet-banks-southafricanorth` | `kubectl config` |
| NODEPOOLS | `systempool` 2/6 (D4s_v3, autoscaler), `banks` 12/17 (D4s_v3, autoscaler), `bytescache` 13/16 (B4ms, autoscaler enabled this session) | `az aks nodepool list` |
| QUOTA | `standardDSv3Family` 108+/130 vCPU — banks capped at 17 (22 vCPU headroom = ~5 nodes). `Standard BS Family` ~30/75 — bytescache has headroom to 16 | `az vm list-usage`, autoscaler activity-log failure (VMSS update needed +32 vCPU) |
| NODES | 27 Ready, 0 NotReady | `kubectl get nodes` |

## 2. Workload convergence (namespace `korenet`)

| Metric | Value | Evidence |
|---|---|---|
| Deployments | **231 — all fully ready** (desired = ready = available) | `kubectl get deploy` (correct split parse) |
| Pods | 349 Running, 80 Completed, 0 Pending, 0 CrashLoopBackOff, 0 CreateContainerConfigError, 0 ImagePullBackOff | `kubectl get pods` phase scan |
| Stale ReplicaSets | **0** — no deployment has >1 RS with desired >0 | `kubectl get rs` scan |
| CronJobs | 25 | `kubectl get cronjobs` |
| Ingresses | 154 (ns `korenet`) | `kubectl get ingress -A` |
| Helm release | `korenet-umbrella` rev 1, deployed, original 12-resource core only (chart grew to 374 subcharts / >1MiB — structurally cannot fit Secret-backed storage; bulk is kubectl-managed) | `helm list` |

Auxiliary namespaces created by the render: `korenet-umbrella` (202 per-bank ConfigMaps + cert), `korebtc` (3 resources).

## 3. Semantics and safety keys

| Check | Result | Evidence |
|---|---|---|
| `genesis-reconcile-config` `NO_RECREDIT` | `"true"` | ConfigMap data |
| `genesis-reconcile-config` `PRESERVE_REFS` | `"true"` | ConfigMap data |
| `genesis-reconcile-config` `GENESIS_MODE` | `RECONCILE` | ConfigMap data |
| Regional delta vs canonical | Only `SERVICE_BUS_TOPIC` (`korenet.genesis.reconcile`) + `SERVICE_BUS_SUBSCRIPTION` (`sentinel.genesis.reconcile.worker`) — legitimate regional routing, not a safety-key divergence | hash diff `93383e19…` vs canonical `2c0f93a0…`, key-level diff |
| cert-manager | Installed; `Certificate/twolevel-wildcard-korenet-cloud-tls` Ready; `ClusterIssuer/azure-sp-issuer` + `letsencrypt-prod` Ready | `kubectl get certificate/clusterissuer` |
| TLS secrets | `twolevel-wildcard-korenet-cloud-tls`, `wildcardcloudcert`, `wildcardcloudcert-fullchain` hydrated into `korenet` ns from canonical | `kubectl get secret` |
| KV CSI identity | All 27 SecretProviderClasses → UAMI `b52dffa6-8f7a-42aa-b98f-7d1d682e38b1` (this cluster's CSI identity); wrong-region `71ab2b92` eliminated | `kubectl get spc -o json` |
| Workload identity | `southafricanorth` OIDC federated credential added to `uami-msfabric-integration-korenet-prod` and `id-korenet-api-kv` (`korenet:default` subject) | `az identity federated-credential` |
| Redis | Connection strings repointed to regional `redis-korenet-bffkoudglinj2.redis.cache.windows.net:6380` (passes `RedisManagedServicePolicy` — managed suffix, SSL port); `ConnectionStrings__Redis`/`Redis__ConnectionString` injected live + canonically in 6 charts | deployment env + `Common.Fabric/Configuration/RedisManagedServicePolicy.cs` |
| universal-settlement | `korenetsacr.azurecr.io/korenet-api@sha256:fe6c8fa0…fe2f` — canonical digest, 3/3 | pod `imageID` |

## 4. Residuals (documented, none lifecycle-blocking)

| Item | State |
|---|---|
| `korechain-blockscout-frontend` | **RESOLVED this session** — pre-fix ReplicaSets ran `next-server` bound to pod-name `HOSTNAME` with no listening socket; `HOSTNAME=0.0.0.0` env fix (live + `charts/korechain-blockscout/values.yaml`) + `rollout restart` → 1/1 Ready in <60s. Aux explorer UI only |
| `umbrella-*` ×5 deployments | Intentionally 0/0 — helm-owned dormant core from rev 1, retained |
| `korenet-api` (helm) + `korenet-umbrella-korenet-api` (kubectl) | Both 2/2 live and distinct (different svc names); helm-owned instance retained — actively serving |
| `jpm-config` ConfigMap | Carries `meta.helm.sh/release-name` annotation but lacks `managed-by: Helm` label — inert under the kubectl-apply path |
| Helm adoption annotations | Left in place from the abandoned adoption path; harmless metadata under option 3 |

## 5. Canonical repo changes landed this session

- `values-prod.yaml`: trimmed enable/disable scope (118 subcharts off; lifecycle + assurance + mandated portals retained); `alchemy-node`/`ethereum-beacon` default-disabled.
- `values-southafricanorth.yaml`: `keyvaultIdentity.clientId: b52dffa6…`; `korechain-besu` nodeSelector override (was pinned to nonexistent `addpool2`).
- `Chart.yaml`: `alchemy-node` + `ethereum-beacon` declared as conditional deps (fixes `helm lint` — they were untracked dirs absent from metadata).
- `.helmignore` (new): excludes ~8.6MB of render dumps/logs that were bloating the packaged release past the 1MiB Secret limit.
- Subchart `values.yaml`: Redis env wiring — `blockchain-monitor`, `elite-bank`, `ledger-layers`, `korenet-api-client`, `sa-payment-visibility`, `forensic-pack`; `sentinel-enforce` got Azure Storage + Redis; `korechain-blockscout` got `HOSTNAME=0.0.0.0`.
- `vip-portal/templates/deployment.yaml`: Redis + Azure Storage env in the static env list (its `values.env` hook is dead config).

Verified post-change: `helm lint` 0 failed; `helm template` renders 1010 docs with 0 alchemy/beacon resources.

## 6. B1/B2 closure decision

**Blocker B1 — cert-manager CRD absent: CLOSED (resolved).**
cert-manager namespace live (3d7h), `certificates.cert-manager.io` CRD installed,
wildcard Certificate `Ready`, both ClusterIssuers `Ready`, and the three TLS
secrets referenced by `korenet`-ns ingresses are hydrated. The Certificate object
the chart renders now has a functioning control plane beneath it.

**Blocker B2 — 5 unmanaged ConfigMap collisions: CLOSED (superseded by deployment path + data preserved).**
The collision existed only for the `helm upgrade` adoption path, which was
abandoned when the rendered release proved structurally unable to fit Secret-backed
helm storage (>1MiB). The approved option-3 path applies the bulk manifest via
`kubectl`, which does not perform helm ownership checks — the collision cannot
recur. The B2 semantic concern (do not lose `NO_RECREDIT`/`PRESERVE_REFS`/
`GENESIS_MODE` data) is verified satisfied: all 5 ConfigMaps retain their
pre-adoption data; the only delta vs canonical is regional Service Bus routing.
All 5 carry `meta.helm.sh/release-name` annotations; these are inert under
kubectl management.

**Closure basis:** evidence above; no claim of production go-live readiness is
made — the runbook's remaining gates (PG→SQL migration, bank contract data,
retention periods) remain `BLOCKED`/`BANK_APPROVAL_REQUIRED`/`BLOCKED_EXTERNAL`
per `OMEGAFINAL-PRODUCTION-CHANGE-PACKAGE.md` §Governance.

## 7. Not-verified / open

- RTN settlement-callback endpoint (`/api/settlement/callback/rtn`) is in local code only — **no deployed `korenet-api`/`universal-settlement` image digest contains it**. Live coverage requires a korenet-api + bank-agent-node image build.
- `helm lint` passes but packaged chart still exceeds 1MiB if ever released via Secret driver — irrelevant under option 3 unless helm management is re-attempted.
- Azure Files CSI mount behavior on bytescache nodes: workloads converged, but dedicated CSI soak on the new pool was not run.
