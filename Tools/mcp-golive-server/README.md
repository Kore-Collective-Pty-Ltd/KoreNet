# mcp-golive-server

Enterprise **go-live / deployment / rollout orchestration** MCP tools for the
KoreNet agent fleet. Read-only observability plus a **gated** rollout proposal
that flows through the runbook-executor confirmation gate.

## Tools

| Tool | Access | Purpose |
|---|---|---|
| `golive.getGoLiveReadiness` | READ | PNR armed-state + kill-switch → `READY` / `NOT-READY` verdict with reasons |
| `golive.getDeploymentStatus` | READ | Image + replica status per service (optional `service` filter), with a health-gate verdict per deployment |
| `golive.getRolloutHealth` | READ | Rollout health gate for one service (`healthy=true` only when updated/ready/available == desired) |
| `golive.proposeRolloutRunbook` | PROPOSE (gated) | Build a health-gated rollout runbook **proposal** (image promote + auto-rollback). Returns a LICK-signed proposal + the exact confirmation phrase. **Never executes.** |

## Doctrine

- **READ tools never modify state.** The only state-changing capability is
  *proposing* a runbook — execution is performed exclusively by the
  `runbook-executor` after a human supplies the exact phrase
  `CONFIRM RUNBOOK EXECUTION: <runbookId>`.
- **LICK-HMAC signed** outbound requests (`X-Kore-LICK-*`).
- **PNR preflight gated** — refuses to serve when go-live `state != Armed` or
  the kill-switch is armed. Fail-closed on unreachable/malformed PNR.
- **Workload Identity** (`DefaultAzureCredential`) Bearer for KoreNet API.
- No stubs, no simulated data, no silent fallbacks.

## Configuration (env)

| Var | Required | Default | Notes |
|---|---|---|---|
| `KORENET_API_BASE_URL` | yes | — | KoreNet API base for deployment/rollout reads |
| `KORENET_API_SCOPE` | no | `${KORENET_API_BASE_URL}/.default` | Entra scope for Workload Identity token |
| `KORE_LICK_HMAC_KEY` | yes | — | LICK-HMAC signing key (Key Vault via CSI/WI) |
| `PNR_PREFLIGHT_URL` | yes* | — | PNR module base; *required unless `PNR_PREFLIGHT_DISABLED=true` |
| `PNR_PREFLIGHT_DISABLED` | no | `false` | Fail-closed: must be literal `true` to skip preflight |
| `PNR_PREFLIGHT_TOKEN` | no | — | Bearer for the PNR status endpoint |
| `GOLIVE_DEPLOYMENT_STATUS_PATH` | no | `/api/v1/fleet/deployments` | Read path for deployment status |
| `GOLIVE_ROLLOUT_HEALTH_PATH` | no | `/api/v1/fleet/deployments` | Read path for rollout health |
| `GOLIVE_DEPLOYMENT_STATUS_SOURCE` | no | `k8s` | `k8s` reads deployments using the existing in-cluster service account; `api` requires the configured API route; `auto` explicitly permits API-first fallback. Invalid values fail closed. |
| `MCP_HTTP_ENABLED` | no | `false` | `true` → Streamable HTTP transport at `/mcp`; otherwise stdio |
| `HEALTH_PORT` | no | `8080` | Health/readiness + MCP HTTP port |

## Build / run

```bash
npm install
npm run typecheck
npm run build
npm test -- --runInBand
node dist/index.js
```

Health: `GET /healthz` (liveness), `GET /readyz` (PNR-gated readiness).

Deployment and rollout reads default to Kubernetes because the legacy fleet
deployment API route is not implemented. This changes only the read source,
not permissions, PNR checks, signing or execution authority. Roll out the new
immutable server image through the existing confirmed runbook; changing a
ConfigMap cannot add Kubernetes support to an older server image.
