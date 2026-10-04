# Sanctions Event Playbook

## Sanctions Designation / Screening Hit Response

### Overview

Response to new sanctions designations or screening hits against counterparties, corridors,
or instruments. Sanctions compliance is non-negotiable and overrides business continuity.

### Activation Criteria

- New designation affecting a KoreNet counterparty, corridor, or instrument
- Screening hit flagged by the sanctions-intelligence surface
- Regulatory instruction concerning a sanctioned party

### Procedure

1. Verify the designation against the primary source (OFAC/EU/UN/UNSC lists) — screening
   hits are leads, not facts
2. Freeze decision: legal obligation → immediate freeze of affected flows via gated path
3. Quarantine affected records; block new initiation on the sanctioned party
4. Notify counterparty-facing surfaces: routing, settlement queues, agent allowlists
5. Legal/compliance review of ongoing obligations and required disclosures
6. Report to the designating authority where required — within the statutory window
7. Update screening lists and rules; re-verify no residual exposure

### Hard Rules

- A screening hit alone does not authorize a freeze; a verified designation does
- Never "route around" a sanctions block through another corridor or intermediary
- Every freeze/block/communication is audit-written with legal basis
- Released funds after de-designation require documented legal sign-off
