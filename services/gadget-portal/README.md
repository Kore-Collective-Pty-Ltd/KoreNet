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

Auto-refreshes every 10s.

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

## Build & deploy (container)

```powershell
az acr build --registry korenetsacr --image gadget-portal:latest `
  --file services/gadget-portal/Dockerfile services
kubectl apply -f services/gadget-portal/k8s.yaml
# Switch the host only when ready (see the note in ingress.yaml):
# kubectl apply -f services/gadget-portal/ingress.yaml
```

nginx serves the static bundle and reverse-proxies `/api` + `/health` to the
in-cluster `korenet-prime` ClusterIP, so the browser only talks to one origin.

## Configuration
- `VITE_API_BASE` (build-time) — override the API origin (default: same origin).
- `VITE_DEV_API_TARGET` (dev only) — Vite proxy target for `/api` and `/health`.
