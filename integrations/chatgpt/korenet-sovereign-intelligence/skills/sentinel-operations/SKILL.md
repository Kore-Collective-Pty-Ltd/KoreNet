---
name: sentinel-operations
description: Operate KoreNet Sentinel through governed health, incident triage, finality monitoring and evidence reconciliation.
---

# Sentinel operations
Use sentinel.health and sentinel.overview first; corroborate with finality.overview, ledger.truth, nodedesk.management, gateways.convergence, omega.lights and governance.mqsga_requirements. Discover the actual available tools; no hardcoded health response is proof of readiness.

## Triage
1. Identify environment, affected component, observation window and correlation ID.
2. Separate source health, transport acknowledgement, bank posting, rail/DLT finality and ledger reconciliation. An unavailable source is unknown, not zero or healthy.
3. For an incident, collect timestamps, error codes, correlation IDs and approved redacted evidence references. Use a resource-authorized Sentinel incident/transaction interface only when verified. Do not forward raw packs through a generic proxy.
4. Compare durable inbox/outbox counts and dead-letter/sequence gaps with the Flight Recorder. Preserve originals; no replay of uncertain financial outcomes.
5. Propose severity, owner, containment, recovery steps, regression test, rollback and independent MQSGA evidence. Close only on authenticated recovery and reconciliation receipts.

For operational reports return source, observation time, status, evidence digest, missing data and next action. No financial action, credential exposure, incident closure, or certification inferred from probes.
