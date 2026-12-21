# Gate 7 — backupRestore

> Requirement: Per-chain snapshot, backup, restore, and recovery-time evidence.

**Status: PARTIAL** (artifacts rendered; zero restore drills run)

Artifacts: `Infrastructure/blockchain/backup-restore/backup-artifacts.yaml` —
`VolumeSnapshotClass chain-data-snap` (Azure Disk CSI, `deletionPolicy:
Retain`, incremental) + per-chain VolumeSnapshot template + restore-drill PVC
template bound to the snapshot.

## Substrate that exists

- All 477 core-node StatefulSets render `volumeClaimTemplates` (2 TiB premium
  SSD per `CORE_ARCHIVE`) — PVC snapshotting is possible via Azure Disk CSI
  `VolumeSnapshotClass`
- `UNIVERSAL_ARCHITECTURE.md` documents backup/rollback intent
- `native-chain-node` chart mounts PVC-backed `data` volume

## Specification

### Per-chain backup model

| Layer | Method | Schedule |
|---|---|---|
| Chain data | `VolumeSnapshot` (CSI) of core-node PVC, per region | daily, retained 7 |
| Validator state | Same + pre-upgrade snapshot on any rollout | on-change |
| Slashing DB (Gate 8) | PITR-capable store (separate from chain data) | continuous |
| Config | Git-committed (charts/values = backup) | n/a |

### Restore drill (required evidence — runbook)

```bash
# 1. Snapshot one core-node PVC per T1 chain (start: korechain, ethereum)
kubectl get pvc -n tiered-cores-eastus2 -l app.kubernetes.io/name=<chain>-core
kubectl create -f snapshot.yaml          # VolumeSnapshot bound to that PVC

# 2. Restore into a *new* PVC + throwaway StatefulSet in a quarantine namespace
# 3. Measure: time-to-Running, time-to-RPC-serving, time-to-head-catchup
# 4. Verify integrity: eth_blockNumber (or chain equivalent) continues from
#    snapshot height; no db corruption logs
# 5. Record RTO in the evidence table below
```

### Evidence schema (to fill per chain)

```yaml
chain: korechain
snapshotId: <arm resource id>
restoredPvc: <name>
rtoMinutes: <measured>
integrityCheck: "<command + result>"
runBy: <operator>
runAt: <date>
```

## Missing

- No `VolumeSnapshotClass` verified in-cluster
- No snapshot taken, no restore drilled, no RTO measured — for any chain
- No retention/off-cluster copy policy (snapshots in-region = correlated-loss risk)

## Acceptance criteria

- [ ] Restore drill executed + timed for **every Tier-1 chain** (10 evidence rows)
- [ ] Integrity check passes on restored data (chain resumes sync)
- [ ] RTO within chain-approved bound, documented per chain
- [ ] Off-region copy strategy defined (region loss ≠ data loss)
- [ ] Quarterly drill scheduled (standing item, evidence appended)
