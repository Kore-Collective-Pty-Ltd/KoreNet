# Event Transport & Outbox Publisher (§51)

The egress half of the lifecycle event outbox. The outbox
(`audit.lifecycle_events`, feature `lifecycle-events`) records canonical
events transactionally with state changes; this layer **drains** them — real
Service Bus publication in production, an opt-in durable journal in dev —
with an audit-grade delivery record per attempt.

## Spec → code map

| Concern | File |
|---|---|
| Transport contract + implementations | `Services/EventTransport.cs` — `IEventTransport`, `ServiceBusEventTransport`, `JournalEventTransport`, `EventTransportFactory` |
| Drain worker (auto-registered `IHostedService`) | `Services/OutboxPublisherService.cs` |
| Delivery journal entity (`audit.event_deliveries`) | `Entities/EventDeliveryEntities.cs` |
| Failure feedback (pending→retry→failed ceiling) | `Services/LifecycleEventService.cs` — `MarkPublishFailedAsync`, `FailedCountAsync` |
| Read surface `api/event-transport/*` | `Controllers/EventTransportController.cs`, `Services/EventDeliveryQueryService.cs` |
| MSSQL schema | `sql/044_event_transport.sql` |
| Tests | `UniversalOnboarding.Module.Tests/EventTransportTests.cs` |

## Configuration

| Key | Default | Meaning |
|---|---|---|
| `EventTransport:Provider` | — | `servicebus` (production) or `journal` (dev). **Unset = fail closed**: the worker idles, events stay `pending`. |
| `EventTransport:ServiceBusConnectionString` | falls back to `MessageBus__ServiceBusConnectionString` | Broker connection (estate convention) |
| `EventTransport:TopicName` | `onboarding.lifecycle.v1` | Destination topic |
| `EventTransport:PollIntervalSeconds` | `5` | Drain cadence |
| `EventTransport:BatchSize` | `50` | FIFO claim size (max 500) |
| `EventTransport:MaxAttempts` | `10` | Retry ceiling → `failed` (poison) |

## Semantics

- `ServiceBusEventTransport` maps each event to a `ServiceBusMessage`:
  body = canonical payload, `Subject` = event type, `MessageId` =
  `evt-{id}-{attempt}`, `CorrelationId` preserved, kind/onboarding/tenant as
  application properties.
- Claim marks the outbox row `published` optimistically; a send failure
  resets it to `pending` until `MaxAttempts`, then `failed` — the
  poison-message signal.
- Every attempt — SENT, JOURNALED or FAILED — writes an
  `audit.event_deliveries` row: transport, destination, broker message id,
  error. The journal is the egress proof.
- `journal` provider is honest dev mode: deliveries are marked `JOURNALED`,
  never `SENT` — nothing pretends to have left the process.
