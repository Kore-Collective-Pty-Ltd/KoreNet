# ESSL / ALIE / RCE / K-ALEF: controlled release checklist (M10)

This checklist is an operator handoff, not an executable runbook, approval,
or live deployment. Deploy a simulation-only lab as production infrastructure,
not as a route for real payments or autonomous model promotion.

## Build and release scopes

- Producer: standalone, one-shot, network-disabled container
  (`ESSL/integration/Dockerfile`, repo-root build context). Store artifacts in
  a scoped protected location and hand off exact digests to the separately
  authenticated producer client. No direct SQL credential in the simulator.
- K-ALEF: existing `services/kalef/Dockerfile`, services build context.
  New inbox remains disabled by default. Existing source declares
  `default/kalef-worker` and `default/kalef` (not the Argo umbrella namespace).
  Live deployment ownership and current immutable image must be read back.
- Gateway: `korenet-copilot/mcp-sovereign-gateway`. Separate PR #9842 changes
  the canonical K-ALEF resolver only; do not bundle a policy or identity change.

## Mandatory sequence

1. Reconcile the reviewed PR heads with main. Pass all required CI including
   Python, native producer, disposable SQL, container smoke and gateway
   builds. Obtain independent model, retention and deployment assessment.
2. After reviewed merge and repository-wide CI, an authorized operator dispatches
   `.github/workflows/essl-kalef-integration.yml` on `main` with `source_commit`
   equal to the intended exact main SHA. All three dedicated jobs must pass.
   That workflow archives the smoke-tested images, checks source SHA, image IDs
   and checksums, and uses existing Azure federation to publish only candidate
   SHA/run-tagged images to `korenetsacr.azurecr.io/essl-producer` and `/kalef`.
   Retrieve `essl-production-candidates` for ACR digest readback, source SHA and
   migration hash. This is publication only, not a production deployment or
   independent release approval. Require a separate SBOM/scan and provenance
   review. CI-local image IDs are not registry digests.
3. Verify actual cluster/namespace/workload ownership and Ready-pod rollback
   image digests against authenticated live resource readback. The existing
   GO LIVE deployment status endpoint returned HTTP 404 for `kalef` and
   `kalef-worker` in the 2026-12-29 check; resolve before release.
4. For gateway only, registered executable runbook
   `RB-MCP-SOVEREIGN-GATEWAY-ROLLOUT-001` requires exact immutable image,
   rollbackImage, sourceCommit, rollbackOnFailure, executionIntentObject,
   signed approval, PNR, dry-run and exact confirmation. Verify `/readyz`
   and authenticated K-ALEF tools/list after rollout; a DNS fix does not
   establish JWT/LICK entitlement. Never weaken downstream authentication.
5. Authorized DB owner reviews and applies additive
   `db/azure-sql/131_kalef_essl_worker.sql` in the approved managed SQL resource,
   after backup/recovery readiness. Record exact source SHA and migration
   digest, schema readback, role/procedure review and rollback strategy.
   Provision separate least-privilege Entra workload/database identities
   for producer, reviewer and worker with exact engine/profile/tenant/
   compartment bindings. Do not reuse a broad host SQL identity, grant
   direct table access, or execute the disposable fixture in production.
6. Establish a reviewed resource-specific signed deployment path for the
   K-ALEF workloads and scoped producer/uploader. Do **not** apply the
   umbrella Argo runbook to them merely because it is registered:
   its declared workload namespace is `korenet`, while the K-ALEF source
   declares `default`. Confirm actual GitOps ownership first. No dedicated
   K-ALEF rollout/migration runbook was observed in the live registry.
7. Deploy the immutable worker image with inbox disabled. After database
   and identity preflight, approved scoped activation config sets
   KALEF_ESSL_WORKER_ENABLED=1, KALEF_REQUIRE_MSSQL=1 and exact scope.
   Start in a dedicated synthetic compartment. Run approved simulations
   in all three engines; submit original computed artifacts. Confirm
   PENDING_REVIEW, independent approval, LEASED and RECORDED using the same
   immutable receipt digest, scoped readback and history.
8. Verify restart recovery, retry fencing, rejected cross-scope requests,
   no live financial execution, no promotion, no external feedback,
   monitoring and rollback. Complete independent MQSGA review and register
   deployment/image/SQL evidence. Repeat per authorized profile/compartment.
9. Rollback: disable new claims, reconcile active leases by original digest,
   restore verified prior image/config via signed operator workflow and
   retain SQL history. Do not drop tables in response to a rollout failure.
   Source producers never execute payment instructions.

## Observed release status (2026-12-29, not a certification)

The authenticated executor readiness read reported Bob mTLS transport and
registry ready, but exact operator execution entitlement not verified,
signed approval still required, and direct ChatGPT execution not enabled.
GO LIVE read reported armed and kill-switch inactive; that is general
readiness, not this release's PNR approval. K-ALEF and MQSGA MCP discovery
reported DNS failures; independent assessment and production readback remain
required. No runtime mutation, privilege grant, or rollout was submitted.
