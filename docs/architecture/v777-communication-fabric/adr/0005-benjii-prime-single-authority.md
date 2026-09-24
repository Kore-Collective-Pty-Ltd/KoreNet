# ADR 0005 — Benjii Prime is the single master authority

**Status:** Accepted · 2026-07-21

## Context

Six control planes (master, fleet, security, data, agent, communication) need a single
point of orchestration and visibility to prevent conflicting autonomous decisions and
memory drift across agents.

## Decision

All six control planes **report to Benjii Prime** as the master orchestration and
visibility layer, consistent with the mesh `orchestrators.benjii-prime` authority and the
architecture doctrine (`ONE_ORCHESTRATOR`). Benjii Prime is fully autonomous in *planning
and multi-agent orchestration* but never autonomous in the irreversible commit or the
arming trigger (non-removable caps). Subordinate orchestrators (KoreOrchestrator, the
python orchestration-service, runbook-executor) route through an authority, never
standalone.

## Consequences

- Single coherent decision authority; no split-brain orchestration.
- Benjii Prime's operational gate (persistence + authority KoreID + orchestration
  interface) must hold, or it fails closed (HTTP 503 + `benjii.blocked`).
- The communication control plane surfaces the channel↔topic map + QoS up to Prime.
