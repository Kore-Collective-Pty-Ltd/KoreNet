# mcp-eventbus Kubernetes deploy

This folder is intentionally **self-contained** and should be applied as a unit.

## Apply (recommended)

- `kubectl apply -k deploy/k8s/mcp-eventbus`

## Why this matters

`mcp-eventbus` keeps MCP HTTP sessions in-memory per pod. With multiple replicas, sessioned calls can fail with `Session not found` if follow-up requests route to a different pod.

Sticky ingress settings are required for stable session continuity:

- `nginx.ingress.kubernetes.io/affinity: cookie`
- `nginx.ingress.kubernetes.io/affinity-mode: persistent`
- `nginx.ingress.kubernetes.io/session-cookie-name: mcp_eventbus_route`
- `nginx.ingress.kubernetes.io/session-cookie-path: /mcp`

## APIM error-relay readiness

`GET /error-relay/readyz` is a machine-to-machine preflight for `RB-DEPLOY-001`.
It requires an RS256 Microsoft Entra bearer token for `api://korenet-fleet` and
fails closed if Workload Identity cannot publish to
`korenet-infrastructure-errors`. A successful probe publishes one
`apim.error-relay.preflight` event with `diagnosticOnly: true`; it performs no
payment, settlement, or ledger action.

The EventBus deployment receives `AZURE_TENANT_ID` from Workload Identity and
sets `ENTRA_JWT_AUDIENCE=api://korenet-fleet`. The executor requests the scope
`api://korenet-fleet/.default`.

## APIM error-relay ingest

`POST /error-relay` is the ingest endpoint APIM's `on-error` policy calls via
`send-request` with `authentication-managed-identity`. It requires the same
RS256 Microsoft Entra bearer token (`api://korenet-fleet`, aud
`df2d2a45-9a91-46f1-aafc-278624be936c`) as the readiness probe, accepts a JSON
object describing the gateway failure (correlationId, apiId, operationId,
productId, statusCode, lastError), and publishes an `apim.gateway.error`
envelope to `korenet-infrastructure-errors`. Responses: `202` accepted,
`400` invalid body, `401` bad/missing token, `403` caller not allowlisted,
`503` relay or topic unavailable.

`APIM_ERROR_RELAY_CLIENT_IDS` (comma-separated AAD client ids) optionally
restricts ingest to specific callers — set it to the APIM managed-identity
client id after `RB-DEPLOY-001` provisions `apim-korenet-prod`. When empty,
any verified `korenet-fleet` token may ingest error telemetry.

## Quick verification

- `kubectl get ingress -n korenet-copilot mcp-eventbus -o jsonpath='{.metadata.annotations.nginx\.ingress\.kubernetes\.io/affinity} {.metadata.annotations.nginx\.ingress\.kubernetes\.io/session-cookie-name} {.metadata.annotations.nginx\.ingress\.kubernetes\.io/session-cookie-path}'`
- `kubectl get deployment -n korenet-copilot mcp-eventbus -o jsonpath='{.spec.template.spec.containers[0].image}'`
- `kubectl get pods -n korenet-copilot -l app=mcp-eventbus`
