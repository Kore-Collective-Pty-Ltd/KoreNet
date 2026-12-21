# KoreNet Control-Plane Event Hub Fan-Out Topology

**Scope:** everything that calls `IMessageBus.PublishAsync` across the
KoreNet ecosystem.
**Decorator:** `Common.Fabric.Messaging.EventHubMirroringMessageBus`
(introduced in PR #4430; KoreBridge participation fixed in this PR).

## 1. What is in the fan-out

The decorator applies to **every module that injects `IMessageBus` and was
registered via `AddCommonFabric`**. Because `IMessageBus` is the canonical
messaging interface across KoreNet, this single DI registration reaches
every control-plane service.

| Tier | Modules | Topics fanned out |
| --- | --- | --- |
| **Payment** | KorePaymentMirror.Module, KorePulse.Module, KoreRouter.Module, KoreValues.Module | `settlement-events`, `payment-mirror-events`, `kore-pulse-events`, `kore-router-events` |
| **Bank rails** | Common.Fabric.BankConnectors (ABSA, FNB, Standard Bank, Nedbank, Capitec, Investec), SARB.NPS.Adapter, SWIFT.MT.Adapter, ISO20022.Adapter | `korenet-payment-errors`, `correspondent-events`, `sa-bank-rail-events`, `swift-rail-events` |
| **Control plane** | KORS.GoLive.Module, GBCC.Module, Sentinel.Module, Watchdog.Module, KoreNet.API | `enforcement-events`, `gbcc-events`, `sentinel-events`, `watchdog-events`, `kors-events`, `control-plane-events` |
| **Vaults + ledger** | KoreVault.Module, KoreSafe.Module, LedgerLayers (SLT/BEL/DLT/APO/MASS), KoreChain.Validators | `vault-operations`, `ledger-layer-events`, `korenet-topology-sync`, `korenet-nostro-sync` |
| **Compliance** | Common.Fabric.Compliance, OFAC/UN/EU screening, SARB compliance, travel rule envelope, EDD | `compliance-events`, `security-events`, `regulatory-events` |
| **Integrations** | StripeWebhook.Module, Wise.Integration, OKX.Rail, OVEX.Rail, Vale.Bridge | `stripe-events`, `wise-events`, `okx-events`, `ovex-events`, `vale-bridge-events` |
| **Comms** | Teams.Integration.Module, MSTeamsNotification.Module, KoreNet.Teams, SignalR hubs | `broadcast-events`, `teams-events`, `signalr-fanout-events` |
| **Agent fleet** | AgentFleet.Module, Persona.Module, Quest.Module, KoreMeshAgents | `agent-fleet-events`, `agent-training-events`, `persona-events` |
| **Bridge (this PR)** | KoreBridge.Module, BitcoinFiatBridgeRelayService | `korechain-bridge-events`, `blockchain-anchoring-events`, `cross-chain-orchestration-events` |
| **Infrastructure** | Common.Fabric.Services, OmniView.Module, LiquidityCard.Module, KoreExchange.Module, KCSA.Module, KoreSwiftNet.Module | `korenet-infrastructure-errors`, `omni-view-events`, `liquidity-card-events`, `kore-exchange-events` |

Every topic above is mirrored to an Event Hub of the same name (identity
map) unless overridden by `KoreNet:EventHub:TopicToEventHub`.

## 2. Partition key extraction

The decorator caches, *per envelope CLR type*, the ordered list of
candidate partition-key properties that exist on the type (see
`ResolvePartitionKeyProperties` in
`Common.Fabric/Messaging/EventHubMirroringMessageBus.cs:178-189`). The
reflection scan runs exactly once per type the process ever publishes.

Per **message** (see `ExtractPartitionKey` at
`EventHubMirroringMessageBus.cs:158-176`), the decorator then iterates
that cached list and returns the first value that is not null / not
whitespace.

Candidate priority (matches the array at
`EventHubMirroringMessageBus.cs:120-124`):

1. `Uetr` (or `UETR` casing alias) — SWIFT / ISO 20022 end-to-end tracking.
2. `UniqueTransactionIdentifier` — payment-mirror UTI.
3. `TransactionHash` — blockchain-anchored bridge events.
4. `TrancheId` — tranche-scoped settlement events.
5. `CustomerKoreId` — KoreID of the customer on payment events.
6. `KoreId` — any identity-keyed event.
7. `AgentId` — agent-fleet / training events.

**Semantic:** a multi-candidate envelope (e.g. a settlement event with
an optional `Uetr` and a stable `TrancheId`) is safe — instances with
`Uetr == null` automatically fall through to `TrancheId` for partition
assignment and retain per-tranche ordering on the hub, rather than
collapsing onto a single hash of the topic name.

**Fallback:** if every candidate that exists on the type is null or
whitespace on a given message (or if no candidate property exists at
all), the decorator returns null → caller uses the topic name as
partition key. This concentrates same-topic events on one partition but
never throws.

**Hot-path cost:** the reflection scan per-type is amortised to one-off;
per-message cost is a short loop over already-resolved
`PropertyInfo[]` plus a null/whitespace check on each value until one is
populated. For single-candidate envelopes (the common case) that is one
`GetValue` call plus one string check.

## 3. Sink asymmetry (plaintext vs encrypted)

| Sink | Payload format | Consumer authz |
| --- | --- | --- |
| Service Bus | Encrypted via `IEncryptionService.EncryptAsync` (regulatory compliance envelope) | Consumer decrypts via its own `IEncryptionService`; requires Key Vault access. |
| Event Hub (mirror) | Plaintext JSON of the envelope | Consumer reads via Azure RBAC `Azure Event Hubs Data Receiver` scoped to the consumer group. |

Event Hub is namespace-secured:

* Managed identity (`DefaultAzureCredential`) — no shared-access key leakage.
* Consumer group RBAC scoped to specific hubs per workload.
* Egress restricted to the KoreNet AKS NAT IP.

## 4. Fail-open contract

The decorator publishes to the inner `IMessageBus` first, then to Event
Hub. A Event Hub publish failure is handled in two layers:

**Layer 1 — `KoreEventHubPublisher` (singleton producer).** On any
`EventHubProducerClient.SendAsync` throw the publisher:

1. Logs to `ILogger<KoreEventHubPublisher>`.
2. Audits via `IAuditTrail`, resolved inside a short-lived scope obtained
   from `IServiceScopeFactory` (captive-dependency-safe, fixed in
   PR #4430). See `Common.Fabric/Messaging/KoreEventHubPublisher.cs`.
3. Swallows the exception when `KoreNet:EventHub:SwallowPublishFailures`
   is `true` (default) — `SendAsync` completes normally (it returns
   `Task`, so there is no boolean signal; callers only observe whether
   the task faulted). When the flag is `false`, the exception is
   rethrown and the caller sees a faulted task.

**Layer 2 — `EventHubMirroringMessageBus` (scoped decorator).** As
defence-in-depth, the decorator's `catch` block at
`EventHubMirroringMessageBus.cs:60-69` also catches any unexpected
exception that escapes layer 1 and:

1. Logs to `ILogger<EventHubMirroringMessageBus>`.
2. **Swallows** — never re-thrown into the caller.

The decorator itself does **not** inject `IAuditTrail` or
`IServiceScopeFactory` — its role is purely to shield the caller's
business path from stream-sink errors; the audit write is the
publisher's responsibility (layer 1) so the audit record captures the
original Azure SDK exception with full partition/hub context.

Rationale: the authoritative Service Bus publish has already completed by
the time the Event Hub publish is attempted, so the caller's business
outcome is preserved even during Event Hub outages. Only the secondary
analytics / replay path is lost, and it is designed to be recoverable via
Service Bus replay.

`KoreNet:EventHub:SwallowPublishFailures=false` inverts this contract and
is only used in the xunit harness to assert failure paths.

## 5. Flag-gated rollout

`KoreNet:EventHub:Enabled` is a **restart-required DI flag**. Flipping it
at runtime does not toggle behaviour; the DI container is built once per
process. Operations flip the flag in Azure App Configuration, then roll
the control-plane deployments so the decorator wires in on next start.

## 6. Observability dashboard

Per Event Hub:

* Publish rate (`log.EventHub.mirror.publish`)
* Failure rate (`log.EventHub.mirror.failure`)
* Partition-key cardinality (to detect hotspot envelopes)
* Payload size percentiles (p50 / p95 / p99)
* Envelope-type histogram (which orchestrators emit most)

Correlate with Service Bus publish metrics to detect Event Hub loss and
trigger recovery via Service Bus DLQ replay.

## 7. Coupling to Scope B part 2

The agent fleet trainer consumes `agent-training-events` and
`persona-events` from Event Hub directly (it does not need the encrypted
Service Bus path). The M365 Copilot declarative-agent packs subscribe to
Event Hub consumer groups per persona. Each persona's Teams bot manifest
is also updated to point at the Event Hub-backed fan-out so bidirectional
Teams ↔ agent traffic lands on the same canonical topics.
