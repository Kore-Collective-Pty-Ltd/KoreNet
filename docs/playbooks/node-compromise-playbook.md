# Node Compromise Playbook

## KoreNet Blockchain/Cluster Node Compromise Response

### Overview

Response when a KoreChain validator node or an AKS cluster node is suspected compromised.
Applies to consensus-critical and workload nodes alike.

### Activation Criteria

- `node-health` critical signal failures with anomalous indicators
- Unexpected processes, egress, or key material use detected
- Fleet attestation drift reported by Sentinel

### Procedure

1. Record evidence before touching the node (process list, network state, logs)
2. Isolate: cordon/drain (AKS) or remove from validator set (KoreChain) — gated action
3. Assess key exposure: node keys, LICK signing material, workload identity credentials
4. Rotate any exposed credentials via Key Vault; never reuse rotated-forward material
5. Rebuild node from known-good image; verify `node-health` all signals before rejoin
6. Assess chain state for forged/orphaned contributions during compromise window
7. Post-incident review + `audit-write` entry

### Hard Rules

- A compromised validator is never returned to consensus without rebuild + attestation
- Do not sign with possibly-exposed key material "to check it works"
- Node compromise touching financial flows: also open `fraud-investigation` assessment
