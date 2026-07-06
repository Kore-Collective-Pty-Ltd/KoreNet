# KoreNation · Benjii Prime Quantum Sovereign Orchestrator (Windows desktop)

A KoreNation-branded Windows desktop **orchestrator** that runs **Benjii Prime** —
the sovereign merged prime identity (supersedes `benjii` + `general-benjii`) — with
a **Devin-style autonomous engineering skillset**, wired to the **entire KoreNet
MCP mesh and toolset**, commanding **8 orchestration workers + 4 attached fleet
specialists**, and connected to both the repo and the shared **`korenet_root`**
folder that your collaborator ("guy") works in.

## What it wires up

- **Benjii Prime persona** — loaded live from `.github/agents/benjii-prime.agent.md`
  (same name, model, tool allow-list, sovereignty tier). Not a fork.
- **8 orchestration workers** — LiquidityOracleAgent, LiquidityAgent, CorridorAgent,
  ChainIndexAgent, SettlementReconciliationAgent, TopologyAgent, HydrationAgent,
  Orchestrator (from `config/fleet/orchestration-agents.option3.yaml`, embedded so
  the packaged exe is self-contained).
- **4 attached fleet specialists** — **Inspector Gadget** (audit/compliance evidence),
  **MASS** (multi-agent surveillance / analytics), **Quantum Satellite Mesh** (OOB
  relay / quantum key exchange / disaster continuity), and **KoreNet Prime** (the
  **Devin** autonomous software engineer).
- **Custom commands (host tools, fail-closed + operator-gated):**
  - `route_to_agent { agent, task }` — delegate a scoped task to one named agent;
    it runs a bounded plan→act→observe loop restricted to its own MCP toolsets.
  - `devin_task { task }` — KoreNet Prime's Devin autonomous engineering (full local
    hands: files/terminal/git + engineering MCP); every write/terminal/git/gated
    action requires operator confirmation.
  - `list_agents`, `swarm_status` (probes each agent's MCP servers up/down),
    `broadcast_to_swarm`.
- **Full MCP mesh** — spawns and connects every KoreNet MCP server
  (korenet, settlement, atomic-settlement, ull, koreoracle, payments,
  control-plane, escrow, eventbus, graph, github, runbook-executor) over stdio.
- **Devin skillset** — autonomous plan → act → observe loop with local hands:
  `read_file`, `list_dir`, `write_file`, `run_terminal`, `git`, plus every live
  mesh tool. Gated/state-changing tools and writes outside the repo require an
  **operator confirmation dialog**.
- **Two workspaces** — the KoreNet repo (auto-detected) **and** the shared
  `korenet_root` folder. Benjii Prime reads `korenet_root` to stay in sync with guy
  and can write there only with confirmation.
- **Live mesh event stream** — non-destructive peek of EventBus/Graph topics.
- **KoreNation Sovereign brand** — deep-navy + sovereign-gold palette matching the
  KoreNation Sovereign Authority portal.

## Architecture

```
electron/
  main.ts                 Electron main: bootstrap, IPC, confirmation dialogs
  preload.ts              Secure contextBridge (no Node in renderer)
  config/servers.ts       KoreNet MCP server registry (+ gated-tool map)
  mcp/manager.ts          Spawns/connects MCP servers, proxies tool calls
  mesh/mesh-bridge.ts     Live EventBus/Graph peek stream
  agent/
    benjii-persona.ts     Loads the REAL benjii-prime.agent.md (persona + tools + roster)
    subagents.ts          8 workers + 4 specialists (Inspector Gadget, MASS, Quantum
                          Satellite Mesh, KoreNet Prime/Devin) + custom-command roster
    agent-router.ts       runAgentTask() — scoped, gate-preserving sub-agent runner
    workspace.ts          Resolves repo + shared korenet_root (env + fallbacks)
    llm.ts                Azure OpenAI / Foundry / Anthropic (env-only secrets)
    tools.ts              Host tools (fs/terminal/git + custom commands) + MCP proxy
    orchestrator.ts       Benjii Prime + Devin autonomous plan→act→observe engine
src/                      React renderer (chat, fleet, mesh, tools, workspaces)
config/benjii.config.json Runtime config (identity, workspaces, mesh, safety)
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
