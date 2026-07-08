# Control Plane UI Map — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Maps each control plane to its UI surface, card, and dashboard panel. correlationId everywhere.

| Plane | Control planes | UI screen | Card | Toggle(s) shown (read-only) |
|---|---|---|---|---|
| Master | mcp-control-plane, mcp-korenet | Master Control Plane Dashboard | Master Control Status | shadowMode, failClosed |
| Governance | governance-engine | Compliance Console | — | failClosed |
| Enforcement | sentinel-*, gbcc-*, kors-pnr | Compliance Console / Master | Incident Alert | killSwitch (locked) |
| Runtime | korenet-api-fleet, mcp-runbook | Master Control Plane Dashboard | Master Control Status | — |
| EventBus | service-bus, event-hub | Master (EventBus panel) | Error | — |
| Communications | microsoft-graph, teams-*, msteams-gateway | Teams tab | all cards | — |
| Fleet / Agents | korenet-api-fleet, copilot-agents | Master Control Plane Dashboard | — | selfHealing (locked) |
| Mesh Transport | ApiKoreMesh | Mesh Status Panel | — | meshRouting (locked) |
| UX / Cards | cardportal | Card Management Portal | Bank Routing | cardAuthorisation (locked) |
| Crypto / Settlement | blockchain-orchestration, bitcoin-service, mcp-settlement, mcp-payments | Settlement Dashboard | Settlement Status | atomicSettlement (locked), autoFailover (locked) |
| CRM | crm-portal | (CRM portal) | — | — |
| NCD | ncd-portal | (NCD portal) | — | — |
| Fabric | mcp-fabric | Master (data source badge) | — | — |
| Trading (forward) | trading services (SOURCE_GAP) | Trading Dashboard | — | tradingExecution (locked) |

> All "locked" toggles are display-only in shadow mode. Changing any requires a separate GO-LIVE quorum.
