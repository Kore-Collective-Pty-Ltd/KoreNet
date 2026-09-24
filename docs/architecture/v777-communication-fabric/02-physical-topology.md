# 02 — Physical Topology

Concrete Azure + AKS placement of the V777 fabric. All values reference existing
production resources; nothing here is hypothetical.

## Azure resources

| Resource | Name / SKU | Role in V777 |
|---|---|---|
| AKS cluster | `akskoreneet` (rg `korenetprod`) | Hosts mesh, agents, MCP fleet, bridges |
| Container Registry | `korenetsacr.azurecr.io` | Agent + MCP + bridge images |
| Service Bus | `korenet-servicebus` (Standard/Premium) | Secondary tier + error/ops topics |
| Service Bus (bond) | `korenet-bond-servicebus` | GBCC/settlement topics |
| Event Hubs | `korenet-eventhub` namespace | Tertiary tier (high-throughput mirror) |
| Event Grid | `eventgrid.korenet.cloud` topic | Quaternary tier (domain events) |
| Azure Cache for Redis | fabric cache tier | Dedup window + session/hot state |
| PostgreSQL Flexible Server | KoreID/registry/ledger | Durable relational (via Workload Identity) |
| Cosmos DB | globally-distributed state | Durable document store |
| Key Vault | fleet KV | App IDs, LICK keys, JWT signing, mTLS CA |
| SignalR Service | real-time hub | Primary push + presence |
| Azure Monitor / App Insights | telemetry sink | OpenTelemetry export |

## AKS namespaces

| Namespace | Workloads |
|---|---|
| `default` | Fleet agents, KoreMesh, MCP servers, KoreNet API, portals, Teams bridge |
| `kore-orch` | KoreOrchestrator |
| `argocd` | GitOps reconciliation of `korenet-umbrella` |

> **GitOps note.** `korenet-umbrella` is managed by ArgoCD Application
> `argocd/korenet-akskoreneet` with a **pinned commit SHA** targetRevision and
> `selfHeal + prune + Force`. Imperative edits to umbrella workloads are auto-reverted.
> V777 cluster changes to umbrella-managed workloads MUST advance the pinned revision
> (high blast radius — never autonomous). The Teams bridge + eventing config here are
> deployed as a **discrete release**, not into the umbrella, to avoid that coupling.

## Physical message flow (primary → quaternary)

```mermaid
flowchart LR
  E[Entity / Agent] -->|OTel span| GW[Common.Fabric envelope]
  GW -->|1 primary| GRAPH[(Graph / Teams)]
  GW -->|2 secondary| SB[(Service Bus)]
  GW -->|3 tertiary| EH[(Event Hub)]
  GW -->|4 quaternary| EG[(Event Grid)]
  SB --> BR[teams-integration-bridge]
  BR --> GRAPH
  GRAPH --> BR
  BR --> SB
  GW --> AI[(App Insights / Prometheus / Grafana / Fabric)]
```

## Network posture

- All server-to-server hops: **mTLS min TLS 1.3, client cert required** (`s2s`).
- Public ingress: HTTPS min TLS 1.3 via ingress + WAF; plain HTTP tunnel-only.
- No `hostNetwork: true`, no `privileged: true`, no `--allow-privileged`.
- Containers: non-root, `readOnlyRootFilesystem` where possible, resource limits set.
