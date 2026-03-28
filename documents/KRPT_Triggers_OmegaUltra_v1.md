# OMEGA ULTRA SOVEREIGN EDITION
## KRPT (Cryptographic Receipt Token) Triggers Documentation v1

**Document Version:** 1.0.0  
**Effective Date:** 2025-11-29  
**Classification:** TECHNICAL SPECIFICATION

---

## Overview

The KRPT (Cryptographic Receipt Token) system is a core component of the Omega Ultra Sovereign Edition visibility and reporting stack. KRPTs provide cryptographic proof of vault operations, ensuring auditability, traceability, and compliance across all financial positions within the KoreNet ecosystem.

---

## KRPT Structure

Each KRPT record follows the schema defined in `krpt-metadata-schema.json` and contains the following sections:

### 1. KRPT Header

```json
{
  "krpt_header": {
    "version": "v1.0.0",
    "krpt_id": "KRPT-{UUID}",
    "created_at": "ISO8601_TIMESTAMP",
    "expires_at": "ISO8601_TIMESTAMP",
    "issuer": "OMEGA_ULTRA_ENGINE"
  }
}
```

### 2. Vault Operation

```json
{
  "vault_operation": {
    "vault_id": "KV-{VAULT_IDENTIFIER}",
    "instruction_type": "visibility_sweep|transfer|mint|burn|dissolve",
    "amount": "0.0000",
    "currency": "EUR|USD|ZAR|USDT|USDC|BTC|ETH|BNB|SOL",
    "target_vault_id": "KV-{TARGET_IDENTIFIER}",
    "operation_reference": "OUVR-{REPORT_ID}-{POSITION_ID}"
  }
}
```

### 3. Authorization

```json
{
  "authorization": {
    "signers": [
      "BW Maiden Governor",
      "Kore Society Sovereign DAO Cooperative",
      "General Benjii",
      "Notary Public"
    ],
    "signature_threshold": 4,
    "signatures": [],
    "authorization_status": "pending|authorized|rejected"
  }
}
```

### 4. Validation

```json
{
  "validation": {
    "schema_validation": {
      "status": "passed|failed",
      "validator": "Draft202012Validator",
      "validation_timestamp": "ISO8601_TIMESTAMP",
      "errors": []
    },
    "business_rules": {
      "high_value_check": false,
      "compliance_check": true,
      "risk_assessment": "low|medium|high"
    }
  }
}
```

### 5. Execution

```json
{
  "execution": {
    "execution_status": "pending|in_progress|completed|failed",
    "execution_timestamp": "ISO8601_TIMESTAMP",
    "completion_timestamp": "ISO8601_TIMESTAMP",
    "transaction_hash": "0x{HASH}",
    "block_number": 12345678,
    "gas_used": 21000,
    "error_message": null
  }
}
```

### 6. Audit Metadata

```json
{
  "audit_metadata": {
    "audit_id": "AUD-{UUID}",
    "compliance_framework": "OMEGA_ULTRA_ENGINE_v1.0",
    "regulatory_flags": ["AML", "KYC", "SANCTIONS"],
    "retention_period": "P7Y",
    "encryption_status": "encrypted"
  }
}
```

---

## Trigger Types

### 1. VISIBILITY_SWEEP

Triggers a read-only visibility sweep across all configured vaults, accounts, and chains.

**Endpoint:** `POST /api/omega-ultra/krpt/trigger`

**Request:**
```json
{
  "triggerType": "VISIBILITY_SWEEP",
  "mode": "READ_ONLY",
  "visibilityRequest": {
    "mode": "READ_ONLY",
    "fromDate": "2025-01-01T00:00:00Z",
    "toDate": "2025-12-31T23:59:59Z",
    "bankFilter": ["BANK-FNB-ZA", "BANK-HSBC-HK"],
    "vaultFilter": ["KV-MASTER-EUR-500B"],
    "chainFilter": ["CHAIN-ETH", "CHAIN-BTC"],
    "includeTransactions": true,
    "includePositions": true,
    "includeBankSummaries": true
  },
  "requestedBy": "system_admin",
  "correlationId": "UUID"
}
```

**Response:**
```json
{
  "jobId": "JOB-{UUID}",
  "status": "COMPLETED",
  "queuedAt": "ISO8601_TIMESTAMP",
  "mode": "READ_ONLY",
  "generatedKrpts": [...],
  "reportPath": "/path/to/output"
}
```

### 2. BANK_LETTER_GENERATION

Triggers generation of bank officer letters for specified banks.

**Endpoint:** `POST /api/omega-ultra/banks/{bankId}/letter`

**Request:**
```json
{
  "outputFormat": "PDF",
  "requestedBy": "compliance_officer"
}
```

### 3. FULL_REPORT_EXPORT

Triggers export of full visibility report in JSON and CSV formats.

**Endpoint:** `GET /api/omega-ultra/visibility/report`  
**Endpoint:** `GET /api/omega-ultra/visibility/report/csv`

---

## Sentinel Integration

### CLI Triggers

The KRPT system integrates with Sentinel for CLI-based job triggering:

```bash
# Trigger visibility sweep via Sentinel CLI
sentinel krpt trigger --type VISIBILITY_SWEEP --mode READ_ONLY

# Trigger with specific vault filter
sentinel krpt trigger --type VISIBILITY_SWEEP --vaults KV-MASTER-EUR-500B,KV-CRYPTO-90B

# Trigger bank letter generation
sentinel krpt trigger --type BANK_LETTER --bank BANK-HSBC-HK --format PDF

# Get KRPT status
sentinel krpt status --job-id JOB-{UUID}

# List pending KRPTs
sentinel krpt list --status pending
```

### API Triggers

Sentinel can also trigger KRPT jobs via the REST API:

```bash
# Trigger via API
curl -X POST https://api.korenet.cloud/api/omega-ultra/krpt/trigger \
  -H "Authorization: Bearer {JWT_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "triggerType": "VISIBILITY_SWEEP",
    "mode": "READ_ONLY",
    "requestedBy": "sentinel"
  }'
```

### gRPC Integration

For internal module communication, KRPT triggers use gRPC through the Fabric layer:

```protobuf
service OmegaUltraKrptService {
  rpc TriggerKrptGeneration(KrptTriggerRequest) returns (KrptTriggerResponse);
  rpc GetKrptRecord(GetKrptRequest) returns (KrptRecord);
  rpc GetPendingKrpts(Empty) returns (KrptRecordList);
}
```

---

## Execution Modes

### READ_ONLY Mode (v1 Default)

In READ_ONLY mode, the KRPT system:

- Enumerates all vaults, accounts, and chains
- Generates KRPT records with `execution_status: "pending"`
- Does NOT execute any live mutations on external systems
- Produces visibility reports for audit purposes
- Generates bank officer letters for review

**Constraints:**
- No settlement execution
- No fund transfers
- No blockchain transactions
- No external API mutations

### ACTIVE Mode (Future)

Active mode will enable:

- Live execution of KRPT instructions
- Settlement processing
- Fund transfers between vaults
- Blockchain transaction submission
- ULL broadcast for active transactions

**Requirements for ACTIVE mode:**
- All 4 signatories must authorize
- Compliance team sign-off
- Technical readiness checklist completed
- Rollback plan in place

---

## Authorization Flow

### 4-Signatory Requirement

All KRPT executions require authorization from 4 signatories:

1. **BW Maiden Governor** - Primary authorization
2. **Kore Society Sovereign DAO Cooperative** - Institutional authorization
3. **General Benjii** - Military authorization
4. **Notary Public** - Legal witness

### Authorization Process

```
1. KRPT Generated → authorization_status: "pending"
2. Signatory 1 Signs → signatures.length: 1
3. Signatory 2 Signs → signatures.length: 2
4. Signatory 3 Signs → signatures.length: 3
5. Signatory 4 Signs → signatures.length: 4, authorization_status: "authorized"
6. Execution Proceeds (if ACTIVE mode)
```

### Override Capability

Bryan and General Benjii can override the 4-signatory requirement when needed for operational flexibility.

---

## Risk Assessment

### High-Value Check

Transactions exceeding thresholds trigger additional review:

| Currency | High-Value Threshold | Risk Level |
|----------|---------------------|------------|
| EUR | 10,000,000 | HIGH |
| USD | 10,000,000 | HIGH |
| ZAR | 150,000,000 | HIGH |
| BTC | 100 | HIGH |
| ETH | 1,000 | HIGH |

### Compliance Checks

All KRPTs undergo:

- AML (Anti-Money Laundering) screening
- KYC (Know Your Customer) verification
- OFAC sanctions check
- FATF compliance validation

---

## Audit Trail

### Retention Policy

- KRPT records: 7 years (P7Y)
- Audit logs: 10 years
- Blockchain anchors: Permanent

### Audit Events

| Event | Description |
|-------|-------------|
| KRPT_GENERATED | New KRPT record created |
| KRPT_SIGNED | Signatory added signature |
| KRPT_AUTHORIZED | All signatures collected |
| KRPT_EXECUTED | Execution completed |
| KRPT_FAILED | Execution failed |
| KRPT_EXPORTED | Records exported to file |

---

## Error Handling

### Error Codes

| Code | Description | Resolution |
|------|-------------|------------|
| INVALID_MODE | Mode not READ_ONLY in v1 | Use READ_ONLY mode |
| INSUFFICIENT_SIGNATURES | Not enough signatories | Collect required signatures |
| VAULT_NOT_FOUND | Vault ID not in registry | Verify vault configuration |
| COMPLIANCE_FAILED | Compliance check failed | Review compliance status |
| EXECUTION_TIMEOUT | Execution timed out | Retry or escalate |

### Rollback Procedures

In case of execution failure:

1. Set KRPT status to "failed"
2. Log error details to audit trail
3. Notify stakeholders
4. Initiate rollback if partial execution occurred
5. Generate incident report

---

## Configuration

### Environment Variables

```yaml
OMEGA_ULTRA_MODE: READ_ONLY
OMEGA_ULTRA_VERSION: 77777.7.7
OMEGA_ULTRA_KRPT_RETENTION: P7Y
OMEGA_ULTRA_SIGNATURE_THRESHOLD: 4
OMEGA_ULTRA_HIGH_VALUE_EUR: 10000000
OMEGA_ULTRA_HIGH_VALUE_USD: 10000000
```

### Helm Values

```yaml
omegaUltra:
  enabled: true
  mode: READ_ONLY
  version: "77777.7.7"
  krpt:
    retentionPeriod: P7Y
    signatureThreshold: 4
    highValueThresholds:
      EUR: 10000000
      USD: 10000000
      ZAR: 150000000
```

---

## API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/omega-ultra/dashboard | Get dashboard summary |
| POST | /api/omega-ultra/visibility/sweep | Run visibility sweep |
| GET | /api/omega-ultra/visibility/report | Get JSON report |
| GET | /api/omega-ultra/visibility/report/csv | Get CSV report |
| GET | /api/omega-ultra/banks | List all banks |
| GET | /api/omega-ultra/banks/{id} | Get bank details |
| POST | /api/omega-ultra/banks/{id}/letter | Generate bank letter |
| GET | /api/omega-ultra/banks/{id}/letter/download | Download letter PDF |
| GET | /api/omega-ultra/chains | List all chains |
| POST | /api/omega-ultra/krpt/trigger | Trigger KRPT generation |
| GET | /api/omega-ultra/krpt/{id} | Get KRPT record |
| GET | /api/omega-ultra/krpt/pending | List pending KRPTs |
| GET | /api/omega-ultra/actions | List required actions |
| GET | /api/omega-ultra/templates/letter | Get letter template |
| GET | /api/omega-ultra/checklist/read-only-to-active | Get transition checklist |

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2025-11-29 | Initial release - READ_ONLY mode |

---

*Kore Collective Pty Ltd*  
*Military Sovereign Omniversal Universal Passport Symbolic KoreOrchestrator*  
*Version 77777.7.7 - GLOBALLY ACTIVATED*
