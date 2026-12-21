---
name: pr-governance
description: KoreNet pull-request governance checklist and reviewer focus. Use when opening or reviewing a KoreNet PR to verify no financial-execution logic, complete event emission, EventBus + Teams error routing, correlationId enforcement, idempotency, and fail-closed paths.
---

# KoreNet PR Governance

## ✅ Checklist

- [ ] No financial execution logic introduced
- [ ] All components emit events
- [ ] Errors routed to EventBus
- [ ] Teams alerting implemented
- [ ] No secrets exposed
- [ ] CorrelationId enforced everywhere
- [ ] Idempotency handled
- [ ] Fail-closed paths implemented

---

## 🔍 Review Focus

Reviewers must verify:

- no silent failures
- no hidden execution paths
- all decisions logged
- event emission is complete

---

## 🚨 PROHIBITED

Reject PR if it includes:

- payment execution logic
- fund movement logic
- blockchain transfer signing
- bypass of event system
