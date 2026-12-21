# 05 — Communication Architecture

This is the operative specification of the 20 communication patterns, the qualities
every path must satisfy, and the redundancy ladder that guarantees delivery.

## Cross-cutting qualities (QoS) — apply to every path

| Quality | Implementation |
|---|---|
| Bidirectional | Every channel declares inbound + outbound legs |
| Acknowledged | Send awaits ack; no fire-and-forget |
| Retriable | Exponential backoff, 8 attempts, base 200 ms / max 30 s, jitter |
| Deduplicated | `(messageId, correlationId)`, 600 s window |
| Idempotent | `idempotencyKey` per logical operation |
| Encrypted | mTLS min TLS 1.3 in transit; KV-managed keys |
| Observable | OTel span + `correlationId` + `causationId` on every hop |
| Correlation-aware | Envelope propagates correlation/causation end-to-end |

## The 20 patterns

| # | Pattern | Primary | Fallbacks |
|---|---|---|---|
| 1 | Agent-to-Agent | mcp | servicebus, signalr |
| 2 | Agent-to-Fleet query | mcp | grpc, servicebus |
| 3 | Fleet-to-Agent routing | mcp | servicebus, signalr |
| 4 | Fleet-to-Fleet | grpc | servicebus, eventhub |
| 5 | Teams Channel | graph | servicebus, signalr |
| 6 | Teams Chat | graph | servicebus |
| 7 | Adaptive Card | graph | signalr |
| 8 | Email | graph | servicebus |
| 9 | Notification | signalr | graph, servicebus |
| 10 | Service Bus | servicebus | eventhub |
| 11 | Event Hub | eventhub | servicebus |
| 12 | Event Grid | eventgrid | servicebus |
| 13 | Kafka | kafka | eventhub |
| 14 | Graph | graph | servicebus |
| 15 | MCP | mcp | grpc, https |
| 16 | gRPC | grpc | https |
| 17 | REST | https | grpc |
| 18 | Webhook | https | eventgrid, servicebus |
| 19 | SignalR | signalr | servicebus |
| 20 | Presence-aware | signalr | servicebus |

Source of truth: `communication-fabric.v777.yaml#communicationPatterns`.

## Redundancy ladder

```mermaid
flowchart LR
  P[Primary: Teams/Graph] -->|fail| S[Secondary: Service Bus]
  S -->|fail| T[Tertiary: Event Hub]
  T -->|fail| Q[Quaternary: Event Grid]
  Q -->|exhausted| DL[(Dead-letter + korenet-infrastructure-errors)]
```

A logical message is considered delivered once **any** tier acks it. The sender records
the winning tier in the envelope (`tier`) for observability. Only when all four tiers are
exhausted does the message dead-letter, with a mandatory `reason`.

## Transport protocols (wire level)

| Transport | Role | TLS posture |
|---|---|---|
| grpc | Low-latency RPC (settlement, orchestrator, MCP streaming) | mTLS required |
| http2 | Multiplexed HTTP/2 | mTLS required |
| https | Default public + service API | Required (TLS 1.3) |
| s2s | Server-to-server mesh hop | mTLS required, client cert |
| http | Legacy | Tunnel-only, never public |
| sftp | Bank/counterparty file exchange | SSH-encrypted |

## Hubs and the bridge

Every path is wired to the mandatory hubs (`communication-fabric.v777.yaml#hubs`):
Teams, Graph, Service Bus, Event Hub, Event Grid, Kafka, Redis Streams, KoreMessaging,
KoreRouter, KoreMesh, MCP Mesh, Unified Memory Mesh.

The **Teams ↔ Service Bus bridge** performs the two-way channel/topic sync
(`k8s/teams-integration-bridge.yaml`). Inbound Teams posts arrive via
`korenet-graph-events`; outbound events post through `msgraph_postTeamsMessage`.

## Worked example — a settlement exception surfaced to Teams

1. Reconciler emits `settlement.exception.detected` (envelope with correlationId).
2. Primary (Graph→Teams "Settlement Operations") posts an Adaptive Card.
3. In parallel, secondary (Service Bus `korenet-settlement-errors`) persists for consumers.
4. The Scribe consumes the topic (peek-lock), anchors an audit record, `complete`s.
5. If Graph is unavailable, the card is reconstructed from the topic by the bridge once
   Graph recovers — the human sees it either way. No message is lost.
