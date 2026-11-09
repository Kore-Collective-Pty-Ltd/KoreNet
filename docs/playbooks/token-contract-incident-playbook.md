# Token Contract Incident Playbook

## Token-Specific Contract Incident Response

### Overview

Response specific to token contracts (supply anomalies, mint/burn issues, holder impact,
bridge misalignment). Extends `smart-contract-incident-playbook.md` with token-specific concerns.

### Activation Criteria

- Supply integrity anomaly: unexpected mint, supply drift vs backing/reserves
- Bridge incident affecting a wrapped token's collateral claim
- Holder-facing defect: transfer restrictions, allowlist failures

### Procedure

1. Verify on-chain state: supply, reserves, event history — `chain-index` evidence
2. Classify: accounting anomaly vs actual unauthorized mint vs display-layer issue
3. If unauthorized mint confirmed: freeze/pause if designed-in, quantify dilution
4. Holder impact assessment: who holds affected supply, blast radius across venues
5. Reserve/backing verification for asset-backed tokens: do reserves still match supply
6. Remediation path per `smart-contract-incident-playbook.md`; token-specific steps added
7. Public communication via comms lead if holder-facing — accuracy is everything

### Hard Rules

- Never "burn to rebalance" without a verified supply ledger and owner authorization
- Wrapped-token incidents are simultaneously bridge/custody incidents — check both sides
- Display-layer anomalies never trigger token-level containment — verify on-chain first
