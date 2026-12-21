# Gate 6 — pdbAndSpread

> Requirement: Three verified zones, required anti-affinity, topology spread, and PDB behavior.

**Status: PARTIAL** (rendered hard-spread for T1, not applied, zones unverified)

## Evidence produced

From `rendered/tiered-fleet/validators-{region}.yaml` (109 docs/region):

- **327 PodDisruptionBudgets** rendered (109 chains × 3 regions), `minAvailable` sized per tier
- **topologySpreadConstraints** on every validator Deployment, `topologyKey: topology.kubernetes.io/zone`, `maxSkew: 1`
- Per-chain PDBs paired 1:1 with Deployments

## T1 hard spread now rendered

`render_tiered_fleet.py` emits, for Tier-1 validator Deployments only:
`whenUnsatisfiable: DoNotSchedule` zone spread + `required` podAntiAffinity
on `kubernetes.io/hostname`. T2/T3 stay soft (ScheduleAnyway) — hardening
them before capacity exists would guarantee Pending pods.

**Remaining gap**: nothing is *applied*, and whether each region actually has
3 schedulable zones is unverified until Gate 1's pools exist.

## Three "zones" clarification

The gate says *zones*; the tiered model distributes across three **regions**
(eastus2, japaneast, australiaeast) with soft spread across the AZs *inside*
each region. Zone-level guarantees within a region depend on the node pools
actually spanning AZs — not yet verified (needs `kubectl get nodes -L
topology.kubernetes.io/zone` per pool).

## Acceptance criteria

- [ ] `kubectl get nodes -L topology.kubernetes.io/zone` shows ≥3 zones with schedulable capacity per region (depends on Gate 1)
- [ ] After capacity: renderer emits `whenUnsatisfiable: DoNotSchedule` (or required podAntiAffinity) for T1 deployments — re-rendered + diff-attached
- [ ] PDB behavior test: voluntary disruption (drain one node) → per-chain availability stays ≥ `minAvailable`; evidence = `kubectl get pdb` + drain log
- [ ] All applied, not just rendered — `kubectl get pdb -n tiered-validators-eastus2` (namespace per manifest)

## Re-verify

```bash
grep -c "kind: PodDisruptionBudget" Infrastructure/blockchain/rendered/tiered-fleet/validators-eastus2.yaml   # expect 109
kubectl get nodes -L topology.kubernetes.io/zone -o wide | awk '{print $NF}' | sort | uniq -c
```
