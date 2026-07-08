# UX Screen Spec — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> All screens show `correlationId` and real-time state. Shadow mode: toggles are display/read-only; no live-fire enablement.

## Screens
| Screen | Purpose | Key widgets | Data source |
|---|---|---|---|
| Master Control Plane Dashboard | overall posture of 27 planes | health grid, posture badge, armed=false banner | control-plane health probe |
| Settlement Dashboard | pending/settled/exceptions | totals, aging buckets, UETR search | settlement MCP |
| Trading Dashboard | order/liquidity/execution (forward design) | order book, routing, fills | trading services (SOURCE_GAP) |
| Card Management Portal | issuing + auth (shadow) | card list, auth simulator, fraud score | cardportal |
| Compliance Console | screening + anomalies | sanctions hits, anomaly feed, SAR drafts | compliance |
| Mesh Status Panel | topology + liveness + MTLS | peer graph, liveness matrix, MTLS attest | mesh telemetry |

## Cross-cutting requirements
- `correlationId` visible on every screen and every card.
- `armed=false` / `shadowMode` banner persistent.
- Real-time via SignalR `/chatHub`.
- Toggles render current state but are **locked** in shadow mode (see `SYSTEM_TOGGLES_MATRIX.md`).
