# Thorium to BW Maiden and Mbele: Preparation

Status: THORIUM_ACTIVATED_BOTH_R11_SUBMITTED_BANK_REJECTED_AG01

## Latest Sequence And Execution Evidence

### Separate R25 Million Approval Preparation Blocked: 2026-09-17

Follow-up source tracing located the recipient-not-found path in
`MovementOrchestratorWorker.DispatchOneAsync`, which looks up TreasuryRecipients
by RecipientCode. This is separate from the direct two-leg treasury orchestrator.
`FNBTreasuryFlowOrchestrator` creates a pending transfer before making its direct
bank calls; the reviewed `TreasuryTransferService.ClaimPendingTransfersAsync`
selects PENDING/PROCESSING movement rows without excluding that transfer type.
This is a potential competing-dispatch path, not proof that duplicate bank
submission occurred. Adding a missing recipient alone is not a verified remedy.
The worker's historical failure cannot establish the direct bank-call outcome.

Read-only service selection identified the serving API pod
`korenet-korenet-api-766bd4cff7-6qzs9`, image
`korenetsacr.azurecr.io/korenet-api@sha256:2e1bc15535fa891419c386066ef7d98dcadd88efaf788444d67c665d08b310b0`.
Its database connection settings reference `korenet-korenet-api-db-connstrings`.
No credentials were read; actual database identity and reviewed-source parity
with that binary remain unverified. No recipient, runbook or financial state
was changed, and no new envelope was prepared during this follow-up.

Read-only investigation correlation `f7f987c9-61be-4380-8f07-67e3f9ded160`.
The operator selected the unchanged `RB-FNB-KORE-COLLECTIVE-R25M-001` flow:
FNB treasury suffix 2095 to corporate suffix 9155, ZAR 25,000,000.00. No new
signature or execution was performed during this investigation.

The authority-provenance response at `2026-09-17T19:17:29.203Z` returned three
integrity-valid accepted approvals dated 2026-09-03. Parameterized reads in
`korenet_fabric.public.TreasuryTransfers` found matching records for correlations
`8345f73b-c7fd-4c1b-ae4e-e76c181fbfcc` and
`bc88693c-2eca-4a6e-ab8c-882b43f91fa8`, both marked `FAILED` with recipient
suffix 9155 not found, null provider reference and null completion time.
The third accepted approval, `23a7463a-6d0d-4e33-a175-03a8f87b50cb`, has no
outcome established by these reads. Acceptance alone is not proof of execution.
No rows for this runbook were returned from `executor_persistence.runs`; that
absence does not resolve historical bank outcomes or prove no funds moved.

The current `korenet_fabric.public.TreasuryRecipients` query returned no match
for the exact destination account as RecipientCode or AccountIdentifier, or for
a Kore Collective name. This is a bounded database finding, not an estate-wide
claim or proof of the current API database configuration. Linked-account
onboarding does not establish presence in this separate recipient store.

Source review of `FNBTreasuryFlowOrchestrator.ExecuteBoundVaultToTreasuryToCorporateAsync`
shows it forces `DryRun=false`; the bound POST must not be used as a readiness
probe. Its two-leg path and best-effort reversal require independent outcome
verification. Current downstream bank readiness and available funds remain
unverified. Resolve recipient registration in the actual serving API store and
historical execution outcomes before preparing a fresh approval. The runbook,
its account bindings, and financial records were left unchanged.

### Both R11 Instructions Rejected By FNB: 2026-09-16

Read-only report inquiry correlation `943b6690-fbe0-447d-be66-3c45c511f039`
retrieved HTTP 200 reports at `2026-09-16T07:02:49.999Z` (BW Maiden) and
`2026-09-16T07:02:50.367Z` (Mbele). Both reports returned group status `RJCT`,
payment-information status `RJCT`, reason `AG01`, and additional information
`TRANSACTION FORBIDDEN`. Each report's instruction ID and original message ID
matched its submitted instruction and reference. Independent local SHA-256 and
structured field assertions passed for both protected raw reports:

- BW Maiden: `13e3ec18a9f4f2f428b17cb1d5f241923574f7f1438010fbcf7a1d5570eb5731`.
- Mbele: `9987b969a29d2539bb173ec5b93bfe1ff2f8015a81aaa073f9d8633487a15668`.

Both ZAR 11.00 instructions were submitted once, but neither is a successful
payment. No beneficiary credit is confirmed. The bank's code does not identify
the precise entitlement/configuration defect; FNB must clarify the rejection.
No retries, claim resets, ledger updates or fabricated completion receipts were
performed. Executor persistence remains `UNKNOWN` from initiation; the independently
retrieved bank reports establish rejection without rewriting immutable execution
records. Raw report files are retained in the existing protected directory under
`r11-bw-report-943b6690-fbe0-447d-be66-3c45c511f039.json` and
`r11-mbele-report-943b6690-fbe0-447d-be66-3c45c511f039.json`.

### Two R11 Instructions Submitted: 2026-09-16

Following the operator's exact `RB-FNB-THORIUM-EFT-001` confirmation, each signed
instruction was submitted once with execution date 2026-09-16:

- BW Maiden, ZAR 11.00, account suffix 6273, correlation
   `92d68e2e-5582-4853-88bc-f811e6a10184`, reference `R11-BW-MAIDEN-F9DE114F`,
   idempotency `005f8104-ed86-4375-b2b3-023d11648661`, executedAt
   `2026-09-16T06:58:51.064Z`, FNB instruction
   `JP5994-JP5994-payments-jsonv1-41574240-015f-4e2c-a1cc-e4920159a4ea`.
- MBELE AND MBELE GROUP (PTY) LTD, ZAR 11.00, account suffix 5596, correlation
   `667e436f-98ac-4e92-8b86-bfa71e1bb75b`, reference `R11-MBELE-E31EEB00`,
   idempotency `2055a9a1-554b-438f-905e-a0a1ae56765b`, executedAt
   `2026-09-16T07:00:16.701Z`, FNB instruction
   `JP5994-JP5994-payments-jsonv1-46baf946-6aa1-4679-9a2a-0156552e4d0e`.

Both FNB initiation responses were HTTP 200. The executor returned its conservative
"result unverified" error; read-only queries against
`korenet_fabric.executor_persistence.runs` and `artifacts` independently established
`submissionAttempted=true`, `upstreamStatus=200`, phase `UNKNOWN`, and no confirmed
beneficiary credit. Stored result and artifact SHA-256 values matched independently
computed SQL hashes for both requests. No retry was performed. These identities
must not be reset or replaced to resend. Bank report inquiries are required before
asserting a terminal outcome; initiation HTTP 200 is not settlement evidence.

### R11 Execution Date Selected By Operator: 2026-09-16

The operator instructed "set executiondate to today and submit". UTC and local
`+02:00` clocks both read 2026-09-16, which was applied to both protected R11
drafts. Amounts, destination details, references and idempotency IDs were retained.
Old payload hashes were preserved as `priorPayloadSha256`; the current payload
hash is unset pending regeneration with a fresh creation timestamp.

The signing-only helper `.tmp/sign-thorium-r11.cjs` pins both reviewed draft
hashes, verifies live activation, preserves payment idempotency IDs, and generates
fresh 300-second operator envelopes with fresh correlation IDs/nonces. Complete
signed parameters are written only to protected storage; console output masks
account numbers. Syntax and both non-signing validation modes passed. No payment
signature was generated by the agent and neither R11 was submitted. Separate
payment approvals and exact `RB-FNB-THORIUM-EFT-001` confirmation remain required.
Prior FNB AG01 rejection remains unresolved; the selected date is the operator's
instruction, not a claim of bank entitlement or bank acceptance.

### Post-Repair Activation Completed: 2026-09-16

The fresh operator envelope for correlation `664c82ba-4e71-4916-9df3-13ef1189b8af`
was submitted once with the retained exact activation confirmation. The executor
accepted the approval at `2026-09-16T06:44:59.345Z` and returned `ACCEPTED` at
`2026-09-16T06:45:12.806Z`, creating Job
`fnb-thorium-664c82ba-4e71-4916-9df3-13ef1189b8af`.
Readback at `2026-09-16T06:46:14.7762982+00:00` showed the worker active and the
deployment still at generation 725/resource version `1233755561`, two ready
replicas, and neither activation flag present. Completion was not yet established.
The Job subsequently completed at `2026-09-16T06:47:56Z`. Independent readback
at `2026-09-16T06:52:33.9586408+00:00` verified generation/observed generation
726, resource version `1233824117`, and desired/ready/updated/available replicas
all 2. Both live replacement pods (`mcp-runbook-executor-67fb9bccb4-45j6m`, UID
`9b91c6e2-b579-47e9-8b58-e54b560f5032`; and
`mcp-runbook-executor-67fb9bccb4-69csh`, UID
`04fa5136-6cc9-4662-8f2f-51fe2a0b6f30`) had zero restarts, the approved repair
digest, `RUNBOOK_DISABLE_FNB_THORIUM_EFT=false` and `FNB_THORIUM_ALLOW_SEND=true`.
Do not reuse this accepted envelope. No payment was submitted. The two protected
R11 drafts remain unsigned, `execute=false`, dated 2026-09-15, with date-convention
review required; their old creation timestamps cannot be submitted.

### Post-Repair Activation Prepared: 2026-09-16

Operator export `8509647b-f3b5-4b53-98c0-b2f3e6e6cd6d` was verified against
generation 725, resource version `1233755561`, and both live repair-image pods.
Its SHA-256 is `2599972eb3183b77b4d2324e1840c544b5164159d8cab320403156bd4a009abf`.
Recovery item `01FPYREH52POVMWZO7DFG22H5WLJ3Z4US7` (1575 bytes) was independently
downloaded and hash-verified at `2026-09-16T06:31:33.5563346+00:00`; grants
remained Bryan and the retained KoreNet Owners group, with no sharing links.

The operator activation helper now pins the `18ab03de...` repair image and this
export/recovery. Read-only validation passed the activation planner, detached
worker builder and exact owned-pod evidence checks. The only planned mutations
are `RUNBOOK_DISABLE_FNB_THORIUM_EFT=false` and `FNB_THORIUM_ALLOW_SEND=true`.
Canonical activation parameter hash:
`4e5629eb4097c5a0241c92d17b1ef056a7a961ae428cc8fa31eda4484ae078f0`.
No new signature, activation or payment was submitted during this preparation.

### Patch Transport Rollout Completed: 2026-09-16

The operator confirmed `RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03` and supplied
a fresh RS256 envelope for correlation `cbc51a24-fc4d-4e18-a4d2-b5b6cdddfd68`.
The executor accepted it at `2026-09-16T06:26:27.423Z` and returned `ACCEPTED`
at `2026-09-16T06:26:30.426Z`, creating Job `executor-rollout-cbc51a24-fc4`.
The Job completed at `2026-09-16T06:27:50Z`. Independent readback at
`2026-09-16T06:28:17.9951573+00:00` verified generation/observed generation 725,
resource version `1233755561`, and desired/updated/ready/available replicas all 2.
Both replacement pods ran the approved `18ab03de...` digest with zero restarts:
`mcp-runbook-executor-78c7ff97bb-24zdn` (UID
`1a6ad714-d32b-4449-9504-dcfe41cadc0b`) and
`mcp-runbook-executor-78c7ff97bb-wwcmk` (UID
`807fe739-202d-409f-b4c5-17b646154da0`). The old pod was terminating at readback;
the subsequent read-only deletion wait returned successfully. Thorium's two
activation flags remained absent. Post-rollout export/recovery and a separate
activation approval are required before proceeding; neither R11 was submitted.

The exact reviewed parameters are in
[executor-patch-transport-rollout.parameters.json](../../../Receipts/executor-patch-transport-rollout.parameters.json),
canonical hash `f197fef3a906ef98735f5fa38de3c80d3893cba6456dd730391002b554866259`.
Export `5689cf56-dbcf-4fcc-9ed7-1a7b3c8ee96f` passed current owned-pod validation
against resource version `1232226343`; its SHA-256 is
`7fab4e43cf728607927cf37cd9e4478b52146473fa12536331872ef2169918fe`.
Recovery item `01FPYREH2UNKXFIXAMBND3FKMVCXQQFCP5` was downloaded independently
and hash-verified at `2026-09-16T06:12:16.1307974+00:00`; access remained Bryan
and the retained KoreNet Owners group, with no sharing links.

This approval covers the repair image only. No Thorium activation or payment
was submitted. The old activation helper is pinned to pre-rollout evidence and
must not be reused after pod replacement. The accepted envelope must not be reused.

### Patch Transport Repair Published; Fresh Export Required

On 2026-09-16 the temporary patch-file transport repair was packaged as a
one-module overlay on the current `566d0d17...` image and published at:

`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:18ab03de2c061e3fd224e946848e65291f0a9eaf298b3fa2138a2cc332bbf771`

Tag: `patch-file-transport-eae8608d-20260916`. Independently pulling that digest
verified the compiled helper SHA-256 as
`eae8608d3653ab45bcedc82c58dd8ef092742ad7c106ff104d1876ac2d8a9999`.
Application inventory comparison found exactly one changed file across 397
files: `/app/dist/executorPnrDnsRepairRunbook.js`. The packaged Linux test used
actual kubectl in local mode, no network, UID 1000, read-only root and temporary
memory-backed storage; patching, mode-0600 permissions and cleanup passed.
Initial registry authentication expired; refreshing the existing tenant-bound
operator login resolved publication without exposing credentials.

Live readback at `2026-09-16T05:57:50.0108238+00:00` remained generation 723,
resource version `1232226343`, image `566d0d17...`, with two of two replicas ready.
The latest protected export `c14f9266-e0a4-488e-b3ba-11ac329c6c6c` binds resource
version `1231754067`, so it cannot satisfy the exact current-baseline check.
A fresh operator export and independently verified protected recovery copy are
required before preparing reviewed parameters and a new 300-second operator
signature. No rollout, Thorium activation, signature or payment was performed.

### Patch Transport Repair Verified Locally

The patch-input failure is now reproduced independently in the published
`566d0d17...` Linux image: Node `spawnSync` with input and kubectl's
`--patch-file=/dev/stdin` returns `open /dev/stdin: no such device or address`
before reaching Kubernetes. This establishes a concrete transport defect; it
does not prove that no additional runtime blocker exists.

The current working tree already contained `withExecutorPatchInput` in
[the shared wrapper](../../../Tools/runbook-executor/src/executorPnrDnsRepairRunbook.ts).
It writes an exclusive mode-0600 file inside a fresh temporary directory,
passes only its filename to kubectl, and cleans up in `finally`. Non-patch stdin
is preserved. That repair was retained, and a real child-process regression was
added to the existing test file rather than duplicating the implementation.

Validation completed: four focused patch transport tests, executor TypeScript
checking and compilation, and 58 DNS/Thorium worker tests passed. One known
unrelated DNS registration/packaging assertion was excluded. An offline Linux
container test mounted the compiled wrapper into the published image, ran its
actual kubectl against a local synthetic ConfigMap, and verified successful
patching, mode 0600, and cleanup. It used UID 1000, read-only root, temporary
memory-backed storage, dropped capabilities and disabled networking.

No image publication, production rollout, activation, signature or payment was
performed in this repair verification. The repaired compiled wrapper is in
`%TEMP%/korenet-patch-transport-repair-dist`; this is local build output, not a
deployed artifact. Existing approval, PNR, evidence and tenant checks are unchanged.

### Repaired-Image Activation Attempt Failed: 20:47 UTC

The newest operator-signed activation, correlation
`e364cef5-99f6-4dee-a96d-1054dc03efd8`, was submitted once with retained exact
confirmation after expiry and current binding validation passed. Parameter SHA256:
`670f6952df3b4e2f78be8026509d88e0066dd998fc408d32fb497cb14e9f69ce`.
Correlated runtime logs record signed approval accepted at
`2026-09-15T20:47:30.073Z`, authorization at `20:47:30.136Z`, activation
preflight start at `20:47:32.227Z`, and `PREFLIGHT_FAILED` at `20:47:37.895Z`.
The executor returned FAILED. No retry followed.

Independent readback at `20:48:04.1761961Z` found no corresponding activation
Job, unchanged generation 723/resourceVersion `1231754067`, two ready replicas,
and neither Thorium flag present. Read-only cluster/deployment/evidence checks
under executor service-account impersonation passed. Server-side dry-runs of
the flags-only patch and generated worker Job also passed under that identity;
the Job admission probe used inert approval placeholders and did not create a Job.
The first local patch probe used Linux `/dev/stdin` on Windows and failed locally;
the corrected inline-patch dry-run passed. This local error does not explain the
deployed Linux failure.

The deployed PNR URL is the existing non-absolute cluster DNS URL on port 8080.
No explicit or inherited status-path, timeout or disabled override was found.
These checks do not establish why the runtime preflight failed. The inner PNR
decision and exact failing Kubernetes operation are hidden by the generic failure
wrapper; offline success is not proof of in-pod runtime success. No further
permission, probe, timeout or identity changes are justified by this evidence.
Retain the failed approval/claim and do not request another signature until the
remaining runtime blocker is diagnosed. No activation or R11 payment occurred.

### Repaired-Image Activation Prepared: 20:44 UTC

Export `c14f9266-e0a4-488e-b3ba-11ac329c6c6c` passed independent verification
against supplied SHA256
`5897c7a07c2e8656f767446d7781e7704699c19265a537835c1f98e95e5fc70c`
at `2026-09-15T20:43:25.828391Z`, causation
`88edf887-9cc7-4325-854d-ad440ae157d4`. Operator event timestamp was
`20:42:07.470215Z`; bundle timestamp was `20:42:26.238999Z`.
Both current pod records and resourceVersion `1231754067` matched the live
inventory, with zero files in each export. Quiescence is operator-attested.

The [repaired-image recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/07%20-%20Operations/Executor%20Recovery%20f45b3736-4883-470d-827e-8536b456fba0/executor-evidence-c14f9266-e0a4-488e-b3ba-11ac329c6c6c.json)
has item ID `01FPYREH7M54QOIBICHNEZRVVSUVTFESPV`, size 1571 bytes, ETag
`"{E420EFEC-0205-493B-98D6-B2A5665249F5},1"`. Independent download matched the
hash and passed bundle verification at `20:44:01.368801Z`, causation
`0878640c-8096-43ee-b2f4-63dede4de2c5`. Version and restricted grants passed
at `20:44:02.2372564Z`; local ACLs passed. Earlier exports were retained.

The existing activation signing helper now references this export and recovery
item and pins repaired image `566d0d17...`. Planner, worker Job construction and
current evidence checks passed without signing or execution. Canonical parameter
SHA256: `670f6952df3b4e2f78be8026509d88e0066dd998fc408d32fb497cb14e9f69ce`.
The only planned changes remain the two Thorium enablement flags. Retain the
operator confirmation for `RB-FNB-THORIUM-ACTIVATION-001`; a fresh signature is
pending. No activation or payment occurred in this verification step.

### Audit Repair Retry Completed: 20:36 UTC

Only the newest supplied approval, correlation
`cd043fd0-8661-4cd5-a655-5e8087375e10`, was submitted for the image-only
retry. Its parameter SHA256 was
`5baa1ae1860e62cbaa115ac8c49788ffd4b227c4952c2b05643e767890f58b06`.
Expiry, current baseline and export coverage passed before dispatch. Server
approval acceptance was recorded at `2026-09-15T20:34:20.322Z`, envelope
SHA256 `e5afd60a712ba784317352057d84a6462a198f424ed53fbff92d8fca9839800e`.
The executor created `executor-rollout-cd043fd0-866` at `20:34:26.406Z`.
The older supplied approvals were not reused.

Job completion timestamp: `20:36:30Z`. Independent verification at
`20:36:49.6510142Z` found generation/observedGeneration 723, resourceVersion
`1231754067`, and desired, total, ready, updated and available replicas all
equal to two. Deployment and both owned-pod runtime image IDs matched
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:566d0d176db6d542df8f18c21d307cc31e8ee12e614e69f05fc6a095394642ee`.
New pod UIDs: `171f24e6-ba6a-4da7-9c8f-6da13872bd1d` and
`e719132f-d7ff-4388-ac55-3655525c6981`; both recorded zero restarts.

The repair image rollout is complete. Both Thorium enablement flags remain
absent; no activation or payment was included. The pre-rollout recovery copy
is retained for the replaced pods. The separate activation still requires
evidence for these new pod identities and a fresh parameter-bound approval;
neither R11 payment has been submitted. Successful retry does not establish
the root cause of the previous pod's startup failure.

### Post-Rollback Export And Retry Preparation: 20:08 UTC

Operator export `22a57500-c6d8-4a4b-a588-cfa118706f5b` independently verified
against supplied SHA256
`68253bf8ddd914916c2f7be4b653712b591801488878181593e880f2b7d05e69` at
`2026-09-15T20:07:36.682740Z`, causation `53a82f60-94c8-468d-877b-7573a0df5142`.
Operator event timestamp: `20:06:53.858096Z`; bundle timestamp:
`20:07:10.849727Z`. Live deployment UID, resourceVersion `1231288664`, and
both full current-pod records matched. Both exports have zero files; current
pods run `6a6d31e4...` with zero restarts. Quiescence is operator-attested.

The [post-rollback recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/07%20-%20Operations/Executor%20Recovery%20f45b3736-4883-470d-827e-8536b456fba0/executor-evidence-22a57500-c6d8-4a4b-a588-cfa118706f5b.json)
has item ID `01FPYREHYYN7QVIKXAVRAISYXKGY6RIYLJ`, size 1569 bytes and ETag
`"{54E16F18-E02A-40AC-8962-EA363D146169},1"`. Independent remote download
matched the supplied hash and passed bundle verification at `20:08:24.429743Z`,
causation `994ef293-efff-47aa-9eec-5f6614a8809d`. Stable remote version and
restricted grants were verified at `20:08:25.3367411Z`; local ACLs also passed.
No prior export was overwritten.

The existing [image-only repair retry request](../../../Receipts/thorium-audit-repair-rollout.parameters.json)
now references this verified export, recovery item and current deployment version.
The image remains the same `566d0d17...` candidate; no speculative probe or image
change was made. New canonical parameter SHA256:
`5baa1ae1860e62cbaa115ac8c49788ffd4b227c4952c2b05643e767890f58b06`.
The signing helper is pinned to this hash and passed unsigned live baseline and
export-coverage checks. Previous signed parameters remain historical and must not
be reused. A fresh operator signature is pending; rollout confirmation is retained.
No rollout retry, activation or payment occurred in this preparation step.

### Repair Rollout Startup Investigation

After the requested fix/retry, read-only investigation used Log Analytics
workspace `6a1f4113-41c9-4893-a0fa-82f0becb4cca` for the exact UTC window
`2026-09-15T18:12:00Z` through `18:20:00Z`. `ContainerLogV2`, filtered to the
two target pod names, returned HTTP-listener and started messages for
`mcp-runbook-executor-85d8dc5844-lp6x9` at `18:13:13Z`, and no log rows for
`mcp-runbook-executor-85d8dc5844-g6867`. Absence of retained logs is not proof
that its process never ran. `KubePodInventory` independently confirmed the
failed pod's image-pull errors followed by Running and Terminating observations,
with recorded restart count zero. The corresponding K8SNode CPU/memory `Perf`
query returned no samples; no resource-pressure conclusion is supported.
The failed node's current conditions report Ready without pressure or runtime
problem conditions, which does not establish its historical startup behavior.

An offline test of the repaired image's actual HTTP entrypoint, limited to
0.5 CPU and 2 GiB with networking disabled, returned `/healthz` 200 and
`/readyz` 503 after 2018 ms in its existing deferred read-only startup mode.
The test supplied only non-production settings and no approval dependencies.
Initial eager-mode test exits reflected missing test approval/audit settings;
they were not evidence of the live failure. No production deferral, probe or
timeout setting was changed. This test establishes listener startup in the
isolated mode only, not production readiness or the failed pod's root cause.

No further code defect or node-wide cause was established. Do not claim a root
cause fix, change probes to manufacture success, or quarantine the node on this
evidence. A same-image retry remains a separately signed rollout, not a completed
repair. The recovered deployment now contains replacement pod
`mcp-runbook-executor-fd7dbc6d5-6drkj`; the previous export and signed baseline
cannot be reused. A fresh operator export/recovery and freshly bound approval
are required before retry. No rollout retry, activation or payment occurred
during this investigation.

### Audit Repair Rollout Failed; Automatic Rollback Verified

The wait for `executor-rollout-7ffea5e6-db5` timed out. Subsequent Job logs
confirmed the target rollout timed out and the runbook restored its previous
image; this was not a successful repair deployment. Job status became Failed
with `BackoffLimitExceeded` at `2026-09-15T18:19:16Z`.

Independent readback at `18:19:37.6866900Z` verified image
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:6a6d31e4e4060f2b2a976a5c0bd9fbddfed123b64798cce950c7454b4099cc46`,
generation/observedGeneration 721, resourceVersion `1231288664`, and desired,
total, ready, updated and available replicas all equal to two. Both Thorium
flags remain absent. No activation or R11 payment was performed or retried.

Target-pod events for `mcp-runbook-executor-85d8dc5844-g6867` recorded a registry
token HTTP 401 at `18:13:42Z`, successful image pull at `18:15:25Z`, container
start at `18:15:44Z`, and readiness/liveness connection-refused responses on
port 8080. Another target-image pod was ready during recovery. These events
establish pull and startup-readiness problems on the named pod, not their root
cause or a fleet-wide registry outage. Further diagnosis is required before a
new rollout approval. Retain the failed Job and existing evidence; do not reuse
the consumed approval. The pre-rollout export is historical after replacement
of source pods, not current activation coverage.

### Audit Repair Image Rollout Accepted

The exact operator-signed repair rollout request was submitted once through
`RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`, correlation
`7ffea5e6-db57-4003-b10a-92f11223745b`. Expiry, parameter hash, current baseline
and export coverage validation passed before dispatch. Server approval acceptance
was recorded at `2026-09-15T18:12:26.495Z`; envelope SHA256
`1173cbcb14f0a16638de0aa7192bada07ad2362ef4d38db06cf233b9abdbc58d`,
nonce SHA256 `c1e892550b3b3d94411b7da5ead826130d496f0f6eb9e44695fa738658e65a9f`.
The executor returned ACCEPTED at `18:12:29.868Z`, creating
`executor-rollout-7ffea5e6-db5`. Previous image is `6a6d31e4...`; approved
target is `566d0d176db6d542df8f18c21d307cc31e8ee12e614e69f05fc6a095394642ee`.
Job completion and independent runtime verification are pending at this record.
No Thorium activation or payment was included in this request.

### Worker ConfigMap Compatibility Repair Published

Read-only deployment and ConfigMap inspection established the existing audit
source: the executor imports `mcp-common-config` via `envFrom`, which contains
`SERVICE_BUS_NAMESPACE_FQDN=korenet-servicebus.servicebus.windows.net`. The worker
builder previously searched explicit env entries only. This was an implementation
compatibility defect, not a new bank prerequisite or a missing namespace value.

The repaired builder emits a required single-key `configMapKeyRef` only when
the deployment has the exact canonical ConfigMap import and no explicit namespace
override. Explicit overrides retain precedence. Missing, prefixed, optional or
ambiguous imports are refused. It does not copy all envFrom settings, retrieve
secrets, or alter payment/approval/PNR controls. Thirty focused activation tests
passed; the isolated five-suite regression passed 119 tests with no skips and
TypeScript compilation passed. The packaged builder also passed against live
deployment metadata offline, with no Job created.

A one-module patch image based on the running `6a6d31e4...` digest is published:
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:566d0d176db6d542df8f18c21d307cc31e8ee12e614e69f05fc6a095394642ee`.
The entrypoint and five checked payment/persistence/approval/PNR modules remained
byte-identical to the base. The published digest was pulled and its repaired module
matched the tested compiled SHA256
`48684ea9b139ae519c606f3ddf14c1a3bc0417533520241187d2cae9724f5127`
at `2026-09-15T17:48:13.7904875Z`, correlation
`e3250b4a-9a6c-4045-a23e-8696d54dce40`. Source changes remain uncommitted.

The [repair-only rollout parameters](../../../Receipts/thorium-audit-repair-rollout.parameters.json)
have canonical SHA256
`5bbad1f6f72dfa6ac30a5e8fe1b46eea405d8c7dcdd2d729f02b914ade441bd6`.
The signing-only helper `.tmp/sign-thorium-audit-repair.cjs` passed unsigned
validation of this hash, the current deployment and existing export coverage.
The activation helper now pins the repaired image and cannot sign for the broken
image. No operator signature, rollout, activation retry or R11 payment occurred
in this repair step. Execution awaits a new parameter-bound rollout approval;
subsequent activation and each payment retain their separate approval gates.

### Second Activation Attempt: Worker Audit Configuration Missing

The fresh operator approval for correlation
`f356e5e6-876b-425e-8ae4-78b9cb35e959` was submitted once with the retained
activation confirmation, after local expiry and binding validation passed.
The executor returned FAILED. Readback at `2026-09-15T17:33:33.1915475Z`
found no corresponding activation Job, unchanged generation 717 and
resourceVersion `1231007764`, two ready replicas and no Thorium flags.
No retry or payment followed.

An independent non-mutating invocation of the deployed candidate's pure Job
builder against the live Deployment reproduced
`Worker audit or approval configuration missing`. Of its required explicit
environment entries, only `SERVICE_BUS_NAMESPACE_FQDN` is missing. Registry,
Teams webhook and PNR token entries exist as Secret references. This establishes
a worker-construction blocker; raw server-side exception detail remains withheld.
It does not establish whether a namespace value exists through other configuration
sources, or whether the worker identity has Service Bus data-plane permissions.

The signing helper previously checked the planner and evidence but omitted Job
construction. It now checks the Job builder before signing. A focused negative
test verified refusal at `worker-configuration`, with no signature or execution.
Do not request another approval until that worker configuration is repaired and
validated. The previous namespace-read grant remains installed; do not recreate
or widen it. Runtime repair and separately approved activation remain pending.

### Cluster-Identity Read Grant Installed By Operator

The operator reported creating the prepared ClusterRole and ClusterRoleBinding.
Independent live verification at `2026-09-15T17:29:15.933Z` matched both objects
against manifest SHA256
`dd9abf8db85ebf00ba0d8f2e93ec5e80bb4b1a52c63861034c34f333084d0ce0`:
ClusterRole UID `4814d816-c051-4845-9eec-cb42b5e47664`, ClusterRoleBinding UID
`9ed0dba4-36ce-418f-b058-686837805f41`, both named `api-redis-cluster-identity`.
Rules permit only core namespace `kube-system` get; the binding's sole subject
is the existing executor service account. Effective authorization now returns
YES for that named read. The agent did not install or widen permissions.

The read-only activation helper subsequently passed with unchanged parameter
SHA256 `4ec61450787add54987ce5b7f47e90480dbd86615bc2e816726e00dc9b30cd1b`,
deployment resourceVersion `1231007764`, and export `1eb1fe84...`. This resolves
the identified missing-permission blocker, not proof that runtime activation has
completed. Retain the operator's exact activation confirmation; obtain a fresh
signed envelope rather than reuse the failed attempt's consumed approval. No
activation retry or payment occurred during these checks.

### Cluster-Identity Grant Prepared, Not Applied

Following operator approval to prepare the narrow grant, created the
[standalone cluster-identity read manifest](../../../deploy/k8s/mcp-runbook-executor/rbac-cluster-identity-read.yaml).
It reuses the existing `api-redis-cluster-identity` ClusterRole and binding names
from the [Redis verification manifest](../../../deploy/k8s/mcp-runbook-executor/rbac-api-redis-verification.yaml),
but excludes that manifest's unrelated service-proxy Role and RoleBinding.
Exact structured comparison confirms the two cluster-scoped objects are identical
to the existing declared pair. The only rule is core `namespaces`, resourceName
`kube-system`, verb `get`; the sole subject is `mcp-runbook-executor-sa` in
`korenet-copilot`. No secrets, list/watch, wildcard, impersonation or mutation
permission is granted by this proposal.

Manifest SHA256:
`dd9abf8db85ebf00ba0d8f2e93ec5e80bb4b1a52c63861034c34f333084d0ce0`.
Named read-only live checks found both objects absent at preparation time.
No server-side apply, grant installation, activation retry or payment occurred.

Installation handoff: a separately authorized operator or approved installer must
verify this hash, recheck both names immediately before creation, and refuse any
conflicting existing object. Reuse an identical existing pair without duplication;
do not overwrite it or install the full Redis manifest under this narrow approval.
After installation, verify exact live rules/subject/roleRef and positive effective
`get namespace/kube-system` access. Any broader effective permissions must be
attributed to their existing grants, not falsely described as introduced here.
The executor must not grant itself this permission. No new executor runbook has
been registered for this preparation; its original activation confirmation does
not authorize an RBAC installation. Activation needs a fresh approval after repair.

### Activation Attempt: Cluster-Identity Read Blocked

The operator supplied the exact activation confirmation and signed envelope for
correlation `08b3153c-91e5-4e91-bca7-cda06f24a784`, parameter SHA256
`4ec61450787add54987ce5b7f47e90480dbd86615bc2e816726e00dc9b30cd1b`.
Local expiry, plan and current export coverage validation passed before the
single governed executor invocation. Executor logs record signed approval
accepted at `2026-09-15T17:19:35.315Z`, authorization at `17:19:35.362Z`,
activation preflight start at `17:19:36.756Z`, and `PREFLIGHT_FAILED` at
`17:19:38.130Z`. The returned activation result was FAILED; no retry followed.

Independent readback at `17:19:54.8403485Z` found no activation Job for this
correlation, unchanged generation 717/resourceVersion `1231007764`, two ready
replicas, unchanged `6a6d31e4...` image and neither Thorium flag present.
Effective authorization checks for `mcp-runbook-executor-sa` returned NO for
`get namespace/kube-system`, and YES for named executor deployment get/patch,
ReplicaSet list, pod list and Job create. Reading `kube-system` is the first
Kubernetes operation after activation's initial audit and is required to compare
the signed cluster UID. The missing read permission blocks that preflight;
raw Kubernetes error details are suppressed by the runtime.

Remediation requires separately approved installation of a narrowly scoped
cluster-level grant: core `namespaces`, resourceNames `[kube-system]`, verb
`get`, bound only to the existing executor service account. No RBAC mutation,
identity-check bypass, activation or payment was performed. Preserve the consumed
approval/claim; after remediation, use a fresh approval and inspect state before
any retry. This is not authorization to grant other namespace access.

### Post-Rollout Activation Evidence: 17:04 UTC

Operator export `1eb1fe84-1f2c-4ca3-bf4b-af58df3fa79c` was independently
verified against supplied SHA256
`408435a4237eae135429dd277241829083373588f862583a273c75e090ce3a72` at
`2026-09-15T17:03:50.349596Z`, causation `97d85df9-0d52-41ca-a2db-9a4e0529c4bc`.
The operator event timestamp is `17:01:25.695072Z`; bundle timestamp is
`17:01:42.479044Z`. Both complete generation-717 pod records and deployment
resourceVersion `1231007764` matched the live read-only inventory. Both pod
exports contain zero files. Quiescence remains the operator's attestation.

The [post-rollout recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/07%20-%20Operations/Executor%20Recovery%20f45b3736-4883-470d-827e-8536b456fba0/executor-evidence-1eb1fe84-1f2c-4ca3-bf4b-af58df3fa79c.json)
has item ID `01FPYREHZY2NGNXSICXZD3KIB2D5J7DT5B`, size 1573 bytes and ETag
`"{DB4CD338-02C9-47BE-B520-3A1F53F1CFA1},1"`. Independent download matched
the supplied hash and passed bundle verification at `17:04:49.341616Z`,
causation `0abe11ee-2b75-4adb-9247-c24be7fb1b0d`. Remote version and restricted
grants to Bryan Maiden and retained KoreNet Owners passed readback at
`17:04:51.0808731Z`. Local directory/file ACLs were also checked.

The signing-only helper `.tmp/sign-thorium-configuration-activation.cjs` now
validates the exact activation request without signing or mutation. Its initial
coverage check failed with Node's default output buffer; matching the deployed
worker's bounded 8 MiB buffer resolved the helper failure. The deployed evidence
checks themselves were not relaxed. Canonical activation parameter SHA256:
`4ec61450787add54987ce5b7f47e90480dbd86615bc2e816726e00dc9b30cd1b`.
The plan adds only `RUNBOOK_DISABLE_FNB_THORIUM_EFT=false` and
`FNB_THORIUM_ALLOW_SEND=true`. Fresh operator signature and exact confirmation
for `RB-FNB-THORIUM-ACTIVATION-001` remain pending. No activation or payment
occurred. This approval will not authorize either R11 submission.

### Activation-Image Rollout Dispatch

The operator supplied a parameter-bound approval for image-only rollout to
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:6a6d31e4e4060f2b2a976a5c0bd9fbddfed123b64798cce950c7454b4099cc46`.
The exact request was submitted once through
`RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03`, correlation
`f32f36f3-f7f5-4426-87a1-c3024cef421a`, using the retained operator confirmation.
The expiry and signed generation-715 baseline were checked before dispatch.
Server approval acceptance timestamp: `2026-09-15T16:54:11.605Z`.
Envelope SHA256: `99fe3153fd4d7e41d1bb10fd7ae7bc986aa698574ce7e2168115b7f793cc5837`.
Nonce SHA256: `84653e1af447809cb90d024162b154c0bf875d7dde546bc0b9172e02f687b8f2`.
The executor returned ACCEPTED at `16:54:15.913Z`, creating
`executor-rollout-f32f36f3-f7f`, with previous image `b770245...`.
At dispatch, Job completion and independent rollout verification remain pending.
No Thorium flag activation, ledger migration or financial submission was requested.

Completion subsequently verified: Job condition Complete, completion timestamp
`2026-09-15T16:56:43Z`. Independent deployment check at `16:57:11.1691335Z`
found generation/observedGeneration 717, resourceVersion `1231007764`, and desired,
ready, updated and available replicas all equal to two on the approved digest.
Owned-pod runtime image IDs also matched the full `6a6d31e4...` digest:
`mcp-runbook-executor-fd7dbc6d5-q9d2j` (UID
`b9bd15d4-4ea3-4a4c-83a1-d1a5abc58acf`) and
`mcp-runbook-executor-fd7dbc6d5-gpxln` (UID
`d3d88e2d-64cc-4558-95fd-7bed53eb6dc3`), each with zero restarts.
The new live catalogue contains exactly one registered, non-disabled
`RB-FNB-THORIUM-ACTIVATION-001` with `movesMoney=false` and execution path
`fixed-scope-thorium-activation-job`. `RB-FNB-THORIUM-EFT-001` remains disabled;
both Thorium enablement flags remain absent from the live container env list.
The image-only rollout is complete. Activation and both R11 payments are not.
The retained pre-rollout export protects the replaced pods; activation requires
fresh evidence covering these new pod identities and a separate signed approval.

### Current-Pod Export And Recovery: 16:42 UTC

Operator export correlation `4871e61e-041a-4768-94c2-a65c085afd1f` has SHA256
`bf104fac52d7e67f2ec3f7c8922551bc3c2a192f941d2fe61b293a3b6af04e99`.
The supplied operator event timestamp is `2026-09-15T16:41:01.646724Z`;
the bundle timestamp is `2026-09-15T16:41:19.213875Z`. Both are preserved.
Independent original verification passed at `16:41:51.830800Z` with causation
`3477f9e3-4c08-4910-92e4-1fb33068339b`. Read-only live inventory matched the
Deployment UID, resourceVersion `1230697077` and both full pod records. Both
exports contain zero files. Quiescence is operator-attested, not an automatic
drain. The local file ACL passed the current-user/SYSTEM-only check.

The unchanged bundle was stored in the existing restricted KoreNet Docs recovery
folder, without overwriting earlier exports:
[current recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/07%20-%20Operations/Executor%20Recovery%20f45b3736-4883-470d-827e-8536b456fba0/executor-evidence-4871e61e-041a-4768-94c2-a65c085afd1f.json).
Item ID `01FPYREH2MBLBFDWLHFNFYXFHEJV7Q653L`, size 1569 bytes, ETag
`"{51C20A4C-67D9-4B2B-8B94-E44D7F0F776B},1"`.
An independent remote download matched the supplied hash and passed the bundle
verifier at `16:42:55.905877Z`, causation `5f64e660-2565-4d70-98b6-9ba1ba334b52`.
Stable ETag/size and grants to Bryan Maiden and retained KoreNet Owners were
verified at `16:42:57.8183484Z`; no sharing link was created.

This supersedes the stale-export blocker below for the observed generation-715
snapshot only. Maintain quiescence and recheck before replacing pods. No rollout,
activation or payment occurred. Fresh signed rollout approval remains pending;
the export receipt itself is not execution approval.

### Thorium Activation Candidate

Implemented [RB-FNB-THORIUM-ACTIVATION-001](../../../config/runbooks/RB-FNB-THORIUM-ACTIVATION-001.yaml)
with a separate [activation handler](../../../Tools/runbook-executor/src/fnbThoriumActivation.ts)
and [tests](../../../Tools/runbook-executor/src/fnbThoriumActivation.test.ts).
It changes only the two Thorium flags on the fixed executor. Cluster, deployment
UID/resourceVersion, running image, canonical QA references, tenant, stable
replicas and verified-empty current-pod evidence are checked. The detached worker
rechecks the exact signed approval and PNR before mutation. No Secret reads,
RBAC grants, bank calls, image changes or automatic retries are introduced.
Rollback restores only the original environment and refuses concurrent spec drift.
Catalogue, Docker packaging, build staging and CI triggers include the new spec.

The working tree has unrelated entrypoint drift, so the deployable candidate was
staged separately from the running image's recorded source commit
`f41b5eaf441eed24926f25ffc0c9fe6cd1c2d889` under
`%TEMP%/korenet-thorium-activation-f41b5eaf`. Existing persisted R1/Thorium
dispatch and DNS registration from that revision were preserved. Do not build
the shared dirty entrypoint as a replacement for this isolated candidate.

Validation: 112 tests passed across the activation, R1 activation, DNS worker,
Thorium EFT and executor persistence suites, with no skips in the isolated
candidate. TypeScript compilation passed. After staging/CI additions, both
affected suites passed again (48 tests). The earlier working-tree DNS packaging
failure was caused by missing local registration, not a candidate failure.

Local image: `korenet-thorium-activation:candidate-f41b5eaf`, image ID
`sha256:6a6d31e4e4060f2b2a976a5c0bd9fbddfed123b64798cce950c7454b4099cc46`.
It overlays only the compiled entrypoint, new activation module, shared evidence
helper and new spec onto the exact running `b770245...` image. Offline smoke
checks passed. Six existing modules (R1 EFT, Thorium EFT, persisted R1 adapter,
executor persistence, approval envelope and PNR preflight) match the base image
byte-for-byte.

The candidate was subsequently published to ACR as
`korenetsacr.azurecr.io/mcp/runbook-executor:thorium-activation-f41b5eaf-6a6d31e4`,
registry digest `sha256:6a6d31e4e4060f2b2a976a5c0bd9fbddfed123b64798cce950c7454b4099cc46`.
The digest was pulled directly and smoke-tested offline at
`2026-09-15T16:13:21.9000212Z`; publication correlation
`7cb59ae6-61b3-48af-813f-106df711a45e`. Source changes remain uncommitted;
publication is a candidate artifact, not production approval.

No deployment, activation, signing or payment occurred in this implementation
step. An [unsigned image-only rollout request](../../../Receipts/thorium-activation-candidate-rollout.parameters.json)
is prepared for review and a fresh operator-signed envelope. Its observed baseline
is UID `c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1230697077`,
two pods on `b770245...`. The recheck confirmed the saved `f45b3736...` export's
pod inventory and resourceVersion no longer match; fresh current-pod export and
recovery verification are required before replacing these pods. The
activation needs its own fresh signed envelope and exact confirmation after the
new handler is running, plus evidence covering the then-current pods. The earlier
generation-713 export is retained as historical recovery evidence, not proof of
current coverage after generation 715 or another rollout. Each R11 additionally
needs its own finalized date, exact payment parameters and signed approval.
Activation does not establish that FNB's AG01 rejection cause has been resolved.

### Runtime And Bank Recheck

At `2026-09-15T15:50:04.3040746Z`, the executor Deployment was healthy at
generation/observedGeneration 715 with desired, ready, updated and available
replicas all equal to two. Its image is
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:b770245cc1fbea195a267f18c88d2c814b1b61da5f86dfea968b9df4eb164952`.
This newer rollout occurred separately; do not overwrite it with the earlier
`962e566...` candidate. The fresh live catalogue contains
`RB-FNB-THORIUM-EFT-001`, registered with `disabledForExecution=true` and the
persisted Thorium execution path. Neither `RUNBOOK_DISABLE_FNB_THORIUM_EFT`
nor `FNB_THORIUM_ALLOW_SEND` appears in the live container's explicit env list.
An image rollout alone does not supply those flags. The fixed R1 activation
contract is not a general Thorium activation contract. A governed enablement
path and fresh separate R11 approvals remain prerequisites; neither R11 was sent.

The R1 report at `2026-09-15T15:50:33.380Z` now matches the submitted instruction
and reference and reports `RJCT / AG01 / TRANSACTION FORBIDDEN`, replacing the
earlier pending-report interpretation. Report SHA256:
`88fba1dcc94bf714f0eb2c9e914fed9234ff88208e2bcafa66963a881cdecb8d`.
See the [R1 receipt](../../../Receipts/fnb-r1-preparation-20260914.md).
The original durable UNKNOWN submission record remains unchanged. No automatic
retry or source fallback was performed. The reason for the bank prohibition
remains undetermined. EventBus and Teams accepted the matched-rejection alerts
at `15:51:18.035Z` and `15:51:18.957Z`, respectively, under the R1 correlation.

### Approved SharePoint Recovery Copy

The operator selected `docs.korenet.cloud`, whose configured SharePoint site is
`https://4one7.sharepoint.com/sites/Docs`. A new recovery folder was created under
`07 - Operations`; its own inherited grants were removed before uploading any
bundle. Existing site and Operations permissions were not changed. Readback of
folder and uploaded item grants lists Bryan Maiden and the retained KoreNet Owners
administrative group, with no Docs Members, Visitors or sharing-link grant.
This is not a claim that SharePoint administrators cannot access the item.

- [Protected recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/07%20-%20Operations/Executor%20Recovery%20f45b3736-4883-470d-827e-8536b456fba0/executor-evidence-f45b3736-4883-470d-827e-8536b456fba0.json).
- Drive: `b!B1K151hwgEqC3t9-nygmFrwAbwhQWIpGggNgta5O8S7_jxULDnAuTK8x1sA9QtDX`.
- Item: `01FPYREHZRMD3E7DS4NFAIHNAPWV3T4FBQ`.
- ETag: `"{4FF66031-5C8E-4069-83B4-0FB5773E1430},1"`; size: 1579 bytes.
- Independent remote download SHA256:
   `f25b76b7640a7b4631d69086de595567f0e909358cb0e2faea994317839f0599`.
- Downloaded bundle verifier passed at `2026-09-15T15:23:39.738721Z`,
   causation `75024ea1-13ae-415e-bdc6-8c2a13287acc`.
- Remote version, size and restricted grants reverified at
   `2026-09-15T15:23:40.7022268Z`. The downloaded copy remains in the existing
   protected local directory outside Git; no bundle contents were printed.
- The exact source export file's ACL was restricted to the current Windows user
   and SYSTEM, with inheritance disabled and permissions read back. Other exports
   and the parent directory's ACL were not changed. Local disk encryption remains
   unverified; the ACL change is not encryption.

This completes recovery-copy upload and verification, superseding the missing-copy
and source-file-ACL findings below. It does not establish continued executor
quiescence or authorize a new payment. No rollout or payment occurred in this step.

### Original Export Verification

New post-R1 export supplied by the operator: correlation
`f45b3736-4883-470d-827e-8536b456fba0`, operator event timestamp
`2026-09-15T15:17:03.320074Z`, SHA256
`f25b76b7640a7b4631d69086de595567f0e909358cb0e2faea994317839f0599`.
Independent bundle verification passed at `2026-09-15T15:18:57.643189Z`,
verification causation `ff2bdc9f-9449-45b7-b317-83ad106a2617`.
The subsequent read-only inventory comparison matched Deployment UID,
resourceVersion and both complete pod records. Bundle contents were not printed.
The new file under `C:\Code\exports` still inherits Authenticated Users Modify
and Users ReadAndExecute permissions. Its EFS encrypted attribute is false;
volume-level encryption was not verified. Separate approved durable recovery-copy
verification remains outstanding. Integrity and inventory verification do not
satisfy these storage requirements or establish continued execution quiescence.
No rollout or payment was performed during this verification.

The operator explicitly selected the pasted R1 to BW Maiden first, followed by
ZAR 11.00 to BW Maiden and ZAR 11.00 to Mbele, all from Thorium QA ending 9385.
The pasted R1 was submitted once under correlation
`a3a6ad0d-ce62-44be-909c-4671fde36821`. Its durable result is UNKNOWN with
HTTP 200 initiation; subsequent report inquiries returned HTTP 425 and
`Too Early. Retry-After 120 seconds`. See the
[R1 execution evidence](../../../Receipts/fnb-r1-preparation-20260914.md).
Neither R11 has been submitted; the drafts below remain unsigned execute=false.

The operator export with correlation `7fe01e31-b928-4cc6-b8ca-55a1ddcb0a45`
passed independent verification at `2026-09-15T15:10:01.893083Z`, SHA256
`a3e1c24f03eddaa8632d0d8a2c6473500ae3f2f2b9ade9ed6e583a501c050d17`.
Its bundle timestamp is `15:06:48.356700Z`, whereas the supplied operator event
timestamp is `15:06:31.732862Z`; retain both. It covered both current pods with
zero files at the earlier coverage check. A separate approved durable recovery
copy has not been verified. The later R1 execution ends the quiescence assumption;
repeat export after draining before the pending executor rollout, per the
[export procedure](../executor-evidence-export.md).

The live catalogue retrieved at approximately `2026-09-15T15:14Z` contains the
fixed R1 runbook but not `RB-FNB-THORIUM-EFT-001`. The two R11 payments still
require the general handler rollout and governed enablement, then fresh exact
parameter-bound approvals and date review. Existing rollout confirmation is
retained; it is not a payment approval or proof of deployment completion.

## Latest Instruction: Two R11 Payments

The operator increased the intended amount to ZAR 11.00 for each of BW Maiden
and Mbele. This supersedes the earlier R1 preparation below, not its historical
evidence or the rejected R1 instruction. Source remains Thorium QA ending 9385.
No source fallback is selected. Intended handler: `RB-FNB-THORIUM-EFT-001`.

Two separate unsigned execute=false drafts were generated and readback-validated:

- BW Maiden ending 6273, branch 250655: `R11-BW-MAIDEN-F9DE114F`, correlation
   `f9de114f-8377-4d61-b998-b256b55de9a4`, payload SHA256
   `ff90655b6e24e448d9c4821cc16d51835ba12a7a5060e97a7274b5009e86494a`.
- Mbele ending 5596, branch 223526: `R11-MBELE-E31EEB00`, correlation
   `e31eeb00-dc0f-46d2-9d35-38e6d6764fda`, payload SHA256
   `66b20b4812f9638cb0af9fc640602b1e3408855c782c5f27261975d8948b72ad`.

Drafts are retained outside Git in the existing protected directory documented
below as `r11-bw-maiden-f9de114f-8377-4d61-b998-b256b55de9a4.json` and
`r11-mbele-e31eeb00-dc0f-46d2-9d35-38e6d6764fda.json`. The existing BW Maiden
binding hash, Mbele document/account hashes and common source hash matched.
The actual general handler validated amount "11.00" and each destination.
Proposed date remains 2026-09-15 with date-convention review required; timestamps
and signatures must be freshly prepared for any eventual executable requests.

Live check at `2026-09-15T15:02:58.736Z`: generation 713, two ready replicas,
old image digest `35eb21ac3f3ad98311c1991d8646e3490b6d3b823df7858abfab5f1b71e57e1e`,
no general Thorium enablement flags, and sovereign-evidence on emptyDir. No
operator export in the designated directory matched current pod coverage.
The new image digest `962e5660860e0313ccfddeb19cf3209149afbfbb11ce332d69bd7f2bb1ed374d`
previously passed offline runtime checks, but rollout/enablement remain pending.
Retain the supplied image-rollout confirmation; do not reuse the R1 payment
envelope for either R11 draft. No payment or deployment occurred in this check.

## Earlier R1 Instruction (Superseded)

- Selected source: THORIUM QA, account ending 9385, the same source as the R1
  runbook. This latest operator selection supersedes the 4one7-first plan.
- No alternative source or automatic fallback is selected.
- Intended handler: `RB-FNB-THORIUM-EFT-001`.
- Amount: `"1.00"`; currency: `ZAR`.
- Recorded recipient: MBELE AND MBELE GROUP (PTY) LTD.
- Bank: First National Bank; ZAR account ending 5596; paired BIC FIRNZAJJ.
- Full account number is available in the linked-account registry and matches its
   active pairing. Branch code: `223526`, from the existing bank-document handoff.
   The blank pairing routing field is a database gap, not missing source evidence.
- Execution date: not finalized for this new instruction. Do not inherit the
  rejected instruction's date or extrapolate a QA-calendar offset.
- Preparation only: a private execute=false draft exists; no signature, live
   execution request or payment has been sent.

## Reuse the Existing Contract

Use the [Thorium EFT specification](../../../config/runbooks/RB-FNB-THORIUM-EFT-001.yaml)
and [handler](../../../Tools/runbook-executor/src/fnbThoriumEftRunbook.ts).
The handler accepts a supplied destination, including interbank routing through
`destination.accountNumber` and `destination.branchCode`. Optional `destination.bank`
is signed metadata, not an endpoint override. It is not locked to BW Maiden or
account suffix 6273. The separate fixed BW Maiden R1 runbook is not used here.

The existing `RB-FNB-4ONE7-R10M-001` is fixed to ZAR 10,000,000.00, not R1.
Its beneficiary evidence is reusable, but its amount, source binding and execution
approval are not an authorization for this instruction. Do not lower or bypass
its fixed-amount check, or make the Thorium handler impersonate the 4one7 source.

## Selected Source And Duplicate Protection

Prepare only Thorium QA to Mbele for ZAR 1.00. Do not attempt 4one7 first or
substitute another source. The earlier 4one7 reference mismatch is historical
context, not a blocker for this newly selected source.

A timeout, UNKNOWN, pending state, HTTP failure or missing acknowledgement must
be reconciled before another attempt. Use a new Mbele-specific reference and
idempotency ID, not the rejected BW Maiden instruction's identifiers or approval.

## Preparation Checks: 15 September 2026

- Superseded source investigation: the earlier instruction was 4one7 first,
   Thorium QA only if the primary failed. The latest instruction selects Thorium only.
   A read-only lookup in `korenet_fabric` at `2026-09-15T09:40:37.094Z` found no
   linked-account name containing 4one7. A subsequent exact-reference lookup found
   the runbook vault `FNB-ZAR-VAULT-TREASURY-627921` linked to Kore Collective Pty Ltd,
   account ending 9155, with a matching active pairing. Its pinned nostro reference
   `KORE-ENT-F6EEC49B-DF09` instead identifies account ending 2095. The older handoff's
   `FNB-ZAR-VAULT-4ONE7-MOVEMENT-627921` returned no linked or pairing records in this
   database. These conflicting references do not establish the intended 4one7 debit
   account. No 4one7 selection or execution followed; it is no longer the requested source.
- An isolated general Thorium integration candidate based on main
   `b591dc1f56631b88d6bfc83a80421b8207f8f836` passes 92 focused general-EFT, R1 and
   persistence tests plus TypeScript compilation. Candidate tree:
   `82aebad295ad5f74765c72cc8cd93b62cba57ea2`. It adds the existing general handler
   with its own disabled-by-default registration and durable invocation identity.
   Published as commit `a87e98e77a42c5c7e75f3a5338b70b4e49f8fe0f` in
   [PR 7369](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7369), branch
   `fix/thorium-eft-durable-dispatch-20260915`. Six explicit integration files,
   no deployment or RBAC changes. CI is pending; not deployed or enabled.
- Private draft correlation: `a9bd55cc-da68-4e5e-b49c-cf74b3aaa6b5`;
   reference: `R1-MBELE-20260915-A9BD55CC`. Located under the existing owner/SYSTEM
   protected directory `%LOCALAPPDATA%/KoreNet/Protected/R1-880d0c70236d4d02bb4467dc8d1e471f`
   as `mbele-draft-a9bd55cc-da68-4e5e-b49c-cf74b3aaa6b5.json`. No full account
   number is duplicated here. Original PDF hash verified and active linked-account
   value matched the existing document-bound account SHA256
   `12d60045f6e66f9acbca16fe1b513e3935000763e3bd1f562ec65bd13682b1da`.
   The actual general-handler validator accepted source suffix 9385, destination
   suffix 5596, branch 223526, amount "1.00" and execute=false. Draft payload SHA256:
   `e1b3d64d128d98953cfbce3917e4dc8161ef68744ac6d4707da3b44af54e343e`.
   Execution date 2026-09-15 is proposed, not an inferred QA date mapping.
   The draft is unsigned; creationDateTime must be refreshed and the final exact
   parameter set revalidated before a new short-lived approval is requested.
- Bank-document evidence recovered from the
   [Mbele beneficiary handoff](../../../deliverables/bank-onboarding/2026-08-29/FNB_4ONE7_R10M_OPERATOR_HANDOFF_20260829.md):
   FNB account-confirmation letter dated `2026-08-29`, account ending 5596,
   branch `223526`, stamp reference `VODS6CQX44TQ`, PDF SHA256
   `7f02086d10a4d3919447efd22299c983e82052071eb5de9aa6fb664a6e63fc84`.
   The [existing runbook](../../../config/runbooks/rb-fnb-4one7-r10m-001.yaml)
   records official electronic-stamp verification as VERIFIED for that reference.
   This reuses recorded verification; no fresh bank-stamp check was performed here.
   The earlier handoff still contains pending verification checklist items, while
   the runbook records VERIFIED. Preserve that document-status difference rather
   than treating the older checklist as proof verification never occurred.
- Corrected lookup at `2026-09-15T07:54:58.662Z` found the recipient in
   `korenet_fabric.public.linked_bank_accounts`, linked at
   `2026-09-04T12:52:14.108Z`. Joining to `public."BankAccountPairings"` by vault ID
   confirmed an active pairing with the same full account number and FNB bank/BIC.
   The routing_number value is an empty string; use the bank-document branch above,
   not this missing database value, when preparing the protected instruction.
   This is internal account-registration evidence, not bank payment entitlement.
- Live `runbooks_listRegistered` returned no entry for `RB-FNB-THORIUM-EFT-001`.
   This does not establish whether an unregistered module is packaged in the image.
- Parameterized name lookup for Mbele returned no candidates in
   `korenet_fabric.public.beneficiaries` or tenant-scoped
   `korenet_crm.public.crm_beneficiaries`. These bounded searches do not establish
   that no beneficiary record exists elsewhere or under another name.
- The [existing test](../../../Tools/runbook-executor/src/fnbThoriumEftRunbook.test.ts)
   includes BW Maiden with Standard Bank metadata and supplied interbank routing.
   Its test account and branch values are synthetic and must not be used for Mbele.
- No configuration was activated, no existing binding changed, and no payment
   or approval request was issued while preparing this profile.

## Complete Before Signing

1. Use the located linked-account record, active pairing and existing stamped
   account-confirmation evidence, with branch `223526`. Check the source PDF hash
   and exact account match when materializing protected parameters. Resolve the
   selected source independently; do not reuse the earlier R10m amount or approval. Keep full account details
   in protected storage, not this document or chat logs.
2. Validate the endpoint, credential/account entitlement and applicable bank
   execution-date convention. The `FNB_QA_*` names and request label do not prove
   sandbox isolation; the handler uses `api.p.fnb.co.za/apigateway`.
3. Verify the live catalogue exposes the general Thorium handler, the deployed
   image packages it, its own enablement is configured, and durable invocation
   and operation claims are wired. Local source or tests do not prove deployment.
4. Build protected parameters using `prepareThoriumEft` with `execute=false`,
   exact amount `"1.00"`, verified destination fields, source-account SHA256 and
   a reviewed execution date. Generate a new reference, idempotency ID and
   correlation ID for this distinct instruction; generate creationDateTime only
   when preparing the short-lived request.
5. Present the completed instruction for its own confirmation and signed approval.
   Do not reuse the BW Maiden trial's approval or mutate its immutable claim.
   The server's existing PNR, kill-switch and authority checks still apply.

## Prior Instruction Is Separate

The BW Maiden trial reference `R1-20260915-2A1AF8C4` was submitted once and the
bank report returned `RJCT`, `AG01`, `TRANSACTION FORBIDDEN`. Its cause remains
unresolved; changing the recipient is not evidence that the error is corrected.
No automatic retry or inferred beneficiary credit is permitted.

See the [recorded trial evidence](../../../Receipts/fnb-r1-preparation-20260914.md).