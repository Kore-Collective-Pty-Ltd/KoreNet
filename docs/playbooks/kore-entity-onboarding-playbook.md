# KoreNet Entity Onboarding Playbook

**Version**: 7.7.7
**Last Updated**: Auto-generated from system configuration
**Classification**: Internal - Entity Integration Platform

---

## 1. Overview

This playbook defines the end-to-end onboarding process for internal ecosystem entities within the KoreNet platform. Entities are internal ecosystem participants that operate inside Kore infrastructure, including clearing houses, custodians, exchanges, infrastructure operators, liquidity providers, market makers, trust anchors, consortium members, and ACB-type operators.

### Entity Classes

| Class | Description | Approval Level | Monitoring Threshold |
|-------|-------------|----------------|---------------------|
| Core Entity | Platform-critical institutions | Executive + Board | Real-time, 99.99% SLA |
| Financial Entity | Settlement, liquidity, clearing | Executive | Real-time, 99.95% SLA |
| Infrastructure Entity | Network, routing, processing | Senior Management | Real-time, 99.9% SLA |
| Regulated Entity | Licensed providers | Compliance + Legal | Real-time, 99.9% SLA |
| Consortium Entity | Member institutions | Committee Vote | Standard, 99.5% SLA |
| Service Entity | Analytics, data, support | Department Head | Standard, 99.0% SLA |

---

## 2. Intake Flow

### 2.1 Entry Points

- **External Portal**: `entities.korenet.cloud/apply`
- **Internal Admin**: `admin.korenet.cloud/entities/onboard`

### 2.2 Application Routes

| Route | Purpose |
|-------|---------|
| `POST /api/entity/apply` | Submit new entity application |
| `POST /api/entity/verify` | Trigger verification engine |
| `POST /api/entity/upload/{id}` | Upload supporting documents |
| `GET /api/entity/status/{id}` | Check application status |
| `POST /api/entity/onboard` | Orchestrate full onboarding |

### 2.3 Security Controls

- WAF protection on all intake endpoints
- Rate limiting: 10 requests/minute per IP for applications
- Payload validation with schema enforcement
- Anomaly detection on submission patterns
- Idempotency key enforcement on all write operations
- Threat protection: signature verification, timestamp validation, nonce replay protection

### 2.4 Application Schema

Required fields:
- `entity_name`: Legal registered name
- `entity_class`: One of 6 defined classes
- `regulatory_status`: Current regulatory standing
- `licenses`: Array of held licenses with jurisdiction
- `services_provided`: Array of services to be offered
- `integrations_required`: Required integration protocols
- `ip_ranges`: Whitelisted IP CIDR ranges
- `contacts`: Primary, technical, compliance, executive contacts
- `jurisdiction`: Operating jurisdiction

### 2.5 State Machine

```
draft -> submitted -> review -> validated -> provisioning -> active
                        |                                      |
                        v                                      v
                    rejected                          suspended -> deactivated
```

Valid transitions:
- `draft` -> `submitted`: Application complete and submitted
- `submitted` -> `review`: Admin begins review process
- `review` -> `validated`: All verifications pass
- `review` -> `rejected`: Verification failure or policy violation
- `validated` -> `provisioning`: Approved for platform setup
- `provisioning` -> `active`: Tenant created and configured
- `active` -> `suspended`: Policy violation or risk trigger
- `suspended` -> `active`: Reinstatement after remediation
- `suspended` -> `deactivated`: Permanent removal

---

## 3. Verification Engine

### 3.1 Automated Checks

| Check | Description | Weight |
|-------|-------------|--------|
| License Validation | Verify all declared licenses against registries | 20% |
| Corporate Registry | Confirm legal entity registration and standing | 15% |
| Sanctions Screening | OFAC, EU, UN sanctions list screening | 20% |
| Domain Verification | DNS ownership and TLS certificate validation | 10% |
| Duplicate Detection | Cross-reference against existing entities | 15% |
| Technical Capability | Validate declared technical infrastructure | 10% |
| Entity Class Validation | Verify class-specific requirements met | 10% |

### 3.2 Verification Outcomes

- **Pass**: All checks pass with confidence >= 80%. Auto-advance to validated.
- **Manual Review**: Mixed results or confidence 50-80%. Route to admin review queue.
  *(mandatory: ambiguous verification results are a reviewer judgement —
  role: onboarding reviewer; resume automation: only when the scoring rules
  cover the ambiguous class with evidence, i.e. a model/rules change.)*
- **Reject**: Critical failures (sanctions match, license revoked). Auto-reject with audit.

### 3.3 Risk Score Calculation

Risk score is weighted average of all verification check scores (0-100 scale):
- **Low Risk** (score >= 80): Standard processing
- **Medium Risk** (score >= 60): Enhanced review required
- **High Risk** (score >= 40): Executive approval required *(mandatory:
  high-risk entity acceptance is an executive authority decision; role:
  executive sponsor; resume automation: never)*
- **Critical Risk** (score < 40): Auto-reject, escalate to compliance

---

## 4. Secure Document Intake

### 4.1 Supported Document Types

- `license`: Operating licenses and permits
- `compliance_cert`: Compliance certifications (SOC2, ISO27001, PCI-DSS)
- `architecture_doc`: Technical architecture documentation
- `integration_spec`: Integration specification documents
- `financial_statement`: Audited financial statements
- `insurance_cert`: Professional indemnity / cyber insurance
- `legal_opinion`: Legal opinions and regulatory clearances

### 4.2 Security Requirements

- Maximum file size: 50MB per document
- Allowed formats: PDF, PNG, JPEG, DOCX, XLSX, TXT, JSON, XML
- SHA-256 hash computed and stored for integrity verification
- Encrypted storage with signed access URLs
- AV scanning on all uploaded files
- Immutable audit trail with 7-year retention (2555 days)

---

## 5. Admin Review Console

### 5.1 Review Queues

Applications are routed to class-specific review queues:
- Core Entity queue: Requires executive reviewer
- Financial Entity queue: Requires compliance + risk reviewer
- Infrastructure Entity queue: Requires technical + security reviewer
- Regulated Entity queue: Requires legal + compliance reviewer
- Consortium Entity queue: Requires committee review
- Service Entity queue: Requires department head review

### 5.2 Review Actions

| Action | Description |
|--------|-------------|
| `start_review` | Claim application and begin review |
| `approve` | Approve application, advance to validated |
| `reject` | Reject application with documented reason |
| `request_info` | Request additional information from applicant |

### 5.3 Approval Chains

| Entity Class | Required Approvers |
|-------------|-------------------|
| Core Entity | Technical Lead + Compliance Officer + CTO + Board |
| Financial Entity | Risk Officer + Compliance Officer + CFO |
| Infrastructure Entity | Technical Lead + Security Officer + CTO |
| Regulated Entity | Compliance Officer + Legal Counsel + CEO |
| Consortium Entity | Committee Vote (majority) + Compliance |
| Service Entity | Department Head + Technical Lead |

### 5.4 Admin Endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /api/entity/admin/applications` | List applications with filters |
| `POST /api/entity/admin/review` | Submit review decision |
| `POST /api/entity/admin/integration/setup` | Configure integration |
| `POST /api/entity/admin/integration/test` | Test integration connection |
| `GET /api/entity/admin/monitoring/{id}` | View entity metrics |
| `POST /api/entity/admin/risk/{id}/assess` | Trigger risk assessment |
| `POST /api/entity/admin/governance/policy` | Create governance policy |
| `POST /api/entity/admin/credential/rotate` | Rotate credentials |
| `POST /api/entity/admin/report` | Generate reports |

---

## 6. Entity Provisioning

### 6.1 Tenant Creation

On validation approval:
1. Create entity tenant: `{entity-slug}.korenet.cloud`
2. Create admin tenant: `admin.{entity-slug}.korenet.cloud`
3. Register in entity directory at `entities.korenet.cloud`
4. Assign KoreID (ENT type) via centralized KoreIdService

### 6.2 Identity and Access Model

Credentials issued per entity:

| Credential | Lifetime | Purpose |
|-----------|----------|---------|
| JWT Token (short) | 7 days | API access for daily operations |
| JWT Token (long) | 365 days | Service-to-service authentication |
| mTLS Certificate | 2 years | Mutual TLS for secure channels |
| Signing Key (ECDSA-P256) | 2 years | Payload signing and verification |

### 6.3 Permission Templates by Class

**Core Entity**: Full infrastructure permissions
- `infra:*`, `settlement:*`, `liquidity:*`, `routing:*`, `monitoring:*`, `governance:*`

**Financial Entity**: Settlement and liquidity permissions
- `settlement:execute`, `settlement:confirm`, `liquidity:manage`, `liquidity:pool`, `clearing:submit`, `clearing:reconcile`

**Infrastructure Entity**: Routing and processing permissions
- `routing:configure`, `routing:execute`, `processing:submit`, `processing:validate`, `network:monitor`, `network:manage`

**Regulated Entity**: Reporting and audit permissions
- `reporting:generate`, `reporting:submit`, `audit:view`, `audit:export`, `compliance:report`, `compliance:certify`

**Consortium Entity**: Member permissions
- `voting:participate`, `governance:propose`, `settlement:view`, `reporting:view`, `member:manage`

**Service Entity**: Scoped data access
- `data:read`, `analytics:generate`, `support:manage`, `api:limited`

---

## 7. Integration Engine

### 7.1 Supported Protocols

| Protocol | Use Case |
|----------|----------|
| API (REST/gRPC) | Real-time request/response |
| Message Queue (Azure Service Bus) | Asynchronous event processing |
| Streaming (SignalR/WebSocket) | Real-time data feeds |
| File (SFTP/Azure Blob) | Batch file exchange |
| Host-to-Host (VPN/Direct Connect) | Dedicated secure channel |

### 7.2 Integration Capabilities

- **Schema Mapping**: Transform between entity and platform schemas
- **Transformation Rules**: Data transformation pipeline with versioning
- **Replay**: Re-process failed or missed messages with idempotency
- **Reconciliation**: Automated matching and break detection
- **Idempotency**: Duplicate detection and prevention on all operations

### 7.3 Integration Setup

1. Select protocol and integration type (inbound/outbound/bidirectional)
2. Configure endpoints and authentication
3. Define schema mappings and transformations
4. Set up monitoring thresholds
5. Run connectivity test
6. Enable in production with circuit breaker protection

---

## 8. Configurable Capabilities

Entity admins can define and manage:

| Capability | Description |
|-----------|-------------|
| SLA Rules | Response time, availability, throughput targets |
| Routing Logic | Message routing and failover rules |
| Automation Triggers | Event-driven automation workflows |
| Monitoring Thresholds | Alert thresholds for metrics |

All configurations support:
- Version history with full audit trail
- Rollback to any previous version
- Change control with approval workflows
- Configuration diff and comparison

---

## 9. Monitoring Layer

### 9.1 Tracked Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|----------------|
| Latency | End-to-end response time | > 500ms (Core), > 1000ms (Standard) |
| Throughput | Transactions per second | < 80% of SLA target |
| Error Rate | Percentage of failed requests | > 1% (Core), > 5% (Standard) |
| Integration Health | Connection and processing status | Any degradation |
| Anomalies | Unusual patterns in behavior | Any detection |

### 9.2 Monitoring Endpoints

- `GET /api/entity/admin/monitoring/{entityId}` - Current metrics snapshot
- `POST /api/entity/admin/monitoring/{entityId}/record` - Record metrics snapshot

---

## 10. Security Framework

### 10.1 Zero Trust Enforcement

- Continuous authentication on every request
- Context-aware access based on entity class, IP, time, device
- Least privilege: permissions scoped to entity class
- Anomaly detection: behavioral analysis on API patterns
- Device validation: mTLS certificate + IP whitelist

### 10.2 Security Controls

- Payload signing with ECDSA-P256 keys
- Replay protection via nonce + timestamp validation (5-minute window)
- Circuit breakers on all integration endpoints
- Rate limiting per entity based on class tier
- Endpoint validation against registered IP ranges

### 10.3 Credential Lifecycle

| Event | Action |
|-------|--------|
| Issuance | Generate and securely deliver credentials |
| Rotation | Auto-rotate before expiry, notify entity |
| Revocation | Immediate revocation on security event |
| Renewal | Re-issue with fresh validity period |

---

## 11. Risk Engine

### 11.1 Risk Factors

| Factor | Weight | Description |
|--------|--------|-------------|
| Behavior | 25% | API usage patterns, transaction volumes |
| Uptime | 20% | Integration availability and reliability |
| Compliance | 25% | Regulatory status, audit findings |
| Anomaly | 15% | Detected anomalies and security events |
| Incident | 15% | Historical incident count and severity |

### 11.2 Risk Levels

| Level | Score Range | Action |
|-------|-------------|--------|
| Low | >= 80 | Standard monitoring |
| Medium | 60-79 | Enhanced monitoring, weekly review |
| High | 40-59 | Daily review, restricted operations |
| Critical | < 40 | Immediate suspension, executive escalation |

### 11.3 Assessment Schedule

| Entity Class | Frequency |
|-------------|-----------|
| Core Entity | Every 24 hours |
| Financial Entity | Every 48 hours |
| Infrastructure Entity | Every 72 hours |
| Regulated Entity | Every 48 hours |
| Consortium Entity | Every 7 days |
| Service Entity | Every 7 days |

---

## 12. Governance Policies

### 12.1 Policy Types

- Approval policies for privileged actions
- Change control policies for configuration updates
- Access review policies for periodic permission audits
- Compliance policies for regulatory requirements
- Escalation policies for incident management

### 12.2 Enforcement Levels

| Level | Description |
|-------|-------------|
| Advisory | Log and notify, no enforcement |
| Warning | Alert and require acknowledgment |
| Mandatory | Block action until policy satisfied |
| Critical | Escalate to executive + block |

---

## 13. Audit Logging

All entity operations produce immutable audit records:

- **Attributable**: Every action linked to authenticated identity
- **Timestamped**: UTC timestamp with millisecond precision
- **Immutable**: Write-once, append-only audit store
- **Retained**: Minimum 7-year retention (2555 days)
- **Searchable**: Indexed by entity, action, timestamp, actor

Audited operations:
- Application submission and state transitions
- Document uploads and access
- Verification results
- Review decisions
- Credential issuance and rotation
- Integration setup and testing
- Configuration changes
- Risk assessments
- Policy enforcement events

---

## 14. Reporting Engine

### 14.1 Report Types

| Report | Content | Frequency |
|--------|---------|-----------|
| Health Report | Uptime, latency, error rates, integration status | On-demand / Daily |
| Usage Report | API calls, data volume, transaction counts | On-demand / Weekly |
| Compliance Report | Policy adherence, audit findings, certifications | On-demand / Monthly |
| Risk Posture Report | Risk score trends, incidents, assessments | On-demand / Weekly |

### 14.2 Report Generation

`POST /api/entity/admin/report` with `{ entityId, reportType }`

Reports include:
- Executive summary
- Detailed metrics and findings
- Trend analysis
- Recommendations
- Compliance status

---

## 15. Escalation Matrix

| Severity | Response Time | Escalation Path |
|----------|--------------|----------------|
| P1 - Critical | 15 minutes | On-call -> Engineering Lead -> CTO -> CEO |
| P2 - High | 1 hour | On-call -> Engineering Lead -> CTO |
| P3 - Medium | 4 hours | On-call -> Team Lead |
| P4 - Low | 24 hours | Assigned engineer |

### Entity-Specific Escalation

| Entity Class | Default Priority | Auto-Escalate After |
|-------------|-----------------|-------------------|
| Core Entity | P1 | 10 minutes |
| Financial Entity | P1 | 15 minutes |
| Infrastructure Entity | P2 | 30 minutes |
| Regulated Entity | P2 | 30 minutes |
| Consortium Entity | P3 | 2 hours |
| Service Entity | P3 | 4 hours |

---

## 16. Printable Entity Onboarding Form

### Entity Application Form

**Section A: Entity Information**
- Legal Entity Name: _______________
- Trading Name: _______________
- Entity Class: [ ] Core [ ] Financial [ ] Infrastructure [ ] Regulated [ ] Consortium [ ] Service
- Jurisdiction: _______________
- Registration Number: _______________
- Date of Incorporation: _______________

**Section B: Regulatory Status**
- Regulatory Body: _______________
- License Number: _______________
- License Type: _______________
- Expiry Date: _______________
- Compliance Officer: _______________

**Section C: Services**
- Services to be provided: _______________
- Expected transaction volume: _______________
- Expected peak TPS: _______________

**Section D: Technical Requirements**
- Integration Protocol: [ ] API [ ] MQ [ ] Streaming [ ] File [ ] Host-to-Host
- IP Ranges (CIDR): _______________
- Technical Contact: _______________
- Architecture Documentation Attached: [ ] Yes [ ] No

**Section E: Contacts**
- Primary Contact: _______________ Email: _______________ Phone: _______________
- Technical Contact: _______________ Email: _______________ Phone: _______________
- Compliance Contact: _______________ Email: _______________ Phone: _______________
- Executive Sponsor: _______________ Email: _______________ Phone: _______________

**Section F: Declaration**
- [ ] I confirm all information provided is accurate and complete
- [ ] I agree to the KoreNet Entity Terms of Service
- [ ] I acknowledge the security and compliance requirements

Signature: _______________ Date: _______________

---

## Appendix: Dynamic Sync

This playbook auto-updates from the following system sources:
- Enabled modules and services (via Module Registry)
- Active integrations (via Integration Engine)
- Governance policies (via Policy Engine)
- Permission templates (via IAM Service)
- Monitoring thresholds (via Monitoring Service)

Last sync: Auto-generated at build time
