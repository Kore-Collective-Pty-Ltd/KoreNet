# KoreNet Partner Integration Playbook

**Version**: 7.7.7
**Last Updated**: 2026-02-14
**Classification**: Enterprise Integration Standard
**Owner**: KoreNet Integration Architecture Team

---

## 1. Overview

This playbook defines the complete lifecycle for onboarding, provisioning, and managing external integration partners within the KoreNet ecosystem. It covers the end-to-end process from initial application through activation, monitoring, and lifecycle management.

### Scope

- Partner application and intake
- Verification and validation
- Credential issuance and management
- Integration framework and protocols
- Monitoring and observability
- Compliance and governance
- Security and threat protection

---

## 2. Onboarding Process

### 2.1 Application Submission

Partners submit applications via the public intake portal at `partners.korenet.cloud/apply`.

**Required Information:**

| Field | Description | Required |
|-------|-------------|----------|
| Organization Name | Legal entity name | Yes |
| Domain | Primary domain | Yes |
| Integration Type | api, webhook, mq, file_exchange, streaming, host_to_host | Yes |
| Technical Capabilities | JSON describing capabilities | Yes |
| APIs Offered | List of APIs the partner offers | Yes |
| Supported Protocols | rest, grpc, iso20022, json, xml, fix, custom | Yes |
| Security Model | Authentication and encryption details | Yes |
| IP Ranges | CIDR blocks for allowlisting | Yes |
| Contact Matrix | Technical, business, security contacts | Yes |
| Compliance Posture | Certifications and compliance status | Yes |
| Requested Permissions | Scopes and access levels requested | Yes |

### 2.2 Application States

```
draft -> submitted -> under_review -> validated -> provisioning -> activated
                   \-> rejected
                   \-> request_info -> submitted (resubmit)
activated -> suspended -> reactivated
          \-> deactivated
```

### 2.3 Document Requirements

Partners must upload the following documents:

- TLS/SSL certificates
- API specification documents (OpenAPI/Swagger)
- Architecture diagrams
- Legal agreements and NDAs
- Compliance certifications (SOC2, ISO27001, PCI)
- Insurance documentation

All uploads are scanned for malware, validated for format, encrypted at rest, and stored with signed URL access.

---

## 3. Verification Engine

Automated verification runs 7 checks on each application:

| Check | Description | Weight |
|-------|-------------|--------|
| Domain Ownership | DNS TXT record verification | 15% |
| Certificate Validity | TLS certificate chain validation | 15% |
| Signature Verification | Cryptographic signature validation | 15% |
| Duplicate Detection | Cross-reference existing partners | 10% |
| Registry Lookup | Business registry verification | 15% |
| Sanctions Screening | OFAC/EU/UN sanctions list check | 20% |
| Reputation Analysis | Domain age, SSL history, abuse reports | 10% |

**Outcomes:**
- `pass` (confidence >= 80%): Automated approval
- `manual_review` (confidence 50-80%): Requires admin review *(mandatory:
  ambiguous partner-verification results are a reviewer judgement; role:
  integration admin; resume automation: only via scoring-rule expansion with
  evidence)*
- `reject` (confidence < 50%): Automated rejection

---

## 4. Credential Policies

### 4.1 Credential Types

| Type | Format | Lifetime | Rotation |
|------|--------|----------|----------|
| API Key | `kp_{base64_32bytes}` | 1 year | Manual or scheduled |
| JWT Token | HS256 signed | 1 week (short) / 1 year (long) | Automatic |
| Webhook Secret | `whsec_{base64_32bytes}` | 1 year | On rotation |
| Signing Key | RSA-2048 / ECDSA-P256 | 2 years | On rotation |
| mTLS Certificate | X.509 v3 | 1 year | Before expiry |

### 4.2 Credential Lifecycle

1. **Issuance**: Generated during provisioning
2. **Rotation**: Old credential remains valid for 24h grace period after rotation
3. **Revocation**: Immediate invalidation with audit trail
4. **Expiration**: Automatic notification 30/7/1 days before expiry
5. **Anomaly Revocation**: Automatic revocation on suspicious activity detection

### 4.3 IP Allowlisting

- Partners must declare IP ranges (CIDR notation)
- Requests from non-allowlisted IPs are rejected
- Changes require re-verification

### 4.4 Permission Tiers

| Tier | Access Level | Rate Limit |
|------|-------------|------------|
| Sandbox | Test endpoints only | 100 req/min |
| Standard | Production read + limited write | 1,000 req/min |
| Premium | Full production access | 10,000 req/min |
| Enterprise | Unlimited with dedicated resources | Custom |

---

## 5. Integration Standards

### 5.1 Supported Integration Types

| Type | Description | Use Case |
|------|-------------|----------|
| API | REST/gRPC endpoints | Real-time data exchange |
| Webhook | Event-driven callbacks | Notifications, state changes |
| MQ | Message queue (Azure Service Bus) | Async processing |
| File Exchange | SFTP/signed URL file transfer | Batch processing |
| Streaming | WebSocket/SSE real-time feeds | Live data streams |
| Host-to-Host | Direct secure channel | High-frequency trading |

### 5.2 Protocol Compatibility

| Protocol | Format | Schema | Use Case |
|----------|--------|--------|----------|
| REST | JSON | OpenAPI 3.x | General API integration |
| gRPC | Protocol Buffers | .proto files | High-performance services |
| ISO 20022 | XML | ISO schemas | Financial messaging (SWIFT) |
| JSON | JSON | JSON Schema | Data interchange |
| XML | XML | XSD | Legacy systems |
| FIX | Tag-value | FIX 4.4/5.0 | Financial trading |
| Custom | Varies | Partner-defined | Special requirements |

### 5.3 Schema Mapping

All integrations require:
- Input schema definition
- Output schema definition
- Transformation rules
- Validation rules
- Error handling specification

---

## 6. Sync Engine

### 6.1 Sync Types

| Type | Trigger | Latency | Use Case |
|------|---------|---------|----------|
| Real-time | Event-driven | < 1s | Live transactions |
| Scheduled | Cron-based | Minutes-hours | Batch reconciliation |
| Reconciliation | On-demand | Variable | Data consistency checks |
| Replay | Manual trigger | Variable | Error recovery |
| Drift Detection | Periodic | Hours | Configuration consistency |

### 6.2 Reconciliation Process

1. Fetch local records for time window
2. Fetch partner records for same window
3. Match records by correlation ID
4. Identify mismatches and missing records
5. Generate reconciliation report
6. Trigger alerts for significant discrepancies

---

## 7. Monitoring & Observability

### 7.1 Key Metrics

| Metric | Warning | Critical |
|--------|---------|----------|
| API Latency | > 2,000ms | > 10,000ms |
| Error Rate | > 1% | > 10% |
| Throughput | < 10 RPM | < 1 RPM |
| Retry Count | > 20 | > 100 |

### 7.2 Health Status

| Status | Criteria |
|--------|----------|
| Healthy | Error rate < 1%, latency < 2s, retries < 20 |
| Warning | Error rate 1-5%, latency 2-5s, or retries 20-100 |
| Degraded | Error rate 5-10%, latency 5-10s, or retries > 100 |
| Critical | Error rate > 10%, latency > 10s |

### 7.3 Alerting

- **Warning**: Teams notification to integration team
- **Degraded**: PagerDuty alert to on-call engineer
- **Critical**: Immediate escalation + automatic circuit breaker

---

## 8. Security Model

### 8.1 Zero Trust Architecture

- Continuous authentication on every request
- Context-aware authorization (IP, time, behavior)
- Least privilege access by default
- Device validation for mTLS clients
- Behavioral monitoring and anomaly detection

### 8.2 Threat Protection

| Protection | Description |
|-----------|-------------|
| Replay Protection | Nonce tracking + timestamp validation (300s window) |
| Payload Signing | HMAC-SHA256 signature verification |
| Rate Limiting | Per-partner, per-endpoint limits |
| Circuit Breakers | Automatic disable on repeated failures |
| Anomaly Detection | ML-based unusual pattern detection |

### 8.3 WAF Rules

- SQL injection prevention
- XSS filtering
- Request size limits (10MB max)
- Content-type validation
- Bot detection (CAPTCHA for suspicious traffic)
- Geo-filtering (configurable per partner)

---

## 9. Compliance Framework

### 9.1 Framework Mappings

| Framework | Controls | Focus Area |
|-----------|----------|------------|
| SOC 2 | 11 controls | Security, availability, confidentiality |
| ISO 27001 | 14 controls | Information security management |
| PCI DSS | 12 controls | Payment card data protection |
| FAPI | 6 controls | Financial-grade API security |

### 9.2 Compliance Monitoring

- Automated control status tracking
- Evidence collection and gap analysis
- Quarterly compliance reviews
- Annual recertification requirements
- Continuous monitoring for control drift

---

## 10. Partner Maturity Scoring

### 10.1 Scoring Dimensions

| Dimension | Weight | Description |
|-----------|--------|-------------|
| Security Posture | 25% | Credential management, encryption, mTLS usage |
| Uptime | 20% | Integration availability and reliability |
| Latency | 15% | Response time performance |
| Schema Compliance | 15% | Adherence to defined schemas |
| Reliability | 15% | Error rate and retry patterns |
| Automation | 10% | Integration sophistication and automation level |

### 10.2 Maturity Tiers

| Tier | Score Range | Benefits |
|------|------------|----------|
| Bronze | 0-40 | Basic access, standard support |
| Silver | 40-60 | Increased rate limits, priority support |
| Gold | 60-80 | Premium features, dedicated channel |
| Platinum | 80-100 | Enterprise features, SLA guarantees |

---

## 11. Risk Assessment

### 11.1 Risk Dimensions

| Dimension | Weight | Description |
|-----------|--------|-------------|
| Behavior | 20% | Suspicious activity patterns |
| Uptime | 20% | Service availability history |
| Anomaly | 25% | Unusual traffic or error patterns |
| Schema Violations | 15% | Invalid payload frequency |
| Incident History | 20% | Past security incidents |

### 11.2 Risk Levels

| Level | Score Range | Action |
|-------|------------|--------|
| Low | 80-100 | Normal operations |
| Medium | 60-80 | Enhanced monitoring |
| High | 40-60 | Manual review required |
| Critical | 0-40 | Automatic suspension |

---

## 12. Troubleshooting

### 12.1 Common Issues

| Issue | Cause | Resolution |
|-------|-------|------------|
| 401 Unauthorized | Expired/invalid credentials | Rotate credentials via partner portal |
| 403 Forbidden | IP not in allowlist | Update IP allowlist in partner portal |
| 429 Too Many Requests | Rate limit exceeded | Implement backoff or request limit increase |
| 503 Service Unavailable | Circuit breaker open | Wait for recovery or contact support |
| Schema Validation Failed | Payload doesn't match schema | Review schema documentation |
| Signature Mismatch | Incorrect signing implementation | Verify signing algorithm and key |

### 12.2 Support Channels

- **Technical Support**: partners-support@korenet.cloud
- **Security Incidents**: security@korenet.cloud
- **Emergency**: PagerDuty escalation via partner portal

---

## 13. API Reference

### 13.1 Public Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/partner/apply | Submit partner application |
| GET | /api/partner/status/{id} | Check application status |
| POST | /api/partner/verify | Run verification checks |
| POST | /api/partner/upload/{id} | Upload documents |
| POST | /api/partner/onboard | Full onboarding orchestration |

### 13.2 Partner Portal Endpoints (Authenticated)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/partner-portal/{id}/dashboard | Partner dashboard |
| GET | /api/partner-portal/{id}/integrations | List integrations |
| POST | /api/partner-portal/{id}/integrations | Create integration |
| POST | /api/partner-portal/{id}/credentials/rotate | Rotate credentials |
| GET | /api/partner-portal/{id}/metrics | View metrics |
| GET | /api/partner-portal/{id}/compliance | Compliance status |
| GET | /api/partner-portal/{id}/logs | Audit logs |

### 13.3 Admin Endpoints (Authorized)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/partner-admin/applications | List applications |
| POST | /api/partner-admin/applications/{id}/review | Review application |
| POST | /api/partner-admin/applications/{id}/provision | Provision partner |
| GET | /api/partner-admin/partners | List partners |
| POST | /api/partner-admin/partners/{id}/suspend | Suspend partner |
| GET | /api/partner-admin/platform/report | Platform report |

---

## 14. Diagrams

### 14.1 Onboarding Flow

```
Partner                    Portal                     Admin
  |                          |                          |
  |--- Submit Application -->|                          |
  |                          |--- Run Verification ---->|
  |                          |<-- Verification Result --|
  |                          |                          |
  |<-- Status Update --------|                          |
  |                          |--- Notify Admin -------->|
  |                          |                          |--- Review
  |                          |                          |--- Approve/Reject
  |                          |<-- Decision -------------|
  |                          |                          |
  |                          |--- Provision Partner --->|
  |                          |--- Issue Credentials --->|
  |                          |--- Init Compliance ----->|
  |                          |--- Score Maturity ------>|
  |                          |--- Assess Risk --------->|
  |                          |                          |
  |<-- Credentials + Portal -|                          |
  |                          |                          |
  |--- Configure Integration |                          |
  |--- Test Integration ---->|                          |
  |<-- Test Results ---------|                          |
  |                          |                          |
  |=== ACTIVATED ============|==========================|
```

### 14.2 Credential Lifecycle

```
   Issue --> Active --> Rotation Request
                |            |
                |       Old Active (24h grace)
                |            |
                |       New Active
                |
                |--> Expiration Warning (30/7/1 days)
                |            |
                |       Auto-Rotate or Expire
                |
                |--> Anomaly Detected
                |            |
                |       Emergency Revoke
                |
                |--> Manual Revoke
                         |
                     Revoked (Immutable)
```

### 14.3 Integration Architecture

```
+------------------+     +-------------------+     +------------------+
| Partner Systems  |     | KoreNet Gateway   |     | KoreNet Core     |
|                  |     |                   |     |                  |
| REST API ------->|---->| WAF + Rate Limit  |---->| Partner Service  |
| gRPC ----------->|---->| Auth + Signature  |---->| Integration Fwk  |
| Webhook <--------|<----| Protocol Layer    |<----| Sync Engine      |
| MQ <------------>|<--->| Schema Validator  |<--->| Observability    |
| File Exchange <->|<--->| Transform Engine  |<--->| Risk Engine      |
| Streaming <----->|<--->| Circuit Breaker   |<--->| Compliance       |
+------------------+     +-------------------+     +------------------+
                                                          |
                                                   +------+------+
                                                   |  PostgreSQL  |
                                                   | (Azure Mgd)  |
                                                   +-------------+
```

---

## 15. Platform Targeting Model

### 15.1 Overview

Partners must select which Kore platform(s) they are onboarding to. This selection drives provisioning logic, permissions, routing, integrations, and policies.

**Supported Platforms:**

| Platform | Description |
|----------|-------------|
| KoreNet | Financial rails, settlement, liquidity, transaction processing |
| KoreNation | Identity federation, sovereign routing, national network, trust registry |
| Both | Unified access to both platforms with scoped permissions |

### 15.2 Platform Compatibility Matrix

| Partner Type | Allowed Platforms |
|-------------|-------------------|
| Payments Provider | KoreNet |
| Identity Provider | KoreNation |
| Analytics Vendor | Both |
| Liquidity Provider | KoreNet |
| Infrastructure Vendor | Both |
| Compliance Provider | Both |
| Data Provider | Both |
| Security Vendor | Both |
| Settlement Provider | KoreNet |
| Blockchain Provider | KoreNet |
| KYC Provider | Both |
| Banking Partner | KoreNet |
| Sovereign Partner | KoreNation |

### 15.3 Provisioning Paths

**KoreNet Provisioning:**
- Rails integration access
- Settlement routing permissions
- Transaction data scopes
- Liquidity hooks
- Reporting feeds

**KoreNation Provisioning:**
- Identity federation hooks
- National network connectors
- Compliance reporting channels
- Trust registry access
- Sovereign routing permissions

**Both Platforms (Unified):**
- Unified credentials with scoped permissions per platform
- Cross-platform monitoring
- Isolated API scopes
- Platform-specific rate limits

### 15.4 Platform-Scoped Credentials

Generated credentials contain:
- `platform_access`: List of accessible platforms
- `allowed_services`: Platform-specific service scopes
- `permission_tier`: Authorization level per platform
- Platform-specific signing keys
- Platform-specific expiration rules

### 15.5 Routing & Endpoints

| Platform | Endpoint Pattern |
|----------|-----------------|
| KoreNet | `api.korenet.cloud/partner/{partnerId}` |
| KoreNation | `api.korenet.cloud/partner/{partnerId}` |

Partners targeting both platforms receive both endpoint sets with independent routing rules.

### 15.6 Platform-Scoped Access Control

Authorization enforces: `partner → platform → service → permission`

- Cross-platform escalation is blocked
- Platform-scoped keys ensure isolation
- Independent rate limiting per platform
- Platform-specific anomaly detection

### 15.7 Monitoring Separation

Metrics tracked separately per platform:
- Latency
- Error rates
- Throughput
- Incidents

Dashboards support filtering by platform.

### 15.8 Risk Scoring

Risk engine scores separately:
- `risk_korenet`: KoreNet-specific risk
- `risk_korenation`: KoreNation-specific risk
- `risk_combined`: Combined score (never reduces classification)

---

## 16. Audit & Retention

- All partner actions are logged immutably
- Audit events include: actor, action, timestamp, IP, user-agent
- Retention period: minimum 7 years (2,555 days)
- Logs are tamper-evident with hash chains
- Export available in JSON, CSV formats

---

## 17. Version History

| Version | Date | Changes |
|---------|------|---------|
| 7.7.7-platform | 2026-02-14 | Added multi-platform targeting (KoreNet/KoreNation/Both) |
| 7.7.7 | 2026-02-14 | Initial release - Complete partner integration platform |

---

*This playbook is auto-generated and maintained by the KoreNet Partner Integration Platform. It reflects the current system configuration and active policies.*
