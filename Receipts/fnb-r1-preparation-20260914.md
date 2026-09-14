# FNB R1 Implementation Handoff - 2026-09-14

Status: CANDIDATE_PUBLISHED_NOT_DEPLOYED. No payment submitted by this work.

## Confirmed Rollout Preflight - 09:02 UTC

The owner supplied the exact rollout confirmation for the corrected Thorium
digest. Do not request that same confirmation again for unchanged scope.
The enabled Key Vault authority key version
`8acb7ff3657f4f9b801b7c58111e6cf6` and the live public trusted-authority record
matched by SHA-256 fingerprint. No trust configuration was changed.

The approved executor completed a freshly RS256-signed `dryRun=true` request
at `2026-09-14T09:02:09.232Z`, correlation
`7b552261-0b63-42c3-9771-ca9dd9e4441f`, exit code 0. Its returned mode was
`DRY_RUN`; this is not a deployment receipt. No live rollout was called.
A live request requires its own nonce and parameter-bound signature.

The export exists and was modified `2026-09-13T20:17:08.851Z`; it covers the
previous ReplicaSet's pods, not the current pods created at `01:33:16Z` and
`01:34:25Z` on September 14. Current evidence retention remains unverified.
Do not describe this as the owner not having performed an export, and do not
assume that replacement of current `emptyDir` volumes preserves their data.

## Thorium Live Production Candidate - 08:03 UTC

This section supersedes the earlier candidate below for the requested variable
destination and amount entry point. It does not attest a production deployment.

- Image: `korenetsacr.azurecr.io/mcp/runbook-executor:thorium-live-20260914`.
- Independently inspected registry index: `sha256:c8c811a0df68bb1677c31aafb6532289ee49b954623cd0934231e9ccd8e5e5c8`.
- Linux/amd64 manifest: `sha256:b6ac6a69c6048141a5c4c44bbe36c5e313bbe789e7625c1122aa504e82f45539`.
- [Form](../Tools/runbook-executor/public/thorium/index.html) defaults to live production. The selected mode is included in the signed parameters; submission no longer overrides `execute` to false. Review shows source, bank, destination account, branch, exact amount, date and reference.
- [Thorium handler](../Tools/runbook-executor/src/fnbThoriumEftRunbook.ts) supports `execute=true` through existing approval, PNR, persistence and audit checks. QA credentials are not treated as sandbox isolation.
- [Deployment configuration](../deploy/k8s/mcp-runbook-executor/deployment.yaml) explicitly sets `RUNBOOK_DISABLE_FNB_THORIUM_EFT=false` and `FNB_THORIUM_ALLOW_SEND=true`. These settings are NOT applied live.
- Browser checks passed for outgoing live parameters, mode-change invalidation, disabled repeat-click and desktop/mobile layout. All MCP responses in this browser test were intercepted mocks; zero real bank calls.
- Latest Thorium suite: 21 passed, including parsed deployment enablement. Prior combined R1/Thorium/activation suites: 70 passed; full executor typecheck passed.
- Actual corrected-image offline startup, HTTP health, form assets and security headers passed at `2026-09-14T08:03:04.631Z`, correlation `83e5ed03-53da-400f-9e30-ea36a84e2a45`. Production readiness was not tested.

Production read at `2026-09-14T08:01:14.652Z` still showed image
`259b37d6cf551b69d2dd60b86ffdd8c18eb90b154a47e49fee7e6e383ab1f597`,
two ready replicas, no explicit Thorium switches and no explicit
`FNB_QA_ACCOUNT_ID` reference. Environment imports were not resolved in that
read. The preceding deployment read confirmed evidence remains on `emptyDir`.

Remaining deployment blockers:

1. Preserve current-pod evidence using the [authorized operator export procedure](../docs/runbooks/executor-evidence-export.md). The available historical export did not cover the current pods. Do not replace pods first or assert quiescence without operator evidence.
2. Provision the QA CSI projection and source/credential environment references, and apply the explicit Thorium switches through an authorized deployment path. The freshly retrieved live registry exposes an image-only executor rollout, not a Thorium provisioning action. Do not apply the entire dirty deployment manifest blindly. Thorium does not require the fixed R1 binding secret.
3. Use approval bound to this corrected image and exact rollout parameters, perform server-side preflight, then verify production readiness, the live Thorium registry entry, credential projection and form ingress before calling the service live. The earlier R1-image confirmation does not attest this changed artifact.

## Subsequent Owner Selection: QA

The owner selected QA for provisioning. This supersedes the LIVE credential
selection below, not the historical observations or payment execution controls.
The prepared deployment now references `FNB_QA_CLIENT_ID` and
`FNB_QA_CLIENT_SECRET` from `runbook-executor-fnb-r1-qa`, with no explicit LIVE
credential fallback. The [QA CSI mapping](../deploy/k8s/mcp-runbook-executor/fnb-r1-qa-secretproviderclass.yaml)
uses existing `koreconfigsa/fnb-qa-client-id` and `fnb-qa-client-secret` references
and the executor's existing Workload Identity pattern. All 36 R1 tests passed
after this change. These manifests have NOT been applied; credential projection
and identity access are not live-verified. No new RBAC grants were made.

The separate `runbook-executor-fnb-r1` binding secret now needs only the protected
`binding.json` key, whose environment must be QA. The owner supplied source
`THORIUM QA`, account reference `FNB_QA_ACCOUNT_ID`, initiating-party BIC
`FIRNZAJJ`, execution date `2026-09-14`, creditor branch `250655`, and the
beneficiary account matching the existing pairing record ending 6273. The owner
explicitly stated this is real money and funds are in the source account; that
statement is not an independently retrieved bank balance. These supplied fields
are now recorded in the specification. Protected binding materialization and
expiry remain preparation steps, not missing beneficiary input from the owner.
QA is a credential/environment selection, not proof of sandbox isolation.
The published image supports QA already; the new CSI/deployment YAML is external
configuration and is not activated by an image-only rollout.

## Implemented

- [Preparation CLI](../Tools/runbook-executor/src/prepareFnbR1Eft.ts) produces approval parameters from the exact protected binding bytes without signing or making network calls.
- [Shared validation](../Tools/runbook-executor/src/fnbR1EftRunbook.ts) is reused for preparation and execution; no separate owner-ID, bank-confirmation attachment or backing reference was added as a prerequisite.
- [Deployment wiring](../deploy/k8s/mcp-runbook-executor/deployment.yaml) now declares LIVE credential references and a read-only binding mount with decimal permission mode 288 (0440).
- [Operator instructions](../Tools/runbook-executor/README.md) document preparation, protected configuration and the existing schema-on-readiness behavior. Existing local handler, registration, persistence and deployment edits were preserved.

## Verification

- [R1 tests](../Tools/runbook-executor/src/fnbR1EftRunbook.test.ts): 36 passed after the deployment permission correction.
- Earlier combined R1/persistence/evidence-import run: 66 passed before adding the single manifest test. Complete executor typecheck passed; the final image also compiled the complete executor successfully.
- Actual candidate startup and HTTP health passed with Docker networking disabled and read-only filesystem, correlation `ef01943a-f3d1-4d6a-8bab-f566e0812faf`, timestamp `2026-09-14T05:46:31.759Z`. Production readiness was NOT tested.
- Packaged preparation CLI `--help` passed offline. Local CLI missing-input validation returned structured failure with no request output.
- Candidate: `korenetsacr.azurecr.io/mcp/runbook-executor:r1-preparation-20260914-0546`.
- Registry index digest independently verified with `docker buildx imagetools inspect`: `sha256:587a1d4d3a01c913ce648d88252d0c85492424c6474c359367791637f934d283`.
- Linux/amd64 manifest: `sha256:d52a1fe21c9f8c4e664e69ac1b1e33e475c57cce8f89c9c25a5659bb659d062c`.

## Remaining Live Steps

1. Activate the QA CSI projection `runbook-executor-fnb-r1-qa` and provision `runbook-executor-fnb-r1[binding.json]` via the approved provisioning path. A previous read-only existence query in `akskoreneet/korenet-copilot` returned no binding secret. This does not establish that bank credentials are absent elsewhere. No secret values were retrieved.
2. Materialize the protected binding from the owner-supplied fields and the selected source-account reference; bind an explicit expiry before signing. The [runbook specification](../config/runbooks/rb-fnb-bw-maiden-zar1-eft-trial-001.yaml) remains the transaction scope. Do not ask again for supplied account/date/BIC/branch fields.
3. Preserve existing executor evidence, then deploy the candidate and reviewed configuration through the approved path. Observed live generation 697 was still on `259b37d6cf551b69d2dd60b86ffdd8c18eb90b154a47e49fee7e6e383ab1f597` with two ready replicas and evidence on `emptyDir`. Do not apply the entire dirty manifest blindly or replace pods before evidence retention is verified. The image-only self-rollout does not provision the R1 configuration.
4. Verify schema readiness and the live R1 registry entry. The configured `koreops-pnr` Service exists in namespace `korenet`; this is not evidence of PNR Armed or a clear kill-switch.
5. Prepare and sign separate dry-run/live parameter objects through the existing approval workflow. Payment execution still needs the exact operator confirmation and passing server-side gates. No confirmation or bank approval is asserted by this receipt.

Initial ACR push was rejected (correlation `7c52aaaf-f2e6-44c1-a04b-b91296855acc`). Refreshing the existing Azure CLI registry login succeeded; the same candidate was then pushed and independently verified. No deployment, schema mutation or payment was performed.