# Certificate Failure Playbook

## TLS / mTLS / Pinning Failure Response

### Overview

Response to certificate expiry, revocation, or pin-mismatch affecting mutual-TLS surfaces
(fleet agents, bank rails, partner APIs, edge agents).

### Activation Criteria

- `bank-health` certificateValid=false or expiry inside the alert window
- mTLS handshake failures on fleet or rail channels
- Pin mismatch reported by edge/rail agents

### Procedure

1. Identify affected surface and blast radius (which services, which rails)
2. Verify cause: expiry vs revocation vs misissue — misissue = security incident path
3. Obtain replacement via Key Vault issuing CA; never inline certificates
4. Deploy with overlap where the client supports it; else plan a hard-cut window
5. Verify channel (`bank-health` / `api-health` green) before closing
6. Update rotation calendar; add early-warning alert if the failure was unnoticed expiry

### Hard Rules

- Never disable TLS verification "temporarily" — that is a governance violation, not a fix
- Pin mismatches are treated as possible MITM until proven renewal
- All renewals keep prior cert material attributable for audit
