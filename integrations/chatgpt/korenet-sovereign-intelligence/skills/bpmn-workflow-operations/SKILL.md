---
name: bpmn-workflow-operations
description: "Use for BPMN and operating workflow: BPMN, Inbox, Approvals, Signing, Envelopes, Quorum, Outbox, Workflow Designer, Training, Monitoring; discover real tools, coordinate scoped management and track evidence."
---

# BPMN and workflow operations

Cover Inbox, Approvals, Signing, Envelopes, Quorum, Outbox, Workflow Designer, Training, Monitoring and Reporting, plus linked Vault Management, Account Management, Nostro/Vostro, Hydration and Pipelines. Repository workflow/approval/envelope references establish source families, not BPMN engine or connector availability.

Resolve process definition/version, workflow instance, tenant, initiating principal, business key and current task. Inspect durable inbox/outbox, correlation/causation, retries, leases, dead letters and event delivery. Keep created, dispatched, delivered, acknowledged and executed distinct. Use schema-aware input/output mappings and idempotent transitions.

For approval/signing bind immutable digest, signer identity, scope, expiry, quorum/role rules and evidence. Distinguish owner decision, independent assessment, signature integrity and executor authorisation. Verify envelopes and signer receipts; text/checkmarks or a hash alone are not signatures. Invalidate/review approvals when the payload changes according to the actual backend contract.

For Workflow Designer changes render/diff and validate the real process schema, simulate in an isolated environment and retain version/rollback. Do not claim a BPMN definition is deployed or running without engine acknowledgement and instance evidence. Training is reviewed content/evaluation, not an automatic model update.

Suggested request: Trace this workflow from Inbox through quorum/signing to Outbox and show the exact blocked transition.

Read ../ecosystem-control-centre/references/operation-contract.md before actions. Preserve current connection and execution controls.
