# Gate 1 — capacity

> Requirement: Verified per-zone schedulable capacity and storage headroom for every wave.

**Status: NOT_SATISFIED** (measured shortfall — gate is failing on evidence, not missing it)

## Evidence produced

| Artifact | Contents |
|---|---|
| `Infrastructure/blockchain/TIERED-FLEET.md` §7 | Full capacity math |
| `config/fleet/per-chain-core-allocation.omegafinal.yaml` | `observedCapacityHeadroom` per region (collected from live cluster) |
| `rendered/tiered-fleet/render-report.json` | Rendered footprint summary |

## Measured requirement (per region)

Derived from `universal-node-runtime.omegafinal.yaml` profiles × per-chain allocation:

- Validators (`ATTESTATION`: 0.5 vCPU / 4 GiB / 32 GiB PVC): eastus2 159, japaneast 149, australiaeast 119
- Core nodes (`CORE_ARCHIVE`: 2 vCPU / 32 GiB / 2 TiB PVC): 159 per region
- **≈ 400 vCPU, ≈ 5.7 TiB RAM, ≈ 348 TiB storage per region**
- ≈ 190–210 dedicated nodes per region at current node sizes

## Observed headroom (live, at collection time)

| Region | Free vCPU observed | Required | Verdict |
|---|---|---|---|
| eastus2 | ~41.5 | ~400 | **INSUFFICIENT (~10×)** |
| japaneast | ~20.9 | ~400 | **INSUFFICIENT (~20×)** |
| australiaeast | ~-3.4 (negative) | ~400 | **INSUFFICIENT (over-committed)** |

Remediation proposal on file: `Infrastructure/blockchain/capacity/remediation-proposal.yaml` —
dedicated `uvcore`/`uvval` node pools (55 + 24 nodes/region, 3 zones, tainted),
quota asks, and the gated apply sequence. **Owner approval + quota grants required.**

## Acceptance criteria (all required before this gate may be attested)

- [ ] Per-region compute quota raise approved and applied (Azure quota evidence)
- [ ] Dedicated node pools provisioned; `kubectl describe node` shows allocatable ≥ requirement + 15% buffer per region
- [ ] Storage: premium SSD quota ≥ 348 TiB + snapshot headroom per region
- [ ] Per-wave dry-run scheduling proof: `kubectl apply --dry-run=server` + pending-pod simulation for waves [T1: 90 validators / 90 cores per region equivalent]
- [ ] Cost estimate approved by owner (10× current footprint)

## Re-verify

```bash
# Live allocatable vs. requested, per region node pool
kubectl get nodes -o json | python -c "import json,sys; ..."
# Rendered per-region replica counts
python Infrastructure/blockchain/tools/render_tiered_fleet.py --verify-only
```

## Blocking note

This gate alone prevents activation. Signing enablement on an over-committed
region set would produce validator downtime and equivocation risk — the exact
failure this gate exists to prevent.
