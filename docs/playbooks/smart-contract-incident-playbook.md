# Smart Contract Incident Playbook

## Contract Vulnerability / Anomaly Response

### Overview

Response to a discovered vulnerability, exploit attempt, or anomalous behavior in a deployed
KoreChain smart contract. Contracts are immutable — response is about containment, not patching.

### Activation Criteria

- Exploit or vulnerability reported/disclosed affecting a deployed contract
- Anomalous contract behavior: unexpected balances, events, or admin ops
- Audit finding rated exploitable in production

### Procedure

1. Confirm the finding on-chain: reproduce the condition read-only before declaring
2. Assess the admin surface: pause/freeze functions, role revocation, upgrade paths
3. Contain with the contract's own controls (pause/freeze) — gated; only if designed-in
4. Quantify: funds at risk, affected parties, exploit window
5. Decide: mitigation deployment (new contract version + migration) vs compensating controls
6. If funds move is required for rescue: highest-tier gate, never under incident pressure
7. `evidence-seal` all on-chain evidence; `audit-write` the full response record

### Hard Rules

- No emergency code deploys to "fix" a live contract — remediation is a new deployment,
  not a patch
- Rescue operations that move user/counterparty funds require explicit owner authorization
- An unaudited replacement contract is not a fix; it's a second incident
