# Rank 34 · #6 — Runtime Policy Injection

**TITLE:** Runtime Policy Injection
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.85

## A. Business Value
Push policy changes to running services within minutes — no redeploy — so emerging risks
(new sanction, incident lockdown) are enforced immediately across the fleet. Balances agility
with the safety of signed, versioned bundles.

## B. Technical Purpose
Hot-reload signed policy bundles into live OPA PDPs (#21) with atomic activation, version
pinning, and instant rollback — without restarting workloads.

## C. Architecture Design
- **Control plane:** bundle push + activation controller.
- **Data plane:** PDPs swap bundle atomically.
- **Governance:** injected policy still went through gated promotion (#22).
- **Observability:** propagation lag + active-version map.

```mermaid
sequenceDiagram
  participant PAP as Policy Admin (#1)
  participant Dist as Distribution
  participant PDP as OPA PDPs
  PAP->>Dist: publish signed bundle vN
  PDP->>Dist: pull (poll/notify)
  PDP-->>PDP: verify sig -> atomic activate vN
  Note over PDP: rollback to vN-1 on health fail
```

## D. Components
Bundle push controller, PDP poll/notify channel, atomic activation, version pin/rollback,
propagation monitor.

## E. APIs
```
POST /api/v1/policy/inject/{bundleDigest}   # gated activate
POST /api/v1/policy/rollback                 # to previous known-good
GET  /api/v1/policy/active                    # per-PDP active version
```

## F. Event Contracts
`korenet.policy.injected.v1`, `korenet.policy.rollback.v1`,
`korenet.policy.propagation.lag.v1`.

## G. Data Models
Reuses `governance.policy_bundle` (#21) + active-version tracking per PDP.

## H. Security Controls
Only signed bundles activate; injection is gated; unsigned/failed-verify bundle ignored.

## I. Governance Controls
Injected content must have passed Governance-as-Code promotion (#22); emergency-inject still
requires PAA (#63) + post-hoc review.

## J. Audit Controls
Every injection + rollback anchored; propagation lag tracked (breach → alert).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** poll-based hot reload of signed bundles (already in #21).
**Phase 2 — Production:** push/notify for fast propagation; atomic activation; rollback.
**Phase 3 — Scale:** propagation monitor; emergency-inject path (gated).
**Phase 4 — Enterprise:** region-aware staged injection; canary bundle before fleet activate.

## L. Test Strategy
Bad bundle → not activated (verify fails); rollback restores previous; propagation within SLA;
no request dropped during swap.

## M. Rollout Strategy
Poll reload → push notify → emergency path.

## N. Risk Analysis
Fast-propagated bad policy denies fleet-wide instantly — **HIGH**.

## O. Safer Alternative
Canary activation (subset of PDPs) with health gate before fleet-wide; automatic rollback on
deny-rate spike; emergency inject narrowly scoped + auto-expiring.
