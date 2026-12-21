# KoreNation — Mobile (Quantum Sovereign · Omega777)

KoreNation-branded **iOS / Android** client for the **Benjii Prime Quantum Sovereign
Orchestrator**. It mirrors the desktop orchestrator (`apps/benjii-orchestrator`) —
persona, the 8-worker sub-agent swarm + fleet specialists, shadow orchestration, live
mesh events — as a native mobile app backed by the deployed **benjii-prime** API.

Read-only / shadow by design. Every commit or arm step is returned as a **gated
proposal** (confirmation phrase + PNR preflight) and is **never** auto-executed by the app.

## Stack

- **Expo (React Native + TypeScript)** — one codebase for iOS, Android and web.
- No native modules beyond Expo; self-contained roster embedded so the app runs even
  when the backend is unreachable (graceful offline state).

## Screens

| Tab | Purpose |
|---|---|
| **Command** | Benjii Prime persona, live `benjii-prime` connectivity, roster stats, sovereign posture. |
| **Swarm** | The 8 canonical orchestration workers + attached fleet specialists (Inspector Gadget, MASS, Quantum Satellite Mesh, KoreNet Prime). |
| **Orchestrate** | Direct Benjii Prime. Free-text objective → `POST /api/v1/prime/orchestrate` → rendered **SHADOW plan**; commit/arm steps shown as GATED proposals. |
| **Mesh** | Live EventBus / VectorMesh feed (pull-to-refresh). |

## Backend

Talks to the deployed benjii-prime FastAPI (`services/benjii-prime/app.py`):

- `GET  /health` — connectivity
- `GET  /api/v1/prime/operational` — operational state
- `POST /api/v1/prime/orchestrate` — shadow orchestration plan (gated commit/arm)
- `GET  /api/v1/mesh/records` — mesh event feed

The API base is configurable in [`app.json`](./app.json) → `expo.extra.apiBaseUrl`
(default `https://benjii-prime.korenet.cloud`). All calls are fail-safe: network/backend
errors surface as typed results, never crashes.

## Run

```bash
cd apps/korenation-mobile
npm install
npm run start        # Expo dev server — scan the QR with Expo Go
npm run ios          # iOS simulator
npm run android      # Android emulator
npm run typecheck    # tsc --noEmit
```

## Safety

- **Shadow-only**: reads and plans; never executes payments, settlements or arming.
- **Fail-closed**: commit / arm are gated proposals; the app sends no confirmation phrase.
- **State-change gate**: confirmation phrase + PNR preflight are enforced server-side and
  never bypassed. `arm ≠ launch`.
