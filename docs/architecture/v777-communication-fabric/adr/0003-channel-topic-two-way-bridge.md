# ADR 0003 — Two-way Teams channel ↔ Service Bus topic bridge

**Status:** Accepted · 2026-07-21

## Context

Teams is the primary human hub; Service Bus is the primary async backbone. Humans and
services must see the same events without a silo. We need a defined mapping and a
component that keeps both legs in sync.

## Decision

A declared `channelTopicMapping` in the spec (direction `two-way`) is synchronised by the
existing bridge `k8s/teams-integration-bridge.yaml`. Inbound Teams posts arrive via the
`korenet-graph-events` subscription and are republished to the mapped topic; outbound
topic events post to the channel via `msgraph_postTeamsMessage`. Every mapping is
auditable (both legs written).

## Consequences

- Humans and machine consumers never diverge; no communication silo between them.
- The bridge is a discrete deployment (not in the ArgoCD umbrella — see ADR 0006) so
  mapping changes do not require advancing the pinned umbrella revision.
- Mapping changes touching payment/settlement channels are Tier-2 (gated).
