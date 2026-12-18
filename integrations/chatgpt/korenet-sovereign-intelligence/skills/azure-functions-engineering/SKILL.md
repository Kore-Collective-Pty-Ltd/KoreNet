---
name: azure-functions-engineering
description: Design Azure Functions handlers, event consumers and tests with managed identity and durable Azure SQL/Fabric evidence.
---

# Azure Functions engineering
Confirm actual runtime language, hosting plan, trigger/binding extension version and existing repository conventions. Prefer small handlers with dependency-injected business services. Keep secrets out of source and configuration examples.

Handler pattern: authenticate source -> validate schema and correlation -> atomically claim immutable event ID in approved durable store -> process authorized operation -> commit state and outbox -> acknowledge. For duplicate deliveries return the existing outcome without repeating side effects; for unknown external outcomes quarantine and reconcile. Use cancellation/timeouts, bounded concurrency, structured redacted logs, managed identity, dead-letter/poison-message handling and explicit failure status. No in-memory ledger fallback.

Provide unit, integration, concurrent duplicate, restart, replay and failure-injection tests. Validate package, dependencies, configuration and identity before deployment; use approved slots/canary where supported and a rollback plan. A health check is not a posting receipt. No runtime invocation or deployment is implied by generated code.
