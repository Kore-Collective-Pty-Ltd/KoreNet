# gadget.korenet.cloud — Inspector Gadget Mission Control

React + TypeScript (Vite) single-page mission-control UI for KoreNet
(foundation capability #5). Renders the live operational posture and rollups
served by the KoreNet Prime Agent OS: `/health` and `/api/v1/gadget/*`, plus
global knowledge search via `/api/v1/graph/search`.

> Read-only observability surface. It never mutates financial/settlement state —
> it only reads the Agent OS rollups (Inspector Gadget Command Centre, #4).

## Panels
- **Posture banner** — GREEN / AMBER / RED with human label.
- **Fleet Health** — agent counts (healthy/degraded/stale/down) + healthy ratio.
- **Threat Centre** — active alerts by severity.
- **Compliance Centre** — checks by status + failing list.
- **Risk Centre** — items by level.
- **Global Knowledge Search** — semantic/lexical entity search over the graph.

Auto-refreshes every 15s.

## Restored audit website and safe cutover

The site includes operator sign-in, the OmegaFinal/OmegaFull catalogue and real
OmegaPrime mission evidence. Source errors, stale results and unconfirmed event
delivery are explicit. Empty observations are not complete audit coverage.
Tokens are memory-only and protected reads require the existing `audit:read`
permission through `/api/v1/audit/categories`.

nginx allowlists only the read routes used by the site plus the read-only graph
search operation. Unknown API/Omega paths are denied; an audit reader cannot use
the proxy to mint identity tokens or register agents. Telemetry upstream bodies
are fixed, preventing caller-selected bus topics or Teams messages.

The production host owner is `default/inspectorgadget`; the proposed root backend
is `gadget-portal:80`. The old Swagger app-root annotation must be explicitly
removed by the confirmed cutover. The Helm source uses the same owner/backend
and preserves the separate gRPC route. No duplicate host-owner ingress is needed.
Backend production readiness and the exact Gadget confirmation remain mandatory.

## Develop

```powershell
cd services/gadget-portal
npm install
# point dev proxy at a running Agent OS (default http://localhost:8080)
$env:VITE_DEV_API_TARGET = "http://localhost:8080"
npm run dev            # http://localhost:5173
```

## Test / typecheck / build

```powershell
npm run test           # vitest — API client + presentation helpers
npm run typecheck      # tsc -b --noEmit
npm run build          # tsc -b && vite build -> dist/
```

## Build candidate (container)

```powershell
az acr build --registry korenetsacr --image gadget-portal:REVIEWED_UNIQUE_TAG `
  --file services\gadget-portal\Dockerfile services
```

Record the resulting immutable image digest. Production rollout and the existing
ingress cutover use `RB-GADGET-PORTAL-ROLLOUT-001`, never direct `kubectl apply`.
It requires exact image and baseline fingerprints, a fresh verified RS256
approval, PNR readiness and the operator's exact confirmation phrase.

`RB-GADGET-AUDIT-BACKENDS-REPAIR-001` prepares the two actual audit dependencies
separately. It preserves unrelated deployment settings, uses attested immutable
rollback images, and verifies real durable storage and broker delivery via
`/readyz`. Its optional sender grants are limited to the existing OmegaPrime
identity on the two audit/error topics and require explicit signed consent.
Approval expiry, current authority and PNR are rechecked before each mutation,
including rollback. On failure, newly requested grants and the CSI provider are
reported for explicit reconciliation, not silently deleted. Backend repair does
not change Gadget's ingress or authorize website cutover.

nginx serves the static bundle and reverse-proxies `/api` + `/health` to the
in-cluster `korenet-prime` ClusterIP, so the browser only talks to one origin.

## Configuration
- `VITE_API_BASE` (build-time) — override the API origin (default: same origin).
- `VITE_DEV_API_TARGET` (dev only) — Vite proxy target for `/api` and `/health`.
