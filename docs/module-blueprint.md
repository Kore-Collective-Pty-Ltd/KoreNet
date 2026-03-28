# KoreNet Module Blueprint

## Architecture Overview

KoreNet modules follow **Onion/Clean Architecture** with four distinct layers:

```
┌──────────────────────────────────────────┐
│              Integration                  │  External adapters, Service Bus, HTTP clients
├──────────────────────────────────────────┤
│              Infrastructure               │  EF Core, Repositories, Outbox, Workers
├──────────────────────────────────────────┤
│              Application                  │  Use cases, Services, Validators
├──────────────────────────────────────────┤
│              Core (Domain)                │  Entities, Value Objects, Events, Interfaces
└──────────────────────────────────────────┘
```

**Dependency Rule**: Inner layers NEVER depend on outer layers. Dependencies flow inward only.

## Creating a New Module

### 1. Directory Structure

```
src/modules/KoreNet.{ModuleName}/
├── KoreNet.{ModuleName}.Core/
│   ├── Entities/           # Aggregate roots, entities
│   ├── Enums/              # Domain enumerations
│   ├── Events/             # Domain events
│   ├── Interfaces/         # Repository & service contracts
│   └── ValueObjects/       # Value objects (Money, BankAccount, etc.)
├── KoreNet.{ModuleName}.Application/
│   ├── Commands/           # Write operations
│   ├── Queries/            # Read operations
│   ├── Services/           # Application services
│   └── Validators/         # FluentValidation validators
├── KoreNet.{ModuleName}.Infrastructure/
│   ├── Extensions/         # DI registration
│   ├── Outbox/             # Outbox processor
│   ├── Persistence/
│   │   ├── Configurations/ # EF Core entity configurations
│   │   ├── Migrations/     # EF Core migrations
│   │   └── Repositories/   # Repository implementations
│   └── Workers/            # Background services
├── KoreNet.{ModuleName}.Integration/
│   ├── Bankserv/           # External adapter (example)
│   ├── Extensions/         # DI registration
│   └── ServiceBus/         # Azure Service Bus pub/sub
└── KoreNet.{ModuleName}.Tests/
    └── Domain/             # Domain logic tests
```

### 2. Project References

```
Core         → (no project references, only shared abstractions)
Application  → Core
Infrastructure → Core, Application, KoreNet.Persistence.Postgres
Integration  → Core, Infrastructure
Tests        → All layers
```

### 3. Allowed Dependencies

| Layer          | Allowed NuGet Packages                                      |
|----------------|-------------------------------------------------------------|
| Core           | (none beyond .NET BCL)                                      |
| Application    | FluentValidation, Microsoft.Extensions.Logging.Abstractions |
| Infrastructure | EF Core, Npgsql, Microsoft.Extensions.Hosting               |
| Integration    | Azure.Messaging.ServiceBus, System.Text.Json, Polly         |

## Persistence Standards

### Database
- **PostgreSQL (Azure Flexible Server)** — the ONLY relational store
- Zero SQL Server, RabbitMQ, or self-hosted Redis dependencies
- Use **Azure Service Bus** for messaging
- Use **Azure Redis Cache** for caching (if needed)

### Schema
- Schema name per module: `{module_name}` (e.g., `payments_sa`)
- **snake_case** naming convention for all tables and columns
- `tenant_id UUID NOT NULL` on every business table
- `created_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- `created_by TEXT NOT NULL`
- `updated_at TIMESTAMPTZ`
- `updated_by TEXT`
- Money fields: `numeric(19,4)` precision
- Primary keys: `UUID` (external/shared) or `bigint identity` (internal only)

### Indexes
Required indexes per business table:
- `tenant_id`
- Any external reference (UETR, external_reference, kore_id)
- Status/state columns used in queries

### Append-Only Tables
These tables MUST be append-only (no UPDATE/DELETE):
- `compliance_events`
- `visibility_state_log`
- `clearing_confirmations`
- `outbox_messages`

Enforced via `SaveChanges()` override in DbContext.

## Adding EF Core Migrations

```bash
cd src/modules/KoreNet.{ModuleName}/KoreNet.{ModuleName}.Infrastructure

dotnet ef migrations add InitialCreate \
  --context {ModuleName}DbContext \
  --startup-project ../../../KoreNet.API/KoreNet.API.csproj \
  --output-dir Persistence/Migrations

dotnet ef database update \
  --context {ModuleName}DbContext \
  --startup-project ../../../KoreNet.API/KoreNet.API.csproj
```

## Transactional Outbox Pattern

### How It Works
1. Domain event raised during aggregate operation
2. Event serialized and saved to `outbox_messages` table in SAME database transaction
3. `OutboxProcessorWorker` polls for pending messages
4. Worker publishes to Azure Service Bus
5. Message marked as `Dispatched` (append status, never delete)

### Outbox Table Schema
```sql
CREATE TABLE {schema}.outbox_messages (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    correlation_id TEXT,
    status TEXT NOT NULL DEFAULT 'Pending',
    retry_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    dispatched_at TIMESTAMPTZ,
    error TEXT
);
```

## Azure Service Bus Integration

### Publishing
- Use `IOutboxMessagePublisher` interface
- Publisher reads from outbox, sends to topic
- Topics per module: `{module}-transactions`, `{module}-settlement`, etc.

### Consuming
- `BackgroundService` creates `ServiceBusProcessor` per topic/subscription
- Idempotency enforced via `idempotency_keys` table
- Dead-letter after max delivery attempts
- Retry with exponential backoff

### Adding a New Handler
1. Add topic/subscription pair in `ExecuteAsync`
2. Add case in `HandleMessageByTypeAsync`
3. Register any required services in DI

## Helm Deployment

### Chart Structure
```
Infrastructure/helm/korenet-umbrella/charts/{module-name}/
├── Chart.yaml
├── values.yaml
└── templates/
    ├── _helpers.tpl
    ├── deployment.yaml
    ├── service.yaml
    ├── ingress.yaml
    ├── secretproviderclass.yaml
    └── serviceaccount.yaml
```

### Key Vault Integration
Secrets injected via **CSI SecretProviderClass + Workload Identity**:
- PostgreSQL connection string
- Azure Service Bus connection string
- External API keys (e.g., Bankserv)

**No secrets committed to repo. Ever.**

### Adding to Umbrella Chart
1. Create chart in `charts/{module-name}/`
2. Add dependency to `Chart.yaml`:
   ```yaml
   - name: {module-name}
     version: 77777.7.7
     repository: "file://./charts/{module-name}"
     condition: {module-name}.enabled
   ```
3. Add configuration to `values.yaml`:
   ```yaml
   {module-name}:
     enabled: true
   ```

### Health Checks
- Liveness: `/health/live` — basic process alive check
- Readiness: `/health/ready` — DB connectivity, Service Bus connectivity
- Startup: `/health/live` with higher failure threshold

## Visibility State Pipeline

Funds MUST NOT be marked as credited/posted/available until PASA rails have crossed the node desk.

```
NOT_VISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE
```

| Transition | Condition |
|---|---|
| NOT_VISIBLE → VISIBLE | Transaction received and validated |
| VISIBLE → DEPENDABLE | Compliance checks passed (AML/KYC) |
| DEPENDABLE → AVAILABLE | PASA rail settlement confirmed at node desk |
| AVAILABLE → SPENDABLE | Final clearing cycle complete |

**Hold states** block advancement:
- `FraudPending`, `AmlHold`, `InternalReview`, `SettlementOnly`, `LedgerPremerge`, `TreasuryRestriction`

## Escalation Tiers

| Tier | SLA Window | Label | Action |
|---|---|---|---|
| T1 | 24h | Observation | Monitor and log |
| T2 | 48h | Technical Nudge | Automated retry + ops notification |
| T3 | 72h | Ops Escalation | Operations team intervention |
| T4 | 96h | Compliance Notice | Compliance officer notification |
| T5 | 120h | Executive Notice | Executive management notification |
| T6 | 168h | Regulatory Readiness | Human gate — manual approval required |

T6 requires `bryan@korenet.cloud` approval. No delegation. No auto-resolve.

## Observability

### Structured Logging
- All log entries include `CorrelationId`, `TenantId`, `TransactionId`
- Use `ILogger<T>` with structured parameters
- Application Insights for telemetry

### Correlation IDs
- Propagated via `AsyncLocal<T>` through `ITenantContextAccessor`
- Set at API boundary, flows through all layers

## Version
All modules: version **77777.7.7**, .NET **9.0**, image tag **77777.7.7**
