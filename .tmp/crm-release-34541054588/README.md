# CRM Release Approval Package

Prepared 2026-09-11; status updated 2026-09-12. The CRM image rollout completed
successfully after deployment of the bounded verification retry fix.

## Verified Completion

- Runbook: `RB-CRM-PORTAL-ROLLOUT-001`.
- Correlation: `3c1b7542-74ad-45b0-a7cf-d544a18e8726`.
- Executor result: `COMPLETED`, exit code 0, mode `APPLIED`, completed at
   `2026-09-12T16:36:15.679Z`; public surface verified on attempt 2.
- Returned RS256 completion receipt hash:
   `50e44f6e3baf5da603943cd1f09bb80e04cadf1956774a3d76eb7eb8943cc6a6`.
   Receipt signature was returned by the executor; not independently reverified here.
- Independent Kubernetes check: `default/crm-portal` was 1/1 Ready, updated and
   available on image
   `korenetsacr.azurecr.io/crm-portal@sha256:a2ef610bc3b68bcfa3a8aec8a9d07ed648dd0b75c9c279ee8613d1970a6c7106`.
   Application pod `crm-portal-598dd86d69-dgqkh` reported that image ID, Ready,
   zero restarts, and no deletion timestamp.
- Independent HTTP checks: `/health` returned 200 and `status=healthy`, with
   response timestamp `2026-09-12T18:36:53.38371+02:00`.
   `/api/admin-forms/korebank` and `/api/admin-forms/operations` both returned
   401 without authentication.
- Authenticated read-only checks on 2026-09-12: both catalogue endpoints and
   `/api/admin-forms/requests` returned HTTP 200 with `Cache-Control: no-store`.
   All 20 rendered operational form labels matched the workflow catalogue;
   configuration-drafts control was visible. No request contents were reported,
   form fields changed, or operational requests submitted.
- Focused local validation passed for `tests/test_crm_operational_forms.py`,
   `tests/test_crm_control_panel.py`, and
   `services/banking-portal/tests/test_korebank_contract.py` using pytest with
   `--noconftest`. Local role, tenant, replay and adapter checks do not attest
   production request submission or external connectivity.
- Banking adapter configuration requires `KORENET_API_URL`, `LICK_HMAC_KEY`,
   and `BANKING_INTERNAL_TOKEN`. Live deployment metadata includes the URL
   variable and inherited Secret configuration; credential presence and validity
   were not established, and no credential values were read.
- Non-admin production access, banking checker dispatch, insurance assessment,
   external provider connectivity and the separate .NET API deployment remain
   unverified. VellumPay connection work is deferred at the owner's request;
   its `NOT_CONNECTED` status remains unchanged.

The sections below retain historical failure and repair evidence. Consumed
approval envelopes must not be reused. The completed image deployment does not
establish completion of the full banking ecosystem.

## Banking Backend Follow-up

Read-only observations on 2026-09-12, after authenticated CRM verification:

- CRM's configured `KORENET_API_URL` is
   `http://korenet-api.default.svc.cluster.local:8080`.
- Service `default/korenet-api` selects
   `app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korenet-api`.
   The matching pods belong to `default/korenet-korenet-api`, not the separate
   deployment named `default/korenet-api`.
- Both selected containers named `korenet-korenet-api` were Ready and reported
   `korenetsacr.azurecr.io/korenet-api@sha256:7fcc4ddd52b6d6fece3c44cfb9b877fadbe6dd0f0701d7396688cd7d42e1cf7f`.
   The pod-spec image tag was `20260907-cdca4469fe1c`. Recheck at execution time.
- Anonymous public GET `/api/banking/health` returned 200; GET
   `/api/banking/transfer-review/contract` returned 404. This proves the public
   contract is unavailable to that probe, not that a signed internal request
   would have the same outcome. Public ingress-to-service parity is unverified.
- Source defines the version-2 contract in
   `KoreNet.API/Controllers/CoreLedgerAccountsController.BankingBff.cs` and
   CRM requires that contract before checker-review dispatch.
- Existing source runbook `RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03`
   targets the selected deployment/container. Review its entire configuration
   scope and live registration before proposing execution; it is not assumed
   to be image-only. A candidate image receipt, contract inclusion, signed
   read-only connectivity check, insurance data mapping and separately approved
   rollout remain prerequisites. Do not reuse the CRM image-rollout approval.

No service selectors, credentials, backend deployments or financial requests
were changed during these checks. VellumPay remains deferred.

## Follow-up Failure: Ingress Convergence

Correlation `6673d417-549c-46a3-9feb-b93386f4a7b2` was authorized at
`2026-09-12T14:38:29.009Z` and failed at `2026-09-12T14:40:26.363Z`.
Retained Azure Monitor evidence establishes:

- `ContainerLogV2`, ingress pod `ingress-nginx-controller-547c475fc8-dlb47`,
   `2026-09-12T14:39:33Z`: `GET /health`, user agent `Wget/1.21.3`, HTTP 499,
   request/upstream duration 20.019 seconds, upstream `10.224.8.255:8080`,
   backend `default-crm-portal-8080`, request ID
   `458c8c3b91faaddc4fd080f06fd3491a`.
- `KubePodInventory` at `14:38:44Z` maps that upstream to the old pod
   `crm-portal-56d8574b8d-v7ptw`. The target pod
   `crm-portal-598dd86d69-7tjwb` had IP `10.224.10.245` at `14:39:44Z`.
- Target application logs show database initialization completing at
   `14:40:19Z` and graceful termination at `14:40:24Z`; they do not establish
   that the target received the timed-out public health request.

Source workspace (confirmed from the cluster's OMS configuration):
`defaultworkspace-5ebb02ce-71f3-409b-91d3-e33bd7352b03-eus` in
`defaultresourcegroup-eus`. Query the tables above for the UTC window
`2026-09-12T14:38:00Z` through `2026-09-12T14:41:00Z` and the exact pod names.
The similarly named workspace in `korenetprod` is not this cluster's log sink.

Inference: the one-shot public verifier encountered a retiring ingress backend
and timed out, triggering rollback. Confidence: moderate for the complete causal
chain; high for the logged timeout and old-pod mapping. The exact audited
`script.stderrTail` has not been retrieved, so no signed rollback receipt is
claimed here.

Local repair uses the existing verification retry mechanism for CRM: five
attempts, five seconds between attempts, unchanged per-request timeout, health
semantics, image checks, sign-in policy, and automatic rollback. Regression tests
cover transient recovery and bounded failure with exact rollback. All 64 portal
handler/registration tests and TypeScript validation passed. This new retry
change was published as `558d676b7342efa757de7478c0c67d7796fca186` using an
isolated Git index; shared HEAD and staging were preserved. It was subsequently
built in workflow `34704343816` and deployed as executor digest
`3e84cc90c8f3f49cabd099a7f871fda11835ba032ab571ccca1974df12648898`
under correlation `149601a6-e729-486e-89d8-0d56cc4f50e4`. The detached Job
completed, and both new executor pods were Ready with zero restarts. Its separate
build-only proposal is [executor-build-558d676b.parameters.json](executor-build-558d676b.parameters.json).
Do not retry production solely on the strength of these local tests.

## Interrupted Rollout and Executor Repair

- Accepted correlation: `5f0d7f2a-67d4-498f-b8dc-05a701a3fc8e`.
- Executor logs recorded authorization at `2026-09-12T01:15:15.025Z`.
  Pod `mcp-runbook-executor-5cb4df779b-799kb` terminated at
  `2026-09-12T01:16:44Z` with exit code 137 and reason `Error`.
  The exact termination cause is not established by retained events.
- Last verified CRM deployment served the rollback digest below, with 1/1 ready.
  Public health at `2026-09-12T02:15:09.093619+00:00` reported healthy.
  These are historical observations, not current readiness assertions.
- The local portal dispatcher now awaits a worker thread. Approval checks and
  audit routing remain on the main thread; rollout/rollback logic remains in
  the existing handler. A worker failure reports an uncertain mutation outcome
  and does not automatically retry.
- Local validation: 62 portal handler/registration tests passed, TypeScript
  `--noEmit` passed, and touched-file editor diagnostics were clear.
  This is not proof of deployed worker behavior or production completion.

## Executor Release Handoff

1. Isolate the portal handler, its tests, and the async import/call in
   `Tools/runbook-executor/src/index.ts` from concurrent unrelated edits.
   The isolated four-file candidate was tested and published to main as
   `192dae6867b04ca71d0a9733620daccb516ab5fe`. Both focused suites passed
   (62 tests) and TypeScript passed on that candidate. Shared HEAD and index
   were verified unchanged. This historical candidate was followed by the
   convergence retry build and successful executor deployment recorded above.
2. Propose build-only runbook `RB-GLOBALPIPELINES-IMAGE-BUILD-001` with the
   candidate SHA using [executor-build.parameters.json](executor-build.parameters.json).
   Its fixed workflow also builds GlobalPipelines. Neither
   image is deployed by that build. The existing Sentinel build request is
   separate and must not be repurposed or assumed to contain this repair.
3. After retrieving the build receipt, verify the live registration and propose
   `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03` for namespace `korenet-copilot`,
   deployment/container `mcp-runbook-executor`, and the exact new digest.
   The source handler creates a detached rollout Job and returns `ACCEPTED`;
   that response alone is not completion. Require fresh signed approval and
   the exact confirmation for this separate runbook before execution.
4. Verify the detached Job outcome, actual digest, all replicas, health/readiness,
   restart counts, approval/audit behavior, and unchanged sign-in configuration.
   Reconfirm the runtime contains both the worker and access-preservation fix.
5. Only then renew the unchanged CRM approval, execute it, and verify the CRM
   image, access controls, and receipt. Never reuse the consumed approval nonce.

Do not substitute `.github/workflows/runbook-executor-bootstrap-rollout.yml`:
it changes evidence mounts, JWT/environment wiring and numerous RBAC resources.
That broader governance/infrastructure scope is not part of this repair.
`RB-PHASE0-EXECUTOR-BRINGUP-001` is read-only deployment attestation, not the
image-changing dispatcher. No production deployment was performed during repair.

Build: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34541054588
Source: `2053a20b0a2f8d6ad2fde8da3396f6b9346aa8e3`.
Build receipt: [crm-portal-build-receipt.json](../crm-build-34541054588/crm-portal-build-receipt.json).

The target digest is copied from the build receipt. The rollback digest was read
from deployment `default/crm-portal`, context `akskoreneet`, which reported 1/1
ready, one up-to-date, and one available replica. Recheck that baseline before
execution; no fixed observation guarantees future state.

## Sequence

1. Review [dry-run.parameters.json](dry-run.parameters.json). Have an authorized
   signer create a fresh RS256 envelope bound to exactly these parameters and
   runbook `RB-CRM-PORTAL-ROLLOUT-001` through the existing signing process.
2. Provide `CONFIRM RUNBOOK EXECUTION: RB-CRM-PORTAL-ROLLOUT-001` with that envelope.
   The executor must verify PNR, kill switch, authority, expiry, nonce and intent.
3. Only after dry-run success and release checks, review
   [rollout.parameters.json](rollout.parameters.json). It needs a separate fresh
   envelope because its parameter hash differs. Never reuse the dry-run envelope.
4. Verify the deployed digest, replica health, authenticated Admin Forms access,
   non-admin denial, sign-in policy preservation and dependency error states.
   Record the executor result, audit/Teams receipts and any rollback outcome.

The script [mint-golive-arm-approval.ps1](../../Scripts/mint-golive-arm-approval.ps1)
is the existing operator signing helper. Its RunbookId must be explicitly set to
the CRM rollout ID, not its default arming runbook. ParametersJson must be the
exact selected file content. The helper generates a correlation ID, which must
be reused in the executor request. Keep keys and credential values out of chat;
only the signed public envelope and bound parameters are needed.

## Scope and Limitations

- Image-only CRM release; no access-policy changes, financial actions, arming,
  secrets, database migrations or provider provisioning are authorized here.
- The .NET API is a separate image/release. This CRM image does not deploy the
  banking version-2 review endpoint or insurance record-assessment backend.
- VellumPay remains NOT_CONNECTED. Insurance database mapping, provider contracts,
  full financial execution and end-to-end production workflows remain unverified.
- Build success does not prove container runtime smoke, service readiness,
  messaging delivery, full ecosystem completion, or live executor code parity.
- The local runbook implementation preserves sign-in settings; its presence in
  source is not evidence of the live executor's implementation revision. Confirm
  that parity before the mutating rollout.

Do not run the legacy bulk portal rollout scripts as a substitute for this gate.