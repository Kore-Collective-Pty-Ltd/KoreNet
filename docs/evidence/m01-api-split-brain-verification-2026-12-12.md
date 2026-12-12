# M01 — api.korenet.cloud split-brain verification evidence

Date: 2026-12-12
Cluster context verified immediately before each Kubernetes read: `akskoreneet`
Scope: read-only verification. No cluster, image, DNS, APIM, ledger, vault, settlement, or financial state was changed.

## Source-of-truth availability exception

The prompt-cited convergence files were not present in any local KoreNet worktree and are not present in `origin/main` after `git fetch origin --prune` at the time of verification:
- `config/convergence/campaigns/KALEF-CAMPAIGN-CONVERGENCE-2026-12-11.yaml`
- `config/convergence/GO-LIVE-DIRECTIVE-OMEGA-777.yaml`
- `config/convergence/apex-totality-passport.yaml`
- `docs/handoff/HANDOFF-FROM-CONVERGENCE-SESSION-2026-12-11.md`
- `docs/fleet/FLEET-LIVENESS-LIFE-IS-KORENET-2026-12-10.md`

This evidence therefore records the live cluster state directly and does not claim alignment with those absent documents.

## Digest resolution

| Ref | Resolved digest / finding | Evidence |
|---|---|---|
| `korenetsacr.azurecr.io/korenet-api:20261208-ull-full` mutable tag | `sha256:7ce9f207950b77465bcb3166bc31e3a7f317033412cda5d4a1c6cf2faabf1e97` | `az acr manifest list-metadata`; tag created `2026-12-08T08:58:41.8267817Z` |
| `korenetsacr.azurecr.io/korenet-api:20261210-oraclefix2` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | ACR metadata and live pod `imageID` |
| `korenetsacr.azurecr.io/korenet-api:20261205-de60d1b42d-full` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` | ACR metadata and live pod `imageID` |
| `7ef11c8d` | No matching git commit in local refs, no matching ACR tag, and no manifest digest beginning `sha256:7ef11c8d` found in queried `korenet-api` metadata. Treat the prompt reference as unverified/stale unless the parallel session supplies its exact artifact. | `git rev-parse --verify 7ef11c8d^{commit}` failed; ACR metadata query returned `[]` |

## Current deployment image matrix

| Deployment | Spec image | Live pod digest | State |
|---|---|---|---|
| `default/korenet-api` | `korenetsacr.azurecr.io/korenet-api:20261210-oraclefix2` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | 2/2 ready |
| `default/korenet-korenet-api` | `korenetsacr.azurecr.io/korenet-api:20261210-oraclefix2` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | 2/2 ready |
| `korenet/korenet-api` | `korenetsacr.azurecr.io/korenet-api:20261210-oraclefix2` | not the backend selected by the `api.korenet.cloud` sovereign-external service paths below | 2/2 ready |
| `korenet/korenet-akskoreneet-korenet-api` | `korenetsacr.azurecr.io/korenet-api:20261205-de60d1b42d-full` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` | 2/2 ready |

**Split-brain is real and current, but not in the exact shape described in the prompt.** The two `default` API deployments are now converged on `20261210-oraclefix2`; the live `api.korenet.cloud` nginx server still routes a material subset of sensitive paths to the older `korenet/korenet-akskoreneet-korenet-api` build `20261205-de60d1b42d-full`.

## Rendered nginx truth

The active nginx controller server block for `server_name api.korenet.cloud` was read from both controller pods at the same line range (`10841` through `50306`). Both copies hash identically:

`sha256:a7ce1fb6abf39c9c4be879b2c14639e7b44fa15558c5ab2bb546760186abe559`

Parsed locations: **353**. Machine-readable artifacts:

- `docs/evidence/m01-api-split-brain-location-map-2026-12-12.csv`
- `docs/evidence/m01-api-split-brain-location-map-2026-12-12.json`

## Drift matrix — path families by live backend build

| Count | Winning ingress / backend service | Backend build digest | Path-family summary |
|---:|---|---|---|
| 163 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/korenet-korenet-api:8080` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | `/api/v1/fleet` (8), `/api/v1/sovereign` (6), `/api/v1/vaults` (5), `/api/v1/admin` (4), `/api/v1/vault` (3), `/api/v1/universal-ledger` (2), `/payment-omega777-fnb-seal-r221` (2), `/api/v1/migration` (2), +66 more families |
| 87 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/korenet-infrastructure-fastapi:8000` | `sha256:03225355a0eeb703762cc97c2d2a1c3f72806a678cfd323ab78de299e84a283f` | `/api/v1/fleet` (6), `/api/v1/treasuryefficiency` (2), `/api/v1/korenet` (2), `/api/v1/platform` (2), `/api/v1/incident-pattern` (2), `/api/v1/obs-coverage` (2), `/api/v1/dr-readiness` (2), `/api/v1/surveillance` (2), +34 more families |
| 52 | `korenet-akskoreneet-korenet-api-sovereign-external` → `korenet/korenet-akskoreneet-korenet-api:8080` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` | `/api/v1/oracle` (4), `/api/v1/universal-ledger` (3), `/api/v1/treasury` (3), `/api/v1/vaults` (3), `/api/v1/vault` (3), `/api/v1/payment-mirror` (3), `/api/v1/swift` (3), `/api/v1/ach` (3), +15 more families |
| 22 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/korenet-api-sovgw:8080` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | `/api/v1/agents` (2), `/api/v1/controlplane` (2), `/api/v1/eventgrid` (2), `/api/v1/korenet` (2), `/api/v1/memory` (2), `/api/v1/github` (2), `/api/v1/events` (2), `/api/v1/entra` (2), +3 more families |
| 15 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/korenet-api:8080` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | `/api/v1/sentinel` (2), `/api/KRPTCleanup` (2), `/api/v1/sanc` (2), `/api/v1/edge` (2), `/api/v1/aml` (2), `/swagger` (2), `/health` (2), `/` (1) |
| 4 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/korenet-fastapi:8080` | `sha256:03225355a0eeb703762cc97c2d2a1c3f72806a678cfd323ab78de299e84a283f` | `/api/v1` (2), `/api/v1/health` (1), `/api/health` (1) |
| 4 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/teams-static-tabs:80` | `sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10` | `/overdrafts-dashboard.html` (1), `/eventbus-dashboard.html` (1), `/cards-dashboard.html` (1), `/agent-config.html` (1) |
| 2 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/bank-core-gateway:80` | `sha256:7445a6bd099aa757b6130d2690910a55416e2db1db2da02e01e3fcc22e7a96d3` | `/api/v1/connectors` (2) |
| 2 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/corebanking-connectors:8080` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` | `/api/v1/gateway` (2) |
| 2 | `korenet-akskoreneet-korenet-api-edge-fanout` → `default/sentinel-krpt-api:80` | `unresolved` | `/api/v1/krpt` (2) |

## Sensitive-path spot matrix

| Path | Live winner | Backend build digest |
|---|---|---|
| `/api/ull` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/ull/status` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/treasury` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/treasury/reservations/prepare` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/payment-mirror/mint` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/vaults/VZ-USD-VAULT/balance` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/oracle/sanctions-screen` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/universal-ledger/blockchain-bridge/health` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/universal-ledger` | `korenet/korenet-akskoreneet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-sovereign-external` | `sha256:a4a0186c0af2b43220e48d6af848ceec2599816f556580da392b0d23377ffad6` |
| `/api/v1/settlement` | `default/korenet-korenet-api:8080` via `korenet-akskoreneet-korenet-api-edge-fanout` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` |
| `/api/v1/aml` | `default/korenet-api:8080` via `korenet-akskoreneet-korenet-api-edge-fanout` | `sha256:35a9f9477d7aefa00ac96467fb8264639d18ac9ffded1cca47917bb2a598c8ee` |

## Interpretation for M02

1. `api.korenet.cloud` is not a single canonical API plane today. It is a composite nginx fanout across .NET API copies, FastAPI intelligence/snapshot routes, static Teams tabs, and small numbers of connector/gateway services.
2. The highest-risk divergence is the 52-location `korenet/korenet-akskoreneet-korenet-api` backend still serving treasury/ACH/payment-mirror/oracle/vault/SWIFT/ULL/universal-ledger path families on the older `20261205-de60d1b42d-full` image while the `default` .NET API backends run `20261210-oraclefix2`.
3. Several exact and prefix siblings of the same logical family resolve to different backends (for example universal-ledger blockchain-bridge exact health vs prefix), so unification must use rendered nginx truth, not just Helm values or ingress YAML intent.
4. `gateway.korenet.cloud` currently routes `/` to `default/korenet-regulatory-gateway:80`; it is not yet evidence of a single canonical .NET API behind APIM.

## Raw verification commands used

```sh
kubectl config current-context   # verified akskoreneet before each cluster read
kubectl get deploy -A
kubectl get deploy -n default korenet-api korenet-korenet-api -o json
kubectl get deploy -n korenet korenet-api korenet-akskoreneet-korenet-api -o json
kubectl get pods -n default -o json
kubectl get svc,deploy,pods -n default -o json
kubectl get svc,deploy,pods -n korenet -o json
kubectl get ingress -A -o json
kubectl exec -n ingress-nginx <controller-pod> -- sh -c "sed -n '10841,50306p' /etc/nginx/nginx.conf"
az acr manifest list-metadata -r korenetsacr -n korenet-api --orderby time_desc --top 500 -o json
```

Evidence status: **cluster-observed**. No owner-declared or bank-confirmed claims are made here.
