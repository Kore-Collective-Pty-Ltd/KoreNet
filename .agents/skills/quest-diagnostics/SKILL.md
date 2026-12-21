---
name: quest-diagnostics
description: Builds and validates real-time Q.U.E.S.T. diagnostics for KoreNet event-driven systems. Use when implementing or verifying EventBus silence detection, missing/stale event checks, liquidity/chain staleness, reconciliation mismatch detection, and audit-completeness validation with PASS/FAIL emissions.
---

# Q.U.E.S.T Diagnostics Skill

## 🎯 OBJECTIVE

Continuously validate system integrity across:

- EventBus
- Agents
- Liquidity
- Banking visibility
- Chain indexing
- Reconciliation
- Audit completeness

---

## ✅ REQUIRED CHECKS

You MUST implement diagnostics for:

- EventBus silence detection
- missing events
- stale liquidity snapshots
- stale chain indexing
- missing bank visibility
- reconciliation mismatches
- audit gaps

---

## 📡 OUTPUT FORMAT

All diagnostic results MUST emit:

- PASS or FAIL
- correlationId
- failure details
- recommended actions

---

## 🚨 FAILURE HANDLING

On failure:

1. Emit diagnostic.failure event
2. Route to EventBus
3. Send Teams alert
4. Block downstream assumptions (fail closed)

---

## 🔁 CONTINUOUS VALIDATION

Diagnostics MUST:

- run on schedule
- run on trigger events
- validate every critical path
