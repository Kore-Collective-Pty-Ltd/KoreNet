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

## Quick verification

- `kubectl get ingress -n korenet-copilot mcp-eventbus -o jsonpath='{.metadata.annotations.nginx\.ingress\.kubernetes\.io/affinity} {.metadata.annotations.nginx\.ingress\.kubernetes\.io/session-cookie-name} {.metadata.annotations.nginx\.ingress\.kubernetes\.io/session-cookie-path}'`
- `kubectl get deployment -n korenet-copilot mcp-eventbus -o jsonpath='{.spec.template.spec.containers[0].image}'`
- `kubectl get pods -n korenet-copilot -l app=mcp-eventbus`
