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

The decorator inspects the envelope type once per type (cached) and picks
the first populated field from (order matches
`Common.Fabric/Messaging/EventHubMirroringMessageBus.cs:119-123`):

1. `Uetr` (or `UETR` casing alias) — SWIFT / ISO 20022 end-to-end tracking.
2. `UniqueTransactionIdentifier` — payment-mirror UTI.
3. `TransactionHash` — blockchain-anchored bridge events.
4. `TrancheId` — tranche-scoped settlement events.
5. `CustomerKoreId` — KoreID of the customer on payment events.
6. `KoreId` — any identity-keyed event.
7. `AgentId` — agent-fleet / training events.

If none are present the decorator falls back to the topic name (safe
default, concentrates load but never throws).

This keeps ordering guarantees on a per-entity basis: all events for one
UETR or one KoreID land on the same Event Hub partition, which is what
downstream replay / analytics expects.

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
Hub. A Event Hub publish failure is:

1. Logged to `ILogger<EventHubMirroringMessageBus>`.
2. Audited (scoped resolution of `IAuditTrail` via `IServiceScopeFactory`).
3. **Swallowed** — never re-thrown into the caller.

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
