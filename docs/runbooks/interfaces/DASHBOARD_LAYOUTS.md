# Dashboard Layouts — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Teams + Web dashboards. `correlationId` visible everywhere; real-time via SignalR `/chatHub`. Shadow banner persistent.

## Web — Master Control Plane Dashboard
```
+--------------------------------------------------------------+
|  SHADOW MODE · ARMED=false        correlationId: {id}        |
+--------------------------------------------------------------+
|  Posture: HEALTHY        Planes healthy: {n}/27              |
+----------------------------+---------------------------------+
|  Control-plane health grid |  Recent EventBus (decision log) |
|  (27 cells, colour-coded)  |  correlationId · subject · ts   |
+----------------------------+---------------------------------+
|  Settlement totals  |  Mesh posture  |  Compliance feed      |
+--------------------------------------------------------------+
```

## Web — Settlement Dashboard
- Top: pending / settled-today / exceptions (live).
- Middle: aging buckets bar chart.
- Bottom: UETR search + correlated rail messages.

## Web — Card Management Portal (shadow)
- Card list (masked PAN), auth simulator (no live approvals), fraud score column.

## Web — Compliance Console
- Sanctions hits, anomaly feed, SAR narrative drafts.

## Web — Mesh Status Panel
- Peer graph, liveness matrix, MTLS attestation.

## Teams
- Channel tab mirrors the Web Master Control dashboard.
- Adaptive cards (see `TEAMS_CARDS_SPEC.json`) posted for status/error/incident; each shows `correlationId`.

## Invariants
- `correlationId` on every panel and card.
- Persistent `shadowMode / armed=false` banner.
- No control that enables a live-fire toggle is rendered in shadow mode.
