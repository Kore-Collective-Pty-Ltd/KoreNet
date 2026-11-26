# Emirates Islamic Integration Repair

Status: source repaired and offline-tested on 2026-10-22. These changes have not
been deployed and do not establish live bank authentication, account readiness,
settlement or bank approval of the configured API contracts. No real payment,
webhook or credential was used in verification.

## Repairs

- Module bank metadata, sender BIC and bank headers use `MEBLAEAD`, matching
  the supplied [bank profile](../config/banks/emirates-islamic.yaml), rather than
  the previous inconsistent module identifier. Bank-issued wire requirements
  must still be checked before rollout.
- API and webhook services consume runtime-hydrated configuration rather than
  performing synchronous Key Vault secret reads in their constructors.
- Missing webhook secrets, timestamps and malformed signatures are rejected.
  HMAC-SHA256 covers the exact existing `payload + timestamp` wire format;
  signature bytes are compared in constant time.
- Operator routes use the shared platform JWT validator. Settlement commands
  additionally require the established `settlement.execute` role. Webhooks
  remain separately HMAC-authenticated rather than accepting operator tokens.
- Signed webhook timestamps must be within five minutes and no more than
  thirty seconds in the future. Distributed Redis `SET NX` claims reject
  replays before processing; missing/unavailable storage fails closed. A claim
  is retained if processing fails, so ambiguous outcomes require reconciliation,
  not blind replay.
- Camel-case signed webhook payloads and provider responses are preserved.
  Malformed webhook JSON or a missing event type returns 400; invalid signatures
  return 401 and never reach processing.
- Provider success requires an object with one nonblank bank reference; explicit
  failure, duplicate success/reference fields and generic service-health data
  are rejected. Raw provider error bodies are not returned or logged.
- Unsupported webhook events and payment events without a transaction ID are
  rejected before a replay claim. Completion events also require a bank
  reference and the provider's timestamp.
- Webhook rejections use mapped Service Bus error topics with redacted,
  correlated events. Unconfirmed event delivery fails explicitly, without a
  blind second publication attempt.
- Internal and UAE IPS HTTP acceptance no longer fabricates settlement.
  `202 Accepted` remains submitted. Explicit provider completion can report
  settlement, using only the provider's settlement timestamp when supplied.
- Provider endpoints must be HTTPS without embedded credentials, query strings
  or fragments. Credential-bearing automatic redirects are disabled.

## Runtime Configuration

Hydrate approved bank-issued credential records into the application through the
reviewed deployment/Workload Identity process. The legacy source references the
names below; their existence and validity are not attested by this document.
Map actual approved records to the required environment settings rather than
fabricating credentials or assuming the referenced names exist.
Do not put secret values in source,
command-line arguments, chat or logs. No credential or RBAC provisioning was
performed by this repair.

| Source-referenced Key Vault name | Application environment setting |
| --- | --- |
| EIB-FLEXCUBE-ENDPOINT | EIB_FLEXCUBE_ENDPOINT |
| EIB-FLEXCUBE-API-KEY | EIB_FLEXCUBE_API_KEY |
| EIB-PAYMENT-ENDPOINT | EIB_PAYMENT_ENDPOINT |
| EIB-PAYMENT-API-KEY | EIB_PAYMENT_API_KEY |
| EIB-WEBHOOK-SECRET | EIB_WEBHOOK_SECRET |

Hierarchical configuration aliases take precedence:

- `EmiratesIslamicBank:Api:FlexcubeEndpoint`
- `EmiratesIslamicBank:Api:FlexcubeApiKey`
- `EmiratesIslamicBank:Api:PaymentEndpoint`
- `EmiratesIslamicBank:Api:PaymentApiKey`
- `EmiratesIslamicBank:Webhook:Secret`

Environment providers may express hierarchical separators as double underscores.
The error publisher uses the existing
`Common.Fabric.Messaging.ServiceBusClientFactory`, configured with its normal
managed namespace/identity settings. Publisher configuration does not prove
live Send permission; that must be verified for the deployed identity.

Operator authentication also requires the existing platform JWT signing-key
binding (`KORENET_JWT_SECRET` / `JWT__SecretKey`, per the shared validator).
Replay protection uses `ConnectionStrings__Redis`, `REDIS_CONNECTION_STRING`
or `Redis__ConnectionString`. No volatile replay fallback is provided.

Do not deploy the new image without the corresponding secret bindings. Missing
configuration now fails closed instead of accepting an unsigned webhook.

## Health And Readiness

`/health` remains the process-liveness endpoint.
`/readyz` and `/api/v1/eib/health` report configuration readiness:

- 503 when bank API settings, webhook signing, replay storage or error publication are missing.
- 200 when those configuration prerequisites are present.
- `bankAuthenticationChecked: false` in both cases.

Readiness is not a bank-authentication test, and does not grant execution
authority. Existing human RBAC, maker-checker, runbook, signature and deployment
controls remain applicable. Verify the bank-issued callback timestamp format,
freshness window and reconciliation/idempotency contract before production use.
This does not attest live Redis reachability or persistence configuration.

## Verification

The existing .NET test project contains 61 focused cases for signature
validation, webhook ingress, all six transfer routes with synthetic HTTP
handlers, status parsing, provider-confirmed settlement, configuration
readiness, replay/freshness rejection, malformed provider evidence and mocked error publication. No real bank
endpoint is contacted.

```powershell
dotnet restore KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj --locked-mode
dotnet test KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj --filter "FullyQualifiedName~EibWebhookIntegrationTests" --no-restore
```

The latest verified result is recorded in the session's TRX test artifact.
The existing Python smoke tests verify module/source metadata only; they are not
bank authentication or payment-execution evidence.

## Candidate And Deployment Status

The Dockerfile now uses the repository-relative project dependency layout,
.NET 10 build/runtime images, locked restore, port 8080 and non-root UID 1654.
The current sealed local candidate is `eib-repair:remediated-20261022-final`, local image ID:

`sha256:4108d64aa1647a63bf5dc172403297179be471faab9bd7454ad9325a42b6529b`

The candidate was subsequently published and independently verified in ACR:

`korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:4108d64aa1647a63bf5dc172403297179be471faab9bd7454ad9325a42b6529b`

Candidate tag: `candidate-20261022-4108d64aa164`. ACR reported the matching
digest and update time `2026-10-22T07:23:50.5380344Z`. This is candidate
publication only, not production deployment or reviewed-main provenance.
Earlier receipts retain their pre-publication observations.

Local read-only-container HTTP canaries passed: liveness 200, missing
configuration readiness 503, anonymous command 401, read-only JWT role 403,
and an authorized operator's invalid empty request 400 (`EIB_VALIDATION_FAILED`).
The test used ephemeral local signing material and sent no provider request.

Live deployment is blocked pending verified bank credential bindings and
activation of the source-registered EIB rollout in a separately approved executor
image. The inspected
live EIB-labelled workloads run the general `korenet-api` image; a direct swap
must not silently remove unrelated API behavior. Existing Emirates tenant-portal
runbooks do not authorize this bank-module rollout. Any live execution still
requires its exact confirmation phrase, fresh signed approval and PNR preflight.

## Dedicated Deployment Proposal

The proposal builder in
[../Tools/runbook-executor/src/eibDeploymentProposal.ts](../Tools/runbook-executor/src/eibDeploymentProposal.ts)
prepares a separate `default/emirates-islamic-integration` Deployment and internal
ClusterIP Service. It leaves both existing shared-API workloads unchanged.
Seven focused proposal tests and the executor TypeScript check pass.

`prepareEibDeploymentProposal` requires an actual immutable
`korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:...` repository digest,
a UUID correlation ID, an existing service account, an existing
SecretProviderClass, a managed Service Bus namespace and exact Secret name/key
references for all seven runtime credential settings. Inline values and unknown
input fields are rejected. The generated workload is non-root/read-only with
resource limits, separate liveness/readiness probes and no public ingress.

The pure builder output remains `PROPOSAL_ONLY_NOT_REGISTERED`, with
`registered: false` and `executable: false`; that helper does not execute.
The separately implemented native handler below is now registered in source,
disabled by default. No live executor, RBAC, credentials, ingress or production
workloads were changed. Before execution, an authorized reviewer must establish
the real credential references and service identity, approve the executor
publication/activation, bind the actual ACR digest and verify preflight and
rollback permissions. Do not substitute a local image ID for a registry digest.

Publication evidence: [registry receipt](../Receipts/health/20261022-eib-registry-publication-4108d64a.json).
The direct metadata-only retry after registry login returned no matches for the
five exact source-referenced EIB names in `koreconfigsa`. No values were read.
This does not establish credential availability in other vaults or systems.

## Assigned Prerequisite And Registration Review

Bob The Builder's [runtime prerequisite review](../deploy/k8s/emirates-islamic-integration/README.md)
records explicit shared Redis references and a JWT reference in the `korenet`
namespace. These are metadata observations, not verified values, permissions or
approval to copy references between namespaces. The five bank-specific mappings,
default-namespace JWT mapping, approved EIB identity and compatible CSI sync
contract remain unestablished by that review.

KoreNet Prime's [rollout review](../docs/runbooks/eib-integration/REVIEW.md)
traces the existing native execution boundary and packaging requirements. It is
a draft, not registration or execution authority; the concurrently changed
executor catalog and registry were not modified by this work.

The [metadata preflight](../Tools/runbook-executor/src/eibDeploymentPreflight.ts)
checks supplied ServiceAccount and SecretProviderClass metadata against the
strict proposal inputs: exact namespace/name alignment, tenant and Workload
Identity client-ID compatibility, non-legacy identity mode and unambiguous CSI
declarations/sync keys. Required API/HMAC credential mappings must use Secret
objects, not public key/certificate objects. Malformed input retains redacted
trace metadata. The two proposal/preflight suites pass 68 tests and the executor
typecheck.

`metadataReferencesVerified` is not Secret existence, authorization, federation,
Redis/Service Bus connectivity, bank configuration, bank authentication or
deployment readiness. Unsupported shared hydration needs separate approved
evidence; this validator does not read Secrets or make external calls.

The owner approved implementation and source registration of the isolated
rollout scope. The bank bindings remain unidentified; the owner need only
identify the team, reviewed configuration or existing integration that holds
the bank connection details, not provide secret values in chat.

## Approved Native Rollout Registration

The [native EIB handler](../Tools/runbook-executor/src/eibIntegrationRolloutRunbook.ts)
is registered by the executor source as `RB-EIB-INTEGRATION-ROLLOUT-001` and its
[specification](../config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml) is included
in the executor image recipe. No Python script-registry entry is needed.
`RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT` defaults to true. This source approval
does not deploy a new executor or authorize live bank-service installation.

The handler accepts the flat proposal inputs plus a canonical manifest hash,
expected cluster UID, operator-bound provenance hashes, exact execution intent
and boolean `execute` (default false). It verifies the fixed namespace/resource
scope and metadata references. Existing isolated resources are refused; updates
are not silently treated as first installs. Metadata-only runs create nothing.

Live installation remains behind the existing confirmation, RS256, single-use
nonce, persistence, freeze and PNR gates. The commit callback rechecks enablement,
freeze, accepted approval expiry/authority and live PNR state before server dry
run, each creation and cleanup. It does not consume the approval nonce again.
Created-resource UIDs, observed generation, owned pods, Service EndpointSlices
and two non-financial probe observations are checked. Failed cleanup uses UID
and resource-version preconditions; unknown/partial outcomes remain `UNKNOWN`
with retained resource evidence and no blind retry. No bank authentication or
payment is part of the deployment canary.

Verification: 114 focused EIB handler/registration/preflight/proposal tests plus
the shared approval, confirmation-schema, freeze and PNR regressions passed
(169 cases in the combined run). Executor typecheck passed. A loopback-only
canary confirmed the installed `kubectl` sends UID and resource-version DELETE
preconditions; it contacted no cluster. Live registration remains unverified
until an approved executor image carries this source.

## Enabled Executor Candidate

The owner requested enablement, build, publication and deployment. An additive
executor candidate has been built and published on the exact serving base:

`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:1c7f4764d72df42721a530a833afb72d39d63bd41d687ede0e5dd8ec818be13a`

Its image environment sets `RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT=false`;
the source-code default remains disabled. An AST overlay preserved the serving
base's non-EIB entrypoint exactly after removing the approved EIB additions.
Offline, network-disabled MCP checks confirmed two enabled EIB catalog rows and
full-row multiset parity for all 404 non-EIB rows. The overlay tool's 17 tests
also passed. This preserves the current base rather than replacing it with a
workspace build containing unrelated concurrent changes.

The enabled image is not deployed. The exact executor self-rollout request is
[prepared here](../Receipts/health/20261022-eib-enabled-executor-c376e473.parameters.json),
with [candidate and gate evidence](../Receipts/health/20261022-eib-enabled-executor-c376e473.json).
The owner has supplied the exact `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`
confirmation. Execution now awaits a fresh operator approval bound to these
parameters, with baseline and PNR rechecked at submission. The inspected
consolidated Bob/Table-reader approval was expired and bound to another image;
it was not reused. The [confirmation record](../Receipts/health/20261022-eib-executor-confirmed-awaiting-signature-c376e473.json)
preserves this distinction; repeat confirmation is not requested.

The operator can run `pwsh -NoProfile -File Scripts/Sign-EibExecutorRollout.ps1 -Sign`.
The [helper](../Scripts/Sign-EibExecutorRollout.ps1) defaults to validation only,
checks the exact parameter hash and live baseline, then delegates signing to
the existing operator minter only when `-Sign` is supplied. It preserves the
raw signed JSON in a local approval file and does not submit a runbook.
The agent has not invoked signing mode or minted an owner approval.

After executor rollout, the bank service remains a separate governed first
install. Its actual bank configuration, identity and CSI references are still
required; enabling the handler does not supply credentials, grant permissions,
attest bank authentication or approve a financial transaction.