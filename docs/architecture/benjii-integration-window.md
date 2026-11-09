# Benjii Prime Integration Window

## Implemented Path

The Inspector Gadget window signs users in with MSAL and sends delegated Entra
access tokens, not browser-held LICK secrets. Its API exposes:

- `GET /api/v1/integration/benjii-prime/status`: correlated read-only observations
  of Prime status, VectorMesh stats, presence and control-plane bindings.
- `POST /api/v1/integration/benjii-prime/plan`: forwards a planning objective to
  the canonical `/api/v1/prime/orchestrate` endpoint. It accepts only matching
  correlated SHADOW plan evidence and never represents planning as execution.

The legacy `general-benjii/execute` route remains for compatibility. The aggregate
status endpoint now reads Benjii status instead of submitting an empty plan.
Unmeasured readiness is null. Unavailable components have no synthesized evidence.
Control-plane binding declarations are not proof of successful delivery.

## Human Authentication

Configure these public frontend build values from the reviewed Entra application:

| Setting | Required value |
| --- | --- |
| `VITE_BENJII_TENANT_ID` | Approved tenant UUID |
| `VITE_BENJII_CLIENT_ID` | Public-client application UUID |
| `VITE_BENJII_USER_SCOPE` | Approved delegated API scope URI |
| `VITE_API_URL` | Trusted Inspector Gadget API base ending in `/api/v1` |

Register the actual frontend origin as a SPA redirect URI. No client secret is
used by the browser. MSAL keeps tokens in memory; reload requires sign-in again.

Configure the server's existing Entra app roles and scope, without inventing or
automatically granting permissions:

| Configuration key | Purpose |
| --- | --- |
| `Benjii:BrowserAuthentication:TenantId` | Validated Entra tenant |
| `Benjii:BrowserAuthentication:Audience` | This API's access-token audience |
| `Benjii:BrowserAuthentication:ReadRole` | Required status-reading app role |
| `Benjii:BrowserAuthentication:PlanRole` | Required planning app role |
| `Benjii:BrowserAuthentication:DelegatedScope` | Required token `scp` value |
| `Benjii:ControlPlaneEndpoint` | Trusted canonical Benjii service base URL |

Environment variables use the corresponding double-underscore configuration
names. The server validates issuer, audience, signature and lifetime, then checks
tenant, object identity, delegated scope and the route-specific role. App-only
tokens do not qualify. Missing configuration or signer fails closed.

Only after validation does the two-route middleware generate a server-side LICK
signature and rewind the body. The original LICK middleware and authorization
filter still verify it. No unrelated route receives automatic signing, and no
existing LICK key is sent to the browser. Authentication failures are correlated,
sanitized and routed to `korenet-vault-errors`; failed error delivery is explicit.

## Service Identity Is Separate

Benjii's Q.U.E.S.T. middleware requires a trusted fleet JWT, per-agent LICK
signature over `timestamp.nonce.sha256(body)`, nonce and valid KoreID for protected
upstream paths. A human Entra token is not that fleet credential. Do not relay it
under a mismatched audience or disable Q.U.E.S.T. enforcement.

The adapter does not yet acquire this separate approved service identity.
Planning and VectorMesh stats therefore remain unavailable when Q.U.E.S.T.
requires it and no authorized outbound handler is provisioned. Prime status,
presence and bindings are read-only exceptions in the inspected upstream source.
Production activation requires the reviewed service-identity transport, deployed
authentication configuration and a governed rollout, not just a local build.

## Teams, Memory And Publication Acceptance

The window reports Teams round-trip state as `NOT_VERIFIED`. A live proof must
link an outbound Teams message, inbound webhook/activity, authenticated routing,
memory/awareness handling and the returned response under one correlation chain.
The cancelled subscription read is not evidence of active or missing subscriptions.

All 53 source-registry agent identities have local ZIP coverage and personal/team
scopes, but these checks do not establish tenant installation, current catalog
version, Foundry deployment, plugin authorization or execution readiness. No
tenant-wide publish/install or Foundry mutation occurred in this implementation.

## Validation And Remaining Risk

The focused C# integration and browser-authentication suites pass 42 tests. The
frontend type-check and production build pass. Security tests reject wrong-tenant,
wrong-role, missing-scope, app-only and unvalidated identities, and preserve body
and signing isolation. Earlier browser checks covered sanitized failures and
malformed results; the latest authenticated UI still requires configured live
sign-in and a fresh browser acceptance run.

Compatible runtime dependency repairs removed high/critical runtime findings
from the recorded lockfile audit. Two moderate router advisories remain and
require a separately tested React Router 7 migration. Development dependencies
also have unresolved advisories. This is not a security-clear production release.