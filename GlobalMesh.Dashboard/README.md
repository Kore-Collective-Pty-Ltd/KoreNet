# Global Mesh Dashboard

## Overview

- Live dashboard for GlobalMesh operational telemetry and control-plane actions.
- Data source: `GET /api/globalmesh-dashboard/*` runtime endpoints.
- Includes Omega Ultra Sovereign Quantum action wiring (`cross-integration/sync`, node reconnect).

## Setup

- Requires Node.js 18+.
- Install dependencies:
  - `npm install`

## Run

- Development server:
  - `npm run dev`
- Build:
  - `npm run build`
- Preview production build:
  - `npm run preview`

## Data

- The dashboard loads runtime API data from `VITE_API_BASE` (or same-origin when unset).
- Required endpoints include: `/overview`, `/status`, `/metrics`, `/nodes`, `/routes`, `/service-discovery/status`, `/distributed-state/sync`, `/satellite/mesh`, `/reporting/network-summary`.

## Notes

- This dashboard is wired for live telemetry and operational control actions; no static sample JSON is used.
