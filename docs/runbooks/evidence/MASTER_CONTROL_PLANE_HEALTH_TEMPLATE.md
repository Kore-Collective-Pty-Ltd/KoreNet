# Master Control Plane Health — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Template. Read-only health/liveness snapshot of all 27 control planes. correlationId on every row.

| correlationId | `RB-MSF-V1-{uuid}` |
|---|---|
| mode | `shadowMode` |
| capturedAt | `{ISO8601 UTC}` |

| Plane | ID | URL | Status | Latency ms | Notes |
|---|---|---|---|---|---|
| gbcc | gbcc-authority | api.korenet.cloud/api/gbcc/authority/status | | | |
| gbcc | gbcc-ops | gbcc.korenet.cloud/health | | | |
| sentinel | sentinel-core | sentinel.korenet.cloud/health | | | |
| sentinel | sentinel-api | sentinel-api.korenet.cloud/health | | | |
| sentinel | sentinel-enforce | sentinel-enforce.korenet.cloud/health | | | |
| sentinel | sentinel-omniview | sentinel-omniview.korenet.cloud/health/live | | | |
| sentinel | sentinel-live-monitor | sentinel-live-monitor.korenet.cloud/health/live | | | |
| kors | kors-pnr | pnr.korenet.cloud/health | | | |
| fleet | korenet-api-fleet | api.korenet.cloud/api/v1/fleet/governance/agents | | | |
| eventbus | service-bus | mcp-eventbus.korenet.cloud/health | | | |
| eventhub | event-hub | mcp-eventbus.korenet.cloud/health | | | |
| graph | microsoft-graph | mcp-graph.korenet.cloud/health | | | |
| teams | teams-integration | teams-bot.korenet.cloud/health | | | |
| teams | msteams-gateway | msteams.korenet.cloud/health | | | |
| mcp | mcp-korenet | mcp-korenet.korenet.cloud/health | | | |
| mcp | mcp-control-plane | mcp-control-plane.korenet.cloud/health | | | |
| fabric | mcp-fabric | mcp-fabric-proxy.korenet.cloud/health | | | |
| mcp | mcp-settlement | mcp-settlement.korenet.cloud/health | | | |
| mcp | mcp-payments | mcp-payments.korenet.cloud/health | | | |
| mcp | mcp-runbook | mcp-runbook-executor.korenet.cloud/health | | | |
| copilot | copilot-agents | api.korenet.cloud/api/v1/fleet/health | | | |
| cards | cardportal | cardportal.korenet.cloud/health | | | NEW |
| crypto | blockchain-orchestration | cryptohost.korenet.cloud/health | | | NEW |
| crypto | bitcoin-service | bitcoin-service.korenet.cloud/health | | | NEW |
| governance | governance-engine | api.korenet.cloud/api/v1/governance/health | | | NEW |
| crm | crm-portal | crm.korenet.cloud/health | | | NEW |
| ncd | ncd-portal | ncd-portal.korenet.cloud/health | | | NEW |

**Overall posture:** `{HEALTHY | DEGRADED | FAIL-CLOSED}`
