# KoreNet MCP Watchdog

Monitors the MCP servers that run as **local processes on this host**, auto-restarts them
when they crash, and guards the governance content of `AGENTS.md` and its
`.github/agents/*.agent.md` sub-files.

The local restart registry does not include cluster-hosted MCP servers. The legacy
`health-check.ps1` checks integration-manifest endpoints separately in observation-only
mode. For services running in AKS, Kubernetes owns container health:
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
# Run a one-shot health check without restarting or sending notifications:
.\mcp-watchdog.ps1 -Once -DryRun

# Observe integration endpoints without restarting them:
.\health-check.ps1 -DryRun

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

1. **Poll** — Every 30 seconds (configurable), sends HTTP GET to each configured health endpoint. Only a missing health endpoint (HTTP 404) permits a fallback to `/mcp`
2. **Detect** — Connection failures, redirects, 4xx/5xx responses, HTML or malformed JSON health responses, and explicitly unhealthy or degraded responses fail the check. An MCP fallback must return a 2xx JSON or event-stream response
3. **Log** — Writes structured JSON to `logs/mcp-watchdog-YYYYMMDD.jsonl`
4. **Publish** — Sends the error to the configured EventBus API and notifies the Infrastructure Errors Teams channel. Missing credentials, transport failures, and unconfirmed delivery are logged explicitly
5. **Restart** — Only loopback-owned endpoints can be restarted. Recovery accepts Node scripts or an exact `docker restart <server-name>` mapping, not arbitrary commands. Startup and watchdog recovery share a mutex, and health is checked again immediately before each restart; attempts are bounded by `maxRestartAttempts` and spaced by `restartCooldownSeconds`. Persistent lock contention is reported after `restartLockTimeoutSeconds` without forcing the lock
6. **Escalate** — Once the restart budget is exhausted, emits one CRITICAL escalation for that failure streak. A healthy check resets the streak and budget

The EventBus API receipt must identify the requested topic, a message ID, and
`azure-service-bus-eventbus` as its publisher. Event Hub fallback is recorded as
unconfirmed Service Bus delivery, not as Service Bus success. The error API
uses the receipt's message ID as the Service Bus message ID; its sequence number
is `null` because the sender does not receive one. Teams delivery is confirmed
only when the API reports `SENT` and `delivered: true`. The supervisor
uses the same delivery checks to report startup failures and unexpected watchdog
exits. Repeated exit alerts are limited to one every five minutes; each retry is
still logged locally. If notification configuration cannot be read, that
limitation is recorded locally.

The integration checker retains its `-Continuous`, `-IntervalSeconds`, and
`-MaxRestarts` parameters for compatibility. It never restarts endpoints, so
`-MaxRestarts` does not apply to that observation-only mode. Local recovery is
performed by the separate watchdog. A one-shot `-DryRun` diagnostic can run
while the continuous watchdog is active.

`reconcile-all-servers.ps1` adds missing remote servers to the VS Code picker
without inserting them into the local restart registry. Existing watchdog entries
are preserved; remote entries, if present, remain observation-only.

The retired local mTLS forwarding proxy is not in the registry and is not
restored. Direct remote MCP clients still need their own approved client
certificate configuration; local health does not prove that remote MCP
initialization or tool calls work.

## Configuration

Edit `mcp-servers.json` to:

- Change poll interval (`watchdog.pollIntervalSeconds`)
- Adjust health timeout (`watchdog.healthTimeoutSeconds`)
- Adjust restart cooldown (`watchdog.restartCooldownSeconds`) and budget (`watchdog.maxRestartAttempts`)
- Adjust the startup-lock alert threshold (`watchdog.restartLockTimeoutSeconds`)
- Configure restart commands per server (`restartCommand`, `restartArgs`)
- Configure EventBus and Teams delivery with the `publishToEventBus`,
  `eventBusEndpoint`, `publishToTeams`, `teamsEndpoint`, and `teamsChannel` fields
- Add or remove servers from the `servers` array

### Credentials and client certificates

The watchdog uses an injected `KORENET_MCP_JWT` for its HTTPS EventBus and Teams
API calls. If the endpoint requires mTLS, set
`KORENET_MCP_CLIENT_CERT_THUMBPRINT` to the 40-hex-character thumbprint of an
approved, valid client certificate with an accessible private-key handle in the
current user's `My` certificate store. The health checker uses the same
certificate for HTTPS probes. An invalid or unavailable configured certificate
fails the health check; TLS verification is never disabled. The thumbprint
does not configure the VS Code MCP client.

The startup script no longer retrieves Key Vault secrets directly or creates or
patches Kubernetes secrets. Supply required runtime configuration through an
approved injection mechanism. Missing authentication is reported and dependent
clients remain unavailable until it is supplied.

### Startup ownership

Automatic startup skips occupied ports. For an explicit
`start-mcp-servers.ps1 -KillExisting` request, it stops a listener only if its
PID, process start time, executable and previously recorded script match
`logs/mcp-servers-owned.json`. Existing listeners without an ownership record are
never stopped, and a refused restart returns a failure. The legacy autostart
installer starts the supervisor without `-KillExisting`; previously installed
tasks retain their old configuration until they are updated through the approved
operational process.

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
  "correlationId": "a64350fe-5b13-442e-8d75-4bb93e9495e2",
  "causationId": "a64350fe-5b13-442e-8d75-4bb93e9495e2",
  "eventType": "watchdog.error",
  "severity": "CRITICAL",
  "timestamp": "2026-05-11T14:23:01Z",
  "timestampUtc": "2026-05-11T14:23:01Z",
  "tenantId": null,
  "source": "mcp-watchdog",
  "error": {
    "code": "MCP_SERVER_DOWN_KORENET",
    "message": "korenet-mcp health check failed (HTTP_503, HTTP 503, poll 1)",
    "category": "infrastructure"
  },
  "context": {
    "name": "korenet-mcp",
    "port": 9091,
    "consecutiveFails": 1,
    "maxAttempts": 5,
    "restartAttempts": 0,
    "healthReason": "HTTP_503",
    "httpStatus": 503
  }
}
```

## Operational Rules

- The watchdog **never** reads or writes payment, settlement, or ledger state
- Restart operations are limited to MCP infrastructure processes only
- Failure of the local `eventbus-mcp` does not suppress an attempt to publish through the separate EventBus API; any failure is logged and included in the Teams alert
- All events include a `correlationId` for traceability
