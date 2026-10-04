# Regulatory Request Playbook

## Responding to Regulatory / Lawful-Authority Requests

### Overview

Handling of requests for information, records, or action from regulators and lawful
authorities. Accuracy beats speed; every disclosure is logged and scoped.

### Activation Criteria

- Written regulatory or lawful-authority request received
- Compliance flags a reportable event under applicable rules

### Procedure

1. Record the request: authority, reference, scope, deadline — `audit-write`
2. Route to Legal/Compliance for scope assessment and authority verification
3. Assemble responsive material: ledger records, audit trail, evidence packs
4. Legal review of response before transmission — no direct technical answers to authorities
5. Transmit via the required channel; record transmission evidence
6. File the complete interaction (request + response + authority verification) in evidence store

### Hard Rules

- Never disclose beyond the scope of the verified request
- Never fabricate, summarize-away, or clean-up records for a regulator — raw evidence or nothing
- Verbal requests get no data; everything in writing
- Reportable events have statutory deadlines — clock starts at detection, not assessment
