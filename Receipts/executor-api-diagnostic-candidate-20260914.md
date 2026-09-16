# Executor API Diagnostic Candidate

## Deployed And Live Registration Verified

The owner supplied the exact executor rollout confirmation. The submitted
[parameter record](executor-api-diagnostic-rollout.parameters.json) targets only
`akskoreneet/korenet-copilot/mcp-runbook-executor`, with immutable image digest
`e1e99a7fba7780ad240c24b6ed1e89766fcd4f173383d7b2da5d7172a8d54398`.
Rollout correlation: `cca7f5ce-2c63-43d5-921d-7231eb47ef3f`.

The detached Job `executor-rollout-cca7f5ce-2c6` started at
`2026-09-14T16:32:39Z`. Its logs record the image update at 16:33:25 UTC,
successful rollout at 16:36:19, and exact-image verification at
`2026-09-14T16:36:20.839802540Z`. A bounded Kubernetes wait independently returned
the Job's Complete condition. No second execution request was submitted during
this completion verification.

Post-rollout observations:

- Deployment UID remains `c2705960-18cc-400a-bf96-2c920b5c08dc`.
- Generation and observedGeneration both 701; desired, updated, ready and
  available replica counts are all 2.
- Deployment image equals the approved digest and its self-rollout annotation
  equals the rollout correlation above.
- Pod `mcp-runbook-executor-55c56cfc45-tm7bm`, UID
  `01ee9396-d987-4ace-adb7-c9842bf1510b`, is Ready on the approved image, zero restarts.
- Pod `mcp-runbook-executor-55c56cfc45-xwkr4`, UID
  `a9b9c20b-7aae-4ab7-b999-c7f4544460e1`, is Ready on the approved image, zero restarts.
- The live `runbooks_listRegistered` response includes
  `RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001` as registered, ACTIVE, executable,
  not disabled, and eligible only after arming. Required parameters are
  `tenantId` and `executionIntentObject`; financial and customer-visible mutation
  flags are false.
- The retained Dev recovery bundle still hashes to
  `4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.

Confidence is High for these direct Job, deployment, pod, catalog and local-hash
observations. They verify this executor update, not continuous uptime, restored
pod-local evidence, remote storage durability or diagnostic connectivity. The
export's source pod IDs are now historical; keep that recovery artifact and do
not treat it as a current-pod export for future replacements.

The diagnostic has not been executed and the main API rollout has not been
retried. Diagnostic invocation uses its own exact confirmation:
`CONFIRM RUNBOOK EXECUTION: RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001`, plus a fresh
tenant-bound signed approval and the existing preflight checks. This completion
does not authorize resuming other quiesced workflows or changing evidence storage.

## Scope

Historical local candidate record for the owner-requested registration of
`RB-EXECUTOR-API-CONNECTIVITY-DIAGNOSTIC-001`. The deployment verification above
supersedes the original publication and deployment limitations below; the build
checks remain historical evidence, not proof of diagnostic execution.

- Diagnostic source commit: `dfaa2dbf4a36a1e8e710dffece0feb7b44d1349a`.
- Immutable runtime baseline:
  `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:cfd5eef233e4908e69791363148e0d068dad214a77b88069a2022fe559e83892`.
- Local image: `korenet-review/runbook-executor:diagnostic-47efce07c5e1`.
- Local image ID:
  `sha256:e1e99a7fba7780ad240c24b6ed1e89766fcd4f173383d7b2da5d7172a8d54398`.

## Build And Verification

The diagnostic source was extracted from the commit and built in an isolated
temporary directory with `npm ci --ignore-scripts`. Compilation and 71 tests
across diagnostic, rollout, approval-envelope, PNR and Teams suites passed.
Dependency-install deprecation warnings were not suppressed; this step did not
perform a new dependency vulnerability assessment.

The live baseline image uses `/app/dist/index.js`, unlike the nested path assumed
by the current repository recipe. Its source-commit label is absent. To avoid
reverting unrelated runtime work, the candidate derives from that exact digest.
TypeScript compiler ASTs locate the diagnostic import, registration and dispatch
branch in the compiled source and their insertion anchors in the baseline.
Only those three additions alter the existing entrypoint. Reversing them
reconstructs the original entrypoint byte-for-byte. One diagnostic module is added.

| Artifact | SHA-256 |
|---|---|
| Baseline entrypoint | `b21cecf4a20c12713dce662ccae3d54fd9df886b07b52b175b5fcbd7fdfe0052` |
| Candidate entrypoint | `47efce07c5e120e66334ce7f31a97813aa426170438a1199bb9d2f95528d01cc` |
| Diagnostic module | `42cc334e1711bcf18dd6f0c3d0cba6a29314d726c9ccdb90b3314ad7aa44a14a` |

Image inspection confirms unchanged runtime user (`mcpuser`), entrypoint, command,
working directory, environment, exposed ports and healthcheck. Network-disabled,
read-only container checks validated entrypoint syntax, loading the diagnostic
against the baseline's actual dependencies, and rejecting invalid scope before
network access. The full executor process was not started by these checks.

## Remaining Gates

The modified entrypoint's source map was not regenerated. Full startup, live
diagnosis, current vulnerability assessment and live registry visibility remain
unverified. Image availability does not establish any of them or certification.

The [verified recovery record](executor-export-verification-20260914.md) includes
the owner-designated Dev copy and recorded sync/quiescence attestation. Recheck
pod identity and relevant state immediately before mutation; preserve both copies.
The image-only rollout does not migrate or restore evidence. The retained PVC and
two migration helpers were absent at this inspection. Follow the documented
[storage preparation sequence](../deploy/k8s/mcp-runbook-executor/README.md), not
an unreviewed volume change or an assertion that backup equals restoration.

Executor deployment uses its own confirmed runbook and fresh signed envelope;
the earlier main-API approval cannot be reused. Diagnostic execution subsequently
requires its separate exact confirmation and tenant-bound intent. No API rollout
retry is authorized by deploying this diagnostic.