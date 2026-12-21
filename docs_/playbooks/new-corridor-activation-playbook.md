# New Corridor Activation Playbook

## Activating a New Payment/Settlement Corridor

### Overview

Procedure for bringing a new payment corridor (currency pair, rail, or counterparty route)
into service. Activation is staged: shadow-mode observation before any live capability.

### Prerequisites

- Counterparty agreement + KYC/KYB complete
- Sanctions/AML clearance for corridor + counterparty
- Rail connectivity verified (`bank-health` green on both ends)
- Liquidity provisioning plan approved

### Procedure

1. Register the corridor: routing rules, settlement rails, nostro/vostro mapping
2. Enable in shadow mode: `payment-trace`/`settlement-trace` observe; no execution
3. Certification flows: end-to-end test transactions per rail certification requirements
4. Reconciliation verification: `reconciliation-match` must pass on certification window
5. Limited-liquidity enablement: low-value cap, alerting tuned tight
6. Staged limit increase only after clean operating window
7. Full activation with runbook registration in the executor registry

### Hard Rules

- No corridor activates without sanctions clearance — ever
- Certification transactions are real-but-capped; never simulated-as-real in records
- Corridor activation is gated; the activation approval is recorded with the corridor record
- Deactivation path is tested at activation time — a corridor with no tested off-switch
  is not activated
