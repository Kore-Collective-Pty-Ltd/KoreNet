# 03 — Logical Topology

The logical view describes *what talks to what* and *how a message is guaranteed
to arrive*, independent of physical placement.

## Entity classes and their addressability

Every entity is reachable over at least one **primary** and one **fallback** transport.
No entity is reachable over only a single transport (the no-silos invariant).

| Entity class | Primary transport | Fallback transports | Discoverable via |
|---|---|---|---|
| Fleet agent | mcp | servicebus, signalr | fleet-registry, mcp-registry |
| Copilot agent | graph | servicebus | copilot-catalogue |
| Teams agent | graph | servicebus, signalr | teams-catalogue |
| Foundry assistant | mcp | https | foundry-registry |
| Bot Service bot | botframework | graph, signalr | teams-catalogue |
| Agents 365 agent | graph | servicebus | copilot-catalogue |
| Entra agent | https | grpc | api-registry |
| External agent | https | eventgrid, servicebus | api-registry |
| MCP server | mcp | grpc, https | mcp-registry, watchdog |
| Tool / skill | mcp | — (via server) | tool-registry |
| Service / app | grpc | https, servicebus | service-registry |
| Orchestrator | grpc | servicebus | mesh topology `orchestrators` |

## Message envelope (canonical)

Every message on every transport carries the same logical envelope. Transport
adapters map these fields onto native headers (Service Bus application
properties, Graph message metadata, Event Grid event fields, gRPC metadata).

```json
{
  "messageId": "uuid-v4",
  "correlationId": "uuid-v4",
  "causationId": "uuid-v4 | null",
  "idempotencyKey": "deterministic-per-operation",
  "timestampUtc": "ISO-8601",
  "eventType": "domain.subject.verb",
  "source": "entity-key",
  "target": "entity-key | topic | channel | broadcast",
  "severity": "LOW|MEDIUM|HIGH|CRITICAL",
  "tier": "primary|secondary|tertiary|quaternary",
  "lick": { "signature": "...", "timestamp": "...", "nonce": "..." },
  "payload": {}
}
```

## Delivery guarantee state machine

```mermaid
stateDiagram-v2
  [*] --> Published
  Published --> AwaitAck: send(primary)
  AwaitAck --> Acked: ack received
  AwaitAck --> Retry: timeout / nack
  Retry --> AwaitAck: attempt < max (backoff+jitter)
  Retry --> Failover: primary exhausted
  Failover --> AwaitAck: next redundancy tier
  Failover --> DeadLetter: all tiers exhausted
  Acked --> Deduped: within window? drop : deliver
  Deduped --> [*]
  DeadLetter --> [*]: reason -> korenet-infrastructure-errors
```

- **Acknowledged** — no path is fire-and-forget; every send awaits an ack.
- **Retriable** — exponential backoff (base 200 ms, max 30 s, 8 attempts, jitter).
- **Deduplicated** — `(messageId, correlationId)` within a 600 s window.
- **Idempotent** — `idempotencyKey` makes redelivery safe.
- **Fail-closed** — exhaustion dead-letters with a mandatory reason; never silent.

## Channel ↔ Topic two-way sync

```mermaid
flowchart LR
  subgraph Teams
    C1[Compliance & Ops channel]
    C2[Payment Ops channel]
  end
  subgraph ServiceBus
    T1[(sentinel-events)]
    T2[(korenet-payment-errors)]
  end
  C1 <-->|teams-integration-bridge| T1
  C2 <-->|teams-integration-bridge| T2
  GRAPHSUB[korenet-graph-events] --> C1
  GRAPHSUB --> C2
```

The bridge (`k8s/teams-integration-bridge.yaml`) subscribes to `korenet-graph-events`
for inbound Teams posts and republishes to the mapped topic; outbound topic events are
posted to the channel via `msgraph_postTeamsMessage`. Full mapping table lives in
`communication-fabric.v777.yaml#channelTopicMapping`.

## Control-plane logical hierarchy

```mermaid
flowchart TB
  BP[[Benjii Prime — master authority + visibility]]
  MCP2[Master Control Plane] --> BP
  FCP[Fleet Control Plane] --> BP
  SCP[Security Control Plane] --> BP
  DCP[Data Control Plane] --> BP
  ACP[Agent Control Plane] --> BP
  CCP[Communication Control Plane] --> BP
  FCP -.reads.-> FR[(fleet-registry + heartbeats)]
  SCP -.enforces.-> IDN[(KoreID/JWT/LICK/mTLS)]
  DCP -.governs.-> DF[(Data Fabric / lineage)]
  CCP -.owns.-> MAP[(channel<->topic map + QoS)]
```
