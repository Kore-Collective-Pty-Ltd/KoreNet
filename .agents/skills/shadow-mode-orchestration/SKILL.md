---
name: shadow-mode-orchestration
description: Builds and maintains KoreNet's safe, read-only, event-driven financial observability and diagnostics layer. Use when working on Azure Functions orchestration, Service Bus event flows, liquidity visibility, corridor scoring, blockchain indexing, read-only bank visibility, or settlement reconciliation.
---

# KoreNet Shadow-Mode Skill

## 🎯 PURPOSE

Use this skill when working on:

- Azure Functions orchestration
- Event-driven systems (Service Bus)
- Liquidity visibility
- Corridor scoring
- Blockchain indexing
- Bank visibility integration (read-only)
- Settlement reconciliation
- Diagnostics and audit systems

---

## 🧠 REQUIRED OPERATING MODEL

You MUST ALWAYS:

1. Operate in SHADOW MODE ONLY
2. Use event-driven architecture
3. Emit events for ALL actions
4. Fail closed on ambiguity
5. Route ALL errors to:
   - EventBus
   - Teams

---

## 🔁 STANDARD EXECUTION FLOW

1. Plan architecture changes
2. Identify required files
3. Implement complete files only
4. Apply changes atomically
5. Validate build/tests
6. Fix errors before proceeding

---

## 📡 REQUIRED EVENTBUS DISCIPLINE

All components MUST:

- publish events (never silent)
- include correlationId and causationId
- support retry semantics
- support dead-lettering
- use deterministic message IDs

---

## 🔐 SAFETY ENFORCEMENT

YOU MUST NEVER implement:

- payment execution
- settlement execution
- banking instructions
- blockchain value transfer signing
- mint/burn/bridge execution

---

## ✅ SAFE ALTERNATIVES

Instead implement:

- validation logic
- simulation logic
- reconciliation logic
- anomaly detection
- audit evidence capture
- alerting via Teams
- policy violation events

---

## 🧩 REQUIRED COMPONENTS

When building solutions, prefer:

- Azure Functions (isolated)
- Azure Service Bus topics/subscriptions
- Cosmos DB for state + audit
- HTTP clients (read-only integrations)
- Teams Workflows webhook for alerts

---

## 🧪 DIAGNOSTICS EXPECTATION

All systems MUST support:

- health checks
- state verification
- event flow validation
- audit completeness checks
- real-time diagnostics

---

## 🛑 FAIL-CLOSED CONDITIONS

Immediately block operation if:

- configuration missing
- dependency unavailable
- invalid state detected
- ambiguity detected
- policy violation detected

---

## 🚨 ERROR ROUTING LAW

ALL errors MUST:

1. Emit EventBus event
2. Include full correlation metadata
3. Be categorised (payment, settlement, infra, compliance)
4. Be sent to Teams

---

## ✅ SUCCESS CRITERIA

A task is complete ONLY when:

- no stubs remain
- no TODOs remain
- system builds successfully
- errors are correctly routed
- diagnostics are in place
- outputs are fully traceable
