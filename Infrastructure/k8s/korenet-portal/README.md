# korenet-portal

Sovereign KoreNet Tenant Portal served at:

- `https://korenet.cloud` (apex)
- `https://www.korenet.cloud`
- `https://tenant.korenet.cloud` (legacy aggregator alias)
- `https://tenants.korenet.cloud` (canonical multi-tenant hub)
- `https://vector.korenet.cloud` (Vector Zulu tenant rails)
- `https://fnb.korenet.cloud` (FNB-branded portal + API; elite stays on `elite.korenet.cloud`)

All hostnames route to the same FastAPI portal running in the `korenet` namespace on the `akskoreneet` cluster (eastus), fronted by the shared `ingress-nginx-controller` LoadBalancer and the GoDaddy `*.korenet.cloud` wildcard TLS secret. Tenant portal ingresses are **zero-trust exempt** (`korenet.cloud/zero-trust: exempt`); JSON API paths on `/api` are wired via `Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml`.

The portal surfaces:

- Public sovereign landing, welcome-pack index, OIDC discovery (`/.well-known/openid-configuration`), `/healthz`.
- Authenticated per-tenant dashboard with OAuth client, JWT bearer (cert-bound via `mtls_cert_sha256`), full cert posture, live JWT ↔ cert binding check, credential rotation (including CSR flow for mTLS cert rotation).
- Scope-gated operational workbenches: `/vault` (SARB sovereign vault console; pairing only for Tier-1 banks), `/ncd` (SARB-only NCD issuance), `/sentinel` (LICK-signed, KoreChain-anchored event stream).

Tenants currently provisioned (pack metadata bundled into the image at `/app/packs_meta/{tenant}/`):

| Tenant | Role | Subdomain | SWIFT / Branch |
|---|---|---|---|
| `sarb` | Sovereign Regulator · Tier-0 · 4-sig quorum | `sarb.korenet.cloud` | RESBZAJJ |
| `absa` | Commercial Bank · Tier-1 · 2-sig quorum | `absa.korenet.cloud` | ABSAZAJJ / 632005 |
| `investec` | Investment Bank · Tier-1 · 2-sig quorum | `investec.korenet.cloud` | INVLZAJJ / 580105 |
| `vector-zulu` | Sovereign Counterparty · Tier-1 · 2-sig quorum | `vector.korenet.cloud` | — |

## Manifest inventory

- `namespace.yaml` — `korenet` namespace (idempotent, matches the cluster's existing namespace).
- `secret.session.yaml` — `korenet-portal-session` Opaque Secret with `KORENET_SESSION_SECRET`.
- `deployment.yaml` — 2-replica rolling Deployment with anti-affinity, 50m/128Mi request + 500m/512Mi limit, readiness + liveness on `/healthz`, `acr-pull-secret`, image `korenetsaacr.azurecr.io/korenet-portal:7.7.7` (no `latest`).
- `service.yaml` — `korenet-portal` ClusterIP on port 80 targeting container port 8080.
- `ingress.yaml` — nginx Ingress for all three hostnames, TLS via `wildcardcloudcert-fullchain` (GoDaddy leaf + intermediate chain).
- `tls-secret.copy.yaml` — documentation of the cross-namespace TLS secret copy procedure (the secret itself is never committed).

## Build & publish the container image

```bash
./Scripts/korenet-portal/build.sh 7.7.7
# internally runs:
#   az acr build \
#     --registry korenetsaacr \
#     --image korenet-portal:7.7.7 \
#     --file Dockerfile \
#     .
```

No `latest` tag — all deployments are pinned to an explicit semver per the KoreNet production-image policy.

## Apply to AKS

```bash
# one-off: copy wildcard TLS secret from default ns → korenet ns
./Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh
kubectl -n default get secret wildcardcloudcert-fullchain -o json \
  | jq '{apiVersion,kind,type,data,metadata:{name:"wildcardcloudcert-fullchain",namespace:"korenet"}}' \
  | kubectl apply -f -

# deploy (or reapply) the portal
kubectl apply -f Infrastructure/k8s/korenet-portal/

# wait for rollout
kubectl -n korenet rollout status deployment/korenet-portal
```

## DNS records (Azure DNS zone `korenet.cloud`, resource group `korenetprod`)

| Record | Type | Target |
|---|---|---|
| `@` | A | `172.191.98.135` (ingress-nginx LB) |
| `www` | A | `172.191.98.135` |
| `tenant` | A | `172.191.98.135` |
| `tenants` | A | `172.191.98.135` |
| `vector` | A | `172.191.98.135` |
| `fnb` | A | `172.191.98.135` |

Apex and `www` previously pointed at `4.157.37.241` (dormant Azure Container App). Re-pointed in this PR's cutover.

## Smoke-test

```bash
for h in korenet.cloud www.korenet.cloud tenant.korenet.cloud; do
  curl -sS -o /dev/null -w "https://$h/healthz → %{http_code}\n" \
       --resolve "$h:443:172.191.98.135" "https://$h/healthz"
done
```

All three must return `200`.
