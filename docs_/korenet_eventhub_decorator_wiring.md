# KoreNet Event Hub Decorator Wiring

**Scope:** Common.Fabric / KoreBridge.Module
**Depends on:** PR #4430 (`EventHubMirroringMessageBus` decorator introduced in Common.Fabric)
**Follow-up fix:** KoreBridge scoped `IMessageBus` + decorator participation

## 1. Why the decorator exists

Azure Event Hubs is KoreNet's **secondary, read-oriented** fan-out sink for the
control plane:

* **Authoritative sink (unchanged):** Azure Service Bus topic via
  `Common.Fabric.Messaging.MessageBus`. Every mint / burn / settle / escalate
  hot path remains gated on this publish succeeding. Payloads go through
  `IEncryptionService.EncryptAsync` so regulatory compliance envelopes are
  encrypted at rest on the bus.
* **Secondary sink (new):** Azure Event Hubs namespace
  `korenet-eventhub-ns`. Downstream consumers are stream analytics, Kusto
  (Azure Data Explorer) ingestion, fleet replay, and the forthcoming agent
  fleet trainer. These consumers need **partition-key preserving, plaintext
  JSON** to be queryable — they don't have access to the encryption-service
  key material that Service Bus consumers do.

The decorator (`Common.Fabric.Messaging.EventHubMirroringMessageBus`) wraps the
canonical `IMessageBus` so that one DI registration change wires the entire
control plane — GBCC, Sentinel, Watchdog, KORS, API, Ops, Payment Mirror,
Correspondent, Cards, Blockchain, Notification, Settlement, Vaults, Stripe,
Wise, Teams, Agent Fleet — into the Event Hub fan-out without a single
per-service code change.

## 2. DI wiring contract

`Common.Fabric.DependencyInjection.AddCommonFabric` is the **single
registration site** for `IMessageBus`.

```csharp
services.Configure<KoreEventHubOptions>(config.GetSection("KoreNet:EventHub"));
var eventHubEnabled = config.GetSection("KoreNet:EventHub")
    .GetValue<bool>("Enabled");

if (eventHubEnabled)
{
    services.AddSingleton<IKoreEventHubPublisher, KoreEventHubPublisher>();
    services.AddScoped<MessageBus>();
    services.AddScoped<IMessageBus>(sp => new EventHubMirroringMessageBus(
        sp.GetRequiredService<MessageBus>(),
        sp.GetRequiredService<IKoreEventHubPublisher>(),
        sp.GetRequiredService<ILogger<EventHubMirroringMessageBus>>()));
}
else
{
    services.AddSingleton<IKoreEventHubPublisher, NoopKoreEventHubPublisher>();
    services.AddScoped<IMessageBus, MessageBus>();
}
```

**Lifetime rules:**

| Service | Lifetime | Why |
| --- | --- | --- |
| `IKoreEventHubPublisher` | Singleton | Holds the per-hub `ConcurrentDictionary<string, Lazy<EventHubProducerClient>>`. The AMQP connection pool must be shared across scopes. |
| `MessageBus` (concrete) | Scoped | So the decorator factory can resolve a request-bound Service Bus sender. |
| `IMessageBus` | Scoped (plain or decorated) | Everything in the control plane takes `IMessageBus` as a scoped dependency. |

**Captive-dependency rule:** the singleton `KoreEventHubPublisher` takes
`IServiceScopeFactory` (never `IAuditTrail` directly); audit is resolved
inside a short-lived scope only on the failure path, matching the
`PaymentMirrorEventPublisher` pattern we fixed on PR #4428.

## 3. The KoreBridge regression the follow-up fix prevents

Before: `KoreBridge.Module/Program.cs` called `AddCommonFabric` then
**re-registered `IMessageBus` as a singleton** built from a hand-rolled
`MessageBus` factory. Two problems:

1. **Decorator bypass.** Last-registration-wins is how
   `Microsoft.Extensions.DependencyInjection` resolves `GetRequiredService<T>()`.
   KoreBridge's late `AddSingleton<IMessageBus>` shadowed the decorator
   produced by `AddCommonFabric`, so KoreBridge was silently excluded from
   the Event Hub fan-out even when `KoreNet:EventHub:Enabled=true`.
2. **Captive dependency.** The singleton's factory resolved scoped
   dependencies (`IEncryptionService`, `IAuditTrail`,
   `IRegulatoryComplianceService`) directly from the root `sp`, which is the
   same anti-pattern Devin Review flagged on
   `PaymentMirrorEventPublisher` in #4428 and `KoreEventHubPublisher`
   earlier in #4430.

After: KoreBridge deletes the override. `AddCommonFabric`'s scoped
registration stands and the decorator applies uniformly across every module
that calls `AddCommonFabric`.

## 4. Regression tests (Common.Fabric.Tests/Messaging)

`EventHubDecoratorRegistrationTests` guards the DI contract without standing
up the full transitive service graph by inspecting `ServiceDescriptor`s
directly. The last descriptor registered for `IMessageBus` after
`AddCommonFabric` runs must be:

* `KoreNet:EventHub:Enabled=false` — `Lifetime=Scoped`,
  `ImplementationType=MessageBus`, `ImplementationFactory=null`
* `KoreNet:EventHub:Enabled=true` — `Lifetime=Scoped`,
  `ImplementationType=null`, `ImplementationFactory!=null` (i.e. the
  decorator factory)

If a future edit re-introduces a late override of `IMessageBus` in any
module's `Program.cs`, these assertions fail.

`EventHubMirroringMessageBusTests` separately guards the runtime contract:

* Disabled EventHub — inner publish called exactly once.
* Enabled EventHub — inner publish called and mirrored send records the
  partition key extracted from the canonical envelope (Uetr, CustomerKoreId,
  UniqueTransactionIdentifier, TransactionHash, TrancheId, KoreId, AgentId).
* Throwing EventHub — inner publish still completes successfully
  (fail-open semantics on the mirror sink).
* Vault / security channels — canonical Service Bus publish still fires
  even when the Event Hub mirror is active; compliance envelopes are not
  stripped.

## 5. Observability

Each Event Hub mirror publish records:

* `log.EventHub.mirror.publish` — topic, partition-key, envelope type,
  payload byte-length.
* `log.EventHub.mirror.failure` — topic, error class, error message.
  Also posts an audit record to `IAuditTrail` via a scoped resolution.
* `log.EventHub.mirror.disabled` — emitted at publisher construction when
  `KoreNet:EventHub:Enabled=true` but neither `ConnectionString` nor
  `FullyQualifiedNamespace` is configured (partial-arming guard).

## 6. Operational flags

| Key | Default | Meaning |
| --- | --- | --- |
| `KoreNet:EventHub:Enabled` | `false` | **Restart-required** master flag. Gates decorator registration at DI time. |
| `KoreNet:EventHub:ConnectionString` | `null` | Azure Event Hubs connection string; sourced from Key Vault `koreconfigsa/EVENTHUB-CONNECTION-STRING`. |
| `KoreNet:EventHub:FullyQualifiedNamespace` | `null` | AAD-auth alternative; uses `DefaultAzureCredential`. |
| `KoreNet:EventHub:TopicToEventHub` | `{}` | Optional map of `IMessageBus` topic → Event Hub name. Identity map if absent. |
| `KoreNet:EventHub:SwallowPublishFailures` | `true` | Fail-open semantics on the mirror sink. Set `false` only in test harnesses. |

## 7. Security posture

**Event Hub payloads are plaintext JSON.** This is deliberate so Kusto /
stream analytics / fleet replay consumers can query on envelope fields
without needing `IEncryptionService`. The compensating control is at the
namespace / transport layer:

* Namespace access is authenticated via managed identity
  (`DefaultAzureCredential`). Shared-access keys live in Key Vault, not
  appsettings.
* Consumer groups are gated per workload via Azure RBAC
  (`Azure Event Hubs Data Receiver` scoped to specific hubs).
* Network reach is restricted to the KoreNet AKS egress IP
  (`4.156.232.176`) or a dedicated OKX-style egress IP for external
  ingestion.

Regulatory compliance envelopes (mint / burn / settle / proceeds / vault
ops / security events) remain **encrypted on Service Bus** — the
authoritative sink. Event Hub sees the same payload in plaintext for
analytics; Service Bus sees the encrypted envelope.

## 8. Rollout

1. Provision `korenet-eventhub-ns` (Azure MFA required).
2. Save connection string to Key Vault `koreconfigsa/EVENTHUB-CONNECTION-STRING`.
3. Flip `KoreNet:EventHub:Enabled=true` in the environment config.
4. Restart control-plane pods to pick up the DI change.
5. Observe `log.EventHub.mirror.publish` volume matches Service Bus publish
   volume across the control-plane topics.
