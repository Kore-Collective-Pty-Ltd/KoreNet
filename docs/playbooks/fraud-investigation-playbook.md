# Fraud Investigation Playbook

## Suspected Internal or External Fraud Response

### Overview

Structured response to suspected fraud: preserved evidence first, containment second,
investigation third. Accusations are never logged as findings — only evidence.

### Activation Criteria

- Anomaly indicators: impossible settlements, phantom UETRs, ledger/recon breaks with
  fraud patterns
- Internal report or whistleblower channel
- `payment-exception` / `settlement-exception` with unauthorized-transaction indicators

### Procedure

1. Open a restricted-access investigation record; limit visibility to the investigation team
2. Preserve everything before probing: logs, ledger snapshots, access records, evidence seal
3. Contain without tipping off where applicable: quiet monitoring vs visible block is a
   case-by-case decision recorded with rationale
4. Reconstruct the flow end-to-end: initiator → approvals → execution → confirmation
5. Quantify exposure: amounts at risk, counterparty reach, time window
6. Disposition: false positive / confirmed internal / confirmed external — each has
   different escalation (HR/Legal/authorities)

### Hard Rules

- Evidence sealing happens before interviews or confrontations
- No suspect has access to the investigation record — enforced by access controls
- Financial blocking actions are gated; the investigation itself never moves money
- If fraud touched settlement: parallel `settlement-outage` assessment of integrity
