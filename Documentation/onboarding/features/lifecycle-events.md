# Lifecycle Event Outbox (§51)

Canonical lifecycle events are written transactionally to `audit.lifecycle_events`
with the state change that produced them. A Service Bus publisher adapter drains
pending rows to topic `onboarding.lifecycle.v1` — the outbox is the durable
handoff, the module never sends directly.

## Spec → code map

| Spec element | Implementation |
|---|---|
| Canonical event set | `Engines/LifecycleEvents.cs` — `LifecycleEvents.All` (27 names), `ActivationForKind(kind)`, `ToOutbox(...)` |
| Outbox table | `audit.lifecycle_events` — `Entities/LifecycleEntities.cs` (`LifecycleEventEntity`), `sql/024_lifecycle_events.sql` |
| Transactional emission | `Services/AuditFabric.cs` — `LogAsync` adds an outbox row in the same save when `action ∈ LifecycleEvents.All` (existing behaviour, not modified) |
| Publish / query / claim | `Services/LifecycleEventService.cs` (`IScopedService`, auto-registered) |
| API surface | `Controllers/LifecycleEventController.cs` — `api/events` |

## Canonical events

| Group | Events |
|---|---|
| Onboarding | `OnboardingStarted`, `TemplateSelected`, `CapabilityResolved`, `ModulesResolved`, `BlueprintGenerated` |
| DSM | `DSMGenerated`, `DSMValidated`, `DSMApproved` |
| Provisioning | `ProvisioningPlanned`, `ProvisioningStarted`, `DatabaseProvisioned`, `ModuleProvisioned` |
| Validation / training | `ValidationPassed`, `TrainingAssigned`, `TrainingCompleted` |
| Activation | `ActivationApproved`, `TenantActivated`, `UserActivated`, `BankActivated`, `CountryActivated`, `KingdomActivated`, `VendorActivated`, `BeneficiaryActivated`, `EntityActivated` |
| Drift | `DriftDetected`, `DriftResolved`, `DriftRequiresApproval` |

`LifecycleEvents.ActivationForKind` maps onboarding kind → activation event
(`USER`→`UserActivated`, `BANK`→`BankActivated`, `COUNTRY`→`CountryActivated`,
`KINGDOM`→`KingdomActivated`, `VENDOR`→`VendorActivated`,
`BENEFICIARY`→`BeneficiaryActivated`, `ENTITY`/`KORENATION_ENTITY`→`EntityActivated`,
default→`TenantActivated`).

## Row shape (`audit.lifecycle_events`)

`id` (bigint identity PK), `event_type`, `onboarding_id`, `tenant_id`,
`correlation_id` (mandatory), `payload_json`, `occurred_at`,
`publish_status` ∈ `pending|published|failed`, `published_at`, `attempts`.
Indexes: `(publish_status, occurred_at)` drain index, `(onboarding_id, occurred_at)`.

## Service surface

| Method | Behaviour |
|---|---|
| `PublishAsync(eventType, onboardingId, tenantId, correlationId, payload)` | Validates against `LifecycleEvents.All` — unknown/empty → `ArgumentException`; correlation id mandatory. Inserts pending row, audits `LifecycleEventPublished`. |
| `QueryAsync(onboardingId?, eventType?, status?, take=100)` | Composable filters, newest first, take bounded to 500. |
| `GetAsync(id)` | Single row by identity id. |
| `PendingCountAsync()` | Backlog gauge. |
| `TypesAsync()` | Canonical catalogue, sorted. |
| `ClaimBatchAsync(take, actor)` | FIFO claim (occurred_at, id): pending → `published`, `published_at=utcnow`, `attempts+1`. Audits `LifecycleOutboxClaimed` under an `EVT-` correlation id. |

## API

| Route | Handler |
|---|---|
| `GET api/events?onboardingId=&eventType=&status=&take=` | `QueryAsync` |
| `GET api/events/{id}` | `GetAsync` (long-constrained route) |
| `GET api/events/pending/count` | `PendingCountAsync` → `{ pending }` |
| `GET api/events/types` | `TypesAsync` |

## Service Bus adapter boundary

`ClaimBatchAsync` is the **drain seam** — it marks and reads; it deliberately
does **not** send. A publisher worker/adapter is expected to:

1. Call `ClaimBatchAsync(take, actor)` to atomically mark-and-read the oldest
   pending batch.
2. Send each row's `payload_json` to Service Bus topic `onboarding.lifecycle.v1`.
3. On send failure, reset the row to `pending` for retry, or mark `failed`
   once `attempts` is exhausted — `attempts` is the poison-message signal.

There is no HTTP endpoint for claiming; the adapter is a process-side consumer
of the scoped service, keeping the send path honest (no fake-send surface).
