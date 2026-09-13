# Bob Recovery and Portal Repair - 2026-09-10

## Delivery State

Local implementation and focused validation are complete for the slices below.
No image was published and no production deployment, controller suspension,
payment submission, or authentication removal was performed in this work.
This is not a fleet-wide readiness or OmegaFinal completion attestation.

## Implemented

- Bob internal version 1.1.0 exposes `bob_getArgoStatus`,
  `bob_prepareArgoChange`, `bob_prepareFleetPromotion`,
  `bob_getOperationsReadiness`, `bob_executeOperations`,
  `bob_auditRepository`, and `bob_auditIngress`.
- `RB-ARGO-RECONCILIATION-CONTROL-001` has a real async handler, catalog entry,
  dispatch branch, specification, scoped RBAC and bootstrap registration check.
  It changes only the replica counts of the two named Argo reconciliation
  controllers in `akskoreneet/argocd`.
- Suspension saves original replica counts under the executor's shared durable
  evidence directory before mutation. Partial failure retains the active record.
  Restore requires its suspension ID, a fresh snapshot hash and a separate
  approval. There is no automatic restart against potentially stale Git state.
- Bob forwards signed requests to the fixed executor endpoint using mTLS and a
  bearer token loaded from mounted files. It checks live registration first.
  Ambiguous execution is `UNKNOWN`, never automatically retried.
- Promotion resolves KoreNet `main` to an explicit SHA and produces the existing
  `RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001` handoff. It inventories other observed
  workloads and reports unsupported owners. It does NOT claim to promote all
  clusters, all KIP apps, or every image independently.
- Shared portal UX now registers the real top Benjii bar, avoids asset/route
  collisions, and preserves the command palette. The bar uses the maintained
  `/api/v1/agent/chat` contract and existing authentication forwarding.
- Palette fixes cover stale responses, stale selectable results, duplicate
  initialization, bounded requests and Ctrl+K ownership. Backend failures are
  reported instead of being silently represented as empty successful searches.
- NCD registry and edit-dialog repair controls reach the existing authenticated
  locked-record repair endpoint with its existing reason, confirmation and
  evidence protections. No record was repaired during development.
- Canonical ingress source maps Admin, Superadmin and Unify roots to the existing
  AdminPortal SPA, preserving explicit authentication and service API paths.
  Live duplicate root owners have NOT been removed.

## Verification

- Bob: 17 Node tests, including an actual MCP catalog/tenant smoke test; build
  and lint pass.
- Argo handler: 7 Jest tests; executor typecheck passes.
- Combined Python checks: 29 pass across shared search, NCD repair/rendering,
  canonical portal ownership and runbook wiring.
- Local browser fixture: top-bar answer, Ctrl+K palette focus and mobile-width
  overflow check passed. Its answer was deliberately mocked; this is not an AI
  backend availability test. A missing fixture favicon was the only console error.
- Repository and ingress counts below were independently recomputed in Python.

## Audit Evidence

Repository report:
[repository-a936a3c6-5c59-4656-a0f4-75ac532df3a8.json](../../artifacts/engineering-audit/repository-a936a3c6-5c59-4656-a0f4-75ac532df3a8.json).
Scanned 27,369 tracked source files; 983 marker-based review candidates, one
missing tracked project reference, five unreadable files and nine skipped cases.
Generated/output directories and untracked files are excluded. This is a
working-tree scan, not a clean build or proof that all imports resolve.

The missing reference belongs to the archived OmegaPortal project. Reviewed
BlockchainMonitor code also contains unconditional empty collection returns in
`GetTokenTransfersAsync` and `GetTokenHoldersAsync`; those merit implementation
review. Other `NotSupportedException` matches legitimately restrict chain types.
Do not classify all marker matches as broken production modules.

Ingress report:
[ingress-5d80d2e7-e2dc-4e9a-94fb-c9293bc313f0.json](../../artifacts/engineering-audit/ingress-5d80d2e7-e2dc-4e9a-94fb-c9293bc313f0.json).
It covers 1,497 route entries and 409 overlapping route groups: 1,267 entries
have matching Services/ports and explicitly ready endpoints; 192 have no ready
endpoints; six ExternalName backends remain unverified; seven have port
mismatches; 25 reference missing Services. These are route entries, not unique
public-site outage counts. No 401/403 response was treated as grounds to remove
authentication.

## Deployment Prerequisites

1. Isolate and publish reviewed task changes. The shared executor entrypoint and
   bootstrap workflow contain unrelated concurrent edits; do not publish their
   whole working-tree diff without review.
2. Build Bob and executor images from that reviewed source and obtain immutable
   digests. Bob's build workflow now derives tags from package version and runs
   tests. Existing deployment manifests still reference the old deployed image.
3. Provision `mcp-bob-executor-client` through the approved Key Vault/identity
   mechanism, with `tls.crt`, `tls.key`, `ca.crt` and `token` file bindings.
   No credentials were created, read from Key Vault, or embedded here. The mount
   is optional so read tools remain usable; missing files block execution and
   are reported by `bob_getOperationsReadiness`.
4. Deploy the executor with the new handler and RBAC via the established gated
   bootstrap path. Verify the live registry reports the new execution path.
5. Review/update the Bob rollout's old fixed digest before rollout. A deployment
   of that old digest cannot expose the new tools. Check actual MCP tools/list
   and operations readiness after rollout.
6. For portal releases, ensure each image consumes the changed shared assets.
   Service-local copies and non-Flask sites require packaging/adapters; the
   shared Flask fix alone does not establish all-site coverage.
7. Reconcile duplicate ingress ownership and promote corrected Git desired state
   before restoring Argo. Preserve TLS, authentication, tenant boundaries and
   API routing. Do not delete whole ingress/application resources indiscriminately.

Each live execution still needs its exact confirmation and a fresh bound RS256
approval plus passing PNR preflight. Do not mint short-lived approvals before
images, registration, permissions and deployment parameters are ready.

## Executor Binding Check - 2026-09-13

Read-only inspection of `akskoreneet`, namespace `korenet-copilot`, found:

- Deployment `mcp-bob`, UID `d1a98389-cf04-4c72-a240-9ead4e0580b8`,
  generation 2, has two desired, updated, ready and available replicas. Its
  pod template contains only the `receipts` and `tmp` volumes; the repository's
  `executor-client` volume and mount are absent.
- ConfigMap `mcp-bob-config`, UID `7ac3c13e-b615-43a8-bbcd-47aea8b98b43`,
  resourceVersion `1067258502`, has none of the four `BOB_EXECUTOR_*_FILE`
  settings declared in the repository manifest.
- A name-only Secret listing filtered to `mcp-bob-executor-client` returned no
  match. No secret data, certificate contents, private keys or tokens were read.

These observations distinguish deployment availability from executor readiness.
Adding file-path settings alone cannot restore the absent credential bundle.
The existing `RB-MCP-BOB-ROLLOUT-001` contract is image-only and explicitly forbids
configuration or credential changes; it is not a provisioning repair. The
first-deployment contract is not verified as a repair path for this existing
deployment.

Required handoff: identify the approved Key Vault credential object references,
issuing identity, and governed provisioning operation for `tls.crt`, `tls.key`,
`ca.crt` and `token`. Then prepare an exact-target binding repair preserving the
current image, replica policy, service account and unrelated settings. Review
the proposal before obtaining a fresh parameter-bound approval and confirmation.
Re-read live resource identities and state before executing; this snapshot must
not be used as a stale mutation precondition. No live state was changed.

## Remaining Scope

Full cross-cluster promotion, remediation of every ingress finding, complete
service-local asset propagation, production AI connectivity, live portal
template convergence, and production deployment remain unverified/incomplete.
Internal module versions must follow their actual compatible release lineage;
7.7.7 is neither a universal minimum nor a maximum. A 15-minute recovery goal
requires predeployed validated tools and measured rehearsal; this work does not
assert that operational SLA has been achieved.

## Rail Image Candidate - 2026-09-12

This dated update supersedes the opening no-image-published statement for the
KORS candidate only. It does not change Bob or production deployment status.

- Source: `42c21d2ce5f57b7c7cc89a202963409cf4d909f4`, exported with `git archive`
  into an isolated build context containing the committed KORS dependency set.
  Concurrent working-tree changes were not included.
- ACR run: `df67w`, status `Succeeded`, Linux/amd64; finished
  `2026-09-12T00:27:57.146029+00:00`.
- Candidate tag: `korenetsacr.azurecr.io/kors-golive:rail-read-42c21d2ce5-candidate`.
- Immutable image:
  `korenetsacr.azurecr.io/kors-golive@sha256:1c96ee6b6d2dc1eeff1a860dd831e20b931252ffb8247a99bb5a3e27a3f0d67f`.
  An independent ACR repository read confirmed this digest after the build.
- Isolated rail component suite: 69 passed, zero failed.
- Isolated full KORS suite: 27 passed, one failed. The failing
  `GlobalEvidenceVerificationTests.VerifyGlobalOrchestration_returns_503_when_totals_do_not_match`
  expects `Expected 38 orchestrations`; the controller returned
  `Expected 40 orchestrations but received 37.` The expected HTTP 503 and
  `IsVerified=false` assertions passed before that message assertion failed.
  Neither rail repair commit changed this controller or test. Do not change the
  expected count merely to make the release green; establish the intended
  orchestration contract separately.
- Promotion status: **BLOCKED** by the full-host test failure and the outstanding
  reviewed immutable release revision / bound rollout approval. No manifest pin,
  Argo revision, workload, payment or settlement state was changed.
- Container runtime smoke and authenticated bank connectivity are **NOT VERIFIED**.
  A successful image build is not production readiness.

Reproduce the tests from the committed snapshot:

```powershell
dotnet test MessagingRail.Adapters.Module.Tests/MessagingRail.Adapters.Module.Tests.csproj --configuration Release
dotnet test KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj --configuration Release
```