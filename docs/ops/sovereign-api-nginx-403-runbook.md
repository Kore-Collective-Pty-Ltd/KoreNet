# Sovereign API - nginx 403 at `api.korenet.cloud`

## Symptom

External runners (GitHub Actions, operator laptops, `Scripts/run_*_sovereign_*.py`) calling sovereign routes on `https://api.korenet.cloud` receive **HTTP 403** with `Server: nginx` before the request reaches the `korenet-api` pod. Application logs show no matching request.

Typical paths:

- `/api/v1/sovereign/stack/*`
- `/api/v1/sovereign/signoff/*`
- `/api/v1/sovereign/emergency-payroll/*`
- `/api/v1/orchestrator/global/sovereign-override/status` (connectivity probe)

## Root cause

Production nginx ingress applies **mandatory fleet mTLS** when `zeroTrust.enabled: true` on the `korenet-api` Helm release. The chart template `korenet-api.zeroTrustMtlsAnnotations` sets:

```yaml
nginx.ingress.kubernetes.io/auth-tls-verify-client: "on"
```

Clients without a fleet CA�signed client certificate are rejected at the ingress layer with **403 Forbidden**. This is intentional zero-trust edge posture; API `ZeroTrustMiddleware` and LICK never run.

Secondary factors (less common for sovereign scripts):

- ModSecurity / OWASP CRS on ingress (`enable-modsecurity`, `modsecurity-snippet`) blocking POST bodies
- Rate limits (`limit-rps`, `rate-limit`)
- WAF annotations on other ingresses (`enable-owasp-core-rules` on `bank.korenet.cloud`, etc.) - not on default `korenet-api` values

Repo references:

| Location | Role |
|----------|------|
| `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/templates/_helpers.tpl` | `zeroTrustMtlsAnnotations` vs `clientAuthAnnotations` |
| `Infrastructure/helm/KoreNet-umbrella/charts/korenet-api/templates/ingress.yaml` | Chooses annotation set from `zeroTrust.enabled` |
| `Infrastructure/helm/KoreNet-umbrella/templates/_helpers.tpl` | Fleet-wide `korenet.zeroTrustMtlsAnnotations` |
| `Scripts/korenet_api_connect.py` | Probe + port-forward helper |

## Ingress fix (repo - requires `helm upgrade`)

Chart `korenet-api` ships a **second Ingress** `*-sovereign-external` with **optional** client TLS for sovereign path prefixes only (`ingress.sovereignExternal.enabled: true` in `values.yaml`).

After upgrade, longer path prefixes on `api.korenet.cloud` use `auth-tls-verify-client: optional`; catch-all `/` may still require fleet mTLS if `zeroTrust.enabled` remains true.

```bash
helm upgrade korenet-api Infrastructure/helm/KoreNet-umbrella/charts/korenet-api \
  -n default \
  --reuse-values \
  --set ingress.sovereignExternal.enabled=true \
  --set zeroTrust.enabled=false
```

`zeroTrust.enabled=false` aligns edge optional mTLS with in-process `ZeroTrustMiddleware` (still enforces LICK/JWT/CIDR). Use sovereign-external ingress alone if you must keep strict mTLS on non-sovereign routes.

Verify:

```bash
kubectl get ingress -n default | findstr sovereign
kubectl describe ingress -n default <release>-korenet-api-sovereign-external
```

## Operator workaround - port-forward `18081`

*(mandatory: operator cluster access — port-forward requires VPN + prod kubeconfig,
credentials an agent session does not hold ambiently; role: operator; resume
automation: retire this workaround once the `*-sovereign-external` ingress above
is enabled — external runners then call the API directly with optional mTLS.)*

Bypass nginx entirely; hit the ClusterIP service. Requires VPN + kubectl context to the prod cluster.

```powershell
kubectl port-forward -n default svc/korenet-api 18081:8080
$env:KORENET_API_BASE = "http://127.0.0.1:18081"
$env:KORENET_VERIFY_SSL = "0"
python Scripts/korenet_api_connect.py
python Scripts/run_four_bank_full_repair.py --port-forward
```

Or auto port-forward:

```powershell
python Scripts/run_wise_revolut_sovereign_repair.py --port-forward
```

Service name/namespace may be `korenet-korenet-api` in namespace `korenet` on some clusters - confirm with:

```bash
kubectl get svc -A | findstr korenet-api
```

## External probe (expect 403 without cert)

```bash
curl -sS -o /dev/null -w "%{http_code} %{header_json}\n" \
  "https://api.korenet.cloud/api/v1/orchestrator/global/sovereign-override/status" \
  -H "Authorization: Bearer <jwt>" -H "X-Correlation-Id: probe-001"
```

403 + `Server: nginx` ? edge mTLS block. 401/403 with ASP.NET body ? reached API (auth/LICK).

## Security note

Optional mTLS at ingress for sovereign paths does **not** disable API-side controls. Runbooks still require LICK keys, JWT, and sovereign override headers where applicable. Prefer fleet mTLS for steady-state automation when certs are available.
