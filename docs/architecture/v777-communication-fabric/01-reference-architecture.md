# 01 — Reference Architecture

V777 layers a universal communication contract over the live Quantum Sovereign Mesh.

## Layered view

```mermaid
flowchart TB
  subgraph L0[Layer 0 — Identity & Trust]
    KID[KoreID + Passport + Biometrics + eSIM]
    LICK[LICK signatures]
    JWT[JWT RS256 auth.korenet.cloud]
    MTLS[mTLS min TLS 1.3 + PQC-ready certs]
    KV[Azure Key Vault + Workload Identity]
  end
  subgraph L1[Layer 1 — Transport]
    GRPC[gRPC] --- HTTP2[HTTP/2] --- HTTPS[HTTPS] --- S2S[s2s mTLS]
  end
  subgraph L2[Layer 2 — Eventing Surfaces]
    SB[Service Bus] --- EH[Event Hub] --- EG[Event Grid] --- KAFKA[Kafka] --- SR[SignalR] --- GRAPH[Graph]
  end
  subgraph L3[Layer 3 — Fabric Nervous System]
    MESH[KoreMesh] --- QSAT[Quantum Satellite Mesh] --- MCPM[MCP Mesh] --- ROUTER[KoreRouter] --- MSG[KoreMessaging]
  end
  subgraph L4[Layer 4 — Communication Patterns 1..20]
    A2A[Agent-to-Agent] --- F2F[Fleet-to-Fleet] --- TEAMS[Teams/Chat/Cards] --- WH[Webhooks] --- PRES[Presence-aware]
  end
  subgraph L5[Layer 5 — Entities]
    AG[Fleet + Copilot + Teams + Foundry + Bot + Entra + External agents]
    MCP[MCP servers/tools]
    SVC[Services + Apps + Workflows + Registries]
  end
  subgraph L6[Layer 6 — Control Planes -> Benjii Prime]
    CPM[Master] --- CPF[Fleet] --- CPS[Security] --- CPD[Data] --- CPA[Agent] --- CPC[Communication]
    BP[[Benjii Prime — master orchestration + visibility]]
  end
  L0 --> L1 --> L2 --> L3 --> L4 --> L5 --> L6
  CPM --> BP
  CPF --> BP
  CPS --> BP
  CPD --> BP
  CPA --> BP
  CPC --> BP
```

## Principles

1. **No silos.** Every entity is discoverable (catalogues) and addressable over ≥2
   transports (≥1 primary + ≥1 fallback). Enforced by `verify-fabric.ps1`.
2. **Redundancy by default.** Primary (Teams/Graph) → Secondary (Service Bus) →
   Tertiary (Event Hub) → Quaternary (Event Grid). A message survives any single-tier loss.
3. **Governed writes.** All persistence writes route through `fabric-proxy-mcp` and the
   Data Fabric governance plane (KoreID compulsory, lineage tracked, KoreChain-anchored).
4. **Bounded autonomy.** Self-heal/observe autonomously; money/settlement/arming gated.
5. **Single master authority.** All six control planes report to Benjii Prime.

## Reuse map (build on existing, do not duplicate)

| V777 concept | Backed by existing asset |
|---|---|
| Nervous system | `meshCore` (KoreMesh + Quantum Satellite Mesh) |
| Eventing | `eventingSurfaces` (Service Bus, Event Hub, Event Grid, Kafka, SignalR, Graph) |
| Persistence/memory | `persistenceFabric` (VectorMesh, Redis, Postgres, Cosmos, Data Fabric) |
| MCP mesh | `.vscode/mcp.json` + `infra/mcp-watchdog/mcp-servers.json` |
| Registry generation | `Scripts/generate_agent_registry.py` → `infra/agent-registry/agents.yaml` |
| Control planes | `controlPlanes` + `orchestrators.benjii-prime` |
| Gate | runbook-executor + PNR preflight |
