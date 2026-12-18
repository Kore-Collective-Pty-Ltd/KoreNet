# KoreNet Fleet Architecture — done / deployed / installed-on-everyone

> Generated 2026-07-21. Source diagram: [fleet-topology.mmd](fleet-topology.mmd) · Rendered: `fleet-topology.png`.

```mermaid
flowchart TB
    subgraph Clients["Installed on everyone - M365 / Teams / Copilot / Agents 365"]
        U[Users in Teams and Copilot]
    end

    subgraph Fleet["KoreNet Fleet - ~40 agents (minimal hardwired core)"]
        direction LR
        AP["Apex + Engineering<br/>Benjii Prime - Sovereign Cloud - Copilot Prime<br/>The Commander - Bryan Fury - Bob The Builder<br/>Eternal Dragon Kingdom - Autonomous Operator"]
        OPS["Ops / Intel<br/>Fleet Intel - Sentinel - Hachiko - MASS<br/>Inspector Gadget - The Scribe - The Oracle"]
    end

    subgraph Gov["Applyable Governance (declarative, no agent redeploy)"]
        RIGHTS["agent-authority-tiers.yaml<br/>Tier-0 read - Tier-1 autonomous - Tier-2 propose-only"]
        QUORUM["Fleet Quorum via coordinator-mcp<br/>minor 0.51 - major 0.67 floor 5<br/>+ human sovereign ratify"]
    end

    subgraph Hub["MCP Hub - single interface (.vscode/mcp.json) - load-on-demand via tool_search"]
        direction LR
        READ["READ tools - fleet-wide (~140)<br/>korenet - postgres - koreoracle - azure - k8s<br/>github - memory - knowledge-graph - presence"]
        WRITEGATE["WRITE servers - GATED<br/>fabric-proxy (execute / postgresExecute / health / repair)<br/>runbook-executor - eventbus"]
    end

    subgraph Gate["Fail-closed State-Change Gate"]
        PHRASE["CONFIRM RUNBOOK EXECUTION: id"]
        PNR["PNR preflight - GO-LIVE Armed + kill-switch clear"]
        KILL["Supreme kill-switch (arm not launch)"]
    end

    subgraph Backend["Layer 3 Connectivity - Layer 4 S.A.T.O.S.H.I Settlement"]
        API["KoreNet API - Fabric write gateway<br/>/internal/fabric/execute"]
        PG[(PostgreSQL)]
        SB[[Service Bus - error/audit topics]]
        FIN["Financial core - payment - settlement - ledger<br/>vault - ULL - LICK (DENY-listed)"]
    end

    subgraph Infra["AKS Cluster - ACR - Key Vault"]
        AKS["AKS - ~150 MCP deployments<br/>liveness/readiness probes"]
        HEAL["autoheal-controller<br/>ns default,korenet-copilot,korenet,korenetprod<br/>restart-only - deny-list beats allow"]
        KV[(Key Vault - Workload Identity)]
    end

    U --> Fleet
    Fleet -->|governed by| RIGHTS
    RIGHTS -.major change.-> QUORUM
    Fleet -->|tool_search on demand| Hub
    READ -->|read, no gate| Backend
    WRITEGATE --> Gate
    Gate --> API
    API --> PG
    API --> FIN
    WRITEGATE -. audit/alert .-> SB
    Gate --> KILL
    AKS --- HEAL
    Hub -. kept alive .- AKS
    API --- AKS
    Backend --- KV
    FIN -. protected .- HEAL

    classDef gate fill:#3a1f1f,stroke:#c0392b,color:#fff;
    classDef read fill:#1f2f3a,stroke:#2980b9,color:#fff;
    classDef write fill:#3a2f1f,stroke:#e67e22,color:#fff;
    classDef gov fill:#2a1f3a,stroke:#8e44ad,color:#fff;
    class Gate,PHRASE,PNR,KILL gate;
    class READ read;
    class WRITEGATE write;
    class RIGHTS,QUORUM gov;
```

## Legend
- **Installed on everyone** — ~40 agents surface in Teams/Copilot; minimal hardwired core, everything else hub-discovered.
- **One hub, load-on-demand** — single `.vscode/mcp.json` catalogue (~150 servers) via `tool_search`; new tools need no agent redeploy.
- **Reads free, writes gated** — only `fabric-proxy` / `runbook-executor` / `eventbus` write; every write passes confirmation phrase + PNR preflight under the kill-switch.
- **Applyable rights** — `config/governance/agent-authority-tiers.yaml`; major changes need fleet quorum + human sovereign ratify (never a gate-lift).
- **Self-healing** — `autoheal-controller` restarts unhealthy `mcp-*`/`omega*` across 4 namespaces; financial services deny-listed.
