# Tier-1 Mandatory Gate Evidence

Fail-closed evidence pack for the nine `mandatoryGates` in
`config/blockchain/supersonic-validator-fleet.v1.yaml`.

**Every document in this directory is evidence, not attestation.** A gate flips
to satisfied only when an independent reviewer (not the producing agent)
verifies the artifacts and signs the acceptance. `spec.activation` remains
`BLOCKED` and `consensusSigning` remains `disabled` until all nine gates are
attested AND the owner raises the activation gate.

Status vocabulary used in each gate doc:

| Status | Meaning |
|---|---|
| `EVIDENCE_DRAFTED` | Evidence artifacts produced; not yet independently verified |
| `PARTIAL` | Some required evidence exists; named gaps remain |
| `NOT_SATISFIED` | Measured state fails the gate's acceptance criteria |

## Gate index

| # | Gate | Doc | Current finding |
|---|---|---|---|
| 1 | capacity | [01-capacity.md](01-capacity.md) | **NOT_SATISFIED** — observed headroom 8.6–41.5 vCPU vs ~800 vCPU/region required |
| 2 | immutableImage | [02-immutable-image.md](02-immutable-image.md) | **PARTIAL** — digest pins exist for 4 images; 11 native overlays unbound, no SBOM/provenance |
| 3 | hsmNonExportableKey | [03-hsm-nonexportable-key.md](03-hsm-nonexportable-key.md) | **PARTIAL** — korechain AKV binding verified; 9 other T1 chains have no signer key design |
| 4 | antiEquivocation | [04-anti-equivocation.md](04-anti-equivocation.md) | **EVIDENCE_DRAFTED** — spec written; nothing built |
| 5 | chainAdmission | [05-chain-admission.md](05-chain-admission.md) | **PARTIAL** — korechain genesis evidence collected; 9 chains have zero admission evidence |
| 6 | pdbAndSpread | [06-pdb-and-spread.md](06-pdb-and-spread.md) | **PARTIAL** — 327 PDBs + soft zone spread rendered; not required-affinity, not applied |
| 7 | backupRestore | [07-backup-restore.md](07-backup-restore.md) | **EVIDENCE_DRAFTED** — spec written; no snapshot/restore test run |
| 8 | slashingDatabase | [08-slashing-database.md](08-slashing-database.md) | **EVIDENCE_DRAFTED** — HA design written; nothing built |
| 9 | observability | [09-observability.md](09-observability.md) | **PARTIAL** — korechain-besu + tiered manifests emit metrics ports; no ServiceMonitor/alerting for T1 |

## Standing rules

- Artifacts may not self-certify. Drafted evidence ≠ passed gate.
- Capacity gate is currently **failing on measurement** — this alone keeps
  activation blocked regardless of other gates.
- quorum / hyperledger_besu are `ADAPTER_REQUIRED_UNVERIFIED`; no gate evidence
  may cite their workloads as functional.
