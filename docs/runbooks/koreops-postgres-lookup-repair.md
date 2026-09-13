# KoreOps PostgreSQL Lookup Repair

Status as of 12 September 2026: the executor connection repair is deployed;
KoreOps application rollout remains pending. No payments, account mappings,
database rows or escrow contracts were changed. The NV Group posting outcome
remains unverified. Earlier verification sections below are historical snapshots.

## Credential Lifecycle Follow-Up

### Cross-Integration Evidence

This release enhances the KoreOps read-only integration, not every database or
control plane in the estate. Source declarations and synthetic tests do not prove
live connectivity. Missing or unknown evidence must not render as a healthy chart.

| Surface | Evidence and current boundary | Required live verification |
| --- | --- | --- |
| MCP/API routes | All five tools tested through the actual MCP SDK against a synthetic backend; GET-only, bearer forwarding, correlation and slash-containing KoreID preserved | Authenticated lookup against intended backend, with token omitted from outputs |
| Shared health | Legacy MCP routes retained; `/health/live` and `/health/ready` aliases tested; backend and MCP startup probes use liveness | CSI startup, backend readiness, ready/updated replicas and rollback |
| Azure PostgreSQL | Npgsql-only backend, TLS verification, read-only sessions; schema compatibility previously checked | Actual deployed database identity, role permissions and tenant isolation |
| Key Vault/CSI storage | Pinned renewal and create-only binding contracts tested; JWT/AES retained | Fresh bearer expiry, identity access, mounted versions and retained-data decryption |
| Hub/AI tool discovery | `.vscode/mcp.json` declares `koreops-mcp`; local SDK catalog equals the five configured tools | Authorized hub/client discovery and invocation; no new agent grants in this release |
| Fleet/master control planes | `config/fleet/quantum-sovereign-mesh-topology.option3.yaml` declares KoreOps; shared product fabric links CRM and KoreTradeX to KoreOps | Correlated live reads from actual consumers; declarations are not execution evidence |
| EventBus/Teams signals | Existing bounded error publication and outer runbook audit/Teams routing retained | Confirm receipt and fan-out delivery using one correlation; no financial event replay |
| Watchdog/monitoring | Local watchdog deliberately excludes cluster-hosted servers; Kubernetes probes own these workloads | Confirm cluster monitoring receives readiness failures; do not add local docker restart rules |
| Search indexes/panels/charts | No index refresh, panel deployment, or tenant-wide search validation performed | Source-linked results, unavailable-vs-zero rendering, tenant boundaries and timestamp freshness |
| Build/security | UUID 11.1.1 minimum, patched qs override, runtime uses builder-generated dependency lock via npm ci | Rebuild and audit exact release image; installed-package audit is not an SBOM or full image scan |

Rollout completion must include Deployment and Publication Verification Reports,
Search Catalog/Index/Result reports, and Platform Replacement Verification where
applicable under the shared fleet contract. Until supplied and validated, these
reports are MISSING or UNKNOWN, not PASS. No background monitor is claimed to be
running merely because source wiring or a probe exists.

The executor rollout for correlation `6b96019e-afa2-4cd3-975b-d793566ad21d`
completed with image digest
`a55580df05727377006a07880a5301d059fabf2024c24c0a4eb9a49a79a89de1`:
two desired/updated/ready/available replicas and observed generation 664.
Both KoreOps runbooks were subsequently confirmed executable in the live catalog.
The previously issued bearer expired at `2026-09-12T20:16:41Z`; do not reprovision
JWT/AES keys merely to renew that token.

The following lifecycle extensions are local source changes, not deployed:

- Credential runbook intent `RENEW_KOREOPS_BEARER_ONLY` requires `renewal` with
  the original `issuanceId`, `jwtVersion` and `aesVersion`. All are version-pinned
  metadata, never values. It reads only the exact JWT secret version, verifies
  enabled/owner/purpose/issuance/validity/key format, and writes only a new bearer
  under a unique name. AES is not read or written; the supplied version is retained.
- The receipt supplies `bindingReferences` containing original backend pins and
  the new `bearerId`/`bearerVersion`. The rollout runbook's `bindings` phase creates
  the two canonical SecretProviderClasses, accepts only exact preexisting specs,
  and never patches/deletes bindings or changes workloads. Dry-run all missing
  objects first; reconcile attempted names after any ambiguous create failure.
- Backend/MCP requests using `mountCredentialBindings: true` must now include
  `bindingReferences`. Full specs, including object versions and aliases, are
  checked before mount. MCP can replace its dedicated mount only when it matches
  the prior bearer reference exactly and is not shared by other containers.
  UID/resourceVersion/template guards and independent rollback remain intact.

Release order: review/build/deploy the updated executor; publish verified application
images; renew bearer shortly before use; install pinned bindings; deploy backend;
deploy MCP; verify authenticated read-only lookup and audit delivery. Each live
operation needs its own exact signed parameters and confirmation. No RBAC grants
are added. Binding creation alone does not verify Key Vault access, token validity,
CSI mirroring, database identity or bank posting.

## Changes

- Standalone KoreOps uses Npgsql only. The actual parsed host must end in
  `.postgres.database.azure.com`; a database name is mandatory. MSSQL and
  non-Azure endpoints fail closed. TLS uses VerifyFull, connection and command
  timeouts are five seconds, and query sessions default to read-only.
- PostgreSQL readiness checks the columns needed by all five MCP tools.
  Liveness is independent of database availability.
- Searches no longer exclude pending/failed transactions. Database failures
  propagate as correlated HTTP 503 responses instead of empty search results.
- KoreID query routing supports slash-containing references without weakening
  the existing MCP path-parameter validation. The legacy backend route remains.
- MCP readiness checks backend readiness; tool error publication is bounded.
  The candidate URL is the dedicated internal service
  `http://koreops-readonly.korenet-copilot.svc.cluster.local:8080`.
- Prepared backend resources create no public ingress or RBAC grants. An ingress
  NetworkPolicy permits only same-namespace `app=mcp-koreops` pods on TCP 8080.
  Existing cluster policies and enforcement must be checked before rollout.
- The MCP strategic patches preserve existing identity, ingress, replica count,
  sidecars and unrelated configuration, and add explicit bearer-secret wiring.
- Earlier candidate edits to the public backend chart were removed. Concurrent
  Graph configuration changes were preserved; they are outside this repair.

## Local Verification

```powershell
npm --prefix Tools/mcp-koreops-server test
npm --prefix Tools/mcp-koreops-server run lint
& 'C:/Program Files/dotnet/dotnet.exe' test KoreOps.Module.Tests/KoreOps.Module.Tests.csproj --verbosity quiet --tl:off
```

MCP tests include a real local process and MCP SDK handshake against an unavailable
upstream. They verify a correlated error result, readiness 503 and liveness 200.
PostgreSQL policy tests are offline; they do not prove live database access.

### Verified on 12 September 2026

- Backend suite: 13 passing tests, including an isolated actual-host HTTP test
  with a newly generated test key. Missing, malformed, expired, wrong-issuer and
  wrong-audience tokens return 401 with correlation headers.
- Local backend image `korenet/koreops-module:local-postgres-repair` builds with
  the Dockerfile-specific narrow context and runs as UID 1654.
- `KoreOps.Module.Tests/container-smoke.sh` passed inside that image with
  networking disabled and a read-only filesystem: liveness 200, readiness 503,
  missing/malformed authentication 401, and missing/MSSQL configuration rejected.
  Run the script through a bounded timeout and supply only a freshly generated
  test signing key. It must never receive production credentials.
- Approved PostgreSQL metadata query, correlation
  `12cb935e-52fc-4ccf-a564-4a8d53f37046`, identified the connected database as
  `korenet_fabric`. The public lookup/sync tables exist, but
  `public.transactions.sender_bic` does not. The lookup now returns null for that
  unavailable field and explicitly uses the verified public schema. No sender
  identity is inferred. The exact revised lookup SQL executed successfully using
  a deliberately nonexistent nonpayment reference.
- This verifies compatibility with the connected database, not the deployed
  backend's secret binding, bank connectivity, tenant isolation or NV Group credit.

### Release Scope Blocker

Inspection of `Tools/runbook-executor/src/index.ts` and
`Scripts/rb_mcp_fleet_digest_rollout_001.py` established that
`RB-MCP-FLEET-DIGEST-ROLLOUT-001` requires its fixed fleet of 17 names and does not
include KoreOps. It changes images only, not backend URLs, probes or affinity.
Do not use it to claim this repair is deployable.

`RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001` can promote an immutable umbrella revision,
but the backend chart currently defaults to the general KoreNet API image. Its
ingress source forwards all paths. Authenticated live route usage has not been
verified, so replacing that image could break unrelated callers.

The owner approved preparation of the dedicated internal-only backend and narrowly
scoped MCP rollout on 12 September 2026. That preparation is now in
`deploy/k8s/koreops-readonly`. Approval did not execute a runbook or change a grant.
The owner subsequently requested credential wiring and a runbook. The scoped
executor contract is now implemented and registered in local source as
`RB-KOREOPS-READONLY-ROLLOUT-001`. It is not yet registered in the running executor
until the reviewed executor image is built and deployed.

### Live Reference Preflight, 12 September 2026

Read-only checks used context `akskoreneet`, namespace `korenet-copilot`.
No secret values were read, decoded or printed.

- `mcp-koreops` still uses image
  `korenetsacr.azurecr.io/mcp/koreops:1.0.0-20260721-mcpfleet` and service account
  `mcp-readonly-sa`. That account has a Workload Identity client-ID annotation;
  effective Azure permissions and federation were not verified by this metadata check.
- Its sole explicit environment setting is `KOREOPS_API_URL`. Its imported
  `mcp-readonly-config` contains only `HEALTH_PORT`, `MCP_HTTP_ENABLED` and
  `SERVICE_BUS_NAMESPACE_FQDN`. No backend bearer credential is wired through
  these declared sources. Image defaults and admission-injected values were not inspected.
- Existing deployment references include `mcp-postgres-db/POSTGRES_CONNECTION_STRING`,
  `korenet-api-jwt/jwt-secret` and
  `mcp-bus-secrets/BOND_SERVICEBUS_CONNECTION_STRING`. These are discovery candidates,
  not approved release bindings: contents, database identity, read privileges,
  JWT compatibility, expiry and scope remain unverified.
- CSI metadata declares Key Vault `koreconfigsa` references including
  `globalpipelines-secrets/KORENET_PG_CONNECTION_STRING` and
  `korenet-api-jwt/jwt-secret`. A declaration alone does not prove successful sync
  or authorize reusing another service's credentials. Do not copy secret values.
- Label and exact-name queries found no `koreops-readonly` Deployment, Service
  or NetworkPolicy in this namespace at inspection time.
- Refreshed `runbooks_listRegistered` output contains no KoreOps-specific entry.
  The existing MCP fleet entry still advertises the fixed fleet image rollout;
  its inspected implementation excludes KoreOps and has no configuration patch support.

That preflight preceded the local implementation described below. No live
registration, role grant or execution was performed. Local source registration
does not prove the running executor can dispatch the operation.

## Implemented Scoped Runbook

### Dedicated Credential Issuance

The owner requested new credentials as needed. Local source now registers
`RB-KOREOPS-CREDENTIAL-PROVISION-001` with its specification at
`config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml` and handler at
`Tools/runbook-executor/src/koreopsCredentialRunbook.ts`.

It defaults to a plan-only dry-run with no Key Vault access or credential generation.
With separately confirmed, signed execution it uses DefaultAzureCredential to create
fresh, uniquely named objects in `koreconfigsa`: a dedicated 64-byte-random JWT key,
a 32-byte-random AES-256 key, and a scoped HS256 MCP token with an explicit expiry.
The token lifetime is 15-1440 minutes (60 by default). No shared key or database
credential is accepted as a mutation target. Output contains only references,
versions, expiry, generated binding manifests and recovery metadata, never values.

Each issuance is tagged by correlation and unique issuance ID. Existing correlation
tags refuse another issuance; partial/ambiguous failures retain attempted names for
reconciliation. This is not an atomic distributed lock: serialize issuance per
correlation and never blindly retry after a lost response. New names prevent an
issuance from replacing shared keys. Do not expire/delete AES keys needed for old
ciphertext. There is no automatic token renewal or encryption-key migration.

The receipt prepares two version-pinned Azure SecretProviderClass manifests using
the previously observed `mcp-readonly-sa` identity: backend JWT/AES only and MCP
bearer only. Identity access must be reverified before applying them. Binding
manifests are **not applied** by the provisioning operation.

After the exact generated bindings are applied through an approved deployment path,
use `mountCredentialBindings: true` on the rollout with the returned JWT/encryption/
bearer references. The handler checks binding namespace, provider, vault, tenant,
identity and mirrored keys, adds only its dedicated CSI volume/mount and preserves
existing mounts. With CSI enabled, mirror secrets may not exist until pods mount
the volume; readiness must fail if CSI cannot supply them. Existing PostgreSQL and
Service Bus references are still checked for nonempty presence before mutation.
The prepared rendering chart remains the existing-reference path; the executor's
CSI option is the path for newly provisioned keys.

KoreOps startup now rejects absent, malformed or non-256-bit encryption keys. This
prevents the shared EncryptionService from silently generating or resizing a key.
No shared encryption implementation or historical ciphertext was modified.

Latest checks: 25 backend tests and 22 credential/rollout tests pass; executor
typecheck, production lint and editor diagnostics pass (pre-existing TypeScript
lint-version warning only). Fresh live registry inspection on 12 September 2026
found neither KoreOps runbook ID. **No real credentials have been generated or
stored, no CSI binding applied, and no workload deployed by this work.** The
reviewed executor image must be deployed before live credential creation can be
requested through its exact confirmation phrase and signed approval envelope.

Specification: `config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml`.
Handler: `Tools/runbook-executor/src/koreopsReadonlyRunbook.ts`.
The handler is wired into the existing executor registry and dispatch path;
the specification is included in full/overlay images and the context stager.

Parameters are strict: `phase` (`backend` or `mcp`), `sourceCommit`,
`expectedMcpImage`, `backendImage`, `mcpImage`, `serviceAccountName`
(exactly `mcp-readonly-sa`), `credentials`, `executionIntentObject`, and optional
`execute` (default false). Intent is exactly:

```json
{
  "runbookId": "RB-KOREOPS-READONLY-ROLLOUT-001",
  "requestedAction": "DEPLOY_INTERNAL_KOREOPS",
  "movesMoney": false
}
```

`credentials` contains `postgres`, `jwt`, `serviceBus`, `encryption` and `bearer`,
each with only `name` and `key`. The first four wire the backend environment;
`bearer` wires the MCP `API_TOKEN`. Preflight requests only a nonempty/empty marker
for each existing key. It does not return, decode, copy, create, rotate or validate
the credential value. Missing or inaccessible references block both phases before
mutation. Actual encryption and bearer credentials remain unprovisioned by this
work; JWT compatibility/expiry and Azure PostgreSQL database identity must still
be validated by the approved operator process.

Both phases require the existing signed approval, exact confirmation, PNR and audit
gates. Dry-run performs Kubernetes server validation; it does not deploy. The
source SHA is signed input/provenance metadata, not independent image attestation.

Backend creates policy first and refuses any preexisting target. An ambiguous
creation failure reports all attempted resources for operator reconciliation and
does not delete them automatically. MCP patches are UID/resourceVersion-guarded
JSON patches, preserving unrelated fields, and restore original template and
affinity independently only if current specs still match the candidate. Conflicts
are reported rather than overwritten. Restored specs do not assert baseline health.

Verification: 16 focused runbook tests pass; executor typecheck and production-file
lint pass (existing TypeScript-eslint version compatibility warning remains).
Stager syntax and specification/image packaging tests pass. No live run was made.

Before execution, verify effective Kubernetes permissions. No RBAC grant was added:
Kubernetes cannot name-restrict `create` via `resourceNames`, so blindly adding a
namespace-wide create permission would exceed the stated narrow scope.

## Prepared Two-Phase Package

This chart is a rendering utility, **not a Helm installation**. In particular, the
MCP phase contains partial strategic-merge patches, not complete resources.
Never run `helm install`, `helm upgrade`, or `kubectl apply` on MCP phase output.

All inputs are metadata/references, never secret values. Supply a reviewed values
file outside this document with:

| Input | Requirement |
| --- | --- |
| `backend.image` | Published `korenetsacr.azurecr.io/koreops-module@sha256:...` |
| `backend.serviceAccountName` | Existing approved identity in `korenet-copilot` |
| `backend.secrets.postgres.name/key` | Existing Key Vault-backed Npgsql credential for intended Azure PostgreSQL database |
| `backend.secrets.jwt.name/key` | Existing backend JWT verification secret |
| `backend.secrets.serviceBus.name/key` | Existing Azure Service Bus credential, audit/observability scope |
| `backend.secrets.encryption.name/key` | Existing valid base64 AES key, no generated fallback permitted |
| `mcp.image` | Published `korenetsacr.azurecr.io/mcp/koreops@sha256:...` |
| `mcp.bearerSecret.name/key` | Existing valid backend-audience bearer token; verify expiry and rotation ownership |

Secret references must exist in the namespace and resolve through the approved
Key Vault integration. No Secret, ServiceAccount, Role or RoleBinding is created.
Rendering verifies image format, not registry existence, signature or provenance.

```powershell
helm template koreops-preparation deploy/k8s/koreops-readonly --namespace korenet-copilot -f $reviewedValuesFile --set-string phase=backend
helm template koreops-preparation deploy/k8s/koreops-readonly --namespace korenet-copilot -f $reviewedValuesFile --set-string phase=mcp
```

Backend output: Deployment, ClusterIP Service and NetworkPolicy, all named
`koreops-readonly`, scoped to `korenet-copilot`. MCP output: strategic patches for
Deployment and Service `mcp-koreops` only. The URL, image, bearer reference and probe
change belong in one deployment patch. Null `value`/`valueFrom` fields remove
conflicting legacy env sources while preserving unrelated entries.

Seven executable render tests verify both phases, fixed resource names, absence of
public resources/grants, immutable images and refusal of missing references or the
wrong namespace. Test fixtures use synthetic digests solely for offline validation.

## Execution and Rollback Contract

The operator-approved executor must:

1. Bind reviewed source SHA, real image digests, rendered artifact hashes, inputs
  and correlation ID into the approval; capture old MCP image and configuration
  including token references, readiness and Service affinity without secret values.
2. Check intended database, read-only privileges, existing identity and namespace
  secrets; validate token issuer/audience/expiry and rotation, network policy
  enforcement, tenant scope and EventBus/Teams audit delivery. Fail closed on gaps.
3. Apply backend NetworkPolicy before creating backend pods. Refuse to adopt or
  overwrite preexisting `koreops-readonly` objects without an explicit baseline.
4. Verify backend readiness, authenticated lookups and untrusted-token rejection
  from the allowed MCP pod path before changing MCP. Do not weaken NetworkPolicy
  merely to permit a diagnostic pod.
5. Apply the two MCP strategic patches by explicit name/namespace, preserving all
  unrelated fields. Verify readiness and a correlated MCP lookup after reconnect.
6. If promotion fails, restore the full recorded MCP changes, not only its image.
  Verify restored state; then remove only backend resources created by this run,
  after checking no other clients depend on them. Do not delete a preexisting object.

Public `korenet` namespace Deployments, Services, ingress rules and the umbrella
revision are outside this package. No money movement or database mutation is allowed.

## Release Preconditions

1. Build, publish and record immutable digests for the repaired MCP and standalone
  `KoreOps.Module` images. Local image identifiers are not published ACR digests.
  Supply these as `mcp.image` and `backend.image`; leave the public chart unchanged.
2. Confirm the existing secret reference contains the intended Azure PostgreSQL
   database in Npgsql format. Do not print secrets or substitute a guessed database.
   Verify schema access with `/health/ready`; do not invent transaction rows or
   create substitute tables to make the probe pass.
3. Validate backend authentication, tenant isolation, EventBus/Teams routing,
   schema/search-path selection, and permissions before any public exposure.
   These are live release prerequisites, not certified by the offline tests.
4. Use a registered runbook whose exact scope includes the backend image and
   MCP configuration/image updates. Preserve current digests, release revision,
   config and rollback parameters. Confirmation, signed approval and PNR preflight
   remain required; a generic runbook name alone is not sufficient authorization.
5. Deploy backend first, verify PostgreSQL readiness and the query route, then
   promote MCP. Reconnect the client after replacing stateful MCP pods.
6. Verify an authenticated lookup using the same correlation ID end to end.
   A bank posting finding still requires the bank's actual response/statement;
   an internal `SETTLED` row is not proof of beneficiary credit.

Do not apply the entire shared MCP fleet manifest: it contains unrelated service
images and configuration. Promote only the reviewed KoreOps slice.