# Benjii Quantum Sovereign Orchestrator (Windows desktop)

A Windows desktop **orchestrator** that runs the **real Benjii** — the KoreNet
strategic AI orchestrator — with a **Devin-style autonomous engineering
skillset**, wired to the **entire KoreNet MCP mesh and toolset**, and connected
to both the repo and the shared **`korenet_root`** folder that your collaborator
("guy") works in.

## What it wires up

- **Real Benjii persona** — loaded live from `.github/agents/benjii.agent.md`
  (same name, model, tool allow-list, sovereignty tier). Not a fork.
- **Full MCP mesh** — spawns and connects every KoreNet MCP server under
  `Tools/` (korenet, settlement, atomic-settlement, ull, koreoracle, payments,
  control-plane, escrow, eventbus, graph, github, runbook-executor) over stdio.
- **Devin skillset** — autonomous plan → act → observe loop with local hands:
  `read_file`, `list_dir`, `write_file`, `run_terminal`, `git`, plus every live
  mesh tool. Gated/state-changing tools and writes outside the repo require an
  **operator confirmation dialog**.
- **Two workspaces** — the KoreNet repo (auto-detected) **and** the shared
  `korenet_root` folder. Benjii reads `korenet_root` to stay in sync with guy
  and can write there only with confirmation.
- **Live mesh event stream** — non-destructive peek of EventBus/Graph topics.

## Architecture

```
electron/
  main.ts                 Electron main: bootstrap, IPC, confirmation dialogs
  preload.ts              Secure contextBridge (no Node in renderer)
  config/servers.ts       KoreNet MCP server registry (+ gated-tool map)
  mcp/manager.ts          Spawns/connects MCP servers, proxies tool calls
  mesh/mesh-bridge.ts     Live EventBus/Graph peek stream
  agent/
    benjii-persona.ts     Loads the REAL benjii.agent.md (persona + tools)
    workspace.ts          Resolves repo + shared korenet_root (env + fallbacks)
    llm.ts                Azure OpenAI / Foundry / Anthropic (env-only secrets)
    tools.ts              Host tools (fs/terminal/git) + MCP proxy, sandboxed
    orchestrator.ts       Benjii + Devin autonomous plan→act→observe engine
src/                      React renderer (chat, fleet, mesh, tools, workspaces)
config/benjii.config.json Runtime config (workspaces, mesh, safety)
```

## Prerequisites

- Node.js 20+ and npm.
- The KoreNet MCP servers built (`npm run build` in each `Tools/mcp-*` folder,
  or run the repo's build). The orchestrator launches their `dist/index.js`.
- An LLM backend (choose one):
  - **Azure OpenAI / Foundry** (default): set
    `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT`, and either
    `AZURE_OPENAI_API_KEY` or `AZURE_OPENAI_AD_TOKEN` (Entra). Optional
    `AZURE_OPENAI_API_VERSION`.
  - **Anthropic**: `BENJII_LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY`,
    optional `ANTHROPIC_MODEL`.
- **Shared folder**: set `BENJII_KORENET_ROOT` to the exact path of the shared
  `korenet_root` folder guy works in (local dir, mapped network drive, or synced
  OneDrive/SharePoint folder). You can also click **Connect korenet_root…** in
  the app.

> Secrets are read from the **environment only** (Key Vault / Workload Identity
> injected). Nothing is hardcoded, echoed, or committed.

## Install & run (dev)

```powershell
cd apps/benjii-orchestrator
npm install

# Terminal 1 — renderer dev server
npm run dev

# Terminal 2 — compile main/preload and launch Electron against the dev server
npm run build:electron
$env:VITE_DEV_SERVER_URL = "http://localhost:5273"
npm start
```

## Build a Windows installer

```powershell
cd apps/benjii-orchestrator
npm run build        # tsc (main) + vite (renderer) + electron-builder (NSIS)
# → release/BenjiiOrchestrator-1.0.0-Setup.exe
```

## Safety / doctrine (enforced in-app)

- Every gated mesh tool, terminal command, mutating git op, and any write into
  `korenet_root` prompts an **Approve / Decline** dialog.
- Runbook execution still requires the exact phrase
  `CONFIRM RUNBOOK EXECUTION: <id>` and passes the PNR preflight (enforced by the
  runbook-executor MCP server itself).
- Errors are routed to EventBus with a `correlationId`; no silent fallbacks.
- Money values are never auto-corrected; validation fails closed.
