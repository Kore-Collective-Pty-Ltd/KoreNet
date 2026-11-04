# EIB Integration Rollout Review

Status: DRAFT_REVIEW_ONLY. Not an active runbook specification, registration,
execution request, approval, deployment receipt or readiness attestation.
Correlation ID: `8d908ca7-94f5-4cf2-a5e1-8b4dc7779a35`.
Review date: 2026-10-22. No cloud writes, secret values, signatures or execution.

## Approved Source Implementation Update

The owner subsequently approved implementing and registering the isolated EIB
scope, without live deployment. The native handler and source registration are
now implemented; the catalog defaults execution disabled. The specification is
[RB-EIB-INTEGRATION-ROLLOUT-001](../../../config/runbooks/RB-EIB-INTEGRATION-ROLLOUT-001.yaml).
There is no Python registry mapping because dispatch is native TypeScript.
The earlier snapshot findings and future-design discussion below are historical
review evidence, not a current claim that the handler is still missing.

The implemented contract is flat, not the nested `proposal` draft described
below. It adds explicit first-install-only handling, live gate callbacks,
metadata verification, UID/resource-version cleanup and unknown-outcome
reconciliation. Source registration is not live availability: a separately
approved executor publication/rollout and real bank bindings are still needed.
No new RBAC or authority grants were made. The combined EIB and shared-gate
test run passed 169 cases and the executor compiler passed.

## Scope And Data Examined

The bounded change is an isolated `default/emirates-islamic-integration`
Deployment, container and internal ClusterIP Service of the same name. Preserve
`default/emirates-islamic-bank-module` and
`korenet/korenet-akskoreneet-emirates-islamic-bank-module`; neither is a rollback
target. No ingress, DNS, public callback, bank instruction, payment, settlement,
ledger, vault, authority or identity provisioning is included.

The published candidate is
`korenetsacr.azurecr.io/emirates-islamic-bank-module@sha256:4108d64aa1647a63bf5dc172403297179be471faab9bd7454ad9325a42b6529b`.
This is publication evidence, not reviewed-commit provenance or deployment:
[publication receipt](../../../Receipts/health/20261022-eib-registry-publication-4108d64a.json)
and [module boundary](../../../EmiratesIslamicBank.Module/README.md).

## Data Limitations And Quality Issues

The supplied catalog snapshot is the external session resource ending
`call_nAzSZb6mjlnMCx6xYqIznLe3__vscode-1792607482183/content.json`, under the
VS Code workspaceStorage session identified in the request. Its SHA-256 is
`0ac2eacec2aeb262cd827ac5e4ef2e0a7e57e4756b215679a3d4802a6fb5d52f`.
It is not a fresh live catalog read; later PCF or other registrations may differ.
No claim about the current serving executor image is made. Runtime reference
existence, tenant ownership, permissions and bank authentication were not verified
by this review. Absent search matches are not proof credentials do not exist.

## Verified Findings

The snapshot has no exact `RB-EIB-INTEGRATION-ROLLOUT-001` row. The source
[proposal builder](../../../Tools/runbook-executor/src/eibDeploymentProposal.ts)
exports `prepareEibDeploymentProposal` and returns
`PROPOSAL_ONLY_NOT_REGISTERED`, `registered: false`, `executable: false`.
It emits only the two isolated resources. There is no EIB execution branch or
mapping in the inspected
[native executor](../../../Tools/runbook-executor/src/index.ts) or
[script registry](../../../Tools/runbook-executor/src/scriptRunbookRegistry.ts).
Confidence: High for the inspected source and saved snapshot only.

The nearest native execution pattern is `runbooks_execute` in the native
executor, through `verifyApprovalEnvelope` (or its applicable dual-approval
resolver), exact confirmation, `checkPnrPreflight`, subsequent shared controls
and registered dispatch. The observer branch calls
`dispatchSimplePythonRunbookAsync` with
[rb_sa_bank_edge_observers_rollout_001.py](../../../Scripts/rb_sa_bank_edge_observers_rollout_001.py).
Its real functions are `validate_parameters`, `helm_arguments`, `verify_workload`,
`verify_bank`, `rollback` and `main`. It renders first, defaults `execute` to
false, and server-dry-runs manifests on its execution path. Its parameters are
`image`, `bankServerImage`, `gatewayImage`, `serviceBusNamespaceFqdn`,
`dnsZoneResourceId`, `bindings`, `executionIntentObject`, and optional `execute`.
Its seven-bank bindings, three images, cluster, DNS and Helm resources are NOT
EIB scope. Reuse the lifecycle concept, not this runbook ID or its permissions.

[dispatchPortalDeploymentRolloutRunbookAsync](../../../Tools/runbook-executor/src/portalDeploymentRolloutRunbook.ts)
uses fixed service definitions and validates `namespace`, `deployment`,
`container`, `image`, `sourceCommit`, `rollbackImage`, `rollbackOnFailure`,
`verificationUrls` and `executionIntentObject`; `dryRun`/`dry_run` select its
dry-run path. It reads an existing Deployment. This is not first-install support.
[dispatchPlatformRolloutRunbook](../../../Tools/runbook-executor/src/platformRolloutRunbook.ts)
requires `platformImage`, `watchdogImage` and an intent with
`requestedAction: COMPLETE_CONTROL_PLANES` and `verificationOnly: false`; it
starts `Scripts/rb_control_planes_rollout_001.py`, not the EIB module.

The Emirates tenant portal uses `dispatchSimplePythonRunbook` and
[rb_emirates_tenant_portal_rollout_001.py](../../../Scripts/rb_emirates_tenant_portal_rollout_001.py).
Its [active specification](../../../config/runbooks/RB-EMIRATES-TENANT-PORTAL-ROLLOUT-001.yaml)
fixes `namespace: korenet`, `deployment: korenet-portal`, `container: portal`,
specific source/image/rollback values, `rollbackOnFailure: true`, an intent
object and optional `execute: false`. It changes the existing portal/PVC and
tenant routes. None of these handlers may be repurposed by widening allowlists.

## Calculated Results

Structured snapshot comparison: reported count 418, actual array length 418,
exact EIB-ID matches 0. Count rows without deduplicating IDs: the catalog includes
both registered descriptors and script descriptors for some runbooks. These
counts describe only the hash-bound snapshot above, not current availability.

## Patterns And Anomalies

The nearest proven design is a dedicated script-backed first-install handler
behind the existing native gates, using the EIB pure renderer rather than a
generic portal image swap. This is a recommendation, not an implemented path.
The registry header names `artifacts/gen_script_runbook_registry.py`, but that
path was absent during inspection. Resolve the actual generation workflow and
source catalog before registration; do not hand-edit a generated mapping under
the assumption its header is an executable packaging procedure.

## Inferences And Proposed Contract

The existing pure input contract has exactly these fields, with no `execute`,
`sourceCommit`, rollback or execution-intent fields accepted:

| Existing input | Validation actually implemented |
| --- | --- |
| correlationId | UUID-shaped string; not specifically UUID v4 |
| image | Immutable EIB repository SHA-256 digest shape; not provenance verification |
| serviceAccount | DNS label; not an existence/identity check |
| secretProviderClass | DNS label; not an existence/mapping check |
| serviceBusNamespace | Managed Service Bus FQDN shape; not Send permission |
| credentialReferences | Exact seven settings, each only non-optional Secret name/key reference |

The seven settings are `EIB_FLEXCUBE_ENDPOINT`, `EIB_FLEXCUBE_API_KEY`,
`EIB_PAYMENT_ENDPOINT`, `EIB_PAYMENT_API_KEY`, `EIB_WEBHOOK_SECRET`,
`JWT__SecretKey` and `ConnectionStrings__Redis`. Use actual approved references,
not test fixtures or source-referenced vault names as assumed existing objects.
Redis must be Azure-managed; do not introduce a self-hosted or volatile fallback.

For a future dedicated handler, propose a separately reviewed strict request
schema containing the existing renderer input plus bound reviewed provenance,
manifest hash, explicit baseline/absence evidence, rollback policy,
`executionIntentObject` and boolean `execute` defaulting false. The outer native
envelope retains `runbookId`, `parameters`, `confirmationPhrase`, `correlationId`
and the context-bound RS256 `approvalEnvelope`. Reject unknown fields, inline
values, arbitrary commands, namespaces, resource names, manifests and URLs. Do
not feed this extended request directly into the exact-key pure builder; select
only its existing fields in a tested adapter. This design is not a supported API.

## Unknowns And Owner Decisions

1. Approve the isolated service owner, tenant and exact Deployment/Service scope;
   confirm both shared-API workloads stay untouched and no bank activation occurs.
2. Supply or identify approved non-secret runtime bindings: existing service
   account and Workload Identity association, SecretProviderClass and its seven
   key mappings, managed Service Bus namespace, Azure-managed Redis binding,
   JWT contract and bank-issued API/webhook contract. Do not supply secret values.
3. Approve candidate provenance: reviewed source identity bound to the published
   digest, dependency/recipe hashes and receipts. A workspace snapshot is not a
   manufactured `sourceCommit`; rebuild and re-review if inputs differ.
4. Approve development/registration of the dedicated ID and exact resource
   permissions separately from production activation. Resolve create permissions
   carefully: Kubernetes `resourceNames` does not restrict a top-level `create`.
   Do not grant namespace-wide create on the strength of a named-resource list.
5. Approve first-install cleanup versus update rollback semantics, timeout/soak
   policy, evidence retention and the reviewed executor packaging/bootstrap path.
   No rollback image or signed approval exists in this review.

## Methodology And Acceptance Checks

For the future handler, require the following independently testable controls:

- Compare tenant/cluster/namespace, workload UID/resourceVersion/generation and
  ownership to fresh baseline evidence. If either isolated resource already
  exists unexpectedly, stop. An image match alone is not idempotency proof.
- Verify reference metadata and CSI mapping through an approved metadata-only
  interface; do not grant/read Kubernetes Secret data merely to test key existence.
  Missing metadata evidence blocks execution. Configuration readiness alone does
  not establish Redis connectivity, Service Bus authorization or bank authentication.
- Offline render must stay offline. A later authorized server-side dry-run must
  accept the exact hash-bound Deployment and Service with zero persisted changes.
  Revalidate baseline and gates before commit; dry-run success is not rollout success.
- Preserve non-root UID 1654, read-only root filesystem, dropped capabilities,
  CPU/memory limits, memory-backed temporary volume, CSI and separate `/health`
  and `/readyz` probes. Compare Bob's separately owned manifest output with the
  pure proposal structurally before accepting its package; do not edit his folder.
- Require two updated/Ready/available replicas, observed generation parity, exact
  image digest, owned EndpointSlice addresses and bounded repeated non-financial
  readiness observations. Do not invoke transfer endpoints, real bank auth or
  real webhooks as deployment canaries. The bank-authentication result stays
  NOT_VERIFIED unless separately authorized evidence establishes otherwise.
- First install: capture which objects this run created and their UIDs; cleanup
  may remove only those unchanged owned objects after a failed rollout. Never
  run blind rollout undo or delete pre-existing objects. Update: require a genuine
  captured healthy isolated-resource baseline and restore its configuration and
  digest together with concurrency checks. Unknown outcomes require reconciliation,
  not replay. Retain failed/partial rollback status explicitly.
- Preserve native confirmation, RS256 parameter/correlation binding, durable
  single-use nonce, PNR/kill-switch, change-freeze, intent and persistence controls;
  add no exemptions. Audit every rejection/failure with redacted correlated
  diagnostics, mapped Service Bus errors and Teams failure notification. Test
  uncertain publication and executor restart without repeating mutation.

Registration/packaging work, after owner review, must cover a concrete handler,
strict schema, catalog descriptor and native dispatch integration; the resolved
registry generation source; [executor Dockerfile](../../../Tools/runbook-executor/Dockerfile)
COPY closure; both staging paths
[PowerShell](../../../Scripts/deploy/stage-runbook-executor-context.ps1) and
[Python](../../../Scripts/deploy/stage_runbook_executor_context.py); and the
reviewed bootstrap workflow and narrowly authorized runtime permissions. Use
[portal registration tests](../../../Tools/runbook-executor/src/emiratesTenantPortalRolloutRegistration.test.ts)
as a packaging-test reference, not as permission to alter existing portal grants.
Verify handler presence and catalog equivalence in the exact immutable executor
candidate, preserving unrelated rows as full-row multisets. Verify the serving
catalog and image again after a separately approved executor rollout.

Required tests: existing pure proposal regression; strict-input rejection;
unexpected existing resource; missing/mismatched reference metadata; stale
baseline; dry-run makes no writes; first-install partial failure and UID-safe
cleanup; update rollback with real captured baseline; ambiguous outcome; revoked
approval/nonce replay/PNR failure; audit delivery failure; package closure and
catalog dispatch parity. These future-handler tests cannot pass meaningfully
until the actual handler and approved contract exist. No stub is supplied here.

## Concise Conclusion

The EIB candidate is published, but a dedicated executable rollout path is not
established by the inspected evidence. This review supplies the bounded design
and owner decisions for that path; it does not register, deploy or authorize it.
Main owns proposal/helper changes; Bob owns the isolated manifest folder. Any
future pure reference/provenance adapter should be proposed to Main and tested
there, not added by this review worker outside this folder.