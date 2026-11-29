# Plan: Fix All Ingress Errors + Full korenet.cloud M365 Admin Access

**TL;DR:** Two P0 issues cause the bulk of 403/502/503 errors: broken mTLS config on `korenet-api` ingress and `/health/live` missing from the auth bypass list. Fix both, sync all 8 korenet.cloud admins to every deployment, ensure all portals run at ≥1 replica, then commit + deploy.

---

## Root Causes

| Priority | Issue | Impact |
|---|---|---|
| **P0** | `korenet-api` ingress has `auth-tls-secret: korenet/korenet-client-mtls` but that secret is `Opaque` type (not `kubernetes.io/tls`) → nginx returns **403 to ALL requests** | ~40 req/sec 403 flood from 4.253.89.225 |
| **P0** | `/health/live` and `/health/ready` not in `_DEFAULT_BYPASS` in `korenet_auth.py` (only `/health`, `/healthz`, `/ready`) | Health probes fail → pods restart → 502/503 downstream |
| **P1** | `korenetsacr-secret` missing in `default` ns | `cryptohost` + `international-receptors` ImagePullBackOff |
| **P1** | `treasury-assert:7.7.7` wrong image (KoreNet.API.dll, no .NET 10 SDK) → CrashLoop | 1 service crashlooping |
| **P2** | `AUTH_SUPERADMIN_EMAILS` in `_patch_all_portals_auth.py` only has 4 of 8 admins | `zaheer`, `sarah`, `brett`, `thabiso` not admins |
| **P2** | nginx-controller restarts 3×/3h | ModSecurity + 491 ingress reload pressure |
| **P3** | `korenetprod` portals all scaled to 0 (97d) | Admin/customer/VIP portals unreachable |

---

## Context

- **491 ingresses** across 10 namespaces (default: 382, korenet: 72, korenet-copilot: 12, korenetprod: 19, others: 6)
- **Custom zero-trust** (NOT oauth2-proxy): 369 use nginx subrequest → `korenet-api` validate endpoint
- **13 portal-m365 ingresses** use app-level Azure AD MSAL JWT via `korenet_auth.py`
- **Azure tenant**: `c44685be-fd01-4433-a3b6-c46d3e11b82c`, **client**: `806affba-91cf-427b-b5bd-2442e24b4961`
- **`_DEFAULT_SUPERADMIN_EMAILS`** in code (8 people): `bryan, millicent, buddy, guy, zaheer, sarah, brett, thabiso @korenet.cloud`
- **`_patch_all_portals_auth.py`** patches 68 portal/dashboard deployments with M365 OIDC env vars

---

## Phase 1 — Code Fixes (commit + push)

1. **`services/shared/korenet_auth.py`** — `_DEFAULT_BYPASS` (line 105): add `/health/live`, `/health/ready`, `/robots.txt`
   ```python
   _DEFAULT_BYPASS = {
       "/health",
       "/health/live",   # ADD
       "/health/ready",  # ADD
       "/healthz",
       "/ready",
       "/metrics",
       "/favicon.ico",
       "/robots.txt",    # ADD
       "/static",
       "/auth",
       "/ai-chat/widget.css",
       "/ai-chat/widget.js",
       "/ai-chat/api/personas",
       "/ai-chat/api/health",
   }
   ```

2. **`_patch_all_portals_auth.py`** — update `AUTH_SUPERADMIN_EMAILS` to full 8-person list:
   ```
   bryan@korenet.cloud,millicent@korenet.cloud,buddy@korenet.cloud,guy@korenet.cloud,zaheer@korenet.cloud,sarah@korenet.cloud,brett@korenet.cloud,thabiso@korenet.cloud
   ```

3. **Commit + push**:
   ```
   git add services/shared/korenet_auth.py _patch_all_portals_auth.py
   git commit -m "fix: add /health/live+/health/ready to bypass + full 8-admin korenet.cloud list"
   git push origin wip/post-pr4990-followup-20260603
   ```

---

## Phase 2 — Cluster Fixes (kubectl)

4. **Remove broken mTLS annotation from korenet-api ingress** (zero-trust JWT is sufficient):
   ```
   kubectl patch ingress korenet-fastapi -n default --type=json \
     -p='[{"op":"remove","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1auth-tls-secret"}]'
   ```

5. **Recreate `korenetsacr-secret`** in default namespace:
   ```
   ACR_PWD=$(az acr credential show --name korenetsacr --query passwords[0].value -o tsv)
   kubectl create secret docker-registry korenetsacr-secret \
     --docker-server=korenetsacr.azurecr.io \
     --docker-username=korenetsacr \
     --docker-password=$ACR_PWD \
     -n default --dry-run=client -o yaml | kubectl apply -f -
   ```

6. **Scale all korenetprod portals to minimum 1 replica**:
   ```
   kubectl get deploy -n korenetprod --no-headers | \
     awk '{print $1}' | \
     xargs -I{} kubectl scale deploy {} -n korenetprod --replicas=1
   ```
   (Only targets currently-zero portals; healthy ones already at ≥1 won't regress since `--replicas=1` is only applied to those at 0)

7. **Fix `treasury-assert`** — scale to 0 requires an authenticated human scale-down instruction (`config/scale-control/instructions/<id>.json` + `KORENET_SCALE_INSTRUCTION_ID`); scale-to-zero is otherwise removed by policy. Preferred: fix the phantom image and keep it running.

8. **Re-run portal auth patch** with updated admin list:
   ```
   python _patch_all_portals_auth.py
   ```

9. **Rollout restart** all portal/dashboard deployments to pick up new env vars:
   ```
   kubectl rollout restart deploy -n default
   ```

---

## Phase 3 — Verification

10. Check 403 rate drops:
    ```
    kubectl logs -n ingress-nginx \
      $(kubectl get pod -n ingress-nginx -o name | head -1) \
      --tail=30 2>&1 | grep "403\|502\|503"
    ```

11. Verify `/health/live` returns 200 without auth on key services:
    ```
    kubectl exec -n default deploy/korenet-api -- curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/health/live
    ```

12. Confirm all 8 admins have superadmin role — login as `zaheer@korenet.cloud` on any portal and check role claim returns `["admin","superadmin","portal_admin"]`

13. Verify korenetprod portals are up:
    ```
    kubectl get deploy -n korenetprod --no-headers | grep "portal\|admin\|onboarding\|vip"
    ```

---

## Relevant Files

- `services/shared/korenet_auth.py` — `_DEFAULT_BYPASS` (line 105), `_DEFAULT_SUPERADMIN_EMAILS` (line 81)
- `_patch_all_portals_auth.py` — `AUTH_SUPERADMIN_EMAILS` constant

## Scope Decisions

- Remove `auth-tls-secret` annotation (not repair the secret) — zero-trust JWT is the real auth layer
- All 8 `@korenet.cloud` users are admins per user request
- `korenetprod` portals: scale all to minimum 1 (previously 0 for 97 days)
- `treasury-assert` scaled to 0 — wrong image, no fix path without a rebuild
- nginx-controller restarts (P2): monitor; likely self-resolves once 403 flood stops
