# KoreNation · Benjii Prime Quantum Sovereign Orchestrator (Windows desktop)

A KoreNation-branded Windows desktop **orchestrator** that runs **Benjii Prime** —
the sovereign merged prime identity (supersedes `benjii` + `general-benjii`) — with
a **Devin-style autonomous engineering skillset**, wired to the **entire KoreNet
MCP mesh and toolset**, commanding **8 orchestration workers + 5 attached fleet
specialists + 9 read-only operational desks**, gated behind **Microsoft 365 sign-in**,
and connected to both the repo and the shared **`korenet_root`** folder that your
collaborator ("guy") works in.

## What it wires up

- **Benjii Prime persona** — loaded live from `.github/agents/benjii-prime.agent.md`
  in dev, and from the copy bundled into `config/benjii-prime.agent.md` (which ships
  inside the packaged asar) when installed. Falls back to a built-in default so the
  app always boots. Same name, model, tool allow-list, sovereignty tier — not a fork.
- **Microsoft 365 sign-in** — a **Sign in with Microsoft 365** button (MSAL PublicClient
  + PKCE) provisions the operator's sovereign credentials on demand. If a client id isn't
  preset via `BENJII_M365_CLIENT_ID`, the button lets you enter your Entra **Application
  (client) ID** (a public identifier) once — it's persisted per-user. The app opens even
  when unauthenticated; every privileged action stays credential-gated / fail-closed until
  sign-in. `BENJII_M365_AUTH_DISABLED=true` is a local dev bypass.
- **Sovereign credential provisioning** — after sign-in the app exchanges the user's
  Entra access token at the credential broker (`BENJII_CRED_BROKER_URL`, default
  `https://auth.korenet.cloud`) for their per-session **LICK HMAC key**, **fleet JWT**
  (issuer `auth.korenet.cloud`, audience `korenet-fleet`), and **mTLS client
  certificate**. Secrets are held in the main process only (never on disk, logged, or
  sent to the renderer — the UI shows JWT / mTLS / LICK status pills only). Fail-closed:
  an unreachable/unconfigured/non-2xx broker provisions nothing. The LICK key feeds
  `lick_sign`; the JWT + mTLS cert authenticate KoreNet API calls (e.g. CRM).
- **8 orchestration workers** — LiquidityOracleAgent, LiquidityAgent, CorridorAgent,
  ChainIndexAgent, SettlementReconciliationAgent, TopologyAgent, HydrationAgent,
  Orchestrator (from `config/fleet/orchestration-agents.option3.yaml`, embedded so
  the packaged exe is self-contained).
- **5 attached fleet specialists** — **Inspector Gadget** (audit/compliance evidence),
  **MASS** (multi-agent surveillance / analytics), **Quantum Satellite Mesh** (OOB
  relay / quantum key exchange / disaster continuity), **KoreNet Prime** (the
  **Devin** autonomous software engineer), and **KORE-OPS** (KoreOps compliance &
  operations orchestrator).
- **9 read-only operational desks** — Ops, Treasury, GBCC, GBA, KORS, PNR, Watchdog,
  Sentinel, KoreOps. Observe/brief only; they never arm, approve, or move money
  (the GO-LIVE arming chain is observed, never triggered).
- **Custom commands (host tools, fail-closed + operator-gated):**
  - `route_to_agent { agent, task }` — delegate a scoped task to one named agent;
    it runs a bounded plan→act→observe loop restricted to its own MCP toolsets.
  - `devin_task { task }` — KoreNet Prime's Devin autonomous engineering (full local
    hands: files/terminal/git + engineering MCP); every write/terminal/git/gated
    action requires operator confirmation.
  - `list_agents`, `swarm_status` (probes each agent's MCP servers up/down),
    `broadcast_to_swarm`.
  - `list_desks`, `desk_brief { desk }` — read-only situation report over a desk's
    live mesh toolsets.
  - `lick_sign { method, path, body? }` — LICK per-agent HMAC-SHA256 signature
    (`X-Kore-LICK-Signature/-Timestamp/-Nonce`); key from the environment/Key Vault
    only, **fail-closed** (never fabricates a signature).
  - `crm_case` / `crm_incident { action, ... }` — CRM case + incident management
    (list/get read-only; open/update state-changing + operator-gated; fail-closed on
    API errors, never fabricates a record).
- **Full MCP mesh** — spawns and connects every KoreNet MCP server
  (korenet, settlement, atomic-settlement, ull, koreoracle, payments,
  control-plane, escrow, eventbus, graph, github, runbook-executor) over stdio.
  Mesh connectivity is non-blocking: the UI is live immediately and panels refresh
  as servers come up.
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
  main.ts                 Electron main: M365 gate, bootstrap, IPC, confirmation dialogs
  preload.ts              Secure contextBridge (no Node in renderer) + ready handshake
  config/servers.ts       KoreNet MCP server registry (+ gated-tool map)
  mcp/manager.ts          Spawns/connects MCP servers, proxies tool calls
  mesh/mesh-bridge.ts     Live EventBus/Graph peek stream
  auth/m365.ts            Microsoft 365 sign-in (MSAL PublicClient + PKCE), fail-closed
  agent/
    benjii-persona.ts     Loads benjii-prime.agent.md (repo → bundled config → default)
    subagents.ts          8 workers + 5 specialists (incl KORE-OPS) + 9 desks + commands
    agent-router.ts       runAgentTask() — scoped, gate-preserving sub-agent runner
    workspace.ts          Resolves repo + shared korenet_root (env + fallbacks)
    llm.ts                Azure OpenAI / Foundry / Anthropic (env-only secrets)
    lick.ts               LICK HMAC-SHA256 signing (env/Key Vault key, fail-closed)
    crm.ts                CRM case + incident client (read-only list/get; gated writes)
    tools.ts              Host tools (fs/terminal/git + custom commands) + MCP proxy
    orchestrator.ts       Benjii Prime + Devin autonomous plan→act→observe engine
Scripts/
  bundle-mcp.mjs          Bundles the KoreNet MCP servers (incl. sql-mcp) into resources/mcp-servers/
  copy-persona.mjs        Copies the persona md into config/ for the packaged app
src/                      React renderer (chat, fleet, desks, mesh, tools, workspaces)
config/benjii.config.json Runtime config (identity, desks, lick, m365, crm, mesh, safety)
config/benjii-prime.agent.md  Bundled persona (shipped in the asar)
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
- **Microsoft 365 sign-in** (optional): `BENJII_M365_CLIENT_ID` (+ optional
  `BENJII_M365_TENANT_ID`, `BENJII_M365_REDIRECT_URI`, `BENJII_M365_SCOPES`) to
  require sign-in on launch; `BENJII_M365_AUTH_DISABLED=true` bypasses it in dev.
- **LICK signing** (optional): a LICK HMAC key in `KORE_LICK_HMAC_KEY` (or
  `LICK_HMAC_KEY` / `KORENET_LICK_KEY` / `UNIVERSAL_LICK_HMAC_KEY`) enables
  `lick_sign`; absent it fails closed.
- **CRM** (optional): `KORENET_API_BASE_URL` + `KORENET_API_TOKEN` for
  `crm_case` / `crm_incident`.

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
npm run package:win  # bundle:mcp + bundle:persona + tsc + vite + electron-builder (NSIS)
# → release/BenjiiOrchestrator-1.0.0-Setup.exe  (NSIS installer)
# → release/win-unpacked/KoreNation Benjii Prime Quantum Sovereign Orchestrator.exe
```

## Safety / doctrine (enforced in-app)

- Every gated mesh tool, terminal command, mutating git op, and any write into
  `korenet_root` prompts an **Approve / Decline** dialog.
- Runbook execution still requires the exact phrase
  `CONFIRM RUNBOOK EXECUTION: <id>` and passes the PNR preflight (enforced by the
  runbook-executor MCP server itself).
- Errors are routed to EventBus with a `correlationId`; no silent fallbacks.
- Money values are never auto-corrected; validation fails closed.
