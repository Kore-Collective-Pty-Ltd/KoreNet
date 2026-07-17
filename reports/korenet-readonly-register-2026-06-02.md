# KoreNet Read-Only Register — Stub Images / Missing / Shadowed Ingresses

Snapshot date: **2026-06-02**
Cluster: **live akskoreneet**

## Normalized totals

- Ingress hosts total: **477**
- Live hosts: **372**
- Non-live hosts: **105**
- Stub-image deployments: **104**
  - `nginx:1.27-alpine` edge connector stubs: **56**
  - `korenet/african-ai-engine:2.0.3` shared portal/dashboard stubs: **48**
- Missing/Dark services: declared **102**
  - Genuinely missing services: **6**
  - Backend exists but 0 ready: **97**
  - ⚠️ Count mismatch: sub-buckets total **103**
  - ⚠️ Repo reconciliation note: the “genuinely missing” bucket is not safe to treat as six blank scaffolds. Source-owned manifests already exist for `admin-backend`, `cardgateway`, `correspondence`, `database-api`, and `security`; `virtualcards` also has repo ownership but remained cluster-blocked in the May 2026 duplicate-host audit.
- Shadowed ingress hosts (>1 ingress per host): **99**

## 1) Stub-image deployments (104)

### 1a) `nginx:1.27-alpine` edge stubs (56)

- `default/teams-static-tabs`
- `korenet/edge-abn-amro-westeurope`
- `korenet/edge-absa-southafricanorth`
- `korenet/edge-absa-uganda-eastafrica`
- `korenet/edge-african-bank-southafricanorth`
- `korenet/edge-anz-australiaeast`
- `korenet/edge-bank-of-america-eastus`
- `korenet/edge-bank-of-china-chinaeast2`
- `korenet/edge-bank-of-uganda-eastafrica`
- `korenet/edge-barclays-westeurope`
- `korenet/edge-bdo-southeastasia`
- `korenet/edge-bidvest-southafricanorth`
- `korenet/edge-bny-mellon-eastus`
- `korenet/edge-canada-canadacentral`
- `korenet/edge-capitec-southafricanorth`
- `korenet/edge-citibank-ny-eastus`
- `korenet/edge-citibank-uganda-eastafrica`
- `korenet/edge-commonwealth-bank-australiaeast`
- `korenet/edge-deutsche-bank-westeurope`
- `korenet/edge-dfcu-uganda-eastafrica`
- `korenet/edge-discovery-southafricanorth`
- `korenet/edge-emirates-nbd-uaenorth`
- `korenet/edge-eml-mutual-southafricanorth`
- `korenet/edge-equity-uganda-eastafrica`
- `korenet/edge-fnb-southafricanorth`
- `korenet/edge-grindrod-southafricanorth`
- `korenet/edge-hsbc-hong-kong-eastasia`
- `korenet/edge-hsbc-uk-westeurope`
- `korenet/edge-ing-westeurope`
- `korenet/edge-investec-southafricanorth`
- `korenet/edge-ithala-southafricanorth`
- `korenet/edge-jpmorgan-eastus`
- `korenet/edge-lloyds-westeurope`
- `korenet/edge-mercantile-southafricanorth`
- `korenet/edge-metrobank-southeastasia`
- `korenet/edge-mizuho-japaneast`
- `korenet/edge-mufg-japaneast`
- `korenet/edge-nedbank-southafricanorth`
- `korenet/edge-rabobank-westeurope`
- `korenet/edge-rbc-canadacentral`
- `korenet/edge-rmb-southafricanorth`
- `korenet/edge-sasfin-southafricanorth`
- `korenet/edge-smbc-japaneast`
- `korenet/edge-stanbic-uganda-eastafrica`
- `korenet/edge-standardbank-southafricanorth`
- `korenet/edge-stanlib-southafricanorth`
- `korenet/edge-td-bank-canadacentral`
- `korenet/edge-truist-eastus`
- `korenet/edge-tymebank-southafricanorth`
- `korenet/edge-uae-uaenorth`
- `korenet/edge-ubank-southafricanorth`
- `korenet/edge-ubs-switzerlandnorth`
- `korenet/edge-usa-eastus`
- `korenet/edge-wells-fargo-eastus`
- `korenet/edge-westpac-australiaeast`
- `korenet/edge-zkb-switzerlandnorth`

### 1b) `korenet/african-ai-engine:2.0.3` shared portal/dashboard stubs (48)

- `default/admin-portal`
- `default/africa-dashboard`
- `default/african-ai-engine`
- `default/aile-dashboard`
- `default/alie`
- `default/auth`
- `default/auth-dashboard`
- `default/azureaifoundry`
- `default/bank-dashboard`
- `default/benjii`
- `default/benjii-dashboard`
- `default/cardportal`
- `default/command-dashboard`
- `default/compliance-dashboard`
- `default/customer-portal`
- `default/dex-dashboard`
- `default/ecostress-lab`
- `default/elite-bank`
- `default/exchange-dashboard`
- `default/gbcc-dashboard`
- `default/globalmesh-dashboard`
- `default/governance-dashboard`
- `default/irr-dashboard`
- `default/itt-dashboard`
- `default/kip-dashboard`
- `default/korenet-admin-portal`
- `default/korenet-sentinel-persona`
- `default/korenet-vip-portal`
- `default/ledger-dashboard`
- `default/lick-dashboard`
- `default/omegaomega-korenet-portal`
- `default/omniview`
- `default/onboarding-portal`
- `default/one-dashboard`
- `default/overdraft-dashboard`
- `default/sentinel-chat`
- `default/sentinel-dashboard`
- `default/sentinel-krpt-api`
- `default/sentinel-live-monitor`
- `default/sentinel-omniview`
- `default/sentinel-persona`
- `default/sentinel-web`
- `default/settlements-dashboard`
- `default/swift-dashboard`
- `default/treasury-dashboard`
- `default/umbrella-dashboard`
- `default/vault-dashboard`
- `default/verification-portal`

## 2) Missing / dark services

### 2a) Genuinely missing (no backend exists) — 6

- `admin-backend.korenet.cloud`
- `cardgateway.korenet.cloud`
- `correspondence.korenet.cloud`
- `database-api.korenet.cloud`
- `security.korenet.cloud`
- `virtualcards.korenet.cloud`

### 2a.1) Repo reconciliation of the “genuinely missing” bucket

This report reflects the operator snapshot used to assemble the register, but the repository now carries a more precise reconciliation inventory in `docs/ops/korenet-readonly-register-inventory-2026-06-02.json`.

| Host | Repo status | Canonical source |
| --- | --- | --- |
| `admin-backend.korenet.cloud` | canonical source present | `Infrastructure/helm/KoreNet-umbrella/charts/admin/values.yaml` |
| `cardgateway.korenet.cloud` | canonical source present | `Infrastructure/helm/KoreNet-umbrella/charts/korecardgateway/values.yaml` |
| `correspondence.korenet.cloud` | canonical source present | `Infrastructure/helm/KoreNet-umbrella/charts/cardcorrespondence/values.yaml` |
| `database-api.korenet.cloud` | canonical source present | `k8s/database-service/ingress.yaml` |
| `security.korenet.cloud` | canonical source present | `Infrastructure/helm/KoreNet-umbrella/charts/security/values.yaml` |
| `virtualcards.korenet.cloud` | source present but cluster-blocked | `Infrastructure/helm/KoreNet-umbrella/charts/korevirtualcardmanager/values.yaml` |

Treat the six-host bucket as an inventory-reconciliation problem first, and only create new scaffolds if the canonical source trail is genuinely absent.

### 2b) Backend exists but 0 ready — 97

- `admin-grpc.korenet.cloud`
- `azureaifoundry.korenet.cloud`
- `bel.korenet.cloud`
- `common-fabric.korenet.cloud`
- `core.korenet.cloud`
- `diagnostics.korenet.cloud`
- `dlt.korenet.cloud`
- `enforcement.korenet.cloud`
- `external-integrations-diagnostics.korenet.cloud`
- `fiatbridge.korenet.cloud`
- `forensic.korenet.cloud`
- `form-43-101.korenet.cloud`
- `frontliners.korenet.cloud`
- `fux-token.korenet.cloud`
- `globalpassport.korenet.cloud`
- `gold-tourism.korenet.cloud`
- `gssc-grpc.korenet.cloud`
- `gssc.korenet.cloud`
- `help-token.korenet.cloud`
- `isdo.korenet.cloud`
- `itt.korenet.cloud`
- `jurist.korenet.cloud`
- `keymanagement.korenet.cloud`
- `koreai-integration.korenet.cloud`
- `koreaudit-grpc.korenet.cloud`
- `koreaudit.korenet.cloud`
- `korenet-blockchain-server.korenet.cloud`
- `korepay.korenet.cloud`
- `korepayx.korenet.cloud`
- `korequantum-grpc.korenet.cloud`
- `kraken.korenet.cloud`
- `ledger-finality.korenet.cloud`
- `ledger-layers.korenet.cloud`
- `microsoftfabric-integration.korenet.cloud`
- `migration-runner-infra.korenet.cloud`
- `migration-runner.korenet.cloud`
- `mlg-anomaly.korenet.cloud`
- `monitor.korenet.cloud`
- `morrison.korenet.cloud`
- `nft.korenet.cloud`
- `nodes.korenet.cloud`
- `nomfc-community.korenet.cloud`
- `nostro-fx-monitor.korenet.cloud`
- `nostro-reconcile.korenet.cloud`
- `nostro-stuck-retry.korenet.cloud`
- `nostro.korenet.cloud`
- `nvidiaaifoundry-integration.korenet.cloud`
- `okx.korenet.cloud`
- `omnibridge.korenet.cloud`
- `one-korenet.korenet.cloud`
- `payblockx.korenet.cloud`
- `paystack.korenet.cloud`
- `physical-storage-network.korenet.cloud`
- `prometheus.korenet.cloud`
- `rails.korenet.cloud`
- `reconciliation-cron.korenet.cloud`
- `regulator-pack.korenet.cloud`
- `rememberme.korenet.cloud`
- `revolut.korenet.cloud`
- `rrr.korenet.cloud`
- `sahara.korenet.cloud`
- `satellite-feed.korenet.cloud`
- `satellite-verification.korenet.cloud`
- `sentinel-enforce.korenet.cloud`
- `sentinel-forceclear-engine.korenet.cloud`
- `sentinel-forceclear-service.korenet.cloud`
- `shadow-balancing.korenet.cloud`
- `signalr-integration.korenet.cloud`
- `skr-issuance.korenet.cloud`
- `slt.korenet.cloud`
- `smart-contract-deployment.korenet.cloud`
- `smartcity.korenet.cloud`
- `smartcontracts.korenet.cloud`
- `sniffsniff.korenet.cloud`
- `sovereign-escrow.korenet.cloud`
- `sshdelivery-grpc.korenet.cloud`
- `sshdelivery.korenet.cloud`
- `stability-grpc.korenet.cloud`
- `stability.korenet.cloud`
- `sustainable-gold.korenet.cloud`
- `testnet-rpc.korenet.cloud`
- `toggle.korenet.cloud`
- `token-launch.korenet.cloud`
- `topology.korenet.cloud`
- `transaction-gate.korenet.cloud`
- `transactionmonitor.korenet.cloud`
- `ual.korenet.cloud`
- `ufg.korenet.cloud`
- `uma-grpc.korenet.cloud`
- `umbrella-snapshotter.korenet.cloud`
- `usa.korenet.cloud`
- `uv.korenet.cloud`
- `v13api.korenet.cloud`
- `vale.korenet.cloud`
- `validators.korenet.cloud`
- `workflow-job.korenet.cloud`
- `ws-rpc.korenet.cloud`

## 3) Shadowed ingresses

### Count

- Shadowed hosts with >1 ingress object: **99**

### Canonical source list

The full per-host ingress shadow mapping is preserved from the operator snapshot used to generate this register. Keep one ingress object per host (the one targeting a live backend with ready endpoints), then remove duplicates in lower-priority namespaces.

---

## Suggested next execution views (read-only)

- `host_ownership.csv`: `host,current_winner,duplicate_ingresses,ready_endpoints`
- `stub_replacement.csv`: `deployment,current_image,target_image,owner,status`
- `dark_service_triage.csv`: `host,failure_mode,first_error,last_error,owner,eta`
