# Runbook Handoff: Ingress/Auth Portal Production Patch — 2026-06-12

**Runbook ID:** `RB-INGRESS-AUTH-PORTAL-PROD-PATCH-20260612`

**Required confirmation phrase:**

`CONFIRM RUNBOOK EXECUTION: RB-INGRESS-AUTH-PORTAL-PROD-PATCH-20260612`

## Purpose

Apply the production portal authentication environment remediation through the approved KoreNet runbook executor path.

This runbook is required because production state-changing operations must not be executed with ad-hoc `kubectl patch` commands from an agent session. The approved executor must enforce the confirmation phrase, PNR/fail-closed checks, audit logging, and postflight verification.

## Source changes prepared

- `services/shared/korenet_auth.py`
  - Public bypasses added for `/health/live`, `/health/ready`, and `/robots.txt`.
- `_patch_all_portals_auth.py`
  - Full 8-admin `AUTH_SUPERADMIN_EMAILS` list.
  - `AUTH_SESSION_SECRET` sourced from `secretKeyRef` instead of a literal value.
  - Existing stale `AUTH_SESSION_SECRET` and `AUTH_SUPERADMIN_EMAILS` env vars are force-replaced when present.
- `current-full-values.yaml`
  - Service target port corrected from `80` to `8080`.
- `tests/test_portal_m365_auth_config.py`
  - Regression coverage added for health/robots bypasses, full admin list, secret reference, and forced replacement.

## Read-only preflight evidence

### Focused tests

`python -m pytest tests/test_portal_m365_auth_config.py tests/test_korenet_auth_service_keys.py -q`

Result: `73 passed`.

### YAML validation

`current-full-values.yaml: YAML OK`

### Production ingress/service snapshot

- `default/korenet-api` ingress:
  - `nginx.ingress.kubernetes.io/backend-protocol=HTTP`
  - no `nginx.ingress.kubernetes.io/auth-tls-secret` annotation present
  - TLS secret: `wildcardcloudcert-fullchain`
  - routes `api.korenet.cloud`, `openbanking.korenet.cloud`, `api.korecollective.co.za`, bank subdomains, and PMO/project hosts to `korenet-api:8080`
- `default/korenet-api` service:
  - `8080 -> 8080/TCP`
  - endpoints: `10.224.10.50:8080`
- `default/korenet-fastapi` service:
  - `8080 -> 8080/TCP`
  - endpoints present
- `default/community-projects-tax` service:
  - `80 -> 8080/TCP`
  - endpoints present
- `default/pmo-projects-api` ingress:
  - routes `/api/v1/pmo` and `/api/v1/projects` to `community-projects-tax:80`

### Portal auth secret preflight

`default/korenet-portal-auth` exists.

Observed keys only, no values printed:

- `AUTH_SESSION_SECRET`
- `AZURE_CLIENT_ID`
- `AZURE_CLIENT_SECRET`
- `AZURE_TENANT_ID`
- `KORENET_JWT_SECRET`
- `KORENET_SERVICE_SECRET`

### mTLS secret preflight

- `korenet/korenet-client-mtls` exists but is `Opaque`.
- `korenet/client-ca-secret` was not found.
- `korenet-prod` namespace was not found.

The default production `korenet-api` ingress currently has no mTLS annotation, so this is not included in this runbook's mutation payload.

## Mutation payload

Execute through approved runbook executor only:

1. Run portal auth patcher from repo root:
   - `python _patch_all_portals_auth.py`
2. Capture stdout/stderr as runbook evidence.
3. Do not print secret values.
4. Do not mutate payment, settlement, ledger, or reconciliation state.

## Expected changes

For default-namespace portal/dashboard/bank/card/bond/certificate/green/elite/verification/onboarding/module/vip deployments selected by `_patch_all_portals_auth.py`:

- Missing auth env vars are added.
- Existing stale `AUTH_SESSION_SECRET` env vars are replaced with:
  - `valueFrom.secretKeyRef.name = korenet-portal-auth`
  - `valueFrom.secretKeyRef.key = AUTH_SESSION_SECRET`
- Existing stale `AUTH_SUPERADMIN_EMAILS` env vars are replaced with the full 8-admin list:
  - `bryan@korenet.cloud`
  - `millicent@korenet.cloud`
  - `buddy@korenet.cloud`
  - `guy@korenet.cloud`
  - `zaheer@korenet.cloud`
  - `sarah@korenet.cloud`
  - `brett@korenet.cloud`
  - `thabiso@korenet.cloud`

## Postflight verification

After approved execution:

1. Check rollout state for patched deployments:
   - `kubectl rollout status deploy/<name> -n default --timeout=180s`
2. Verify selected deployments no longer contain literal `AUTH_SESSION_SECRET` values.
3. Verify selected deployments have full `AUTH_SUPERADMIN_EMAILS`.
4. Probe representative hosts using expected adapter semantics:
   - `banking.korenet.cloud` root may redirect/login; `/health` should be healthy.
   - `pmo.korenet.cloud` root may be zero-trust; `/api/v1/pmo` and `/api/v1/projects` should route to `community-projects-tax`.
   - `superadmin.korenet.cloud` should preserve auth-entrypoint behavior.

## Blocker in this session

The current agent session does not expose the approved `runbooks_execute` tool. Per KoreNet doctrine and repo precedent, do not substitute ad-hoc production `kubectl patch` commands for the gated executor.
