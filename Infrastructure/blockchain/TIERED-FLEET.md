# Tiered Validator & Core-Node Fleet Model

> Status: OBSERVE / FAIL-CLOSED. This document defines fleet *sizing intent*. Nothing in
> it grants signing authority, moves funds, or authorizes rollout. Tier-1 signing
> quorums remain gated on `config/blockchain/supersonic-validator-fleet.v1.yaml`
> mandatoryGates — all currently MISSING.

## 1. Model

109 chains are divided into three criticality tiers. Tier membership is by catalogue
position in `Infrastructure/blockchain/mainnets-109.yaml`, recorded explicitly in
`config/fleet/universal-chain-tiers.omegafinal.yaml` (the auditable source of truth).

| Tier | Chains | Validators per chain | Quorum note | Core nodes per chain per region | Core regions | Core nodes per chain |
|------|--------|----------------------|-------------|----------------------------------|--------------|----------------------|
| 1 — Critical | 10 | 7 | tolerates f=2 Byzantine faults (3f+1) | 3 | 3 | 9 |
| 2 — Important | 30 | 5 | tolerates f=1 | 2 | 3 | 6 |
| 3 — Standard | 69 | 3 | tolerates f=1 | 1 | 3 | 3 |

**Totals**

- Validators: 10×7 + 30×5 + 69×3 = **427**
- Core nodes: (10×3 + 30×2 + 69×1) × 3 regions = **477**
- Distinct per-chain workloads: 109 validator sets + 327 (chain × region) core StatefulSets

## 2. Tier membership

Tier 1 = catalogue positions 1–10:
bitcoin, ethereum, binance_smart_chain, solana, cardano, ripple, polkadot,
avalanche, polygon, tron.

Tier 2 = positions 11–40. Tier 3 = positions 41–109.

`korechain` (position 91) lands in Tier 3 by position. This is intentional per the
approved plan: the tiering describes external-chain criticality for validation
capacity; KoreChain's native authority nodes are governed separately by
`universal-chain-services.omegafinal.yaml` (`BLOCKED_GENESIS_BOOTSTRAP`) and are not
affected by this document.

## 3. Regional placement

Core nodes run in three of the six existing core-allocation regions:

| Region | Cluster | Role |
|--------|---------|------|
| eastus2 | akskoreneet-eastus2 | Americas hub (adjacent to primary eastus cluster) |
| japaneast | akskoreneet-japaneast | APAC north |
| australiaeast | akskoreneet-australiaeast | APAC south |

Validator replica split across the three regions per chain:

| Tier | eastus2 | japaneast | australiaeast | Sum |
|------|---------|-----------|----------------|-----|
| 1 | 3 | 2 | 2 | 7 |
| 2 | 2 | 2 | 1 | 5 |
| 3 | 1 | 1 | 1 | 3 |

A Tier-1 chain therefore survives the loss of any single region **and** one
additional fault (7 → 4 surviving quorum members, still ≥ 2f+1 for f=1…2).

The pre-existing universal multi-chain attestation mesh (77 replicas across 38
clusters, `universal-validator-regional-allocation.omegafinal.json`) is unchanged —
it is a separate layer from these per-chain validator sets.

## 4. Validator semantics (hybrid)

| Tier | Type | Signing | Status |
|------|------|---------|--------|
| 1 | Planned BFT quorum | `consensusSigning: DISABLED` until mandatoryGates satisfied | OBSERVE — rendered, never admitted for signing without the 9 gates in `supersonic-validator-fleet.v1.yaml` |
| 2 | Non-signing adapter validator | never | deployable form of the existing model (`Infrastructure/k8s/validators-deployment.yaml`) |
| 3 | Non-signing adapter validator | never | same |

No rendered artifact may assert signing authority, settlement authority, or
chain-native validator admission. The renderer fail-closes on any violation.

## 5. Per-chain core storage sizing

From `UNIVERSAL_ARCHITECTURE.md` where specified; tier defaults otherwise
(estimates — flagged for re-measurement):

| Chain | Archive storage |
|-------|-----------------|
| bitcoin | 16 Ti |
| ethereum | 8 Ti (see §7 risk note: execution client OOMs at 6 Gi memory — storage unaffected but memory floor raised) |
| binance_smart_chain | 4 Ti |
| polygon | 4 Ti |
| tron | 2 Ti |
| avalanche | 2 Ti |
| arbitrum_one | 2 Ti |
| korechain | 4 Ti |
| Tier 1 (unlisted) | 4 Ti |
| Tier 2 | 2 Ti |
| Tier 3 | 1 Ti |

Indicative raw footprint (before filesystem overhead): T1 ≈ 9×(16+8+4+4+2+2 + 4×4)
= 9×52 = 468 Ti; T2 ≈ 6×30×2 = 360 Ti; T3 ≈ 3×69×1 = 207 Ti → **≈ 1,035 Ti (~1 PiB)
total** across the three regions. See capacity section for the consequence.

## 6. Artifacts

| Artifact | Purpose |
|----------|---------|
| `config/fleet/universal-chain-tiers.omegafinal.yaml` | Auditable tier assignment (10/30/69 lists + count policy) |
| `config/fleet/per-chain-validator-allocation.omegafinal.yaml` | Per-chain validator replica → region matrix (sums to 427) |
| `config/fleet/universal-core-regional-allocation.omegafinal.json` | Now restricted to the 3 chosen regions; per-tier core counts (477 total) |
| `Infrastructure/blockchain/tools/render_tiered_fleet.py` | Fail-closed renderer: validates catalogue ↔ tier lists ↔ allocations, asserts totals, emits manifests |
| `Infrastructure/blockchain/rendered/tiered-fleet/` | Rendered Deployments/StatefulSets per region + render-report.json |

## 7. Capacity summary

Computed from rendered manifests (`render-report.json`), per region:

| Demand | eastus2 | japaneast | australiaeast | Total |
|--------|---------|-----------|---------------|-------|
| Validator pods | 159 | 149 | 119 | 427 |
| Validator requests | 94.5 vCPU / 189 Gi | 84.5 vCPU / 169 Gi | 69.5 vCPU / 139 Gi | 248.5 vCPU / 497 Gi |
| Core pods | 159 | 159 | 159 | 477 |
| Core requests | 715.5 vCPU / 1,431 Gi | same | same | 2,146.5 vCPU / 4,293 Gi |
| Core storage | 348 Ti | 348 Ti | 348 Ti | ~1.02 PiB |
| **All requests** | **810 vCPU / 1,620 Gi** | **800 vCPU / 1,600 Gi** | **785 vCPU / 1,570 Gi** | **~2,395 vCPU / ~4,790 Gi** |

Observed headroom (`universal-core-regional-allocation.omegafinal.json`,
measured 2026-08-22 — **stale, re-measure before any rollout**):

| Region | Ready nodes | Free vCPU | Free Gi | Verdict |
|--------|-------------|-----------|---------|---------|
| eastus2 | 15 | 41.5 | 130.6 | ~5% of demand |
| japaneast | 5 | 8.6 | 24.2 | ~1% of demand |
| australiaeast | 18 | **-23.3** | 19.9 | already over-committed; flagged `requiresDedicatedPool` |

**Conclusion:** the full 477-core footprint cannot schedule anywhere near today.
Sizing: ~810 vCPU/region ⇒ at `Standard_D8s_v5` (8 vCPU/32 Gi) with ~1 core pod
per node plus validator/system overhead, order **~190–210 dedicated nodes per
region** (≈ 600 across the fleet) in tainted `uvcore`-style pools, plus
~348 TiB of Premium ZRS Files per region. This is a quota/cost gate, not a
manifest problem — all artifacts stay OBSERVE until capacity evidence exists.

Related finding from the 2026-10-13 diagnostics run: the live `ethereum-core`
execution pods OOMKill at their 6 Gi limit (exit 137, 16–19 restarts) — per-chain
core memory requests (9 Gi req / 16 Gi limit) are set above that failure line
for T1 chains and should be re-validated per client before rollout.

## 8. Rollout posture

1. All artifacts are `mode: OBSERVE` / `RENDER_ONLY`. Applying manifests is a
   separate, gated operation.
2. Tier-1 signing admission requires every mandatoryGate in
   `supersonic-validator-fleet.v1.yaml` to reach a verified state; the rendered T1
   deployments stay `consensusSigning: DISABLED` regardless of replica count.
3. The 99→109 catalogue extension also satisfies `render_universal_omegafinal.py`'s
   `REQUESTED_MAINNETS=109` check, which previously could never pass.

## 9. Native chain services (2026-10-13 update)

Shared Helm chart `charts/native-chain-node` (StatefulSet + Service + optional
headless Service, ConfigMap, ServiceAccount) with 11 pinned-version overlays —
all render clean through `helm template` and parse as valid YAML:

| Overlay | Client | Notes |
|---|---|---|
| values-bsc.yaml | BSC geth fork | snap sync, 2TiB |
| values-polygon.yaml | Bor + Heimdall | sidecar consensus client |
| values-tron.yaml | java-tron | `main_net_config.conf` via ConfigMap |
| values-avalanche.yaml | avalanchego | `staking-enabled=false` |
| values-arbitrum-nitro.yaml | Nitro | L1 dependency env-wired to ethereum svc |
| values-solana.yaml | agave-validator | RPC-only, no vote/identity keys |
| values-cardano.yaml | cardano-node | relay only, no producer keys |
| values-ripple.yaml | rippled | reporting mode, no validator token |
| values-polkadot.yaml | polkadot | full node, no session keys |
| values-quorum.yaml | quorum | `ADAPTER_REQUIRED_UNVERIFIED` — declares adapter contract only |
| values-hyperledger-besu.yaml | besu | `ADAPTER_REQUIRED_UNVERIFIED` — same |

All overlays pin a named upstream release tag with `image.digest` deliberately
empty — digest binding happens under Gate 2's procedure; fabricating digests
would invalidate evidence.

Also completed this pass:

- **ethereum**: `ethereum-node` chart runs real Geth 1.17.7 (digest-pinned);
  the prior "facade stub" blocker is stale. Live `ethereum-core` OOM at 6 Gi
  remains an operational rollout item (chart limits 12 Gi).
- **korechain**: live genesis evidence collected
  (`korechain-genesis/bootstrap-evidence.yaml`); chart values + genesis template
  converged to the live Clique genesis (3 authorities, 5 alloc accounts,
  chainId 7777, timestamp `0x6ab6fc85`). `helm template` output verified
  identical to the live `korechain-genesis` ConfigMap.
- **bitcoin**: usermod/CrashLoop blocker resolved — live `bitcoin-supersonic-0`
  runs the fixed `korebtc-node:77.7.7` image whose imageID matches the
  chart-pinned digest (`rollout-evidence.yaml`). `bitcoin-core-0` upstream
  `bitcoin/bitcoin:27.0` digest recorded for future pinning.
- **service registry**: `config/fleet/universal-chain-services.omegafinal.yaml`
  rewritten — statuses honest per artifact
  (`ROLLED_OUT/IMPLEMENTED_AWAITING_VERIFICATION`, `ADAPTER_REQUIRED_UNVERIFIED`),
  14 chains total.

## 10. Tier-1 mandatory gates — evidence pack (2026-10-13)

Nine gate documents under `Infrastructure/blockchain/tier1-gates/`, indexed by
`README.md`. Gate statuses in `supersonic-validator-fleet.v1.yaml` updated from
`MISSING` to evidence-accurate values; **`activation: BLOCKED` unchanged** —
drafted evidence is not attestation and no artifact self-certifies.

| Gate | Status | Headline |
|---|---|---|
| capacity | NOT_SATISFIED | ~400 vCPU/region required vs 8.6–41.5 observed; australiaeast negative |
| immutableImage | PARTIAL | 5 digests bound; 11 overlays unbound; no SBOM/provenance |
| hsmNonExportableKey | PARTIAL | korechain AKV binding verified; no other T1 key designs |
| antiEquivocation | EVIDENCE_DRAFTED | spec only; signing surface disabled so no live risk |
| chainAdmission | PARTIAL | korechain evidence only; other chains zero admission |
| pdbAndSpread | PARTIAL | 327 PDBs + soft zone spread rendered; not applied |
| backupRestore | EVIDENCE_DRAFTED | runbook + schema only; zero drills |
| slashingDatabase | EVIDENCE_DRAFTED | HA design only |
| observability | PARTIAL | metrics ports exist; no ServiceMonitor/alerts for T1 |

Gate dependency order for remaining work: capacity → immutableImage →
hsmNonExportableKey → slashingDatabase → antiEquivocation → chainAdmission;
pdbAndSpread upgrade to hard spread after capacity; observability parallel.

## 11. Gate remediation pass (2026-10-13, second pass)

Remediation work executed per gate — artifacts real where buildable, proposals
where owner decisions are required:

- **immutableImage**: all 12 native client images digest-bound via
  `imagetools` index digests. Corrected references discovered during
  resolution: `solanalabs/solana` -> `anzaxyz/agave:v2.3.13`,
  `trondocker/java-tron` -> `tronprotocol/java-tron:GreatVoyage-v4.8.2.2`,
  `xrpllabsofficial/rippled` -> `xrplf/xrpld:3.4.1` (renamed official image),
  nitro `v3.6.5-a787eed` -> `v3.11.5-7d41882` (the former tag never existed).
  Still missing: SBOM, provenance, cosign signing policy.
- **pdbAndSpread**: T1 validator Deployments now render `DoNotSchedule` zone
  spread + required hostname podAntiAffinity; T2/T3 keep soft spread.
- **observability**: renderer emits per-chain PodMonitors (validators),
  ServiceMonitors (cores), and a `tier1-chain-alerts` PrometheusRule per
  region (6 rules incl. self-observing `ChainMetricsAbsent`); chart gained a
  `serviceMonitor` template enabled in 7 overlays.
- **antiEquivocation + slashingDatabase**:
  `Infrastructure/blockchain/slashing-protection/slashing-db.yaml` —
  HA Postgres StatefulSet (3 replicas, sync-replication notes, zone/hard
  anti-affinity, AKV-CSI secret mount), fencing advisory-lock schema,
  web3signer remote-signer Deployment (Recreate strategy, `SIGNING_ENABLED=false`),
  plus `fencing-drill.sh` evidence script. Not deployed, not drilled.
- **backupRestore**: `backup-restore/backup-artifacts.yaml` —
  `VolumeSnapshotClass` (driver corrected to `file.csi.azure.com` to match the
  PVC provisioner), VolumeSnapshot + restore-PVC templates. No drills run.
- **hsmNonExportableKey**: `tier1-gates/03-key-designs.md` — per-chain custody
  designs for all 10 T1 chains; honestly flags the AKV Managed HSM ed25519 gap
  (solana/cardano/ripple/polkadot/polygon-heimdall) and nonstandard-admission
  chains (bitcoin/polkadot) as owner decisions.
- **capacity**: `capacity/remediation-proposal.yaml` — dedicated `uvcore`
  (55×D32s_v5) + `uvval` (24×D8s_v5) pools per region, 3-zone, tainted, with
  quota asks and gated apply sequence. Awaiting owner approval; the gate stays
  **NOT_SATISFIED** by measurement.
- **quorum/besu**: fail-closed BOOTSTRAP_REQUIRED configFiles added to both
  overlays + `adapters/permissioned-membership-spec.yaml` defining the
  operator-supplied membership evidence contract.

Post-pass gate states: capacity NOT_SATISFIED; all others PARTIAL.
`activation: BLOCKED` unchanged — no gate self-certifies.

## 12. Pool targeting wired (2026-10-14)

Render outputs now match `capacity/remediation-proposal.yaml` pool topology:

- All 109 validator Deployments render `nodeSelector`/`toleration` for the
  tainted `uvval` (`korenet.cloud/workload=universal-validator`) pool
- All 3 core regions flipped to `requiresDedicatedPool: true` — every core
  StatefulSet now targets `uvcore` (`universal-core`), not just australiaeast
- Fail-closed consequence: until those pools exist, rendered pods stay
  `Pending` — correct Gate-1 behaviour (no silent spill onto shared capacity)

Re-verified: renderer `READY_FOR_GOVERNED_ROLLOUT`, 427/477/109, all manifests
dry-run clean.
