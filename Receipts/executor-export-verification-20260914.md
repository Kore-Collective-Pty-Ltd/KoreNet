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