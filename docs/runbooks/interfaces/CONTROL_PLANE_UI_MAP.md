# CONTROL PLANE UI MAP

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

| Control Plane | UI Surface | Primary Widgets |
|---|---|---|
| Master Control Plane | Master Dashboard | state ribbon, readiness map |
| Governance Control Plane | Compliance Dashboard | quorum panel, authority log |
| Enforcement Control Plane | Security Dashboard | Sentinel/GBCC/KORS posture |
| Runtime Control Plane | Operator Dashboard | stage timeline, idempotency ledger |
| EventBus Control Plane | Operator Dashboard | publication stream, topic health |
| Communications Control Plane | Teams + Dashboard | card feed, notification state |
| Fleet/Agents Control Plane | Fleet Console | agent map, heartbeat strip |
| Mesh Transport Control Plane | Mesh Console | topology graph, MTLS status |
| UX/Cards Control Plane | UX Console | card catalogue, responsive profile |
| Crypto/Settlement Control Plane | Treasury Console | token lifecycle, reconciliation matrix |

## UI Rules

- Every widget must display correlationId context.
- Any mutation-capable widget must be disabled in this runbook.
- Phase 23 controls must not be rendered.
