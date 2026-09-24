# FNB portal DNS — `fnb.korenet.cloud`

## Symptom

- Browser hits `https://fnb.korenet.cloud` and lands on **Microsoft reroute** (`reroute.microsoft.com`) or returns **400/503**.
- `nslookup fnb.korenet.cloud` shows aliases such as `fnb.korenet.cloud.microsoft.com` instead of the KoreNet ingress IP.
- Portal works on **`https://elite.korenet.cloud`** but not on the FNB-branded host.

## Target state

| Host | Points to | Ingress (AKS) | Backend |
|------|-----------|-----------------|---------|
| `fnb.korenet.cloud` | KoreNet ingress IP | `elite-bank` (default ns), path `/` | Elite Bank portal (FNB UI) |
| `fnb.korenet.cloud` | Same IP | `korenet-akskoreneet-korenet-api` (korenet ns), path `/api` | KoreNet API (FNB portal JSON + ISO20022) |

Production ingress IP (verify before cutover):

```bash
kubectl get ingress elite-bank -n default -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
kubectl get ingress korenet-akskoreneet-korenet-api -n korenet -o jsonpath='{.status.loadBalancer.ingress[0].ip}'
```

As of 2026-05-26 both reported **`172.191.98.135`** on cluster `akskoreneet`.

Reference host (working): `elite.korenet.cloud` and `api.korenet.cloud` should resolve to the **same** ingress IP (not `reroute.microsoft.com`).

## Root cause

A **Microsoft 365 / Entra domain reroute** (or stale CNAME) owns `fnb.korenet.cloud` before traffic reaches Azure/nginx. Kubernetes ingress rules are already configured in Helm; DNS never reaches the cluster.

Repo references:

| Location | Role |
|----------|------|
| `Infrastructure/helm/KoreNet-umbrella/charts/elite-bank/values.yaml` | `fnb.korenet.cloud` host on portal ingress |
| `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/values.yaml` | `fnb.korenet.cloud` + TLS, `/api` path to API |

## Fix (DNS operator)

### 1. Remove Microsoft reroute

In **Microsoft 365 admin** / **Entra** / DNS vendor:

1. Delete or disable **domain reroute** / **Microsoft 365 DNS** takeover for `fnb.korenet.cloud` if present.
2. Remove CNAMEs to `*.microsoft.com`, `reroute.microsoft.com`, or `*.trafficmanager.net` used only for M365 mail/teams.

### 2. Publish KoreNet records

At the authoritative DNS zone for `korenet.cloud` (same provider as `elite.korenet.cloud`):

| Type | Name | Value | TTL |
|------|------|-------|-----|
| **A** | `fnb` | `172.191.98.135` | 300 |
| **AAAA** | `fnb` | *(optional, match `elite` if IPv6 published)* | 300 |

If you use a CDN/Front Door in front of ingress, point `fnb` to that front door instead of the raw IP — but it must **not** be the M365 reroute endpoint.

TLS: cert-manager / Let's Encrypt on ingress must include `fnb.korenet.cloud` (already listed in Helm `tls.hosts`).

### 3. Verify

```bash
nslookup fnb.korenet.cloud
# Expect: A record 172.191.98.135 (or your Front Door), NOT reroute.microsoft.com

curl -sk -o /dev/null -w "%{http_code}\n" https://fnb.korenet.cloud/health
# Expect: 200

curl -sk -o /dev/null -w "%{http_code}\n" https://fnb.korenet.cloud/integration
# Expect: 200

curl -sk -o /dev/null -w "%{http_code}\n" https://fnb.korenet.cloud/api/v1/fnb/portal/health
# Expect: 200 (API path via fnb host)
```

In-cluster (always valid regardless of public DNS):

```bash
kubectl run curl-fnb -n korenet --rm -i --restart=Never \
  --image=curlimages/curl:8.5.0 -- \
  curl -sS -w "\nHTTP:%{http_code}\n" \
  "http://korenet-akskoreneet-korenet-api:8080/api/v1/fnb/portal/health"
```

## Interim operator URL

Until DNS is fixed, use:

- Portal: **https://elite.korenet.cloud** (same elite-bank deployment; `/integration`, `/omega-ultra`)
- API JSON pack (if edge returns 404 on `api.korenet.cloud/api/v1/fnb/*`): call from cluster or fix edge routing per `docs/ops/sovereign-api-nginx-403-runbook.md`

## Rollback

Restore previous DNS records only if FNB-branded host must be taken offline; no Kubernetes change required for rollback.
