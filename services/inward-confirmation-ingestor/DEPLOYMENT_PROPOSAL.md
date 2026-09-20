# Inward Webhook Deployment Proposal

Status: HANDLER_REGISTERED_IN_LOCAL_SOURCE; EXECUTOR_RELEASE_PENDING.
Owner approved adding the scoped handler in this conversation. No image build,
executor deployment, ingestor deployment or payment execution was performed here.

## Verified Baseline

Read on 2026-09-12 using Kubernetes MCP with explicit context `akskoreneet`:

- Target: `default/inward-confirmation-ingestor`, container `ingestor`.
- Current image: `korenetsacr.azurecr.io/inward-confirmation-ingestor:20260814-bankapi`.
- Deployment generation and observed generation: 10.
- Desired, ready and available replicas: 2 each. This is replica status, not proof
  of database connectivity or bank delivery.
- Ingress: `inward-confirmation-ingestor`, host `inward-confirmations.korenet.cloud`.
- Existing paths: `/api/v1/inward` and `/api/v1/evidence`, both Prefix.
- The current prefix already covers the new camt052 route; no ingress widening needed.
- Candidate: seven locally modified source/test files plus WEBHOOK_HANDOVER.md.
- Offline verification: 107 tests passed using the service-local conftest boundary.

The live runbooks_listRegistered catalog read before implementation contained no ingestor-specific build or
rollout handler. `RB-DEPLOY-001` is APIM-only, `RB-OPERATIONAL-DEPLOYMENT-001`
is verification-only, and `RB-MCP-GOLIVE-SCOPE-ROLLOUT-001` targets mcp-golive,
not this service. None may be repurposed by substituting this deployment name.

## Approved Local Implementation

Identifier: `RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001`.
The handler and catalog/dispatcher entry are now implemented in executor source.
This does not assert registration in the currently running executor and is not
an execution confirmation request.

The implemented handler will:

1. Accept only an immutable digest in the inward-confirmation-ingestor ACR repository,
   with source revision and candidate test/build evidence attested by the signing operator.
2. Require the existing signed approval, exact confirmation, PNR and kill-switch checks.
3. Pin context, namespace, deployment and container to the baseline above; reject other targets.
4. Resolve and verify the current running digest for rollback. The current tag is not
   an immutable rollback attestation. Refuse concurrent image/configuration drift.
5. Update only the ingestor image, preserving all environment references, secrets,
   service account, replicas, volumes, ingress, Service and database contents.
6. Verify rollout, the new route and enforced HMAC without ingesting test evidence
   into production. An unsigned request must be rejected, never persisted.
7. Restore the exact reviewed rollback digest on failed rollout verification and
   publish correlated audit/error events with the existing executor notification flow.

No payment execution, R1 bank test, secret creation/rotation, ledger mutation,
bank message generation, automatic database migration or permission widening is
included. Handler registration was owner-approved; actual rollout retains its
separate execution confirmation. Audit/Teams routing stays in the existing executor path.

Source files:
[handler](../../Tools/runbook-executor/src/inwardIngestorRolloutRunbook.ts),
[tests](../../Tools/runbook-executor/src/inwardIngestorRolloutRunbook.test.ts),
[runbook specification](../../config/runbooks/RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001.yaml).
Verification: 32 focused handler/registration tests passed, including neighboring
portal registration tests; full executor TypeScript typecheck passed. All these
tests are offline. They do not establish live cluster RBAC or HTTP reachability.

## Release and Invocation Inputs

The signed parameter object must contain:

- `image`: new immutable ingestor ACR digest.
- `rollbackImage`: current digest attested by all Ready pods owned by this Deployment.
- `expectedCurrentImage`: exact existing deployment image (tag or digest).
- `expectedDeploymentUid`: current Deployment UID.
- `expectedSpecSha256`: hash of the complete live Deployment spec using the exported
   `inwardDeploymentSpecSha256` helper. Object keys are sorted, arrays retain order.
- `sourceCommit`: 40-character source revision.
- `buildEvidenceSha256`: SHA-256 of the build evidence reviewed by the signing operator.
   The handler records this binding but does not independently verify OCI provenance.
- `rollbackOnFailure: true` and `execute: false` for the first server-side dry-run.
- `executionIntentObject` exactly as documented in the runbook specification.

The handler uses asynchronous commands and fixed `--context akskoreneet -n default`.
The executor must have that context mapped to the correct cluster and permission
to get/patch this Deployment, list pods and ReplicaSets, and watch rollout status.
This change creates no RBAC grants, kubeconfig, secrets or namespace-wide mutation
capability. Missing access fails closed. JSON Patch is image-only and tests UID,
resourceVersion and full spec to refuse concurrent changes.

Release sequence: build and deploy the reviewed executor through its existing
approved release workflow; verify the live catalog exposes this exact handler;
build the ingestor candidate and verify its digest/source evidence; refresh the
baseline and rollback attestation; obtain a signed dry-run request and its exact
confirmation; inspect the dry-run; then obtain a new signature and confirmation
bound to `execute: true`. Do not reuse the dry-run nonce/signature for live rollout.

Unsigned empty POST verification checks missing-signature rejection for pacs002,
camt052, camt053, camt054 and mt940. No signing secret is read and no evidence is
submitted. Configuration readiness does not prove bank, database or bus connectivity.

## Connection Repair Follow-Up

The approved dry-run retry with correlation `982f15df-0394-43f1-a310-143be593a452`
passed authorization and reached the handler but failed. Its exact failed stage
was not returned to the caller; do not attribute that failure conclusively to
one cause without the detailed audit record.

The deployed handler forces a named local kubeconfig context while the executor
Deployment has no explicit kubeconfig mount or setting. A local repair now uses
the existing in-cluster ServiceAccount pattern in korenet-copilot and retains the
named akskoreneet context outside a pod. Signed Deployment UID/spec checks remain
unchanged. The repair is not deployed. Verification: 27 handler tests and executor
typecheck passed. Sanitized Kubernetes failure codes are included in the result.

Read-only impersonated authorization checks on 2026-09-12 show that
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa` can list pods and
ReplicaSets in default, but cannot get, watch or patch the specific Deployment
`inward-confirmation-ingestor`. Publishing the connection repair alone will not
resolve this permission blocker. A separately approved, resource-name-scoped
Role/RoleBinding is required; no RBAC was changed by this investigation.

## Outstanding Release Inputs

- Governed executor release containing the implemented and tested registration.
- Reviewed source revision and immutable ingestor build digest.
- Attested rollback digest and refreshed live baseline immediately before rollout.
- Confirmation that current persistence migrations support all existing statement tables.
- Evidence-read access review: current ingress exposes `/api/v1/evidence`; the
  application reads are unauthenticated. This proposal does not silently change access.

No digest, signature, bank acknowledgement or deployment result is invented here.
Partner instructions and known delivery limitations remain in
[WEBHOOK_HANDOVER.md](WEBHOOK_HANDOVER.md).