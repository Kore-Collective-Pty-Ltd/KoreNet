# Kore Bank Onboarding & Platform Operations Playbook

**Version**: 7.7.7
**Last Updated**: 2026-02-14
**Owner**: Bryan Maiden (bryan@korechain.cloud)
**Classification**: Internal Operations
**Platform**: KoreNet (korenetsacr.azurecr.io)
**Cluster**: akskoreneet / namespace: korenet
**Database**: korenetprog.postgres.database.azure.com / korenet_fabric

---

## Table of Contents

1. [Onboarding Flows](#1-onboarding-flows)
2. [Rails Assimilation](#2-rails-assimilation)
3. [Credential Policies](#3-credential-policies)
4. [Monitoring](#4-monitoring)
5. [Modules](#5-modules)
6. [Reporting](#6-reporting)
7. [Validation](#7-validation)
8. [Maturity Scoring](#8-maturity-scoring)
9. [Architecture Diagrams](#9-architecture-diagrams)
10. [Security Model](#10-security-model)
11. [Go-Live Gates](#11-go-live-gates)

---

## 1. Onboarding Flows

### External Bank Application

Banks apply via `bank.korenet.cloud` which routes through the Elite Bank portal (`elite-bank` service, image `korenetsacr.azurecr.io/elite-bank:7.7.7`).

**Endpoint**: `POST /api/onboard`

**Intake Schema** (table: `bank_applications`, database: `korenet_fabric`):

| Field | Type | Description |
|-------|------|-------------|
| application_id | varchar(64) | Primary key, UUID |
| institution_name | varchar(256) | Legal institution name |
| institution_type | varchar(64) | bank, fintech, neobank, payment_provider |
| country_code | varchar(8) | ISO 3166-1 alpha-2 |
| regulatory_body | varchar(128) | Primary regulator |
| swift_bic | varchar(16) | SWIFT/BIC code |
| lei_code | varchar(32) | Legal Entity Identifier |
| primary_contact_name | varchar(256) | Primary contact |
| primary_contact_email | varchar(256) | Contact email |
| primary_contact_phone | varchar(32) | Contact phone |
| compliance_officer_name | varchar(256) | Compliance officer |
| compliance_officer_email | varchar(256) | Compliance email |
| requested_rails | jsonb | Requested rail types |
| requested_modules | jsonb | Requested optional modules |
| ip_ranges | jsonb | Declared IP ranges |
| documents | jsonb | Uploaded document references |
| risk_score | decimal(5,2) | Computed risk score |
| validation_status | varchar(32) | pass, manual_review, reject |
| status | varchar(32) | State machine state |
| created_at | timestamptz | Application timestamp |
| updated_at | timestamptz | Last modification |

**State Machine**:

```
draft → submitted → under_review → validated → provisioning → activated
                  ↘ rejected
```

State transitions are enforced server-side. Invalid transitions return HTTP 400.

**Request Requirements**:
- mTLS authentication (optional_no_ca via nginx ingress)
- Signed payload with LICK signature headers (x-lick-sig, x-lick-ts)
- Schema validation against OpenAPI spec
- Idempotency via `idempotency-key` header
- Replay protection via timestamp window validation (5-minute window)

**Response**:
```json
{
  "application_id": "APP-{uuid}",
  "tracking_url": "https://bank.korenet.cloud/status/{application_id}",
  "validation_summary": {
    "dns_check": "pass",
    "email_domain": "pass",
    "sanctions": "pass",
    "registry": "pass",
    "duplicate": "pass",
    "ip_reputation": "pass",
    "document_scan": "pass"
  },
  "status": "submitted"
}
```

### Tenant Provisioning

Once application reaches `validated` status, provisioning begins automatically.

**Endpoint**: `POST /api/tenants/provision`

**Actions**:
1. Create tenant record in `tenant_provisions` table
2. Generate domains: `{bank_slug}.korenet.cloud` (primary), `{bank_slug}admin.korenet.cloud` (admin)
3. Create DNS records via Azure DNS
4. Provision TLS certificates from Azure Key Vault (`korenet-kv`) using wildcard cert
5. Configure nginx ingress rules
6. Create directory listing entry
7. Set up onboarding portals

**Domain Pattern**:
- Primary: `{bank_slug}.korenet.cloud`
- Admin: `{bank_slug}admin.korenet.cloud`
- TLS: Wildcard cert from `korenetcloud` secret

### Admin Review Console

Internal operators review applications at `admin.korenet.cloud` (superadmin-dashboard service).

**Capabilities**:
- View all applications with risk scores
- Filter by status, risk level, institution type
- Approve / Reject / Request additional information
- Full audit trail of all actions
- Approval triggers orchestrator event via Azure Service Bus (`korenet-servicebus.servicebus.windows.net`)

---

## 2. Rails Assimilation

### Rail Types

| Rail Type | Protocol | Use Case |
|-----------|----------|----------|
| API | REST/gRPC | Real-time payment initiation and status |
| MQ | Azure Service Bus | Async message-based settlement |
| File | SFTP/Azure Blob | Batch file processing |
| Host-to-Host | mTLS TCP | Direct bank connectivity |

### Provisioning

**Endpoint**: `POST /api/rails/provision`

**Table**: `rail_provisions` (database: `korenet_fabric`)

Each rail provision includes:

| Capability | Default | Description |
|------------|---------|-------------|
| UIP Propagation | enabled | Universal Instruction Propagation |
| UETR Propagation | enabled | Unique End-to-End Transaction Reference |
| Universal Ledger Mapping | enabled | Cross-ledger transaction mapping |
| Real-time Sync | enabled | Live synchronization |
| Backfill Sync | enabled | Historical data reconciliation |
| Reconciliation | enabled | Automated reconciliation |
| Drift Detection | enabled | Schema/data drift monitoring |
| Replay | enabled | Transaction replay capability |
| Idempotency | enabled | Duplicate prevention |

### Sync Operations

**Endpoints**:
- `POST /api/rails/{railId}/sync` - Trigger real-time sync
- `POST /api/rails/{railId}/backfill` - Trigger backfill sync
- `GET /api/rails/{railId}/drift` - Check drift status
- `POST /api/rails/{railId}/replay` - Replay transactions

**Sync State** (stored as JSONB in `rail_provisions.sync_state`):
```json
{
  "last_sync_cursor": "2026-02-14T09:00:00Z",
  "pending_count": 0,
  "error_count": 0,
  "drift_detected": false
}
```

### Settlement Configuration

**Endpoint**: `POST /api/settlement/configure`

**Table**: `settlement_configurations`

Configurable per rail:
- Settlement windows (open/close times per currency)
- Cutoff times (timezone-aware)
- Currency mappings (ISO 4217 codes)
- Counterparty mappings (BIC/LEI)
- Routing logic (priority, fallback, round-robin)
- Capability flags per counterparty

**Settlement Modes**: `real_time`, `batch`, `hybrid`

---

## 3. Credential Policies

### Initial Admin Creation

When tenant is provisioned, initial admin credentials are created:

**Endpoint**: `POST /api/identity/credentials`

**Table**: `tenant_credentials`

**Credential Types**:

| Type | Details |
|------|---------|
| JWT | RS256, configurable expiry (1 week or 1 year) |
| mTLS | X.509 certificates, stored in Azure Key Vault |
| LICK | HMAC-SHA256 signatures, 4096-bit keys, FIPS 140-3 compliant |

**Admin Email Pattern**: `user@korenet.vip`

### Security Controls

| Control | Configuration |
|---------|---------------|
| MFA | Enabled by default for all tenant admins |
| Device Trust | Enabled, device fingerprint validation |
| IP Allowlist | JSONB array of CIDR ranges |
| JWT Expiry | Configurable: 7 days (standard) or 365 days (service accounts) |
| LICK Key Size | 4096 bits |
| LICK Algorithm | HMAC-SHA256 |
| LICK Hardware Protection | Enabled (Azure Key Vault HSM) |
| LICK FIPS Compliance | 140-3 |

### LICK Signature Headers

All API requests require LICK signature validation:

| Header | Purpose |
|--------|---------|
| `x-lick-sig` | HMAC signature |
| `x-lick-ts` | Timestamp |
| `x-sentinel-trace` | Trace correlation |
| `x-krpt-route` | KRPT routing |
| `idempotency-key` | Idempotency |
| `audit-tags` | Audit metadata |
| `x-lick-variant` | LICK variant identifier |

**Verification Endpoints**:
- Primary: `https://sentinel.korenet.cloud/api/lick/verify`
- Fallback: `https://lick.korenet.cloud/api/verify`
- Sovereign: `https://sovereign.korenet.cloud/api/lick/verify`

---

## 4. Monitoring

### SRE Layer

**Endpoints**:
- `GET /api/monitoring/slos` - List SLO definitions
- `GET /api/monitoring/metrics` - Query metrics snapshots
- `GET /api/monitoring/health/{serviceName}` - Service health
- `GET /api/monitoring/anomalies` - Anomaly detection results

**Tables**:
- `sre_slo_definitions` - SLO targets and current values
- `sre_metrics_snapshots` - Time-series metric recordings

### SLO Configuration

| Metric | Target | Window |
|--------|--------|--------|
| Availability | 99.95% | 30 days |
| Latency P99 | 500ms | 30 days |
| Error Rate | < 0.1% | 30 days |
| Settlement Latency | < 2s | 30 days |

### Dashboards

Deployed via `sre-monitoring` Helm chart (`korenetsacr.azurecr.io/sre-monitoring:7.7.7`):
- Service health overview
- SLO burn rate tracking
- Rail health panels per tenant
- Latency heatmaps
- Error budget consumption
- Anomaly detection alerts

### Alerting

Alerts route to:
- Teams: `<TEAMS_WEBHOOK_URL — injected from Key Vault / GitHub secret>`
- Primary contact: Bryan Maiden (bryan@korechain.cloud)

**Alert Categories**:
- Submission rate anomaly
- Invalid payload spike
- Fraud indicators
- SLO breach
- Rail health degradation

### Sentinel Escalation Integration

Sentinel monitors posted transactions for ACK responses. Non-response triggers 6-tier escalation:

| Tier | Name | SLA |
|------|------|-----|
| 0 | Observation | 24h |
| 1 | Technical Nudge | 48h |
| 2 | Operations Escalation | 72h |
| 3 | Compliance Notice | 120h |
| 4 | Executive Notice | 168h |
| 5 | Regulatory Readiness | Human gate (Bryan only) — mandatory: regulator-facing readiness is an owner-level authority decision; role: sovereign owner; resume automation: never |

Full Sentinel operations documented in `docs/SentinelOpsPlaybook.md`.

---

## 5. Modules

### Module Registry

**Endpoint**: `POST /api/modules/register`

**Table**: `module_registrations`

Modules self-register with the registry and publish heartbeats.

### Available Modules

| Module | Image | Status | Description |
|--------|-------|--------|-------------|
| Liquidity Sentinel | korenetsacr.azurecr.io/korenet/sentinel:7.7.7 | Active | Real-time liquidity monitoring and alerting |
| Treasury Orchestration | korenetsacr.azurecr.io/korenet/treasury:7.7.7 | Active | Treasury operations and fund management |
| Fraud Monitoring | korenetsacr.azurecr.io/korenet/sentinel:7.7.7 | Active | Transaction fraud detection and prevention |
| Reconciliation Engine | korenetsacr.azurecr.io/korenet/settlement-authority:7.7.7 | Active | Cross-ledger reconciliation |
| Risk Monitoring | korenetsacr.azurecr.io/korenet/sentinel:7.7.7 | Active | Risk scoring and threshold monitoring |

### Module Lifecycle

```
registered → deploying → active → degraded → deregistered
                                ↗ healthy
```

### Module Requirements

All modules must:
1. Self-register via `POST /api/modules/register`
2. Publish metrics to `sre_metrics_snapshots` table
3. Log activity with audit hashes
4. Send heartbeats every 30 seconds
5. Expose `/health` endpoint

### Platform Modules (from modules.json)

| Module | Image | Version |
|--------|-------|---------|
| korecard | korenetsacr.azurecr.io/korecard | 7.7.7 |
| korecardgateway | korenetsacr.azurecr.io/korecardgateway | 7.7.7 |
| korevirtualcardmanager | korenetsacr.azurecr.io/korevirtualcardmanager | 7.7.7 |
| cardcorrespondence | korenetsacr.azurecr.io/cardcorrespondence | 7.7.7 |
| korecardorchestrator | korenetsacr.azurecr.io/korecardorchestrator | 7.7.7 |
| sentinel-persona | korenetsacr.azurecr.io/sentinel-persona | 7.7.7 |
| korenet-api | korenetsacr.azurecr.io/korenet/api | 7.7.7 |
| cardportal | korenetsacr.azurecr.io/korenet/cardportal | 7.7.7 |
| uma | korenetsacr.azurecr.io/uma | 7.7.7 |
| sentinel | korenetsacr.azurecr.io/korenet/sentinel | 7.7.7 |
| teams-integration | korenetsacr.azurecr.io/korenet/teams-integration | 7.7.7 |
| koresshdelivery | korenetsacr.azurecr.io/koresshdelivery | 7.7.7 |
| kma | korenetsacr.azurecr.io/korenet/kma | 7.7.7 |
| treasury | korenetsacr.azurecr.io/korenet/treasury | 7.7.7 |
| settlement-authority | korenetsacr.azurecr.io/korenet/settlement-authority | 7.7.7 |
| controlcenter | korenetsacr.azurecr.io/korenet/controlcenter | 7.7.7 |
| gbcc | korenetsacr.azurecr.io/korenet/gbcc | 7.7.7 |
| unify | korenetsacr.azurecr.io/korenet/unify | 7.7.7 |
| verify | korenetsacr.azurecr.io/verify | 7.7.7 |
| international-receptors | korenetsacr.azurecr.io/international-receptors | 7.7.7 |
| customer-portal | korenetsacr.azurecr.io/korenet/customer-portal | 7.7.7 |
| elite-bank | korenetsacr.azurecr.io/elite-bank | 7.7.7 |

---

## 6. Reporting

### Reporting Platform

**Endpoints**:
- `POST /api/reporting/subscriptions` - Create report subscription
- `GET /api/reporting/subscriptions` - List subscriptions
- `POST /api/reporting/generate` - Generate report on demand
- `GET /api/reporting/artifacts` - List generated reports
- `GET /api/reporting/feed` - API feed for programmatic access

**Tables**:
- `report_subscriptions` - Subscription definitions
- `report_artifacts` - Generated report files

### Report Types

| Type | Description | Formats |
|------|-------------|---------|
| settlement_summary | Settlement window summaries | PDF, CSV |
| rail_health | Rail connectivity and sync status | PDF, CSV |
| compliance_audit | Compliance and audit trail | PDF |
| transaction_volume | Transaction volume analytics | PDF, CSV |
| risk_assessment | Risk score trends and alerts | PDF |
| module_status | Module health and metrics | PDF, CSV |

### Scheduling

| Schedule | Cron | Description |
|----------|------|-------------|
| daily | 0 6 * * * | Daily at 06:00 UTC |
| weekly | 0 6 * * 1 | Weekly on Monday |
| monthly | 0 6 1 * * | Monthly on 1st |
| quarterly | 0 6 1 1,4,7,10 * | Quarterly |

### Alerts

Alert conditions trigger notifications via Azure Service Bus to Teams webhook:
- SLO breach
- Risk score threshold exceeded
- Rail sync failure
- Module health degradation
- Settlement cutoff approaching

---

## 7. Validation

### Validation Pipeline

**Endpoint**: `POST /api/onboard` (triggers validation automatically)

**Table**: `bank_application_validations`

| Check | Method | Pass Criteria |
|-------|--------|---------------|
| DNS Domain Ownership | TXT record verification | Valid TXT record found |
| Email Domain Match | MX record lookup | Email domain matches institution domain |
| Sanctions Screening | OFAC/EU/UN list check | No matches found |
| Registry Lookup | LEI/SWIFT registry | Valid registration |
| Duplicate Detection | Application dedup | No existing active application |
| IP Reputation | Threat intelligence feed | Score above threshold |
| Document Scanning | AV scan + MIME validation | Clean, valid format |

### Validation Outcomes

| Result | Action |
|--------|--------|
| `pass` | Application proceeds to `validated` |
| `manual_review` | Application queued for human review — mandatory: ambiguous KYC/onboarding signals are a judgement call the scorer defers on; role: onboarding reviewer; resume automation: only when validation confidence rules expand to cover the ambiguous class — a scoring change, not a workaround |
| `reject` | Application rejected with reason codes |

### Secure Upload

**Supported Formats**: PDF, PEM, CRT, DER, P12
**Security**:
- AV scanning on upload
- MIME type validation (no extension spoofing)
- Encrypted storage in Azure Blob Storage
- Signed URLs with 15-minute expiry
- Retention enforcement per compliance policy (7 years default per KRPT config)

---

## 8. Maturity Scoring

### Rail Maturity Scoring Engine

**Endpoint**: `POST /api/maturity/score`

**Table**: `rail_maturity_scores`

### Scoring Dimensions (7 dimensions, 0-100 each)

| Dimension | Weight | Measures |
|-----------|--------|----------|
| Connectivity | 15% | Uptime, latency, error rate |
| Real-time Capability | 15% | Sync lag, throughput |
| Security | 20% | mTLS, LICK, encryption |
| Sync Reliability | 15% | Reconciliation accuracy, drift |
| Observability | 10% | Metrics coverage, alerting |
| Automation | 15% | Manual intervention rate |
| Resilience | 10% | Failover, replay success |

**Composite Score**: Weighted average of all 7 dimensions (0-100)

### Roadmap Generation

Based on scores, the engine generates upgrade recommendations:

| Category | Score Range | Action Type |
|----------|-------------|-------------|
| Quick Wins | Dimension < 40 | Configuration changes, enable features |
| Medium Upgrades | Dimension 40-70 | Integration improvements, monitoring |
| Architecture Upgrades | Dimension < 30 | Fundamental infrastructure changes |

**Roadmap Endpoint**: `GET /api/maturity/{railId}/roadmap`

**History**: All scores stored with timestamps for trend analysis via `GET /api/maturity/{railId}/history`

---

## 9. Architecture Diagrams

### System Topology

```
                    ┌─────────────────────────────────────────┐
                    │           Azure Front Door / WAF         │
                    │     DDoS Shield + Rate Limiting          │
                    └──────────────┬──────────────────────────┘
                                   │
                    ┌──────────────▼──────────────────────────┐
                    │        nginx Ingress Controller          │
                    │   (akskoreneet / namespace: korenet)     │
                    └──────────────┬──────────────────────────┘
                                   │
         ┌─────────────┬───────────┼───────────┬──────────────┐
         ▼             ▼           ▼           ▼              ▼
  ┌─────────────┐ ┌─────────┐ ┌────────┐ ┌─────────┐ ┌───────────┐
  │ bank.korenet│ │ elite.  │ │ portal.│ │ admin.  │ │ sentinel. │
  │ .cloud      │ │ korenet │ │ korenet│ │ korenet │ │ korenet   │
  │ (Onboard)   │ │ .cloud  │ │ .cloud │ │ .cloud  │ │ .cloud    │
  └──────┬──────┘ └────┬────┘ └───┬────┘ └────┬────┘ └─────┬─────┘
         │             │          │            │            │
         └─────────────┴──────────┴────────────┴────────────┘
                                   │
                    ┌──────────────▼──────────────────────────┐
                    │         korenet-api (7.7.7)              │
                    │   korenetsacr.azurecr.io/korenet/api     │
                    └──────────────┬──────────────────────────┘
                                   │
         ┌────────────┬────────────┼────────────┬─────────────┐
         ▼            ▼            ▼            ▼             ▼
  ┌────────────┐ ┌─────────┐ ┌─────────┐ ┌──────────┐ ┌──────────┐
  │ Azure      │ │ Azure   │ │ Azure   │ │ Azure    │ │ Azure    │
  │ PostgreSQL │ │ Service │ │ Redis   │ │ Key      │ │ Blob     │
  │ Flexible   │ │ Bus     │ │ Cache   │ │ Vault    │ │ Storage  │
  │            │ │         │ │         │ │          │ │          │
  │ korenetprog│ │ korenet-│ │ korenet-│ │ korenet- │ │ sentinel/│
  │ .postgres. │ │ service │ │ redis.  │ │ kv       │ │ evidence │
  │ database.  │ │ bus.    │ │ redis.  │ │          │ │          │
  │ azure.com  │ │ windows │ │ cache.  │ │ korecnfg │ │          │
  │            │ │ .net    │ │ windows │ │ sa.vault │ │          │
  │ DB: korenet│ │         │ │ .net    │ │ .azure.  │ │          │
  │ _fabric    │ │         │ │ :6380   │ │ net      │ │          │
  └────────────┘ └─────────┘ └─────────┘ └──────────┘ └──────────┘
```

### Core Platform Services

```
  ┌──────────────────────────────────────────────────────────────┐
  │                    Core Platform Services                     │
  │                    (All version 7.7.7)                        │
  ├──────────────────┬───────────────────┬───────────────────────┤
  │ tenant-          │ tenant-identity   │ rails-provisioning    │
  │ provisioning     │ POST /api/identity│ POST /api/rails       │
  │ POST /api/tenants│                   │                       │
  ├──────────────────┼───────────────────┼───────────────────────┤
  │ universal-       │ configmap-        │ module-registry       │
  │ settlement       │ governance        │ POST /api/modules     │
  │ POST /api/       │ POST /api/        │                       │
  │ settlement       │ governance        │                       │
  ├──────────────────┼───────────────────┼───────────────────────┤
  │ reporting-       │ sentinel-chat     │ sre-monitoring        │
  │ platform         │ POST /api/        │ GET /api/monitoring   │
  │ POST /api/       │ sentinel-chat     │                       │
  │ reporting        │                   │                       │
  ├──────────────────┴───────────────────┴───────────────────────┤
  │ rail-maturity-scoring                                         │
  │ POST /api/maturity                                            │
  └──────────────────────────────────────────────────────────────┘
```

### Data Flow: Bank Onboarding

```
  Bank            bank.korenet.cloud     korenet-api      PostgreSQL
   │                     │                    │               │
   │  POST /api/onboard  │                    │               │
   │────────────────────▶│                    │               │
   │                     │  Validate LICK     │               │
   │                     │  + Schema          │               │
   │                     │───────────────────▶│               │
   │                     │                    │ INSERT INTO   │
   │                     │                    │ bank_apps     │
   │                     │                    │──────────────▶│
   │                     │                    │               │
   │                     │                    │ Run 7-check   │
   │                     │                    │ validation    │
   │                     │                    │──────────────▶│
   │                     │                    │               │
   │                     │  application_id    │               │
   │◀────────────────────│◀───────────────────│               │
   │                     │                    │               │
   │                     │  Azure Service Bus │               │
   │                     │  → admin review    │               │
   │                     │  notification      │               │
   │                     │                    │               │
```

---

## 10. Security Model

### Network Security

| Layer | Control |
|-------|---------|
| Edge | Azure Front Door with WAF policies |
| DDoS | Azure DDoS Protection Standard |
| Rate Limiting | nginx ingress rate-limit annotations |
| Geo Rules | WAF custom rules per region |
| Bot Detection | WAF bot protection rule set |
| TLS | TLS 1.2+ enforced, wildcard cert (korenetcloud secret) |
| mTLS | Optional client certificate (auth-tls-verify-client: optional_no_ca) |

### Authentication

| Method | Use Case |
|--------|----------|
| JWT (RS256) | Admin portal, API access |
| mTLS | Bank-to-platform connectivity |
| LICK HMAC | All API request signing |
| MFA | Admin login, sensitive operations |

### Authorization

| Role | Access |
|------|--------|
| Superadmin (Bryan) | Full access, human gate authority |
| Tenant Admin | Tenant-scoped config, modules, reporting |
| Operator | Read + action on assigned tenants |
| Auditor | Read-only across all tenants |
| Service Account | API-only, scoped to specific endpoints |

### Data Security

| Control | Implementation |
|---------|---------------|
| Encryption at Rest | Azure Storage Service Encryption |
| Encryption in Transit | TLS 1.2+ for all connections |
| Key Management | Azure Key Vault (`koreconfigsa.vault.azure.net`) |
| HSM Protection | Azure Managed HSM (`korenet-managed-hsm.azure.net`) |
| Audit Retention | 7 years (KRPT retentionPeriod: P7Y) |
| Blockchain Anchoring | Enabled for audit trail integrity |

### Compliance

| Standard | Status |
|----------|--------|
| Basel III | Enabled |
| FATF | Enabled |
| OFAC | Enabled |
| KYC | Enabled |
| AML | Enabled |
| FIPS 140-3 | LICK key compliance |

---

## 11. Go-Live Gates

### Pre-Production Checklist

| Gate | Criteria | Verified By |
|------|----------|-------------|
| G1: Infrastructure | AKS cluster healthy, all pods running | SRE |
| G2: TLS | Valid certificates for all domains | SRE |
| G3: Database | PostgreSQL accessible, migrations applied | DBA |
| G4: Messaging | Azure Service Bus queues created and accessible | SRE |
| G5: Onboarding | POST /api/onboard returns 200 with valid payload | QA |
| G6: Validation | All 7 validation checks execute successfully | QA |
| G7: Provisioning | Tenant provision creates domains and credentials | QA |
| G8: Rails | Rail provisioning with all 9 capabilities enabled | QA |
| G9: Settlement | Settlement config applies correctly per rail | QA |
| G10: Modules | All 5 optional modules register and heartbeat | QA |
| G11: Reporting | Report subscription generates artifact on schedule | QA |
| G12: Sentinel Chat | All 5 personas respond and escalate correctly | QA |
| G13: Monitoring | SLO definitions active, alerts firing to Teams | SRE |
| G14: Maturity | Rail scoring produces valid 7-dimension score | QA |
| G15: Security | LICK validation, mTLS, MFA all operational | Security |
| G16: Isolation | No cross-tenant data leakage | Security |
| G17: Audit | All actions logged with SHA256 hashes | Compliance |
| G18: Playbook | This playbook reviewed and approved | Bryan |

### Go-Live Authorization

Final go-live requires Bryan Maiden approval via human gate:
- All G1-G18 gates must be verified
- Approval logged to audit trail
- Notification sent via Teams webhook

---

## Sentinel Chat Personas

### Embedded Flyout Chat

**Endpoint**: `POST /api/sentinel-chat/start`

| Persona | Role | Auto-Route Criteria |
|---------|------|---------------------|
| Ops | Operations support | Rail sync issues, settlement queries |
| Treasury | Treasury operations | Fund management, liquidity questions |
| Compliance | Compliance guidance | KYC/AML, regulatory inquiries |
| Support | General support | Onboarding, access, general questions |
| Relationship Manager | Bank relationship | Escalations, strategic discussions |

**RBAC**: Conversations scoped to tenant RBAC context. Operators see only assigned tenant conversations.

**Escalation**: Conversations auto-escalate based on priority and response time SLA.

**Logging**: All messages logged to `sentinel_chat_messages` with audit hashes.

---

## ConfigMap Governance

### Tenant-Admin Configurable Policies

**Endpoint**: `POST /api/governance/configs`

**Table**: `config_map_entries`

| Config Type | Description |
|-------------|-------------|
| sla_config | SLA definitions and thresholds |
| template | Document and notification templates |
| automation_rule | Automated workflow triggers |
| routing_rule | Transaction and message routing |
| policy | Security and compliance policies |

### Versioning

Every config change creates a new version:
- Previous value stored in `previous_value` column
- Change reason required
- Modified-by tracked
- Audit hash computed for integrity

### Rollback

**Endpoint**: `POST /api/governance/configs/{entryId}/rollback`

Restores previous version, creating a new version entry with rollback reason.

---

## Infrastructure Summary

### Helm Charts (Umbrella: Infrastructure/helm/korenet-umbrella)

All core platform services deployed via Helm umbrella chart:

| Chart | Version | Image |
|-------|---------|-------|
| tenant-provisioning | 7.7.7 | korenetsacr.azurecr.io/tenant-provisioning:7.7.7 |
| tenant-identity | 7.7.7 | korenetsacr.azurecr.io/tenant-identity:7.7.7 |
| rails-provisioning | 7.7.7 | korenetsacr.azurecr.io/rails-provisioning:7.7.7 |
| universal-settlement | 7.7.7 | korenetsacr.azurecr.io/universal-settlement:7.7.7 |
| configmap-governance | 7.7.7 | korenetsacr.azurecr.io/configmap-governance:7.7.7 |
| module-registry | 7.7.7 | korenetsacr.azurecr.io/module-registry:7.7.7 |
| reporting-platform | 7.7.7 | korenetsacr.azurecr.io/reporting-platform:7.7.7 |
| sentinel-chat | 7.7.7 | korenetsacr.azurecr.io/sentinel-chat:7.7.7 |
| sre-monitoring | 7.7.7 | korenetsacr.azurecr.io/sre-monitoring:7.7.7 |
| rail-maturity-scoring | 7.7.7 | korenetsacr.azurecr.io/rail-maturity-scoring:7.7.7 |
| playbook-service | 7.7.7 | korenetsacr.azurecr.io/playbook-service:7.7.7 |

### Azure Managed Services

| Service | Endpoint |
|---------|----------|
| Azure PostgreSQL | korenetprog.postgres.database.azure.com |
| Azure Service Bus | korenet-servicebus.servicebus.windows.net |
| Azure Redis Cache | korenet-redis.redis.cache.windows.net:6380 |
| Azure Key Vault | koreconfigsa.vault.azure.net |
| Azure Managed HSM | korenet-managed-hsm.azure.net |

### Container Registry

- Registry: `korenetsacr.azurecr.io`
- All images tagged: `7.7.7`
- .NET Runtime: 9.0

---

*This playbook is a live system artifact. It reflects the current state of the KoreNet platform and is served via the playbook-service API at `/api/playbook`.*
