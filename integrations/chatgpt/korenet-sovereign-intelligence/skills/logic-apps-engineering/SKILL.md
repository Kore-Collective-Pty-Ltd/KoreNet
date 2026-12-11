---
name: logic-apps-engineering
description: Design and validate Azure Logic Apps workflows for governed KoreNet events, approvals, resilient integrations and incident response.
---

# Logic Apps engineering
Identify Consumption versus Standard, existing workflow definitions, trigger type and connection identities. Produce a version-controlled workflow change or design; do not invent connectors, resource IDs or runtime receipts.

For an inbound event design: authenticated trigger -> schema validation -> durable inbox and idempotency check -> governed routing -> explicit handling of success, failure and timeout -> durable evidence -> acknowledgement after commit. Use managed identity and Key Vault references, secure inputs/outputs for sensitive actions, explicit runAfter conditions, bounded concurrency and dead-letter routing. Use retries only for demonstrably idempotent operations. Unknown financial execution outcomes require reconciliation, not resubmission.

Provide a test matrix covering invalid signature, wrong tenant, duplicate event, transient failure, permanent failure, delayed acknowledgement and recovery. Validate definition and connection references in CI, deploy to non-production via approved pipeline, require approval and rollback plan for production. Do not deploy, enable triggers or send financial instructions merely from this skill.
