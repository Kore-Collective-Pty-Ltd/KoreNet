# Crypto Browser M365 Access

Candidate routing for these existing `default` namespace hosts:

| Host | Existing root ingress | Backend |
| --- | --- | --- |
| cryptohost.korenet.cloud | korenet-cryptohost | korenet-cryptohost:80 |
| cryptohostservice.korenet.cloud | cryptohostservice | cryptohostservice:80 |
| crypto.korenet.cloud | crypto | dex-dashboard:80 |

This is NOT a completed production deployment. It is disabled by default.
It does not change BTC, the module alias, Swagger, credentials, roles or API grants.

## Callback State Verified; Execution Failure Unresolved

The [callback request](../../../Receipts/crypto-host-callbacks.parameters.json)
targets only the existing app `806affba-91cf-427b-b5bd-2442e24b4961` and the exact
allow-listed CryptoHost/CryptoHostService callback pair. It uses `execute: true`
and preserves existing redirect URIs and the complete Entra web configuration.
Canonical parameters SHA-256:
`0faf2674a5d02dc21e377a9f3ab723c4d71acea55e63bac9b4324b288ffd9ca1`.

The installed image's callback validator accepted this packet offline. Synthetic
additive, preservation and idempotency checks passed without network access.
The owner supplied confirmation and an envelope under correlation
`21b6d933-8941-4b0b-b478-5c4a34b43136`. The executor's provenance read returned
an integrity-valid acceptance record at `2026-09-18T01:20:41.536Z`, before
expiry. Current-pod logs show authorization, then FAILED at `01:20:51.819Z`
with handler exit code 2. This approval is consumed; do not replay it.

A subsequent read-only Graph lookup using AzureCliCredential explicitly scoped
to tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c` found all three crypto callbacks
registered on app object `96d81e5d-0a57-4d1a-8c57-5e52ae092b04`, including the
CryptoHost pair. The first lookup attempt had a local quoting error before any
request; the corrected request succeeded without writes. This verifies current
callback presence, not successful execution of the failed runbook or preservation
of the entire prior web object. No retry or new callback write was performed.

The child process's detailed error and rollback outcome were not available in
the retrieved logs. A non-destructive audit peek failed because the declared
`logicapp-alert-router` subscription does not exist on the connected
`korenet-servicebus` topic. Read-only subscription discovery subsequently found
`error-archiver`; a bounded non-destructive peek of 1,000 messages did not find
this correlation. That does not prove the event is absent from the full archive.
Missing audit detail remains unresolved; do not report this execution as
successful or request another callback write solely on expiry.

Fresh ingress metadata still shows the three intended `default` roots and four
competing exact-host owners in `korenet`: `cryptohostservice` (Helm) and
`korenet-akskoreneet-crypto`, `korenet-akskoreneet-cryptohost`,
`korenet-akskoreneet-cryptohostservice` (Argo). The default roots still use the
machine-auth validator. Ownership reconciliation must preserve Helm/Argo source
ownership; do not delete resources behind a self-healing controller or advance
the whole umbrella chart. No ingress change or public crypto rollout was made.

## Current Executor: Rollout Verified

Read-only recovery of the rollout evidence on `2026-09-18` confirmed Job
`executor-rollout-22b15fd2-54b`, UID `e89193ca-eb0b-4290-9271-2b73b074aaae`,
created at `01:04:13Z`, completed at `01:05:40Z`, and `Complete=True` at
`01:05:41Z`. Worker logs verified the target digest at `01:05:38.202239752Z`.
Correlation: `22b15fd2-54bb-4177-879f-b6fc3a6e5961`. Do not replay this request.
The earlier acceptance claim lacked a visible tool receipt in the resumed chat;
these findings come from independent Job, deployment, pod and worker-log reads,
not from that claim. Exact approval acceptance time was not recovered here.

Deployment UID remains `c2705960-18cc-400a-bf96-2c920b5c08dc`;
generation/observed generation are 738 and resourceVersion is `1242423817`.
Desired, updated, ready and available replicas are all two. Pods
`mcp-runbook-executor-7dc748b6-6pgsz` (UID
`5e572c75-5c45-455e-9c97-f89c50c944d1`) and
`mcp-runbook-executor-7dc748b6-hmtzg` (UID
`d48a8d4d-16c5-40f2-b201-5a431cab9546`) are Running/ready with zero restarts
and actual image IDs matching the digest below. Both retain the evidence PVC
at `/var/lib/runbook-executor/evidence` and the corresponding
`KORENET_SOVEREIGN_EVIDENCE_DIR` setting. Full environment preservation was not
independently compared in this recovery check. Crypto ingress and callback
rollouts remain separate; this result does not establish working public pages.

Installed image, independently verified through the registry and actual pod IDs:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:660f3aed570a6d2258e3f6ee58951e7b008039750128d0a7d43f7aa848bce63e
```

Tag: `crypto-storage-compatible-89499a1885fc`. Linux amd64 child manifest:
`sha256:2ff6b3c0b1de2d62857a4b2d3c433357a176b8801f04fee1c6b26149bb33185e`.
This inherits the deployed `a5b40cf...` image, preserving Redis, Thorium and the
repaired evidence migration module. A conflict-free three-way merge incorporates
the earlier reviewed crypto entrypoint. Reversing just that merge reproduces the
deployed entrypoint bytes, SHA-256
`dcef0b3031c514d73fc8e4540e433f2b5525d26d488d4152e8778764ace1795b`.
Candidate entrypoint SHA-256 is
`89499a1885fcd9ce687d7a269352e9c5fa8aa743faabc4adedfbc0cb59b9bd0d`.

The complete `/app` comparison includes content, mode, ownership and symlink
targets. No files were removed; only the entrypoint and callback handler changed,
and the crypto handler plus its two runbook declarations were added. All existing
runbook identifiers and runtime settings remain; only the reviewed crypto
registration is added. This is a pinned-image overlay, not a whole-runtime
single-source-commit build; the inherited source map was not regenerated.

The crypto handler now uses `KORENET_SOVEREIGN_EVIDENCE_DIR` when
`RUNBOOK_EVIDENCE_DIR` is absent. Explicit empty or invalid overrides fail closed.
Both settings still require an existing absolute directory; no temporary default
or directory creation is introduced. Journal exclusive creation, mode `0600`,
flush and fsync are unchanged. This local addition builds on crypto merge
`491db2afb4b9925577c56cc2ce6c6dd710648881` and is installed in the verified image.

Validation: 38 crypto rollout/callback tests pass, JavaScript syntax passes,
and the packaged fallback/journal/rejection smoke test passes offline under the
production UID 1000. The first smoke test used the image-default user against a
UID-1000 tmpfs and failed with PermissionError; rerunning with the independently
verified Kubernetes UID resolved the test mismatch. No live crypto rollout handler,
financial execution, full server startup or fresh vulnerability scan was run.

The [image-only request](../../../Receipts/crypto-storage-compatible-executor-rollout.parameters.json)
has canonical parameters SHA-256
`6ff5e0dc6365a643e1741255306742821d40a0e7d476c4ab2efd3c992b3c4f6f`.
At preparation, generation/observed generation 736 and resourceVersion
`1242372553` had two desired/updated/ready/available replicas, the unchanged
`a5b40cf...` image and retained evidence PVC. Concurrent environment changes are
preserved. The request changes only the executor image; it does not change
storage, environment, permissions, Redis activation, crypto ingress or Entra
callbacks. The owner supplied confirmation and a fresh RS256 envelope for this
request; rollout completion is recorded above. Subsequent changes require their
own approvals.

## Persistent Storage Cutover

### Cutover Verified: 2026-09-18

The signed dry-run completed at `2026-09-18T00:38:30.656Z` under correlation
`b7aedef2-456c-456c-93bb-d620dc092502`, with `migrated: false` and exit code 0.
Independent metadata reads confirmed the deployment was unchanged.

The owner separately confirmed and signed `execute: true`, parameters SHA-256
`909004fae21baa856e3cf7fddb1647ff78e716f458b27e5c32986ca6f1946ae1`.
Approval was accepted at `2026-09-18T00:41:30.341Z`, before expiry, under
correlation `07ee52ae-4291-44e4-9810-27dd506a1efa`. Both approvals are consumed
and must not be replayed.

Job `evidence-migrate-07ee52ae-4291-44e4-9810-27dd506a1efa`, UID
`58c49c86-ae5f-4ada-99eb-d165dc2018ca`, reached `Complete=True` at
`2026-09-18T00:43:08Z`. Its worker reported exit code 0, `mode: EXECUTE`,
`migrated: true`, and the expected bundle hash
`c2cb75e149e406a3bcf377fb18f45ed2e12663da668c59f6c76e06344159978b`.
The handler verified retained storage, both mounted evidence proofs, rollout
readiness and the exact volume-only deployment change before completing.

Independent context-pinned reads verified generation/observed generation 733,
resourceVersion `1242347092`, unchanged deployment UID, and two desired,
updated, ready and available replicas. Both replacement pods mount
`runbook-executor-evidence` at `/var/lib/runbook-executor/evidence`, retain the
`a5b40cf...` image, and have zero restarts:

- `mcp-runbook-executor-85fb758dc-2w5q4`, UID
   `8a725408-92dc-4ba4-939e-68a38080ebd3`.
- `mcp-runbook-executor-85fb758dc-7qdpl`, UID
   `96d26a22-83e3-45de-9853-274a846f152a`.

The MCP log lookup returned no matching pod; direct read-only logs against
`akskoreneet` resolved the lookup and supplied the correlated worker result.
No agent pod-exec was used. Recovery exports remain retained.

`KORENET_SOVEREIGN_EVIDENCE_DIR` points to the persistent mount.
`RUNBOOK_EVIDENCE_DIR` is still absent. The candidate above reuses the configured
sovereign evidence directory without an environment change; installing that
candidate is separate from this completed volume-only approval.
No crypto site, ingress, callback or image rollout occurred in this migration.
The following sections preserve the pre-cutover preparation history.

### Persistent Claim Provisioned

The latest operator export has correlation
`e8260f1f-5ff8-4776-980a-103d1c6424cc`, timestamp
`2026-09-17T23:18:32.394414+00:00`, and SHA-256
`c2cb75e149e406a3bcf377fb18f45ed2e12663da668c59f6c76e06344159978b`.
Local structure/file verification and independent PowerShell hashing passed.
Read-only metadata comparison matched both current executor pods and deployment
resourceVersion `1241966598`; the export contains zero evidence files and attests
quiescence at export. Current pod files were not independently rescanned.

[Latest verified Docs recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/executor-evidence-e8260f1f-5ff8-4776-980a-103d1c6424cc.json)
has UniqueId `c602f5c2-c7e7-433d-bcf5-cb6bcbf53a83`, last modified
`2026-09-17T23:23:10Z`, and length 1573 bytes. Authenticated readback through
the Docs site API matched the supplied SHA-256 exactly. Initial readback at the
tenant-root API returned 404; correcting the API scope resolved it without
repeating the upload. Earlier recovery copies remain retained. This verifies the
backup, not an import into the persistent claim or the live storage cutover.

After the operator applied the storage manifest, independent cluster reads verified:

- PVC `korenet-copilot/runbook-executor-evidence`, UID
   `c81888c1-8396-4f36-a84d-9a4d992cefb9`, is Bound with 5 GiB and ReadWriteMany.
- PV `pvc-c81888c1-8396-4f36-a84d-9a4d992cefb9`, UID
   `5289a5f3-75e2-4952-a7ab-64d1359fea0a`, has the matching claimRef UID,
   Azure Files CSI driver and Retain policy.
- The executor still runs the approved `a5b40cf...` storage-path repair image.
   Provisioning this claim did not switch its evidence mount.

The [helper pod manifest](../../../Receipts/executor-evidence-storage.helpers.yaml)
contains only `executor-evidence-import` and `executor-evidence-verify`, pinned
to the observed distinct nodes `aks-bytescache-38197709-vmss000022` and
`aks-newpool-56181919-vmss00006w`. Both use the current immutable executor image,
run as UID 1000 with read-only root filesystems and no service-account token,
and mount the retained claim. Server-side create dry-run passed for both.
They were subsequently created by the operator. A repeated create command
returned `AlreadyExists` for both; this was not a provisioning failure and must
not trigger deletion or recreation.

Authorized operator provisioning command:

```powershell
kubectl --context akskoreneet create -f Receipts/executor-evidence-storage.helpers.yaml
```

Fresh read-only verification found both Running and ready, with start time
`2026-09-17T23:13:07Z`. Import helper UID is
`43e7dfbc-5f71-4a7c-a17c-f543c941ab55`; verification helper UID is
`c4b8c97e-869a-43b2-9b8c-e7794dcf7294`. Their actual image IDs, mount definitions,
isolation settings and separate-node affinity match the reviewed manifest.
No commands were executed inside these pods and no shared-volume contents were
verified by that metadata check.

The operator applied the [scoped migration RBAC](../../../Receipts/executor-evidence-storage.rbac.yaml).
Independent comparison verified all four live rules/bindings match the reviewed
manifest. Effective executor authorization now permits GET on the exact PVC,
backing PV and `runbook-evidence-retain` StorageClass, and patch on its deployment.
The dedicated group is `d9889744-6217-4b27-8b43-4409fce7b7b2`; no membership or
broader administrator grants were added by this operation.

Do not repeat the provisioning command while these helpers exist. They expire after
four hours; regenerate a fresh reviewed helper plan if they terminate. Creating
helpers does not import evidence or replace executor pods. Historical exports
remain retained.

### Pre-Cutover Operator Import and Dry-Run Preparation

The operator supplied restore success at `2026-09-18T00:32:44.954593+00:00`,
followed by two verification events at `00:32:46.952126+00:00` and
`00:32:49.212060+00:00`, from the prescribed import/verify helper command loop.
All carry export correlation `e8260f1f-5ff8-4776-980a-103d1c6424cc`, deployment
UID `c2705960-18cc-400a-bf96-2c920b5c08dc`, and bundle hash
`c2cb75e149e406a3bcf377fb18f45ed2e12663da668c59f6c76e06344159978b`.
These are operator-provided mounted-evidence results, not an agent pod-exec
inspection. All report `deploymentPerformed: false`.

Fresh metadata reads confirmed the same two Running helper UIDs on distinct nodes,
stable executor generation 732 with two ready/updated/available replicas, and
resourceVersion `1241966598`. At that checkpoint the executor used `emptyDir`.
The [unsigned dry-run parameters](../../../Receipts/executor-evidence-storage.dry-run.parameters.json)
bind these records to cluster UID `ceec36d9-8979-4aa5-8949-a3670c9004fd` and the
current `a5b40cf...` helper image, with `execute: false`.
The deployed runtime's schema accepted the packet offline; its canonical hash is
`548b706e6d180d571bab7ca8af0f454dcc742f71ad2985d4316168ab5e75c8cd`.
At preparation time no Job was submitted and no approval was signed. The strict execution-intent
object retains the manifest's `verificationOnly: false`; the handler's separate
`execute: false` parameter selects its non-mutating validation branch.

Execution remained quiesced for the separately signed dry-run and cutover
recorded above. The earlier image-rollout approval was not reused.

### Confirmed Storage-Path Repair Completed

The owner confirmed the [image-only request](../../../Receipts/storage-compatible-executor-rollout.parameters.json)
and supplied a fresh RS256 envelope bound to parameters SHA-256
`815a0d9ab37ef0930d4528f5bc26d1120515a53f503ab81d6d6aca14b9f4a3ba`.
The executor accepted the approval at `2026-09-17T22:46:09.412Z`, before its
`22:46:40.771Z` expiry, under correlation
`b2aa67f4-4b26-4297-aece-6564a2a4038b`. The signed parameters were not changed.
The local UTC clock and server receipt timestamps are recorded as returned;
the editor context reported September 18. No clock was adjusted.

Job `executor-rollout-b2aa67f4-4b2`, UID
`93c594c9-01be-4a36-882e-ddb4bd560ceb`, reached `Complete=True` at
`2026-09-17T22:49:48Z` with one successful worker. Acceptance alone was not
treated as completion. Independent deployment and pod reads confirmed:

- Deployment UID `c2705960-18cc-400a-bf96-2c920b5c08dc` is unchanged.
- Generation and observed generation are 732; desired, updated, ready and
   available replicas are all two.
- Spec and both actual container image IDs match
   `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:a5b40cf15136baa477e6440245eedc7335f8d5480555f0bfa862e5e1dd87c51f`.
- Pod `mcp-runbook-executor-65c474c5bd-25srk`, UID
   `e38a9b32-8878-4837-88cc-a9a830adde1f`, is ready with zero restarts.
- Pod `mcp-runbook-executor-65c474c5bd-hslkt`, UID
   `ac34459f-ed07-46d9-ab38-e6fe98983383`, is ready with zero restarts.
- The rollout marker matches the approved correlation ID.
- Public `/healthz` and `/readyz` both returned HTTP 200.

This completed only the migration worker/verifier path repair. The evidence
volume remains `emptyDir`, and a subsequent read found the persistent claim
absent. No storage, permission or financial-setting change was authorized by
this image-only request. The approval is consumed and must not be replayed.

The `00a3cb1d...` export and its SharePoint copy were verified against the
pre-rollout pods immediately before submission. Preserve them as historical
recovery evidence. They do not attest the contents of these new pods; no current
pod filesystem scan or new quiescence attestation is implied by rollout success.
Provision the retained claim and isolated helpers before arranging the next
export/import and storage cutover, avoiding another premature image replacement.
Do not replace `emptyDir` with an empty claim without imported, verified evidence.

### Pre-Repair Redis Baseline

The independently verified Redis executor rollout changed the live image to:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:8f05a67c516e2fa442bdfd2335015809d557bc88abde4136b44d0c4dd7b318dc
```

See the [completed Redis rollout](../../../docs/omega-gap-matrix/OPENAPI_ENDPOINT_REPAIR.md).
The September 18 read confirmed deployment UID
`c2705960-18cc-400a-bf96-2c920b5c08dc`, generation/observed generation 730,
two ready replicas, and evidence still on `emptyDir`. The persistent claim
`runbook-executor-evidence` remains absent.

The current-baseline storage repair is published at:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:a5b40cf15136baa477e6440245eedc7335f8d5480555f0bfa862e5e1dd87c51f
```

Tag: `storage-redis-compatible-a5b40cf15136`. ACR independently confirmed the
digest and `lastUpdateTime=2026-09-17T22:05:33.9156716Z`. This candidate inherits
the exact Redis baseline and changes only `dist/evidenceStorageMigrationRunbook.js`.
Comparison verified every other application file's contents, modes, ownership,
and symlink targets unchanged, plus unchanged container runtime settings.
Offline migration Job construction verified its executable and verifier paths.
Redis and activation bindings remain present. This is a storage-only repair;
it does not add the crypto dispatcher to the Redis runtime.

Do not promote the older `8228de...`, `83a30f...` or `0f1b11...` images over this
new baseline: they do not preserve its Redis additions. Image publication is not
a live migration, and no promotion was executed by these checks.

The earlier `6f8090d2...` SharePoint export remains valid historical recovery
evidence. The refreshed `00a3cb1d...` export covered these pre-repair pods:

| Current Pod | UID |
| --- | --- |
| mcp-runbook-executor-5f777c5fdb-tkp5s | 25471a32-4d1c-41a1-b71d-095eead1c078 |
| mcp-runbook-executor-5f777c5fdb-lkvsh | 9a01619e-c798-4312-b3d7-30be288f6593 |

The operator supplied a new verified export event at
`2026-09-17T22:24:27.520314+00:00`, correlation
`00a3cb1d-837a-4042-b45d-fdbaf28f63ce`, SHA-256
`582ae699b26770c77de194d11e83d7c218917f99cc692d21f7d9203379403ffc`.
Local utility verification and an independent PowerShell hash check passed.
Read-only inventory comparison confirmed matching deployment UID,
resourceVersion and both pod records. The bundle contains zero evidence files
and attests quiescence at export; live pod files were not independently rescanned.

[Refreshed SharePoint recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/executor-evidence-00a3cb1d-837a-4042-b45d-fdbaf28f63ce.json)
was uploaded to the previously selected private Docs library after confirming
the filename was absent. Authenticated readback of the stored 1573 bytes matched
the supplied SHA-256 exactly. SharePoint UniqueId:
`be027456-e9ad-4720-aaa6-f3ad23530e6d`; last modified:
`2026-09-17T22:29:39Z`. The earlier backup was not overwritten.

The refreshed export and recovery-copy prerequisites are complete for this
snapshot. Keep execution quiesced through cutover; these checks do not attest
future file contents or authorize migration. Provisioning the retained claim,
importing/verifying evidence, fixing the deployed migration handler and the
confirmed cutover still remain outstanding. No Kubernetes changes were made
while verifying or copying this export.

The requested persistent storage uses the existing
[Azure Files configuration](../../k8s/mcp-runbook-executor/evidence-storage.yaml):
5 GiB, `ReadWriteMany`, StorageClass `runbook-evidence-retain`, and reclaim policy
`Retain`. Both executor deployment modes now bind `RUNBOOK_EVIDENCE_DIR` and
`KORENET_SOVEREIGN_EVIDENCE_DIR` to `/var/lib/runbook-executor/evidence`, backed
by PVC `runbook-executor-evidence`. The temporary `/tmp` mount remains ephemeral.
These are source changes, not a live cutover. The last live check found both the
StorageClass and claim absent; server-side dry-run accepted their manifests.

The migration worker had two incorrect runtime paths. The repaired candidate
uses `/app/dist/evidenceStorageMigrationRunbook.js` and reads the verifier at
`/app/Scripts/operations/export_executor_evidence.py`. It is published as:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:8228de14bfdf13dc2a9248aa3b235395093cce9fe1fb03d2febe660232e6bb37
```

Tag: `crypto-storage-8228de14bfdf`. ACR confirmed the digest and timestamp
`2026-09-17T20:55:05.4770069Z`. It builds on the compatible `83a30f...` candidate
below and changes only `dist/evidenceStorageMigrationRunbook.js`; a complete
`/app` hash comparison verified every other application file unchanged.
Compilation, 81 migration/activation/approval/PNR/schema tests and an offline
generated-Job executable/verifier path check passed. The two manifest persistence
tests passed separately. No migration Job was submitted.

### Verified Recovery Copy

The operator export at `2026-09-17T21:01:33.569483+00:00` has correlation ID
`6f8090d2-681c-49a2-bcde-f26293595f42` and SHA-256
`f08e384fb0ce9b8891aa3594282d7da5928fabba219ba52eefb19382bebee19c`.
Local utility verification and an independent PowerShell hash check passed.
The export covered two executor pods with zero evidence files; deployment UID,
resourceVersion and pod inventory matched live metadata at the subsequent check.
That check did not rescan live evidence. The owner subsequently confirmed that
execution had remained quiesced.

At the owner's nominated destination `docs.korenet.cloud` (the private SharePoint
Docs site), the bundle was uploaded without overwriting another document or
changing permissions:

[Verified SharePoint recovery copy](https://4one7.sharepoint.com/sites/Docs/Shared%20Documents/executor-evidence-6f8090d2-681c-49a2-bcde-f26293595f42.json)

- SharePoint UniqueId: `69ffd742-9baf-4e8a-b62c-56a3c6db10e7`.
- Last modified: `2026-09-17T21:23:35Z`.
- Bundle length: 1575 bytes (metadata remains present despite zero evidence files).
- Independent authenticated readback SHA-256 matched the export hash above.

The recovery-copy prerequisite is satisfied for this export. Retain both copies
and continued execution quiescence. This does not attest ongoing file contents,
provision a PVC, authorize migration execution, or prove the live storage cutover.

### Operator Handoff Procedure

The [export utility](../../../Scripts/operations/export_executor_evidence.py)
is explicitly operator-only because it reads evidence from production pods.
The agent must not invoke its pod-exec path or assert execution quiescence on the
operator's behalf. After quiescing and draining execution through the approved
operations procedure, run this in an authorized operator terminal using an
access-controlled destination outside the repository:

```powershell
$correlationId = [guid]::NewGuid().ToString()
$destination = "C:\Code\exports\executor-evidence-$correlationId.json"
python Scripts/operations/export_executor_evidence.py export --destination $destination --correlation-id $correlationId --execution-quiesced
```

Retain the returned SHA-256 and independently verify an access-controlled recovery
copy with the utility's `verify --bundle <path> --sha256 <returned-hash>` command.
Do not paste bundle contents or credentials into chat. Keep source pods intact
and execution quiesced until the migration and its verification complete.

The [registered migration](../../../config/runbooks/RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml)
requires a provisioned Bound retained RWX claim, the verified bundle imported onto
that claim, isolated verification helpers on distinct nodes, current cluster and
deployment identifiers, exact confirmation and signed approval with passing PNR.
It does not provision storage, export pods, change images or set journal env vars.
The current running handler still has the old paths; its runtime repair/promotion
must be coordinated after evidence export, not by replacing unexported pods.
The helper image must match the current reviewed executor image at migration time.

After migration, verify the actual bound PVC/PV, evidence hashes from both helper
nodes, stable executor replicas and the migration completion event. Apply the
journal env binding only through the reviewed configuration path and verify it
points to the persistent mount. Never restore `emptyDir` as an automatic rollback.

## Historical Executor Candidate: Superseded

A replacement candidate now preserves the running executor rather than rebuilding
from main without its activation changes:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:83a30f968bd4b49c58d02fc5fb93e9ce761134fc9a9abcee7c178778268ed194
```

Tag: `crypto-compatible-18ab-491db2-83a30f968bd4`. ACR independently confirmed
the digest and `lastUpdateTime=2026-09-17T20:33:51.664946Z`.
Its base is the observed running image `18ab03de...bbf771`, given in full below.
The preserved activation build source reproduced the running compiled entry point
hash `8849e1ad1571c74abf8998efff802dcd3f2e8d74ffef2dd31d9126f485854c79`
before the reviewed crypto registration and dispatch were added.

Only these application files differ from the base image:

- `dist/index.js`
- `Scripts/rb_crypto_browser_rollout_001.py`
- `Scripts/rb_portal_aad_callbacks_001.py`
- `config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml`
- `config/runbooks/rb-portal-aad-callbacks-001.yaml`

The Python/YAML payload is from merged crypto commit
`491db2afb4b9925577c56cc2ce6c6dd710648881`; the dispatcher is compiled against
the hash-reproduced activation source. This is a pinned-image overlay, not a claim
that one Git commit represents the entire inherited runtime. Full `/app` hash
comparison found no removed files and no differences outside the five files.
No registration identifiers disappeared; only `RB-CRYPTO-BROWSER-ROLLOUT-001`
was added. Protected compiled hashes remain:

| Module | SHA-256 |
| --- | --- |
| fnbThoriumActivation.js | 48684ea9b139ae519c606f3ddf14c1a3bc0417533520241187d2cae9724f5127 |
| approvalEnvelope.js | 9b3456eb7cdf9c8ea099b61f200a716731a69422105f74556a6cb0aa2c518dfe |
| pnrPreflight.js | b0483cab39479575c896876b1f4e7f786b410ae3b86183f3811c792618e3e00e |

Validation passed: TypeScript compilation; 65 activation/approval/PNR/schema
tests; 33 crypto rollout/callback/Helm tests; offline packaged-handler smoke
including refusal of unconfirmed execution. The activation test initially lacked
unchanged fixture files in the isolated directory; after restoring those fixtures,
the same suite passed. No production runbooks or payment operations were executed.

**Still not deployed.** A fresh read found executor deployment UID
`c2705960-18cc-400a-bf96-2c920b5c08dc`, generation 728, two ready/available replicas,
still using the base image. `/var/lib/runbook-executor/evidence` is mounted from
the `sovereign-evidence` **emptyDir** volume. A simple image rollout would replace
pods without migrating this evidence. Obtain a current, verified recovery copy
under appropriate execution quiescence or complete the approved durable-storage
migration before replacement. Previous exports from other tasks are not evidence
of a current recovery copy. The crypto journal's `RUNBOOK_EVIDENCE_DIR` also needs
provisioned durable storage. Live approval/signature/PNR, reviewed RBAC, callback
registration and duplicate-ingress ownership reconciliation remain required.
Correlation: `6729e77e-92d0-4315-a7c8-f47ef14f0886`.

## Superseded Executor Candidate: Do Not Promote

[PR 7379](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7379) merged as
`491db2afb4b9925577c56cc2ce6c6dd710648881` on September 16. Its
[executor CI](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35094411126)
passed. That workflow validates and compiles; it does not publish an image.

An exact merged-source executor build was staged from its Dockerfile COPY inputs
using the repository Python stager, including its documented GlobalPipelines
placeholder normalization. The resulting candidate is published at:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:0f1b112a41014c40ef7d4c57b98f4adea1e90998e98ab52addd7eea0c3f9a147
```

Tag: `crypto-491db2afb4b9-0f1b112a4101`. ACR independently confirmed the digest
and `lastUpdateTime=2026-09-17T10:23:20.4174614Z`. The image carries the exact
source-revision label. Offline checks passed for the packaged crypto dispatcher,
declaration, callback selection and refusal of unconfirmed direct invocation.

**Do not promote this candidate:** static inspection of its compiled registration
identifiers found `RB-FNB-THORIUM-ACTIVATION-001` missing relative to the running
executor image:

```text
korenetsacr.azurecr.io/mcp/runbook-executor@sha256:18ab03de2c061e3fd224e946848e65291f0a9eaf298b3fa2138a2cc332bbf771
```

The running image reports only activation base source
`f41b5eaf441eed24926f25ffc0c9fe6cd1c2d889`, not an exact source revision for its
additional activation changes. Its stale `local-candidate-not-deployed` label
does not override the observed live deployment reference. Reconcile that runtime
source before building a replacement that preserves existing capabilities.
Static identifier comparison is a rejection check, not behavioral-equivalence proof.

The live catalog still lacked the crypto handler, and all three public roots and
`/auth/login` paths returned 401 without redirects during this inspection.
Correlation: `1840c70b-4937-44c4-a1c5-3016048a3de5`. No production resources were
changed. The PowerShell stager's missing crypto handler/declaration entries were
repaired locally with focused tests; this build used the Dockerfile-driven Python
stager, not the changing shared PowerShell staging list.

## Behavior

- Browser requests validate the existing signed M365 session through the DEX
  adapter's `/auth/ingress`. Anonymous requests redirect to same-host `/auth/login`.
- `/auth` reaches that same adapter without a recursive external-auth subrequest.
  The application still validates state, tokens and single-use finalization tickets;
  `/auth/ingress` itself rejects anonymous requests, including forged certificate headers.
- CryptoHost `/api` requests retain the existing central bearer validator and do not
  redirect to an HTML login page. M365 browser access does not confer operator access.
- Crypto-management `/api` requests use the session-aware adapter without redirects;
  backend authentication and authorization continue to apply.
- Nginx case-insensitive regex routing covers Express API casing variants. The
  `/api(/|$)` boundary does not capture unrelated paths such as `/apiculture`.
- TLS, rate limits, WAF, secure affinity cookies and existing security response
  headers remain enabled. Do not disable authentication to make a 401 disappear.

## Build And Validate

DEX now builds from the repository root so the image contains the canonical
[shared authentication adapter](../../../services/shared/korenet_auth.py):

```powershell
docker build -f services/dex-dashboard/Dockerfile -t dex-dashboard:m365-browser-candidate .
python -m pytest tests/test_korenet_auth_service_keys.py tests/helm/test_crypto_browser_ingress.py tests/test_korenet_auth_workload_identity_client_id.py --noconftest -o addopts= -q
helm template crypto-browser-access deploy/helm/crypto-browser-access --namespace default --set enabled=true --set sessionService=dex-dashboard
```

Tests use a fake identity provider and synthetic signed sessions. They do not prove
that a real M365 tenant accepts the callback URLs. Local image tests run without
external networking and prove login-page availability and unauthenticated rejection.

## Published DEX Candidate

Published on 2026-09-15 to ACR using the existing authenticated tenant identity:

```text
korenetsacr.azurecr.io/dex-dashboard:m365-browser-20260915-428eeecac2db
korenetsacr.azurecr.io/dex-dashboard@sha256:428eeecac2db1b475c9287527f4519d6e4a6295ad572a2b6aa164660cb13e317
```

ACR independently reported that digest with `lastUpdateTime`
`2026-09-15T17:46:06.9252887Z`; a pull by digest succeeded. At 17:47:26 UTC,
the registry-qualified image passed an offline, non-root, read-only-container
smoke check: canonical `/shared/korenet_auth.py` imported, root redirected,
login page returned 200, forged certificate headers returned 401, and a synthetic
signed session returned an empty, non-cacheable 204 at `/auth/ingress`.

The image was built from the isolated candidate based on main commit
`af533e3dccd55e496b20fb2e08528197e39ded2a` plus uncommitted crypto changes.
It has no OCI source-revision label; the base commit alone does not identify its
complete source. This is a published candidate, not a deployed release or proof
of real Entra login. The callback handler update is separate and is not in this
DEX image. No existing production image tag was overwritten.

The registered `RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612` dispatcher accepts
only `default/korenet-cryptohost`, container `cryptohost`, and the `cryptohost`
image repository. It cannot promote this DEX candidate or reconcile ingresses.
The executor self-rollout accepts only the `mcp/runbook-executor` repository.
Neither must be invoked with mismatched targets as a workaround.

## Observed Deployment Baseline

Read-only inspection on 2026-09-15 found `default/dex-dashboard` at generation 42,
with one ready replica. Service `dex-dashboard` exposes port 80 to pod port 8080.
The `dex-dashboard` container declares port 8080; `african-ai-sidecar` declares
port 8090. Target the former and preserve the sidecar. The main container has no
readiness or liveness probe: replica readiness alone does not prove HTTP health.

Both containers reference `korenet-portal-auth` for `AZURE_CLIENT_ID`,
`AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`, `AUTH_SESSION_SECRET` and
`KORENET_JWT_SECRET`. Secret values were not read; reference presence does not
prove credential validity or callback registration. The live `default/crypto`
ingress belongs to Helm release `crypto` in namespace `default`.

The source DEX Service manifest declares port 8080 while the observed live Service
exposes 80. Reconcile this difference before combining deployment manifests.

Read-only Entra application metadata and an independent Graph GET on 2026-09-15
confirmed the following web callbacks on app
`806affba-91cf-427b-b5bd-2442e24b4961` in tenant
`c44685be-fd01-4433-a3b6-c46d3e11b82c`:

| Callback | Registered |
| --- | --- |
| https://crypto.korenet.cloud/auth/callback | Yes |
| https://cryptohost.korenet.cloud/auth/callback | No |
| https://cryptohostservice.korenet.cloud/auth/callback | No |

This is the app declared by the repository portal configuration, not a verified
reading of the live secret-backed client ID. The app uses `AzureADMyOrg`.
The candidate [callback runbook](../../../config/runbooks/rb-portal-aad-callbacks-001.yaml)
and its [validator](../../../Scripts/rb_portal_aad_callbacks_001.py) now accept
either the original exact portal callback list or this exact, ordered pair:
`https://cryptohost.korenet.cloud/auth/callback`, followed by
`https://cryptohostservice.korenet.cloud/auth/callback`. The crypto selection adds
only that pair and preserves all existing web settings. Partial, reordered,
duplicate and combined selections are rejected. Confirmation, signed approval,
PNR and rollback controls are unchanged. Source support is not live support:
the deployed executor must contain this handler before requesting execution.
The inspected portal-pack rollout and admin ingress cleanup runbooks target other
workloads and must not be repurposed for this repair.

## Ownership Reconciliation

### Current Bounded Proposal

The owner approved implementation/registration of the proposed narrow runbook
by continuing after the explicit approval request. That approval does not
authorize live execution or changes to unrelated agent permissions.

The offline planner is implemented in
[crypto_ingress_ownership_plan.py](../../../Scripts/operations/crypto_ingress_ownership_plan.py)
with [focused tests](../../../tests/test_crypto_ingress_ownership_plan.py).
Its 30 passing tests cover source/owner drift, active Argo operations, duplicate
parameters, pre-existing overrides, unintended render differences, chart hash
mismatch, unapproved caller-selected chart hashes, unhealthy/unconverged or
unknown Argo resource state, and failure to reproduce the installed Helm manifest. It produces a
non-executing plan and a UID/resourceVersion/spec-guarded proposed Argo patch;
it makes no external calls and has no mutation capability. Supplied render
inputs must still be collected and bound by the eventual execution adapter.

No original standalone `cryptohostservice` chart archive or artifact location
was found by targeted workspace searches, configured Helm repositories or
release history. History confirms revision 2 (`7.7.7`) was deployed on
`2026-07-15T20:40:42.459234036Z`, without identifying an archive location.

An immutable historical source candidate was recovered from commit
`9419ee4624a469b405c64e372b53ba321592416c`, chart tree
`770c332c567babb3a0c0b926a09f6308631ededa`. The chart was packaged locally to
`C:/Code/exports/cryptohostservice-7.7.7-reconstructed-9419ee4624a4.tgz`.
Its SHA-256 is `76ece8a4958ffc8d256834a4d0cef95eea201a05b9de4ba07c628959a65bfbf6`.
Rendering that package with installed release values exactly reproduces the
stored release manifest: Deployment, Service and Ingress. Rendering with only
`ingress.enabled=false` omits `korenet/cryptohostservice`, retaining the other
two resources unchanged. Release metadata was rechecked unchanged after the
comparison. No backing Secret was read directly and no live changes were made.

This proves render equivalence for the inspected inputs, not identity with the
original archive. The owner accepted the substitution by continuing after the
explicit artifact approval question. The planner now pins the accepted archive's
SHA-256 in code; a caller cannot substitute another archive by supplying its hash.
This approval is for implementation, not live execution.

A subsequent controller-readiness check found application resourceVersion
`1242714233`, sync `OutOfSync`, health `Progressing`, and operation phase
`Running`, with an operation present. Resource drift includes unrelated Services,
Deployments and ServiceAccounts. Applying an otherwise ingress-only source diff
could trigger broad automated reconciliation. A read-only invocation of the
planner against that live application refused with `Argo operation is in progress`.
Do not cancel the operation, alter sync policy or reconcile unrelated resources
under the ingress-only approval. The controller must be idle and converged, or
the owner must separately approve a reviewed controller-isolation strategy.
Executor registration and the live mutation adapter remain unimplemented;
existing concurrent entrypoint/staging edits were not modified. No live
mutation or registration is claimed by the completed offline planner.

The [non-executable ownership proposal](../../../Receipts/crypto-ingress-ownership.proposal.json)
captures the four retirement targets and preservation requirements. Fresh reads
on 2026-09-18 confirmed Argo application UID
`f941d587-3024-4fe9-9067-a4d07d2aedd6`, still pinned to
`c0d0a95f8d29f2bacac6f62ab0a03c3108831504`. It has six unrelated Helm parameter
overrides, no crypto ingress overrides, and the same ordered values files below.
The proposal merges only three false ingress parameters; it does not replace
the existing parameter list, alter reconciliation policy or advance the revision.

The standalone `korenet/cryptohostservice` release is deployed revision 2,
chart/app version `7.7.7`, with ingress enabled. Its exact release chart artifact
must be established before an ingress-only Helm change; version alone does not
prove chart content identity. Reusing the current workspace chart is not approved.

Five browser-routing chart tests passed previously; those did not cover the
duplicate-owner overlay. The three actual duplicate-owner cases in
`tests/test_rb_crypto_browser_rollout_001.py` subsequently passed separately.

An isolated archive of the exact pinned Argo revision was then rendered with all
five live values files in order and all six live parameter overrides. Structured
YAML comparison found 1,438 baseline resources and 1,435 proposed resources:
only the three named Argo crypto ingresses were omitted, with zero additions
and zero changed retained resources. This used the local Helm renderer; Argo's
server-side Helm version and API capabilities were not independently matched.
The standalone reconstructed-chart comparison passes and its provenance
substitution is owner-accepted as recorded above. Refresh live snapshots and
validate the proposed render again before execution; controller readiness is
currently blocked.

The discovered Bob Argo tool supports controller suspension/restoration only.
The inspected admin/verification ingress cleanup handlers target other hosts;
the crypto rollout itself rejects these competing owners. Implementation was
approved as noted above; live execution still requires a separately confirmed,
signed runbook and PNR checks. No new runtime registration, live values patch,
prune, Helm upgrade or ingress deletion was performed. The proposal is not a
runbook execution packet.

Read-only inspection on 2026-09-16 used context `akskoreneet` explicitly. The
active developer context was `aks-korenet-banks-southafricanorth`; it was not
changed. Do not use the active local context implicitly for this rollout.
Correlation: `460cc52a-93af-4e41-bbf5-6409bf056e12`.

The snapshot hash was
`9665a88cf129db3994a2b3dbb7b1f044f39bbc59b51816f5a152ceb5305f9466`.
It is historical evidence, not a reusable approval: recollect it after ownership
reconciliation and immediately before the dry-run.

Four exact-host competitors remain in namespace `korenet`:

| Ingress | Owner |
| --- | --- |
| cryptohostservice | Helm release cryptohostservice, namespace korenet |
| korenet-akskoreneet-crypto | Argo application argocd/korenet-akskoreneet |
| korenet-akskoreneet-cryptohost | Argo application argocd/korenet-akskoreneet |
| korenet-akskoreneet-cryptohostservice | Argo application argocd/korenet-akskoreneet |

The Argo application was pinned to
`c0d0a95f8d29f2bacac6f62ab0a03c3108831504`, with automated self-healing enabled
and no automated prune flag. Its source is `Infrastructure/helm/korenet-umbrella`,
using `values.yaml`, `values-prod.yaml`, `values-prod-tls.yaml`,
`values-prod-endpoints.yaml`, then `values-eastus.yaml`.

The proposed [duplicate-owner overlay](duplicate-owner-values.yaml) disables
only `crypto.ingress.enabled`, `cryptohost.ingress.enabled` and
`cryptohostservice.ingress.enabled`. Chart-render tests verify that every other
rendered resource is unchanged. It is not wired into the live application or
the default chart values. Add it after existing values only as part of the
reviewed owning-release change. Do not repoint the entire umbrella to current
main merely to pick up this file. Retiring the obsolete resources also requires
explicit, scoped pruning through the approved owner path; self-healing alone
does not remove resources omitted from a render.

For the standalone `cryptohostservice` Helm release, the equivalent proposed
override is `ingress.enabled=false`, preserving its other release values.
Never apply that override to the retained `default` release.

Keep `korenet/korenet-cloud-wildcard` unchanged. NGINX selects an exact server
name before a wildcard ([server-name precedence](https://nginx.org/en/docs/http/server_names.html)).
The planner includes the wildcard in snapshot drift detection but does not
mutate it or mistake it for an exact-host duplicate. Actual competing exact-host
owners still stop the plan before any writes.

The ready, non-deleting pod `dex-dashboard-6987b9b8c9-jzndj` reported this DEX
container recovery image:

```text
korenetsacr.azurecr.io/dex-dashboard@sha256:7d882d5dff2c258aa8513efafdb397e44c22a1d90ee313760c5547b60b288a6e
```

Readiness is not proof of working M365 login. The rollout re-attests the recovery
digest against a ready container; never substitute the mutable baseline tag.
The [rollout handler](../../../Scripts/rb_crypto_browser_rollout_001.py) and
[declaration](../../../config/runbooks/RB-CRYPTO-BROWSER-ROLLOUT-001.yaml) are
implemented locally and have executor dispatch/package tests. They have not
been verified in the deployed executor. Duplicate retirement, callback repair,
executor promotion and the crypto rollout remain unexecuted.

## Executor Prerequisites

The live runbook catalog queried on 2026-09-16 did not contain
`RB-CRYPTO-BROWSER-ROLLOUT-001`. Its local registration is not yet live.
Read-only authorization reviews in `akskoreneet` for
`system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa` returned:

| Operation | Allowed |
| --- | --- |
| get/update default Deployment dex-dashboard | No |
| get default Service dex-dashboard | No |
| list default Pods | Yes |
| list Ingresses across namespaces | Yes |
| create default Ingresses | Yes |
| update default Ingress crypto | No |
| delete default Ingress crypto-m365-auth | No |

The [RBAC proposal](executor-rbac.proposal.yaml) adds only named DEX deployment
get/update/watch, named Service get, get/update on the nine rollout ingresses,
and delete on the six new auth/API ingresses for rollback. It grants no root
ingress deletion, deployment deletion, secret access, wildcard permissions,
role management, or new create/list permissions. Its permission set is checked
against the rollout plan in the existing tests. It is a review artifact, not
applied RBAC, and is not included in the Helm templates or bootstrap workflow.

The pre-existing ingress create grant is namespace-wide: Kubernetes RBAC cannot
restrict create by resource name. The handler's fixed targets, signed parameters
and snapshot checks remain necessary; this proposal must not be described as
constraining that inherited grant. Recheck effective authorization after reviewed
provisioning. A denied permission must block rollout, not trigger a wider grant.

Before requesting the crypto execution signature, publish/promote an executor
artifact containing the handler, provision the reviewed RBAC and durable evidence
storage through the approved path, reconcile owner releases, and repair the two
callbacks. Then perform the executor dry-run against a fresh snapshot and
ready-container recovery digest. No executable request can be finalized from the
current stale snapshot or the undeployed local handler alone.

## Required Rollout Order

1. Build and review an immutable DEX image containing `/shared/korenet_auth.py`
   and the protected `/auth/ingress` endpoint. The old service-local adapter lacks
   the newer callback finalization flow and must not be used by this deployment.
2. Verify the existing stable session secret and M365 client credential references
   through approved secret management. The workload identity client ID is not
   automatically the interactive sign-in application's client ID.
3. Verify these HTTPS web callback registrations on the selected sign-in app:
   `https://crypto.korenet.cloud/auth/callback`,
   `https://cryptohost.korenet.cloud/auth/callback`, and
   `https://cryptohostservice.korenet.cloud/auth/callback`.
4. Verify the upgraded DEX service is ready and that unauthenticated `/auth/ingress`
   returns 401 with no redirect, not 404 or 200. M365 configuration must be present.
5. Review the live ingress host/path owners, including duplicate hosts in other
   namespaces. This template reuses existing root names: do not install it as a new
   Helm owner or force ownership adoption. Reconcile it through the approved current
   owner/execution path, preserving annotations not represented in this candidate.
   Nginx regex behavior is host-wide; review other paths on these same hosts.
6. Apply the reviewed ingress plan only after the image and identity prerequisites
   pass, using the existing signed runbook/confirmation controls. This repository
   change does not itself authorize live application or identity changes.
7. In a real browser, confirm login, callback, finalization, root navigation, refresh
   and logout on all three hosts. Confirm anonymous, forged and expired sessions
   cannot pass the gate. Confirm CryptoHost API bearer and operator rules remain intact.

Recovery must restore the exact captured ingress configuration and image rather
than deleting authentication. Keep a healthy adapter available while its ingresses
refer to `/auth/ingress`.

## Known Separate Issues

The baseline portal-auth test `test_patch_all_portals_auth_uses_full_admin_list_and_secret_ref`
fails on unchanged main because the configured admin list contains two additional
users. This change does not modify that list or resolve the policy discrepancy.
The broader ingress health audit remains separate from this three-host repair.