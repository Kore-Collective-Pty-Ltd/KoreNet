# Crypto Browser M365 Access

Candidate routing for these existing `default` namespace hosts:

| Host | Existing root ingress | Backend |
| --- | --- | --- |
| cryptohost.korenet.cloud | korenet-cryptohost | korenet-cryptohost:80 |
| cryptohostservice.korenet.cloud | cryptohostservice | cryptohostservice:80 |
| crypto.korenet.cloud | crypto | dex-dashboard:80 |

This is NOT a completed production deployment. It is disabled by default.
It does not change BTC, the module alias, Swagger, credentials, roles or API grants.

## Behavior

- Browser requests validate the existing signed M365 session through the DEX
  adapter's `/auth/ingress`. Anonymous requests redirect to same-host `/auth/login`.
- `/auth` reaches that same adapter without a recursive external-auth subrequest.
  The application still validates state, tokens and single-use finalization tickets;
  `/auth/ingress` itself rejects anonymous requests, including forged certificate headers.
- CryptoHost `/api` requests retain the existing central bearer validator and do not
  redirect to an HTML login page. M365 browser access does not confer operator access.
- Crypto-management `/api` requests use the session-aware adapter without redirects;
  backend authentication and authorization continue to apply.
- Nginx case-insensitive regex routing covers Express API casing variants. The
  `/api(/|$)` boundary does not capture unrelated paths such as `/apiculture`.
- TLS, rate limits, WAF, secure affinity cookies and existing security response
  headers remain enabled. Do not disable authentication to make a 401 disappear.

## Build And Validate

DEX now builds from the repository root so the image contains the canonical
[shared authentication adapter](../../../services/shared/korenet_auth.py):

```powershell
docker build -f services/dex-dashboard/Dockerfile -t dex-dashboard:m365-browser-candidate .
python -m pytest tests/test_korenet_auth_service_keys.py tests/helm/test_crypto_browser_ingress.py tests/test_korenet_auth_workload_identity_client_id.py --noconftest -o addopts= -q
helm template crypto-browser-access deploy/helm/crypto-browser-access --namespace default --set enabled=true --set sessionService=dex-dashboard
```

Tests use a fake identity provider and synthetic signed sessions. They do not prove
that a real M365 tenant accepts the callback URLs. Local image tests run without
external networking and prove login-page availability and unauthenticated rejection.

## Published DEX Candidate

Published on 2026-09-15 to ACR using the existing authenticated tenant identity:

```text
korenetsacr.azurecr.io/dex-dashboard:m365-browser-20260915-428eeecac2db
korenetsacr.azurecr.io/dex-dashboard@sha256:428eeecac2db1b475c9287527f4519d6e4a6295ad572a2b6aa164660cb13e317
```

ACR independently reported that digest with `lastUpdateTime`
`2026-09-15T17:46:06.9252887Z`; a pull by digest succeeded. At 17:47:26 UTC,
the registry-qualified image passed an offline, non-root, read-only-container
smoke check: canonical `/shared/korenet_auth.py` imported, root redirected,
login page returned 200, forged certificate headers returned 401, and a synthetic
signed session returned an empty, non-cacheable 204 at `/auth/ingress`.

The image was built from the isolated candidate based on main commit
`af533e3dccd55e496b20fb2e08528197e39ded2a` plus uncommitted crypto changes.
It has no OCI source-revision label; the base commit alone does not identify its
complete source. This is a published candidate, not a deployed release or proof
of real Entra login. The callback handler update is separate and is not in this
DEX image. No existing production image tag was overwritten.

The registered `RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612` dispatcher accepts
only `default/korenet-cryptohost`, container `cryptohost`, and the `cryptohost`
image repository. It cannot promote this DEX candidate or reconcile ingresses.
The executor self-rollout accepts only the `mcp/runbook-executor` repository.
Neither must be invoked with mismatched targets as a workaround.

## Observed Deployment Baseline

Read-only inspection on 2026-09-15 found `default/dex-dashboard` at generation 42,
with one ready replica. Service `dex-dashboard` exposes port 80 to pod port 8080.
The `dex-dashboard` container declares port 8080; `african-ai-sidecar` declares
port 8090. Target the former and preserve the sidecar. The main container has no
readiness or liveness probe: replica readiness alone does not prove HTTP health.

Both containers reference `korenet-portal-auth` for `AZURE_CLIENT_ID`,
`AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`, `AUTH_SESSION_SECRET` and
`KORENET_JWT_SECRET`. Secret values were not read; reference presence does not
prove credential validity or callback registration. The live `default/crypto`
ingress belongs to Helm release `crypto` in namespace `default`.

The source DEX Service manifest declares port 8080 while the observed live Service
exposes 80. Reconcile this difference before combining deployment manifests.

Read-only Entra application metadata and an independent Graph GET on 2026-09-15
confirmed the following web callbacks on app
`806affba-91cf-427b-b5bd-2442e24b4961` in tenant
`c44685be-fd01-4433-a3b6-c46d3e11b82c`:

| Callback | Registered |
| --- | --- |
| https://crypto.korenet.cloud/auth/callback | Yes |
| https://cryptohost.korenet.cloud/auth/callback | No |
| https://cryptohostservice.korenet.cloud/auth/callback | No |

This is the app declared by the repository portal configuration, not a verified
reading of the live secret-backed client ID. The app uses `AzureADMyOrg`.
The candidate [callback runbook](../../../config/runbooks/rb-portal-aad-callbacks-001.yaml)
and its [validator](../../../Scripts/rb_portal_aad_callbacks_001.py) now accept
either the original exact portal callback list or this exact, ordered pair:
`https://cryptohost.korenet.cloud/auth/callback`, followed by
`https://cryptohostservice.korenet.cloud/auth/callback`. The crypto selection adds
only that pair and preserves all existing web settings. Partial, reordered,
duplicate and combined selections are rejected. Confirmation, signed approval,
PNR and rollback controls are unchanged. Source support is not live support:
the deployed executor must contain this handler before requesting execution.
The inspected portal-pack rollout and admin ingress cleanup runbooks target other
workloads and must not be repurposed for this repair.

## Ownership Reconciliation

Read-only inspection on 2026-09-16 used context `akskoreneet` explicitly. The
active developer context was `aks-korenet-banks-southafricanorth`; it was not
changed. Do not use the active local context implicitly for this rollout.
Correlation: `460cc52a-93af-4e41-bbf5-6409bf056e12`.

The snapshot hash was
`9665a88cf129db3994a2b3dbb7b1f044f39bbc59b51816f5a152ceb5305f9466`.
It is historical evidence, not a reusable approval: recollect it after ownership
reconciliation and immediately before the dry-run.

Four exact-host competitors remain in namespace `korenet`:

| Ingress | Owner |
| --- | --- |
| cryptohostservice | Helm release cryptohostservice, namespace korenet |
| korenet-akskoreneet-crypto | Argo application argocd/korenet-akskoreneet |
| korenet-akskoreneet-cryptohost | Argo application argocd/korenet-akskoreneet |
| korenet-akskoreneet-cryptohostservice | Argo application argocd/korenet-akskoreneet |

The Argo application was pinned to
`c0d0a95f8d29f2bacac6f62ab0a03c3108831504`, with automated self-healing enabled
and no automated prune flag. Its source is `Infrastructure/helm/korenet-umbrella`,
using `values.yaml`, `values-prod.yaml`, `values-prod-tls.yaml`,
`values-prod-endpoints.yaml`, then `values-eastus.yaml`.

The proposed [duplicate-owner overlay](duplicate-owner-values.yaml) disables
only `crypto.ingress.enabled`, `cryptohost.ingress.enabled` and
`cryptohostservice.ingress.enabled`. Chart-render tests verify that every other
rendered resource is unchanged. It is not wired into the live application or
the default chart values. Add it after existing values only as part of the
reviewed owning-release change. Do not repoint the entire umbrella to current
main merely to pick up this file. Retiring the obsolete resources also requires
explicit, scoped pruning through the approved owner path; self-healing alone
does not remove resources omitted from a render.

For the standalone `cryptohostservice` Helm release, the equivalent proposed
override is `ingress.enabled=false`, preserving its other release values.
Never apply that override to the retained `default` release.

Keep `korenet/korenet-cloud-wildcard` unchanged. NGINX selects an exact server
name before a wildcard ([server-name precedence](https://nginx.org/en/docs/http/server_names.html)).
The planner includes the wildcard in snapshot drift detection but does not
mutate it or mistake it for an exact-host duplicate. Actual competing exact-host
owners still stop the plan before any writes.

The ready, non-deleting pod `dex-dashboard-6987b9b8c9-jzndj` reported this DEX
container recovery image:

```text
korenetsacr.azurecr.io/dex-dashboard@sha256:7d882d5dff2c258aa8513efafdb397e44c22a1d90ee313760c5547b60b288a6e
```

Readiness is not proof of working M365 login. The rollout re-attests the recovery
digest against a ready container; never substitute the mutable baseline tag.
The [rollout handler](../../../Scripts/rb_crypto_browser_rollout_001.py) and
[declaration](../../../config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml) are
implemented locally and have executor dispatch/package tests. They have not
been verified in the deployed executor. Duplicate retirement, callback repair,
executor promotion and the crypto rollout remain unexecuted.

## Executor Prerequisites

The live runbook catalog queried on 2026-09-16 did not contain
`RB-CRYPTO-BROWSER-ROLLOUT-001`. Its local registration is not yet live.
Read-only authorization reviews in `akskoreneet` for
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa` returned:

| Operation | Allowed |
| --- | --- |
| get/update default Deployment dex-dashboard | No |
| get default Service dex-dashboard | No |
| list default Pods | Yes |
| list Ingresses across namespaces | Yes |
| create default Ingresses | Yes |
| update default Ingress crypto | No |
| delete default Ingress crypto-m365-auth | No |

The [RBAC proposal](executor-rbac.proposal.yaml) adds only named DEX deployment
get/update/watch, named Service get, get/update on the nine rollout ingresses,
and delete on the six new auth/API ingresses for rollback. It grants no root
ingress deletion, deployment deletion, secret access, wildcard permissions,
role management, or new create/list permissions. Its permission set is checked
against the rollout plan in the existing tests. It is a review artifact, not
applied RBAC, and is not included in the Helm templates or bootstrap workflow.

The pre-existing ingress create grant is namespace-wide: Kubernetes RBAC cannot
restrict create by resource name. The handler's fixed targets, signed parameters
and snapshot checks remain necessary; this proposal must not be described as
constraining that inherited grant. Recheck effective authorization after reviewed
provisioning. A denied permission must block rollout, not trigger a wider grant.

Before requesting the crypto execution signature, publish/promote an executor
artifact containing the handler, provision the reviewed RBAC and durable evidence
storage through the approved path, reconcile owner releases, and repair the two
callbacks. Then perform the executor dry-run against a fresh snapshot and
ready-container recovery digest. No executable request can be finalized from the
current stale snapshot or the undeployed local handler alone.

## Required Rollout Order

1. Build and review an immutable DEX image containing `/shared/korenet_auth.py`
   and the protected `/auth/ingress` endpoint. The old service-local adapter lacks
   the newer callback finalization flow and must not be used by this deployment.
2. Verify the existing stable session secret and M365 client credential references
   through approved secret management. The workload identity client ID is not
   automatically the interactive sign-in application's client ID.
3. Verify these HTTPS web callback registrations on the selected sign-in app:
   `https://crypto.korenet.cloud/auth/callback`,
   `https://cryptohost.korenet.cloud/auth/callback`, and
   `https://cryptohostservice.korenet.cloud/auth/callback`.
4. Verify the upgraded DEX service is ready and that unauthenticated `/auth/ingress`
   returns 401 with no redirect, not 404 or 200. M365 configuration must be present.
5. Review the live ingress host/path owners, including duplicate hosts in other
   namespaces. This template reuses existing root names: do not install it as a new
   Helm owner or force ownership adoption. Reconcile it through the approved current
   owner/execution path, preserving annotations not represented in this candidate.
   Nginx regex behavior is host-wide; review other paths on these same hosts.
6. Apply the reviewed ingress plan only after the image and identity prerequisites
   pass, using the existing signed runbook/confirmation controls. This repository
   change does not itself authorize live application or identity changes.
7. In a real browser, confirm login, callback, finalization, root navigation, refresh
   and logout on all three hosts. Confirm anonymous, forged and expired sessions
   cannot pass the gate. Confirm CryptoHost API bearer and operator rules remain intact.

Recovery must restore the exact captured ingress configuration and image rather
than deleting authentication. Keep a healthy adapter available while its ingresses
refer to `/auth/ingress`.

## Known Separate Issues

The baseline portal-auth test `test_patch_all_portals_auth_uses_full_admin_list_and_secret_ref`
fails on unchanged main because the configured admin list contains two additional
users. This change does not modify that list or resolve the policy discrepancy.
The broader ingress health audit remains separate from this three-host repair.