# DASHBOARD LAYOUTS

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

Mode: SHADOW_ONLY

## Layout A - Executive

- Header: runbook state, correlationId, timestamp
- Row 1: control plane health cards
- Row 2: mesh topology + liveness
- Row 3: crypto/token reconciliation + settlement evidence
- Footer: SOURCE_GAP tracker

## Layout B - Operator

- Left panel: toggles and policy state
- Main panel: adapter status, KCM1 stack status
- Secondary panel: trading pipeline simulation status
- Bottom panel: EventBus message journal

## Layout C - Compliance

- Quorum authority summary
- enforcement plane health
- KoreChain decision envelope viewer
- immutable evidence links
