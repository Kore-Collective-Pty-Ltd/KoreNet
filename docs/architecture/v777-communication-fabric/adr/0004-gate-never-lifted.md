# ADR 0004 — V777 never lifts the state-change gate

**Status:** Accepted · 2026-07-21

## Context

V777 introduces broad connectivity and autonomy (auto-heal, auto-redeploy, auto-scale).
There is a temptation to let a "smart fabric" also action money-movement or arming
decisions. This is forbidden by MACHINE LAW.

## Decision

V777 **never** lifts the state-change gate. Every money-movement-adjacent, arming, or
credential-provisioning action requires `CONFIRM RUNBOOK EXECUTION: <runbookId>` **plus**
a passing PNR preflight (state Armed, kill-switch off), fail-closed. Autonomy is bounded
to Tier-0 (read/observe) and Tier-1 (self-heal stateless comms). Tier-2 is never
agent-liftable.

## Consequences

- The fabric can self-heal connectivity but can never move money or arm go-live on its own.
- `deploy-fabric.ps1` is fail-closed and refuses cluster mutation without the phrase.
- Any attempt to bypass routes an audit event; no silent execution is possible.
