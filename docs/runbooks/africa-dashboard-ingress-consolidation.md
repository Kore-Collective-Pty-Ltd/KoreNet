# Africa Dashboard Ingress Consolidation — Remediation Plan (Reviewable)

**Status:** CANDIDATE — nothing applied live. This is a reviewable plan + a
candidate manifest (`deploy/candidates/africa-dashboard-ingress.yaml`).
**Host:** `africa.korenet.cloud`
**Related PRs:** #5989 (built the Pan-African dashboard UI + FastAPI route).
**Image:** `korenetsacr.azurecr.io/fastapi:20260726-africadash` (FastAPI image
rebuilt with the dashboard baked in; build only — NOT rolled out).

## Problem

`africa.korenet.cloud` was served erratically ("response ended prematurely" /
intermittent `{"status":"ok"}`) because multiple ingresses collided on the host,
and none reached a real dashboard frontend:

| Ingress | Namespace | Managed by | Backend | State |
|---|---|---|---|---|
| `africa-dashboard` (stale, 2026-04-14) | default | none | african-ai-engine placeholder | **DELETED** (backed up to `$TEMP\default-africa-dashboard-ingress-backup.yaml`) |
| `africa-dashboard` | korenet | none (non-ArgoCD) | `africa-dashboard:80` (empty nginx) | residual — deletable |
| `korenet-akskoreneet-africa-dashboard` | korenet | **ArgoCD / HELD umbrella** | `korenet-akskoreneet-africa-dashboard:80` (empty nginx) | residual — chart-PR only |

Root causes:
1. The oldest/default-ns ingress won host arbitration and pointed at an
   `african-ai-engine` **placeholder** (removed).
2. The remaining two ingresses point at **empty nginx** `africa-dashboard`
   services — there was never a real dashboard frontend (the africa-dashboard
   chart Dockerfile builds an empty nginx; only the backend
   `/api/africa-dashboard/*` endpoints existed).

## Fix

The Pan-African dashboard now exists as a first-class FastAPI page:
`korenet_infrastructure/dashboard/africa_dashboard.py` →
`@app.get("/africa-dashboard")` (PR #5989). It is served by the live `fastapi`
Deployment/Service in the **`default`** namespace (`fastapi:8080`).

Because Ingress backends are **namespace-local**, the consolidated ingress must
live in `default` (a `korenet`-ns ingress cannot target `fastapi.default`). The
candidate manifest rewrites `/` → `/africa-dashboard`.

## Apply sequence (every step GATED — do not auto-apply)

1. **Deploy the FastAPI image** so `/africa-dashboard` is live:
   ```
   kubectl set image deploy/fastapi fastapi=korenetsacr.azurecr.io/fastapi:20260726-africadash -n default
   kubectl rollout status deploy/fastapi -n default
   ```
   The `fastapi` deploy is NOT ArgoCD-managed, so this sticks — but it is still a
   gated production change.
2. **Umbrella chart change** (queued behind the HELD umbrella advance, same
   pattern as watchdog #5957 and cardportal #5988): drop host
   `africa.korenet.cloud` from `korenet-akskoreneet-africa-dashboard` so it stops
   colliding. A blind `kubectl delete` of that ingress would be reverted by
   ArgoCD self-heal.
3. **Delete the stale non-ArgoCD placeholder ingress:**
   ```
   kubectl delete ingress africa-dashboard -n korenet
   ```
4. **Apply the consolidated ingress:**
   ```
   kubectl apply -f deploy/candidates/africa-dashboard-ingress.yaml
   ```
5. **Verify:**
   ```
   curl -sS https://africa.korenet.cloud/    # -> dashboard HTML
   ```

## Guardrails

- Nothing here moves money or arms anything.
- The dashboard fabricates no data — it renders "no data" states when the
  backend `/api/africa-dashboard/*` endpoints return empty payloads.
- The umbrella (ArgoCD/HELD) ingress must be changed at the chart source; it
  cannot be blind-deleted while the umbrella is auto-sync + held.
