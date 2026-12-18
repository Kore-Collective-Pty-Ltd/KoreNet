# Customer Escalation Playbook

## Escalated Customer Issue Response

### Overview

Handling of customer issues escalated past frontline support: settlement disputes,
missing payments, visibility gaps, and SLA breaches.

### Activation Criteria

- Frontline escalation tag, or repeated contact on the same issue
- Any complaint asserting money moved but not visible/settled
- SLA breach imminent or occurred

### Procedure

1. Create the escalation record with full context chain — never restart a customer's history
2. Gather evidence read-only: `payment-status`, `settlement-status`, `transaction-trace`,
   `reconciliation-*` — the customer's claim is verified against records, not taken as fact
3. Classify: operational failure vs misunderstanding vs upstream (counterparty) issue
4. Resolve or route:
   - Operational: fix within the team, verify, then communicate
   - Upstream: counterparty contact through bank-rail playbooks
   - Disputed: formal dispute path via exceptions, not ad-hoc adjustments
5. Communicate outcome with evidence references — no vague reassurances
6. `audit-write` the resolution; feed systemic findings back to engineering

### Hard Rules

- Never manually adjust a balance to make a complaint go away
- Never confirm a settlement to a customer that the records don't show
- Repeated escalations on one theme get a systemic-issue flag, not another ticket
