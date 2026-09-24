# Executor DNS Preservation Candidate - 2026-09-14

Status: IMAGE_INSTALLATION_VERIFIED. DNS hostname repair not executed.
CorrelationId: `ee34f43c-0b43-4ed8-915d-2b0d2da76d49`.

## Generation 703 Candidate - Current Published Handoff

Read-only inspection found a concurrent executor rollout to generation 703,
observedGeneration 703, two desired/ready replicas and resourceVersion
`1226263888`. Deployment UID remained
`c2705960-18cc-400a-bf96-2c920b5c08dc`. The PNR hostname was still unchanged.
This supersedes the generation-701 candidate below as a promotion candidate;
retain that earlier image only as historical evidence.

The refreshed local tag is `executor-dns-preserve:g703-ee34f43c`, based on
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:1b8e025e7cf5435e21d0b3ece9eef64b83c7962eeb92d6848f0d316aa9662ac1`.
Docker-reported local image ID:
`sha256:fc4596d458498c23f249de25f5c93834a7f09b58c4e52775b6b30ff4e934c9e5`.
Publication subsequently verified this same value as the registry index digest.
Baseline and reversed entrypoint
SHA-256 both equal `96f8b721b3afc24cdc5c0126fc5723734091e26c854eaaecf8b2779735018c6c`;
candidate entrypoint SHA-256 is
`cfa9145b97e8641532caa703cdbfafcd33a27db3c3016741273f73e42c2cb465`.
Shared dependency checks, approval helper/timing checks and exact reversal passed.
The DNS module/specification hashes and preserved approval/PNR hashes below are unchanged.

At `2026-09-14T17:43:16.070Z`, a fresh network-isolated, read-only smoke run
verified all added module/specification hashes, startup, health and catalogue
registration. It additionally required the newly deployed
`RB-FNB-R1-BINDING-RBAC-APPLY-001` registration to survive alongside DNS, R1 and
API diagnostics. R1 remained disabled. Independent local image inspection
confirmed unchanged runtime Config and retention of every new baseline layer.
No runbook or production request was executed by the smoke test.

The earlier 94-test compatibility run used the same preserved approval-module
bytes and the same merged DNS source. It was not rerun as a generation-703 test
matrix; the image smoke and preservation proof were rerun for this new candidate.
Source-map and production-readiness limitations remain unchanged. The prior
generation-701 export cannot be treated as this replacement workload's current
coverage; obtain fresh coverage before further pod replacement.

Published tag:
`korenetsacr.azurecr.io/mcp/runbook-executor:dns-preserve-g703-fc4596d45849`.
Docker push and an independent registry manifest inspection agreed on index
`sha256:fc4596d458498c23f249de25f5c93834a7f09b58c4e52775b6b30ff4e934c9e5`.
Its Linux/amd64 manifest is
`sha256:8a4b614ef329b534140820b6479fe18db44324cdef5241f537d171725208f357`.
Only the candidate artifact was published. No workload configuration, RBAC,
approval envelope, evidence storage or PNR hostname was changed by publication.

## Generation 703 Export Verification - 18:02 UTC

The operator supplied export correlation `4c661deb-d801-4647-b810-6915bdaa58ba`
and expected SHA-256
`b8419456c38c25fcbb713d767e134153942ba0b9c9bfc60979c9f807bbdb2cd9`.
Source: `C:\Code\exports\executor-evidence-4c661deb-d801-4647-b810-6915bdaa58ba.json`.
CLI timestamp `2026-09-14T17:58:42.290094+00:00` and bundle timestamp
`2026-09-14T17:58:59.619978+00:00` are distinct original fields, not normalized.

The original bundle verifier passed at `2026-09-14T18:00:14.934720+00:00`.
At `2026-09-14T18:00:20.771476+00:00`, the GET-only inventory matched the
complete recorded source inventory: Deployment UID
`c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1226271797`,
pod UIDs `2b17f408-8d07-469b-adbc-22675561b986` and
`5a6a7766-4339-4edc-9570-f6d9f0f253ec`, their nodes, baseline image `1b8e025e`
(full digest above), and zero restart counts. Readiness, stable replica coverage
and emptyDir checks passed. Python calculated zero files and zero content bytes
from the export arrays; this is not an independent current pod-content scan.

The same-named recovery file in the previously designated organization Dev
directory was preserved without overwrite. PowerShell independently verified
source and destination hashes at `2026-09-14T18:01:34.8350314+00:00`.
The recovery bundle verifier passed at `2026-09-14T18:02:10.819704+00:00`,
causation ID `44886ff6-8156-4211-bc0e-9e401ef70675`.
No bundle contents were added to Git or displayed.

Confidence: High for byte agreement, internal validation and the observed
inventory match. Quiescence is attested by the operator export, not independently
measured. Remote synchronization of this new recovery copy remains unconfirmed.
This supersedes the missing generation-703 export/local-recovery evidence at the
stated snapshot only. Recheck before mutation; no approval was signed, no runbook
invoked, and no deployment or restoration performed.

## Unsigned Image-Rollout Preparation
The owner subsequently replied "confirm" to the explicit question about sync
completion for recovery copy `4c661deb-d801-4647-b810-6915bdaa58ba`. Record
remote synchronization as operator-attested, superseding the unconfirmed sync
status for that copy above. This is not an independent remote-object download,
new quiescence measurement, signed approval envelope or runbook execution phrase.
Do not request the same sync attestation again unless the relevant state changes.


Read-only continuation observed Deployment UID
`c2705960-18cc-400a-bf96-2c920b5c08dc`, resourceVersion `1226271797`,
generation 703, two ready replicas, baseline image `1b8e025e` as fully specified
above, and `sovereign-evidence` still on `emptyDir`. This is a snapshot, not
a lock or current-pod export. No newer preservation attestation is implied.

The inspected `dispatchRunbookExecutorRolloutRunbook` accepts this parameters
object for its image-only dry-run:

```json
{
  "namespace": "korenet-copilot",
  "deployment": "mcp-runbook-executor",
  "container": "mcp-runbook-executor",
  "image": "korenetsacr.azurecr.io/mcp/runbook-executor@sha256:fc4596d458498c23f249de25f5c93834a7f09b58c4e52775b6b30ff4e934c9e5",
  "dryRun": true,
  "executionIntentObject": {
    "runbookId": "RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03",
    "requestedAction": "ROLLOUT_RUNBOOK_EXECUTOR",
    "verificationOnly": true
  }
}
```

This packet is unsigned and has not been invoked. The inspected dry-run checks
target fields and immutable-image syntax only: it does not inspect evidence,
run a server-side Kubernetes dry-run, or attest successful rollout. The outer
executor still requires its normal signed approval, confirmation and preflight.
The live branch queues a self-rollout Job and reports `ACCEPTED`; completion
requires independent job/rollout evidence. Changing `dryRun` or intent requires
a new parameter-bound approval, never reuse of this packet's future signature.

Before live replacement, review the candidate, verify preservation for the
actual current pods and recovery storage, and recheck baseline and quiescence.
Installing the image only makes the DNS handler available; it does not repair
the hostname. DNS execution is a separate approved request after installation
and refreshed evidence. No signing, dry-run invocation or live rollout occurred
while preparing this packet.

## Confirmed Image Dry-Run Completed - 18:26 UTC

The owner supplied the exact confirmation phrase and a fresh RS256 envelope
for the dry-run packet above. Local pre-dispatch validation at
`2026-09-14T18:26:14.841Z` confirmed unexpired authorization and parameter hash
`28f18382c66aedb950c620f648b9dcff4f5fbb3257b1d5f66eacdece6b8d8daf`.

`runbooks_execute` returned `COMPLETED`, exit code 0, explicit `mode: DRY_RUN`,
at `2026-09-14T18:26:35.021Z`, correlation
`109376b4-6b61-4a32-a0a9-ad297e375d4b`. The target was the published candidate
`fc4596d4` (full digest above), with `dryRun: true` and `verificationOnly: true`.
This supersedes the earlier not-invoked statements for this dry-run packet only.

Approval acceptance was recorded at `2026-09-14T18:26:31.902Z`.
Completion receipt SHA-256:
`7238d11d2d37c3d16a785ddf7018a892c0a31f8aa0c53384ce22f81371172ee6`.
A separate `runbooks_getAuthorityProvenance` query at
`2026-09-14T18:26:43.576Z` returned the matching correlation, authority and
parameter hash with `integrityValid: true`; record SHA-256:
`fc3b5ee56c08ded0414eb971b8deb1ac5558bd88a304b6862a8e8aad635c0a36`.
Receipt signatures were returned by the executor, not independently
cryptographically verified locally. No signature text is reproduced here.

The dry-run validates registered target parameters, not Kubernetes rollout,
preservation completeness or production readiness. No live image replacement
or DNS change was requested. The approval nonce is consumed; never replay it
or change the approved parameters. Live installation requires separate intent,
fresh signature and confirmation, and current preservation/preflight checks.

## Confirmed Live Image Installation - 18:33 UTC

The owner confirmed image installation and supplied a separate live envelope,
correlation `bbdd43fa-146a-4acc-b1b3-8144b46344c4`, with `dryRun: false` and
`verificationOnly: false`. Parameter SHA-256:
`dffdb57b05e027397807b423ccc197aac90d1dffc4e050bfd8a1a43d26ea6eca`.
At `2026-09-14T18:29:28.313532+00:00`, local checks verified that hash,
unexpired authorization, unchanged full source-pod inventory, empty export and
original/recovery-copy integrity against the operator-supplied hash. Previously
accepted recovery-sync and quiescence attestations were retained.

The approved executor accepted the request at `2026-09-14T18:30:49.765Z`
and created Job `executor-rollout-bbdd43fa-146`, UID
`81fd9b37-208f-4881-893d-e389674efc9c`. The initial result was `ACCEPTED`,
not completion, and contained no cascade completion receipt.
Independent approval provenance lookup returned `integrityValid: true` and
record SHA-256 `40c7a1eca43c1555f04416b35b979b5d0fb6f4e62896c5fcf3ac31124212cb0c`.

Kubernetes subsequently reported Job `Complete=True`, one successful worker,
at `2026-09-14T18:33:56Z`. Worker logs explicitly reported successful rollout
and verified target image
`korenetsacr.azurecr.io/mcp/runbook-executor@sha256:fc4596d458498c23f249de25f5c93834a7f09b58c4e52775b6b30ff4e934c9e5`.
Separate Deployment inspection returned generation/observedGeneration 705,
two desired, updated, ready and available replicas, that exact target digest,
and self-rollout marker `bbdd43fa-146a-4acc-b1b3-8144b46344c4`.

The live `runbooks_listRegistered` response contained exactly one registered
DNS repair, FNB RBAC installer, R1 trial and API-connectivity diagnostic entry.
DNS repair, RBAC installer and diagnostic were not disabled; R1 remained disabled.
These are catalogue observations, not authorization to invoke those runbooks.

The PNR URL remains `http://koreops-pnr.korenet.svc.cluster.local:8080`.
This completes the approved image installation only. No DNS repair, financial
operation or new RBAC action was requested. The image rollout replaced pods;
the retained export is pre-installation evidence, not coverage of replacement
pods for another mutation. DNS repair needs refreshed evidence and its own
signed request, exact confirmation and passing PNR. The live rollout envelope
is consumed and must not be replayed. Earlier not-deployed statements in this
record describe prior checkpoints and are superseded by this section.

## Historical Generation 701 Inputs And Scope

- DNS source: merged [PR #7348](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7348),
  commit `b27d9af7f1cc464adcf2c95a5bbceec98d3ba690`.
- Baseline image: `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:e1e99a7fba7780ad240c24b6ed1e89766fcd4f173383d7b2da5d7172a8d54398`.
- Candidate local tag: `executor-dns-preserve:ee34f43c`.
- Docker-reported local candidate image ID:
  `sha256:a8e1852df10a209541843a1e13e37bcd4c989e278d9d5fdf71af5f1363d8a3c2`.
  This is not asserted to be a published registry digest.

The candidate adds only the DNS imports, registration and dispatch branch to
the baseline compiled entrypoint, the two compiled DNS modules, and the
[DNS specification](../config/runbooks/RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml).
No existing approval, nonce, persistence, PNR or other shared module is replaced.
No RBAC, runtime environment, image entrypoint or service-account change is made.

## Verified Preservation

AST insertion and uniquely reversible removal recover the original entrypoint
byte-for-byte. SHA-256 values:

| Artifact | SHA-256 |
| --- | --- |
| Baseline and reversed candidate entrypoint | `47efce07c5e120e66334ce7f31a97813aa426170438a1199bb9d2f95528d01cc` |
| Candidate entrypoint | `11e940a0b46d7040697a80f16aa14e2ce69067ac0acc36f39d3f116e61c25146` |
| Preserved approval module | `cbf580528ced63da0bf64041425541df426d64bdcee15a17a682cc2b3f288ae4` |
| Preserved PNR module | `b0483cab39479575c896876b1f4e7f786b410ae3b86183f3811c792618e3e00e` |
| Packaged specification | `b3c42d6283f10ac9c42614dd6ab318f36435cdcfa859d060e2519d574d072dd3` |

Local Docker inspection confirmed identical runtime Config, OS and architecture,
and all baseline filesystem layers retained as the candidate's layer prefix.
Environment values were compared in memory, not printed. Confidence: High for
these local byte/configuration comparisons; not a production readiness verdict.

## Compatibility And Tests

The baseline approval module differs from main in optional deferred nonce
consumption. It is deliberately retained unchanged. The baseline entrypoint
calls verification without that option, consuming the nonce before dispatch.
The DNS-used approval helpers, canonicalization and timing constants match the
compiled merged source. The three shared callbacks and PNR module also match.

Exact merged-source TypeScript compilation passed. All 94 tests in the five
focused DNS/planner/approval/PNR/Teams suites passed with Jest resolving approval
calls to the unchanged baseline image module. An initial harness-only dependency
resolution failure was corrected by using the existing executor dependency path.
The preservation helper's equality, drift, duplicate and missing-anchor checks passed.

At `2026-09-14T17:36:34.866Z`, a network-isolated, read-only local container
passed packaged-hash checks, startup, HTTP health and read-only MCP catalogue
checks. DNS, existing R1 and API-connectivity registrations were present exactly
once; R1 remained disabled. No runbook was invoked. Synthetic test configuration
was used, not production credentials. The inspection container was never started;
the separate smoke container was removed automatically after testing.

## Limitations And Next Gate

- Source maps were not regenerated; entrypoint debug mappings are stale.
- Tests establish local compatibility for the checked surface, not comprehensive
  equivalence of every runtime operation or live downstream service availability.
- Docker build used disabled RUN-step networking but contacted registry metadata
  and authentication endpoints for the pinned baseline; no candidate was pushed.
- The new recovery export `72b7629f-10c7-4ba0-9421-efbb99228ef1` is locally verified,
  but remote sync remains unconfirmed. See the
  [export checkpoint](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7348#issuecomment-5667685839).
- Review the additive candidate and its local preparation tooling before promotion.
  Do not substitute the separately prepared FNB RBAC candidate for this DNS image.
- Refresh live image/spec/pod coverage and continued quiescence before any rollout.
  This candidate is bound to the stated baseline, not later concurrent deployments.
- The generation-703 registry publication is verified above; image rollout and
  DNS execution are not completed here.
  Live actions retain exact signed parameter binding, confirmation, PNR and
  kill-switch checks under the [DNS handoff](../docs/runbooks/executor-pnr-dns-repair.md).

Conclusion: a tested additive generation-703 candidate is published for review without
replacing the baseline's shared approval or persistence code. No live-readiness,
remote-backup or deployment claim is made.