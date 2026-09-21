# KoreVaults-Based KYC Upgrade

KoreVaults is the portal base for the KYC upgrade. The dashboard exposes an authenticated
`/kyc` workspace launch and a read-only `/api/kyc-workspace` integration descriptor.

## Configuration

Set `KOREVAULTS_KYC_ORIGIN` to the approved HTTPS origin serving KoreKYC. Leave it unset
until that service is deployed and accepted. There is no guessed production URL.
Only an origin on the default HTTPS port is accepted; credentials, paths, query
parameters, fragments, control characters and backslashes fail closed.

The existing shared dashboard authentication runs first. A user session is also required
by the workspace blueprint. The destination performs its own delegated OIDC login;
no dashboard cookie, bearer token, applicant data or financial vault identifier is
forwarded. Matching identity-provider registration can provide SSO but is not configured
by this source change. Browser referrer transmission and response caching are disabled.

Valid UUID `X-Correlation-ID` request headers are preserved on responses. Missing or
malformed values receive a generated UUID; blueprint JSON errors and the integration
descriptor include the same value. Early responses from the shared authentication
middleware retain their body and receive the trace header. Correlation is not appended
to the external launch URL, and no cross-origin trace continuity is claimed.

## Ownership Boundary

- KoreVaults owns the entry point and surrounding portal navigation.
- KoreKYC owns consent, captured evidence, review, retention and verification sessions.
- Financial vault balances, ledger state, transfers, keys and MCP tool grants are unchanged.
- No KYC evidence has been migrated into KoreVaults storage by this integration.
- Deployment, native-device validation and production biometric-provider acceptance
  are not claimed by a working launch route.

## Verification

### Internal Acceptance Handoff

Repository inspection on 2026-09-18 establishes the following configuration
requirements, not live deployment state. The planning record remains
[PREPARATION_ONLY](../../apps/korekyc/config/internal-deployment-handoff.json).
No identity registration, permission change, hosting target or execution approval
is inferred from the dashboard's existing configuration.

| Area | Source evidence | Required before live acceptance |
| --- | --- | --- |
| Portal host | [k8s.yaml](k8s.yaml) declares default/vault-dashboard and vault.korenet.cloud | Verify actual ingress owner, current image and authenticated session behavior |
| Portal image | Manifest uses vault-dashboard:latest | Resolve a reviewed immutable image containing the KYC launcher; do not treat the tag as provenance |
| Workload identity | Manifest contains a WORKLOAD_IDENTITY_CLIENT_ID placeholder | Verify its actual binding; a service identity is not a delegated browser client |
| KYC destination | Planning record recommends https://onboarding.korenet.cloud with originApproved=false | Approve target and internal-access policy, then verify DNS/TLS/ingress; do not set the launcher origin yet |
| Delegated login | [API verifier](../../apps/korekyc/server/app.mjs) requires RS256, configured issuer/audience/tenant, delegated scope and Kyc.Applicant or Kyc.Reviewer | Supply approved client/tenant/audience/JWKS references and test applicant/reviewer identities; do not reuse portal cookies or app-only tokens |
| API permission | [Runtime configuration](../../apps/korekyc/server/index.mjs) defaults KYC_API_SCOPE to Kyc.Access | Confirm the delegated permission and requested OIDC scope agree; a default string is not an existing permission grant |
| Persistent data | Minimal KYC image runs as 65532:65532 and uses single-instance SQLite | Select compatible persistent storage, mount permissions, key custody and backup ownership; local Docker-volume tests do not verify a production driver |
| Update strategy | Dashboard manifest allows maxSurge: 1 with RollingUpdate | Do not copy this to SQLite KYC: prevent overlapping writers during replacement and review downtime/rollback behavior |
| Privacy and audit | KYC handoff leaves notice, retention and Service Bus inputs null | Obtain approved synthetic-test policy and verify authenticated audit delivery; no real customer capture yet |

The [local verification receipt](../../apps/korekyc/release/container-verification.json)
and [security review](../../apps/korekyc/release/container-hardening-review.md) are
engineering evidence only. They do not establish live identity, network, storage
or vendor readiness. The deployment handoff deliberately leaves the registry
image digest unresolved: a local Docker image ID is not a published image reference.

Next operator input is the intended internal-acceptance environment and approved
delegated identity references (identifiers only, never credentials). Read-only
environment discovery may establish existing bindings; registration, role grants,
publication and deployment require their respective approval paths. Keep provider
processing and optional downstream fan-out disabled for this initial scope.

### Host Ownership Check (2026-09-18)

Read-only ingress metadata from context `akskoreneet`, retrieved at
`2026-09-18T13:19:53.0181251Z`, shows:

| Host/path | Namespace/ingress | Class | Backend |
| --- | --- | --- | --- |
| kyc.korenet.cloud / | default/omega30-kyc-intelligence | nginx | omega30-kyc-intelligence:80 |
| vault.korenet.cloud / | default/vault-dashboard | nginx | vault-dashboard:80 |

Source ingress identities: omega30-kyc-intelligence UID
`7b5fae0b-0931-4259-b4d3-7531fdae881d`, resourceVersion `980315289`;
vault-dashboard UID `957f7d45-c220-480f-9223-e4c7ba2d215c`,
resourceVersion `965713998`. Confidence is high for declared routing in this
snapshot, not actual controller selection, DNS/TLS validity or service health.

The original `https://kyc.korenet.cloud` proposal is BLOCKED for a new KoreKYC
deployment: it is already assigned to another service. Do not create another
ingress for it, replace its backend or apply the original launcher/callback
settings. It is retained here as historical intent, not an available host.
Obtain an approved unused origin or an explicit reviewed coexistence/migration
plan before preparing executable configuration. The current handoff recommends
onboarding.korenet.cloud for planning only; no alternative is approved or provisioned.

The earlier reported duplicate vault hostname claim was not reproduced in this
snapshot: only one exact vault.korenet.cloud rule was returned. This does not
exclude wildcard routes or prove which ingress controller serves a request.
No live routes, identities or permissions were changed.

### Existing KYC Service Compatibility (2026-09-18)

Scope: repository source inspection only. The live ingress points to
omega30-kyc-intelligence, but this inspection does not establish that the deployed
image matches these source files or that authenticated live requests succeed.

The existing service is complementary lifecycle intelligence, not a drop-in
replacement for the KoreKYC applicant workspace or biometric gateway:

- [Models](../omega30/kyc-intelligence/kyc/models.py) accept opaque customer
  references, risk ratings, review-age metadata, document types/expiry and EDD
  trigger labels. They explicitly exclude document contents and identity images.
- [Handlers](../omega30/kyc-intelligence/kyc/app.py) analyze snapshots through
  /api/v1/kyc/analyze, /cases, /reviews and /edd; /report fetches an upstream
  snapshot. Some handlers persist reports and emit events, so no live request
  was made merely to test compatibility, including the GET report route.
- [Report engine](../omega30/kyc-intelligence/kyc/engine.py) computes `clear` as
  all case assessments having lifecycle status OK. This is not biometric approval,
  identity verification, documentary authenticity or account activation.
- [KoreKYC gateway contract](../../apps/korekyc/docs/verification-contract.md)
  instead requires create_session/poll_session operations, exact tenant/case/revision/
  evidence/consent binding, explicit liveness and face-match results, and distinct
  hashed report references. The inspected Omega30 report model does not provide
  that response shape. Do not configure it as KYC_VERIFICATION_ENDPOINT.

Recommendation (source-backed, not an implemented integration): keep the existing
service and its protected hostname intact; host the applicant workspace at a
separately approved origin. A later reviewed adapter could submit minimal lifecycle
metadata to Omega30, but only with established field provenance, tenant isolation,
authentication, authorization, retention and audited delivery. Do not derive missing
risk ratings, EDD results, review dates or document expiry from assumptions, and do
not send raw profiles, photos, ID numbers or document contents through that adapter.
An approved migration is an alternative, not implied by the name KoreKYC.

Confidence is high for the inspected field/handler incompatibility; actual deployed
capabilities remain unverified. No adapter, gateway configuration, hostname change,
permission grant or live analysis submission was made. The current blocker remains
an approved workspace origin and delegated identity configuration.

### Candidate Origins: Decision Pending (2026-09-18)

Read-only context `akskoreneet` inspection at
`2026-09-18T13:36:51.1665483Z`, followed by independent exact-field matching,
found no exact ingress rules for `onboarding.korenet.cloud` or
`korekyc.korenet.cloud`. However, `korenet/korenet-cloud-wildcard` declares
`*.korenet.cloud` with class nginx: / routes to korenet-portal:80, while /api,
/health and /swagger route to korenet-akskoreneet-korenet-api:8080.

This was a routing inventory, not a hostname-availability assertion. DNS records,
external gateways, other clusters, certificate coverage and actual controller
selection were not checked in that inventory. A page returned at either candidate could belong to
the wildcard backend and must not be reported as KoreKYC deployment success.
Confidence is high for the exact-rule comparison in this snapshot; availability
and end-to-end route ownership remain unknown.

Recommendation for owner review: `https://onboarding.korenet.cloud`, with
`https://korekyc.korenet.cloud` as an alternative. The planning record now uses
the recommended onboarding origin and aligned launcher/callback/CORS examples,
with `originApproved: false`. This is a non-executing draft, not an owner approval.
Neither origin has been reserved, registered as an OIDC callback or provisioned
by this work. Preserve the existing kyc.korenet.cloud lifecycle-intelligence service.
Do not apply the draft settings until destination and execution requirements are met.

After selection, verify DNS ownership and TLS, review wildcard/exact-route
precedence for every required path, establish restricted internal access, and
resolve delegated identity/redirect references before preparing a rollout.
Any readiness probe must verify application identity and authenticated behavior,
not just HTTP 200. No route, DNS record, certificate or permission was changed.

### Candidate Transport Evidence (2026-09-18)

Read-only probes of onboarding.korenet.cloud produced the following observations:

| Source | Observed UTC | Result |
| --- | --- | --- |
| Resolve-DnsName A lookup | 2026-09-18T13:46:47.6311291Z | 172.191.98.135 |
| curl HTTPS HEAD /, no credentials or redirects | Same probe sequence | HTTP 405; remote IP 172.191.98.135; ssl_verify_result=0 |
| Independent .NET SslStream handshake with default certificate validation | 2026-09-18T13:47:29.8694215Z | TLS 1.3 authenticated; remote endpoint 172.191.98.135:443 |

The HEAD request carried correlationId
`8e911430-4767-4e0d-90ec-8707d7a48bdc`. The TLS certificate subject was
`CN=*.korenet.cloud`, issuer `CN=GoDaddy TLS Intermediate CA DV - R1v1, O=GoDaddy.com, C=US`,
with expiry `2027-02-14T15:40:08.0000000Z`. Neither probe disabled certificate
validation. Confidence is high for observed transport reachability and certificate
validation from this machine at those times, not for global DNS consistency.

HTTP 405 is a method rejection, not a KoreKYC health result or proof of an outage.
The certificate and address are consistent with shared infrastructure, but do not
identify the selected ingress/backend. No response body, login, secret, customer
record or state-changing application endpoint was requested. No TLS/application
probe of korekyc.korenet.cloud is represented by these results.

This resolves only the candidate's observed DNS resolution and TLS handshake.
Authoritative DNS ownership, exact routing, internal access, delegated identity,
callback registration and KoreKYC application acceptance remain unresolved.
The origin remains a recommendation awaiting approval. A subsequent planning-only
update aligned the proposal settings to onboarding.korenet.cloud; no live resources
were changed and none of the acceptance flags were promoted. Executable deployment
preparation still requires destination approval and approved identity references,
not additional local storage drills.

### Identity Reuse Assessment (2026-09-18)

Read-only metadata from `akskoreneet`, deployment `default/vault-dashboard`, at
`2026-09-18T14:41:47.4924848Z` identified UID
`e8f86cb3-4a21-4092-ac42-ec96b7151025`, resourceVersion `1132384111`.
The named vault-dashboard container references `korenet-portal-auth` keys
AZURE_CLIENT_ID, AZURE_TENANT_ID and AZURE_CLIENT_SECRET. Only reference names
were retrieved; no values or secret contents were read. The deployment's explicit
serviceAccountName field was empty in this projection. This does not establish
the pod's effective identity, any registration permissions or successful sign-in.

In the repository [portal auth implementation](korenet_auth.py),
_build_msal_app constructs a ConfidentialClientApplication with a client credential;
_get_m365_scopes requests Microsoft Graph User.Read. In contrast,
[KoreKYC browser authentication](../../apps/korekyc/src/auth.ts) uses its separately
configured public client, and the [KoreKYC API](../../apps/korekyc/server/app.mjs)
requires the configured API audience, tenant, delegated scope and allowed roles.
The inspected portal references do not prove that these KoreKYC requirements exist.
Confidence is high for the source and reference metadata, not live identity validity
or source/image parity. No reuse or new identity registration is authorized here.

Required non-secret evidence from the identity owner or authorized registration
inspection: tenant and issuer/JWKS metadata; public-client application ID; API
audience and exposed delegated scope; allowed SPA/native redirect URIs; consent
and role-assignment evidence for applicant and independent reviewer test accounts.
Distinguish server Workload Identity used for audit/provider access from browser
delegated sign-in. Never copy a client secret into the PWA/APK or infer a public
client from a service principal or a successful redirect.

All KYC identity values remain null in the preparation-only handoff. No Graph
User.Read token, portal cookie or application-only token should be substituted
for a delegated KoreKYC API token. Live discovery is incomplete until appropriate
registration metadata is available; secret extraction is not the next step.

### Registration Discovery Follow-up (2026-09-18)

An existing cached delegated Graph sign-in was restored without requesting new
scopes. The session tenant was pinned to
`c44685be-fd01-4433-a3b6-c46d3e11b82c`. No credentials were displayed or read.

At `2026-09-18T14:46:41.0995211Z`, GET /v1.0/applications with display-name
prefixes KoreKYC, Kore KYC, KYC and KoreVaults returned no matching registrations.
A separate metadata enumeration completed pagination at
`2026-09-18T14:47:16.8203610Z` and found no tenant-owned application matching any
of the following criteria:

- Display name containing KYC, case-insensitive.
- Exposed delegated scope exactly Kyc.Access.
- Role value exactly Kyc.Applicant or Kyc.Reviewer.
- SPA, native or web redirect URI exactly
  https://onboarding.korenet.cloud/auth/callback,
  cloud.korenet.korekyc://callback or https://kyc.korenet.cloud/auth/callback.

The selected Graph fields were id, appId, displayName, identifierUris, spa,
publicClient, web, api and appRoles. Password/key credentials, user records,
consent grants and role assignments were not queried. Only matching metadata
was returned to the transcript, not unrelated tenant applications.

Verified finding: no matching tenant-owned registration was discovered by these
queries. Confidence is high for this scoped snapshot, not for a global claim
that no usable identity exists. Enterprise service principals for externally
owned applications, different callback/scope naming and later changes are outside
this finding. A live successful sign-in was not attempted.

Next step is an identity-owner decision: supply a specific existing public-client
and API registration for review, or approve preparation of new registration
requirements. Creating applications, exposing permissions, changing callbacks,
granting consent and assigning applicant/reviewer roles remain unperformed.
The discovered tenant is evidence, not automatic approval to populate the KYC
configuration. No handoff identity input or live resource was changed.

### Local Launcher Command

Run the isolated Flask tests:

```powershell
uv run --isolated --no-project --python 3.11 --with pytest --with flask python -m pytest services/vault-dashboard/tests/test_kyc_workspace.py --noconftest -o addopts= -q
```

These tests verify authentication, missing configuration, pinned destinations and no
identity leakage. They do not call a live KYC service. The dashboard Dockerfile's
`COPY . .` includes the workspace module in its existing image build.