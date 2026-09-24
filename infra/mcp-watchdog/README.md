# KoreNet MCP Watchdog

Monitors the MCP servers that run as **local processes on this host**, auto-restarts them
when they crash, and guards the governance content of `AGENTS.md` and its
`.github/agents/*.agent.md` sub-files.

**Cluster-hosted MCP servers are deliberately not listed here.** Anything served from
`https://mcp-*.korenet.cloud` runs in AKS, where Kubernetes owns its health:
liveness/readiness probes restart unhealthy containers, and `autoheal-controller`
(ns `korenet-autoheal`) performs bounded rollout restarts for `mcp-` prefixed
deployments. A local `docker restart` cannot heal a cluster-hosted service, so listing
them here only implied an ownership the watchdog never had.

## Covered Servers (local only)

| Server | Port | Access Posture | Error Topic |
|---|---|---|---|
| `korenet-mcp` | 9091 | READ settlement, reconciliation, SLA, exceptions | `korenet-infrastructure-errors` |
| `eventbus-mcp` | 9092 | WRITE Azure Service Bus domain events + errors | `korenet-infrastructure-errors` |
| `graph-mcp` | 9093 | READ/WRITE Teams messages, Adaptive Cards, files | `korenet-infrastructure-errors` |
| `runbook-mcp` | 9094 | EXECUTE approved runbooks (confirmation gate) | `korenet-infrastructure-errors` |
| `fabric-proxy-mcp` | 9101 | WRITE gate for Fabric-routed mutations | `korenet-infrastructure-errors` |
| `redis-mcp` | 9110 | READ/WRITE shared cache context | `korenet-infrastructure-errors` |
| `devin-mcp` | 9111 | Autonomous engineering sessions (gated) | `korenet-infrastructure-errors` |
| `foundry-toolkit-mcp` | 9112 | Foundry model + evaluation tooling | `korenet-infrastructure-errors` |
| `auditor-mcp` | 9116 | READ audit surface | `korenet-infrastructure-errors` |

**Not covered** (stdio-based, spawned on-demand by VS Code): `azure-mcp`, `github`, `filesystem`, `memory`, `playwright`, `postgres`, `docker`, `kubernetes`, `sequential-thinking`, `azure-ai-foundry`, `sentinel-mcp`

## Governance Guard

Every `governanceGuard.everyNPolls` polls (default 10, and always on the first poll) the
watchdog runs `Scripts/validate_agent_manifests.py`. That asserts each agent manifest
still parses, still carries its embedded governance block, keeps an approved model and
version, has no duplicate tool entries, restricts `golive-mcp` to the authorised agents,
and has not lost the gate/arming servers (`koreops`, `kors`, `pnr`, `golive`, `gbcc`,
`sovereign-signing`) relative to `HEAD`.

On drift it logs `AGENT_GOVERNANCE_DRIFT` at HIGH severity and publishes an error event.
It is **detection only** — the watchdog never edits authority files.

## Quick Start

```powershell
# Run a one-shot health check (no side effects):
.\mcp-watchdog.ps1 -Once -DryRun

# Run continuously in foreground (Ctrl+C to stop):
.\mcp-watchdog.ps1

# Install as Windows Scheduled Task (run once as Administrator):
.\Install-McpWatchdog.ps1

# Start the scheduled task:
Start-ScheduledTask -TaskName "KoreNet-MCP-Watchdog"

# Check task status:
Get-ScheduledTask -TaskName "KoreNet-MCP-Watchdog" | Get-ScheduledTaskInfo

# Uninstall:
.\Install-McpWatchdog.ps1 -Uninstall
```

## How It Works

1. **Poll** — Every 30 seconds (configurable), sends HTTP GET to each server's `/health` endpoint and falls back to the `/mcp` endpoint
2. **Detect** — If both URLs fail or return 5xx, the server is considered down
3. **Log** — Writes structured JSON to `logs/mcp-watchdog-YYYYMMDD.jsonl`
4. **Restart** — Tries `docker restart <container>`, then falls back to the configured CLI command
5. **Publish** — Posts a structured error event to `korenet-infrastructure-errors` via the EventBus REST endpoint
6. **Escalate** — After `maxRestartAttempts` consecutive failures, publishes a CRITICAL severity event and stops restarting

## Configuration

Edit `mcp-servers.json` to:

- Change poll interval (`watchdog.pollIntervalSeconds`)
- Adjust health timeout (`watchdog.healthTimeoutSeconds`)
- Configure restart commands per server (`restartCommand`, `restartArgs`)
- Add or remove servers from the `servers` array

### Publishing configuration (production URLs only)

When publishing MCP integration for agents, use:

- `infra/mcp-watchdog/agent-mcp-integration.production.json`

And run:

- `pwsh infra/mcp-watchdog/update-agent-manifests.ps1 -ManifestMode production`

Before publishing, validate the production manifest:

- `pwsh infra/mcp-watchdog/validate-production-manifest.ps1`

This publish manifest is production-safe: it uses production MCP HTTPS URLs (`*.korenet.cloud`) and excludes localhost-only endpoint mappings.

## Log Format

Each log entry is a single-line JSON object:

```json
{
  "correlationId": "A1B2C3D4E5F6",
  "severity": "CRITICAL",
  "timestamp": "2026-05-11T14:23:01Z",
  "source": "mcp-watchdog",
  "error": {
    "code": "MCP_SERVER_DOWN_KORENET",
    "message": "korenet-mcp is unreachable on port 9091 (attempt 1)",
    "category": "infrastructure"
  },
  "context": {
    "name": "korenet-mcp",
    "port": 9091,
    "consecutiveFails": 1,
    "maxAttempts": 5
  }
}
```

## Operational Rules

- The watchdog **never** reads or writes payment, settlement, or ledger state
- Restart operations are limited to MCP infrastructure processes only
- `eventbus-mcp` failure suppresses EventBus publish to avoid recursion — events are logged locally only
- All events include a `correlationId` for traceability
