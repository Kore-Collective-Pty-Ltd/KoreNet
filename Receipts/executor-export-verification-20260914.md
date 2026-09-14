# Executor Export Verification - 2026-09-14

## Scope And Data Examined

User-designated source: `C:\Code\exports`, containing
`executor-evidence-07a0b82c-f203-4a56-aba2-080102d4e129.json`.
Only non-content metadata was reported. No bundle was copied into the repository.
Offline verification ran at `2026-09-14T00:52:22.568620+00:00` using the
[existing verifier](../Scripts/operations/export_executor_evidence.py).

## Data Limitations And Quality Issues

The supplied filename UUID differs from the bundle's internal correlation ID.
The verifier does not bind filenames to correlation IDs; the difference alone
does not establish corruption. A hash computed from the file today establishes
its present identity, not authenticity against a separately retained export-time
hash. No matching hash/correlation record was found under `Receipts`.
Only one file was listed in the user-designated export directory. Independent
durable-copy verification was not located; no other protected storage was searched.

## Verified Findings

The bundle passes the verifier's identity, internal coverage and digest checks.
Its recorded target is `akskoreneet/korenet-copilot/mcp-runbook-executor` and
source root is `/var/lib/runbook-executor/evidence`.

- Internal correlation: `9909d2a1-e9dc-40e3-b441-4929152077a7`.
- Recorded export time: `2026-09-13T20:17:08.851580+00:00`.
- Source Deployment UID: `c2705960-18cc-400a-bf96-2c920b5c08dc`.
- Recorded resourceVersion: `1221445261`.
- `quiescenceAttested=true` is recorded, not independently confirmed.
- Source pod UIDs: `26097afc-269a-4bb1-bcf0-ef6c3225db55` and
  `5d3721e8-e8be-41b9-80c4-c11c07884bf3`.
- Recorded source image digest:
  `sha256:6a618aef847e646e88f1e5632579a779e44603acc009f5456d09bbee99b64f9c`.

Read-only live inspection returned different pod UIDs:
`d82d444d-8725-42c7-a087-095dc32e17d6` and
`d2f7d230-ed2f-4b25-ae17-acb309222cf0`, both ready with zero container restarts,
on digest `sha256:e91649aaa9d26d75eb7f4db719fc8f6ea82c2a44b1b25546e508a5e15376206c`.
Confidence: High for this observed identity mismatch, limited to the inspection
snapshot. Current evidence contents were not read.

## Calculated Results

- File length: 1,573 bytes, measured from the source bytes.
- SHA-256: `7d9a275477b77dc46af1d8c55eca93892f1299db53ea50e588da7989f3cbd822`.
- Two export entries; each records zero files and zero content bytes.

Counts were calculated from the JSON arrays and size fields, not inferred from
bundle size. Confidence: High for the file as inspected, not the historical
truth of the exporter observations or today's evidence directory contents.

## Patterns And Anomalies

No anomaly classification was made. Filename/internal-correlation mismatch and
source/live-pod mismatch are distinct observations, not evidence of intent.

## Inferences

The export cannot establish current-pod preservation because neither recorded
source pod matches the live inventory. This does not establish that historical
evidence was lost, or that current evidence directories are empty.

## Unknowns And Additional Data Required

Obtain the separately recorded export-time hash, protected durable recovery-copy
reference and independent verification receipt, and current quiescence/coverage
evidence. Keep the historical bundle. Follow the
[export procedure](../docs/runbooks/executor-evidence-export.md) for a fresh
operator export if current pod-local preservation is required. Inspect current
storage first; the exporter deliberately refuses non-emptyDir source volumes.

## Methodology And Calculations

Node parsed the source JSON and computed SHA-256 over the complete raw bytes.
The Python verifier independently recomputed that digest and checked its bundle
contract using `verify --bundle <source> --sha256 <digest-above>`; it passed.
Kubernetes read-only pod inspection supplied the current UID/image comparison.
No export, restore, migration, rollout, credential read or financial operation ran.

## Concise Conclusion

Historical export located and internally validated. Current evidence coverage,
export-time authenticity and independent durable recovery remain unverified.
This record does not satisfy deployment preservation or approval prerequisites.

## Follow-Up At 14:38 UTC

The later directory listing contains a second executor bundle:
`C:\Code\exports\executor-evidence-8c8bfc86-0b12-40da-a554-d31ca875a55b.json`.
Unrelated KRPT prompt files in that directory were not opened or executed.
This update supersedes the earlier single-file directory observation only.

- Recorded export time: `2026-09-14T10:45:24.964607+00:00`.
- Internal correlation: `1d7fe714-b50d-45b2-8be0-6f8c9f6f8248`, again different
  from the filename UUID; filenames are not validated identities.
- Bundle size: 2,253 bytes.
- SHA-256: `f652e74f75391cb96e04ae77b373178f2dd5653fe6c7b614664979ca3335e449`.
- Recorded source resourceVersion: `1223332274`; Deployment UID matches above.
- Source pod UIDs: `91fbeb54-02d5-4492-b7e1-5dcc46875a90` and
  `daee7280-8c68-4770-a95f-93c2149e5cf1`.
- The first export entry records no files; the second records one file of
  378 bytes. Filename and file contents were not displayed or copied into Git.
- Source image: `sha256:259b37d6cf551b69d2dd60b86ffdd8c18eb90b154a47e49fee7e6e383ab1f597`.

Node computed the whole-bundle digest and summed the recorded file sizes. The
existing Python verifier independently recomputed the digest, decoded and checked
the file bytes against their recorded size/hash, and validated internal coverage.
It passed at `2026-09-14T14:38:54.647123+00:00`. This proves internal consistency,
not authenticity against a separately retained export-time hash. A scoped search
under `Receipts` found no matching digest, internal correlation or filename UUID
before this update. No separate durable recovery-copy record was located.

Live read-only inspection returned pod UIDs
`dbee5033-801c-4d83-847c-2ae5aba70784` and
`39d60c54-05be-48f5-bb68-10f81841e662`, both ready with zero restarts on
`sha256:cfd5eef233e4908e69791363148e0d068dad214a77b88069a2022fe559e83892`.
Neither matches the second bundle's source inventory. The Deployment reports
generation/observedGeneration 699, two desired/ready replicas, and still uses
`emptyDir` for `sovereign-evidence`. Its PNR URL remains
`http://koreops-pnr.korenet.svc.cluster.local:8080` (without the final DNS dot).

[PR #7315](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7315) merged at
`2026-09-13T11:56:19Z`, merge commit
`fae51c4baecf63447d90d8d12b2dfe9631768cbc`. Source merge therefore does not establish
that the DNS configuration is applied to the live Deployment.

Confidence: High for parsed metadata, offline verifier results and observed
identity/configuration differences; limited to these snapshots. Quiescence is
only attested inside the bundle, current evidence contents were not inspected,
and no conclusion about evidence loss or present emptiness is supported.

Next prerequisite: coordinate a quiesced maintenance window, export every current
pod through the operator procedure, and independently verify a protected durable
recovery copy before any pod-template change. Preserve both historical exports.
Do not reuse their hashes as current coverage or replay historical approvals.
No production mutation or new export was performed during this follow-up.

## Current-Pod Export Verified At 15:29 UTC

The owner supplied `C:\codes\exports`; that exact directory was absent. The
previously designated `C:\Code\exports` contains a newer bundle named
`executor-evidence-ff1a05e3-c96b-468d-9a3c-622e3c6864a6.json`, which was inspected
without displaying evidence contents or copying the bundle into Git.

- Recorded export time: `2026-09-14T15:20:06.928128+00:00`.
- Correlation ID: `ff1a05e3-c96b-468d-9a3c-622e3c6864a6`.
- SHA-256 computed during this inspection:
  `4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.
- Recorded Deployment UID: `c2705960-18cc-400a-bf96-2c920b5c08dc`.
- Both recorded pod UIDs match the current Ready executor pods:
  `dbee5033-801c-4d83-847c-2ae5aba70784` and
  `39d60c54-05be-48f5-bb68-10f81841e662`.
- Two export entries, zero recorded files and zero recorded content bytes.
- `quiescenceAttested=true` is recorded in the bundle.

Python parsed the bundle, computed the digest, compared recorded and live pod UID
sets, and summed the file counts and sizes. The existing offline verifier passed
at `2026-09-14T15:29:33.263631+00:00`, with causation ID
`b6980230-9f51-47c1-8af5-b62ff400f2da`. Confidence is High for internal consistency
and the observed current-pod identity match. This supersedes the earlier
current-pod coverage blocker for this inspection snapshot only.

The zero-file count describes the supplied export, not an independent scan of
current pod contents. The expected digest was computed now, not recovered from
an independently retained export-time receipt. Continued quiescence, the
separately stored durable recovery copy and its independent verification remain
unconfirmed. No export, restore, migration, diagnostic execution or deployment
was performed. Preserve all historical bundles; obtain the recovery-copy
reference and current quiescence confirmation before replacing executor pods.

## Fresh Operator Export Verified At 15:20 UTC

Operator-supplied bundle:
`C:\Code\exports\executor-evidence-ff1a05e3-c96b-468d-9a3c-622e3c6864a6.json`.
The operator supplied the export-time SHA-256 independently in chat:
`4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.
Unlike the earlier inspections, verification used this supplied hash rather than
accepting a newly calculated hash as the expected value.

Node independently hashed the 1,577-byte file and verified the internal correlation
`ff1a05e3-c96b-468d-9a3c-622e3c6864a6`. The existing Python bundle verifier passed
at `2026-09-14T15:20:58.942852+00:00`, including internal pod coverage checks.
The bundle records two exports, each with zero files and zero content bytes;
counts derive from export arrays and recorded sizes. Bundle contents were not
copied into the repository.

The supplied CLI event reports `2026-09-14T15:19:49.502786+00:00`; the bundle's
`timestampUtc` is `2026-09-14T15:20:06.928128+00:00`. Both values are preserved.
The exporter implementation constructs the CLI log context before export and
the bundle timestamp after scanning; these are not identical timestamp fields.
Neither timestamp is independently signed by this verification.

Recorded Deployment UID is `c2705960-18cc-400a-bf96-2c920b5c08dc`, with
resourceVersion `1225197837`. A separate read-only live pod query matched both
recorded pods:

| Pod UID | Node | Container restarts | Ready |
| --- | --- | --- | --- |
| `39d60c54-05be-48f5-bb68-10f81841e662` | `aks-univpool2-32808432-vmss00000r` | 0 | true |
| `dbee5033-801c-4d83-847c-2ae5aba70784` | `aks-bytescache-38197709-vmss000022` | 0 | true |

Both were non-terminating and matched source image
`sha256:cfd5eef233e4908e69791363148e0d068dad214a77b88069a2022fe559e83892`.
Confidence: High for hash agreement, internal validation and observed pod identity
continuity. This supersedes the earlier missing-current-pod-export finding at
this snapshot, not the need to recheck before mutation.

Remaining unknowns: a separately protected durable recovery copy and independent
verification receipt, continued application-level quiescence, and evidence changes
after scanning. `quiescenceAttested=true` is present but not an independent drain
check. Matching pod identities do not prove no later evidence writes occurred.
Keep all historical exports, including the earlier non-empty one; the new empty
export does not explain or establish the disposition of its predecessor's file.

Next step: the operator copies this bundle exclusively to an approved encrypted,
access-controlled durable recovery location and verifies that copy using the same
supplied SHA-256, following the [export runbook](../docs/runbooks/executor-evidence-export.md).
Record that verification and confirm execution remains quiesced before scheduling
any pod-template mutation. This verification performed no export, restore,
deployment, approval signing or financial action, and grants no execution authority.

## Operator-Designated Recovery Copy At 15:41 UTC

The operator designated this destination directory in chat:
`C:\Users\BryanMaiden\Kore Collective Pty Ltd\KoreNet-Dev - Documents\Dev`.
The source bundle `executor-evidence-ff1a05e3-c96b-468d-9a3c-622e3c6864a6.json`
was copied there under the same filename without overwriting any existing file.
The original export remains intact outside the repository.

Before copying, PowerShell `Get-FileHash` checked the source against the
operator-supplied SHA-256. It then independently hashed the destination and
confirmed the same value at `2026-09-14T15:41:20.6798994+00:00`:
`4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.
Destination size was 1,577 bytes.

The existing Python verifier subsequently passed against the destination at
`2026-09-14T15:41:28.656882+00:00`, retaining export correlation
`ff1a05e3-c96b-468d-9a3c-622e3c6864a6` and reporting
`evidenceRestored=false`, `deploymentPerformed=false`.
Confidence: High for the copied bytes and internal bundle validation.

This supersedes the absence of a designated and locally verified recovery copy.
It does not establish remote synchronization, independent storage durability,
encryption, destination access controls or continued executor quiescence. The
organization-document directory name alone is not evidence of cloud upload.
Both inspected paths are local `C:` paths; no remote object was retrieved or
verified. Record remote-copy verification and current quiescence before using
this result to satisfy deployment preservation prerequisites.

Only a local file copy and offline verification were performed. No source-pod
export, Kubernetes mutation, credential read, approval signing or rollout occurred.

## Operator Confirmation And Baseline Recheck

The operator subsequently confirmed in chat: "Sync complete; executor still
quiesced." This supplies the previously missing remote-sync and continued
quiescence attestations for the designated recovery copy. It is an operator
statement, not an independent remote-object download, encryption audit or
application-level drain measurement. Do not request the same attestation again
unless the operation's scope or relevant state changes.

The destination copy was independently reverified at
`2026-09-14T15:44:51.633528+00:00` against supplied SHA-256
`4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.
After the operator confirmation, a read-only baseline recheck returned:

- Deployment UID `c2705960-18cc-400a-bf96-2c920b5c08dc` and resourceVersion
  `1225197837`, matching the fresh export.
- Generation and observedGeneration both 699; two desired and ready replicas.
- Both exported pod UIDs, image IDs and zero restart counts unchanged;
  neither pod terminating.
- `sovereign-evidence` still backed by `emptyDir`.
- `PNR_PREFLIGHT_URL` still
  `http://koreops-pnr.korenet.svc.cluster.local:8080`.

Confidence: High for the observed baseline and local hash verification;
remote synchronization and quiescence remain explicitly operator-attested.
This supersedes the earlier missing-confirmation statements, not the need for
fresh pre-mutation checks. Preserve the verified copies and keep execution
quiesced through the approved operation.

Remaining execution boundary: the DNS-repair document is an operator handoff,
not a registered configuration-capable handler. The image-only self-rollout
cannot apply this environment change. Resolve that execution path before
requesting a short-lived signed approval; this operator confirmation is not
the exact runbook execution phrase and contains no approval envelope.
No production mutation was performed by this verification.

## Recovery Copy Reverified At 16:01 UTC

On receipt of the exact Dev directory path, the matching recovery file was
already present. It was preserved without overwrite; no new copy was necessary.
PowerShell independently compared the source and destination SHA-256 values
against the recorded expected digest
`4a5d5bbdbb4487aeed87789ea166dffb4681a6b647289019aec5dc101b7f5eeb`.

The existing Python verifier passed on the original export at
`2026-09-14T16:01:21.072171+00:00` (causation
`bbe645b9-2d76-44bc-9bf5-d2b26ebed1c7`) and independently on the Dev recovery
path at `2026-09-14T16:01:31.198382+00:00` (causation
`34493c44-ff18-4bd6-9473-b12b7aaa76ef`). Both retained correlation
`ff1a05e3-c96b-468d-9a3c-622e3c6864a6`, reported no restore or deployment,
and verified internal bundle consistency. Confidence: High for local byte
agreement and verifier results.

The operator sync/quiescence confirmation recorded above remains an attestation,
not an independently measured cloud or application state. This re-verification
does not withdraw that confirmation or request it again. No fresh pod inventory,
remote-object download, restart, approval signing or rollout was performed in
this step. Keep the original and recovery copy intact, and recheck relevant live
state before a separately approved deployment.
