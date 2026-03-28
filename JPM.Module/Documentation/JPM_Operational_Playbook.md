# JPMorgan Chase Bank Integration
## Operational Playbook
### KoreNet Financial Infrastructure

---

**Document Version:** 77777.7.7  
**Classification:** OPERATIONAL - INTERNAL USE  
**Prepared by:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Date:** December 2024

---

## Table of Contents

1. Introduction
2. Daily Operations
3. Payment Processing Procedures
4. Sandbox Operations
5. Diagnostic Procedures
6. Forced Release Procedures
7. Compliance Operations
8. Incident Response
9. Escalation Procedures
10. Appendices

---

## 1. Introduction

### 1.1 Purpose

This playbook provides step-by-step operational procedures for the JPMorgan Chase Bank integration within KoreNet. It is designed for operations teams managing day-to-day payment processing, sandbox testing, and incident response.

### 1.2 Audience

- Operations Engineers
- Payment Operations Specialists
- Compliance Officers
- On-Call Engineers
- Support Teams

### 1.3 Prerequisites

- Access to KoreNet API (api.korenet.cloud)
- Access to JPM Module endpoints (jpm.korenet.cloud)
- Valid JWT authentication token
- LICK authentication credentials
- kubectl access to AKS cluster

---

## 2. Daily Operations

### 2.1 Morning Health Check

**Procedure:**

1. **Check Service Health**
   ```bash
   curl -s https://jpm.korenet.cloud/health | jq .
   ```
   Expected response: `{"status": "Healthy"}`

2. **Check Pod Status**
   ```bash
   kubectl get pods -n korenet -l app.kubernetes.io/name=jpm
   ```
   All pods should be in `Running` state with `3/3` ready.

3. **Check Recent Errors**
   ```bash
   kubectl logs -n korenet -l app.kubernetes.io/name=jpm --since=1h | grep -i error
   ```

4. **Verify Metrics**
   - Access Prometheus: https://prometheus.korenet.cloud
   - Check `jpm_payment_success_rate` > 99.9%
   - Check `jpm_payment_latency_p95` < 500ms

### 2.2 End-of-Day Reconciliation

**Procedure:**

1. **Generate Daily Report**
   ```bash
   curl -X GET "https://jpm.korenet.cloud/api/jpm/ledger/daily-report?date=$(date +%Y-%m-%d)" \
     -H "Authorization: Bearer $JWT_TOKEN"
   ```

2. **Verify Nostro/Vostro Balance**
   ```bash
   curl -X GET "https://jpm.korenet.cloud/api/jpm/ledger/nostro-vostro/NVM-JPM-CITI" \
     -H "Authorization: Bearer $JWT_TOKEN"
   ```

3. **Run Reconciliation**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/ledger/nostro-vostro/NVM-JPM-CITI/reconcile" \
     -H "Authorization: Bearer $JWT_TOKEN"
   ```

---

## 3. Payment Processing Procedures

### 3.1 Standard Payment Processing

**Procedure:**

1. **Initiate Payment**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/payment" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "debitAccountId": "VAULT-001",
       "creditAccountId": "BENEFICIARY-001",
       "amount": 100000.00,
       "currency": "USD",
       "beneficiaryName": "Acme Corporation",
       "beneficiaryAccount": "123456789",
       "beneficiaryBIC": "CITIUS33",
       "beneficiaryCountry": "US",
       "paymentPurpose": "Invoice Payment",
       "callbackUrl": "https://client.example.com/callback"
     }'
   ```

2. **Monitor Payment Status**
   ```bash
   curl -X GET "https://jpm.korenet.cloud/api/jpm/payment/status?instructionId=<INSTRUCTION_ID>" \
     -H "Authorization: Bearer $JWT_TOKEN"
   ```

3. **Verify Settlement**
   - Check ledger entries for debit/credit postings
   - Verify ULL broadcast completion
   - Confirm escrow release

### 3.2 High-Value Payment Processing

**For payments > $1,000,000 USD:**

1. **Obtain Multi-Signature Authorization**
   - Minimum 2 signers required
   - Contact authorized signatories:
     - General Benjii
     - BW Maiden
     - Governor
     - Kore Society Sovereign DAO Cooperative

2. **Generate LICK Signature**
   ```bash
   # Generate HMAC-SHA256 signature
   TIMESTAMP=$(date +%s)
   BODY='{"transactionId":"<TXN_ID>","amount":1000000}'
   SIGNATURE=$(echo -n "${BODY}${TIMESTAMP}" | openssl dgst -sha256 -hmac "$LICK_HMAC_KEY" | cut -d' ' -f2)
   
   curl -X POST "https://lick.korenet.cloud/api/authorize" \
     -H "x-lick-ts: $TIMESTAMP" \
     -H "x-lick-sig: $SIGNATURE" \
     -H "Content-Type: application/json" \
     -d "$BODY"
   ```

3. **Process Payment with Authorization**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/payment" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "X-LICK-Authorization: $LICK_AUTH_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "debitAccountId": "VAULT-001",
       "amount": 1000000.00,
       "currency": "USD",
       "multiSignatureAuth": {
         "signers": ["General Benjii", "BW Maiden"],
         "threshold": 2
       }
       ...
     }'
   ```

### 3.3 PACS.008 Message Generation

**Procedure:**

1. **Generate PACS.008 JSON**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/payment/pacs008" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "debitAccountId": "VAULT-001",
       "amount": 50000.00,
       "currency": "USD",
       "beneficiaryName": "Test Corp",
       "beneficiaryAccount": "987654321",
       "beneficiaryBIC": "HSBCUS33"
     }'
   ```

2. **Generate PACS.008 XML**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/payment/pacs008?asXml=true" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{...}'
   ```

---

## 4. Sandbox Operations

### 4.1 Creating a Sandbox Environment

**Procedure:**

1. **Create Sandbox**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/sandbox/create" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "config": {
         "environment": "SANDBOX",
         "enableLedgerSimulation": true,
         "enableNostroVostroMirror": true,
         "simulatedLatencyMs": 100,
         "simulatedFailureRate": 0.01
       },
       "initialBalances": {
         "SANDBOX-ACCOUNT-1": 10000000,
         "SANDBOX-ACCOUNT-2": 5000000
       }
     }'
   ```

2. **Note the Sandbox ID** from the response for subsequent operations.

### 4.2 Running Sandbox Simulations

**Ledger Simulation:**
```bash
curl -X POST "https://jpm.korenet.cloud/api/jpm/sandbox/<SANDBOX_ID>/simulate/ledger?amount=100000&currency=USD" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

**Nostro/Vostro Simulation:**
```bash
curl -X POST "https://jpm.korenet.cloud/api/jpm/sandbox/<SANDBOX_ID>/simulate/nostro-vostro?operation=CREDIT_NOSTRO&amount=50000" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

### 4.3 Resetting Sandbox

**Procedure:**
```bash
curl -X POST "https://jpm.korenet.cloud/api/jpm/sandbox/<SANDBOX_ID>/reset" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

---

## 5. Diagnostic Procedures

### 5.1 Diagnosing Stuck Ledger

**When to Use:** Payment appears stuck in PENDING status for > 30 minutes.

**Procedure:**

1. **Run Diagnostic**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/diagnostic/stuck-ledger" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "transactionId": "<TRANSACTION_ID>",
       "includeLedgerAnalysis": true,
       "includeNostroVostroCheck": true
     }'
   ```

2. **Analyze Response**
   - `stuckReason`: Identifies why the transaction is stuck
   - `stuckLocation`: Where in the pipeline the transaction is held
   - `canForceRelease`: Whether forced release is available
   - `requiredApprovals`: Who needs to approve release
   - `recommendedAction`: Suggested next steps

3. **Follow Recommended Action**
   - If `canForceRelease: true`, proceed to Section 6
   - If compliance hold, contact Compliance team
   - If technical issue, escalate to Engineering

### 5.2 Viewing Trace Logs

**Procedure:**
```bash
curl -X GET "https://jpm.korenet.cloud/api/jpm/diagnostic/trace/<TRANSACTION_ID>" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

**Trace Log Levels:**
- `INFO`: Normal operation events
- `WARN`: Potential issues requiring attention
- `ERROR`: Failures requiring investigation
- `DEBUG`: Detailed debugging information

---

## 6. Forced Release Procedures

### 6.1 Prerequisites

- Transaction must be eligible for forced release (`canForceRelease: true`)
- Minimum 2 authorized approvers
- Documented reason for forced release
- Audit trail requirements met

### 6.2 Forced Release Procedure

**CAUTION:** Forced release bypasses normal controls. Use only when necessary.

1. **Obtain Approvals**
   - Contact at least 2 authorized signatories
   - Document approval in ticketing system
   - Record reason for forced release

2. **Execute Forced Release**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/diagnostic/force-release" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "transactionId": "<TRANSACTION_ID>",
       "reason": "Stuck in compliance hold for 4 hours, manual review completed",
       "authorizedBy": "operator@korenet.cloud",
       "approvers": ["General Benjii", "BW Maiden"],
       "bypassComplianceCheck": false,
       "bypassBalanceCheck": false
     }'
   ```

3. **Verify Release**
   - Check payment status is now `RELEASED`
   - Verify ledger entries are posted
   - Confirm callback notification sent

4. **Document Incident**
   - Create incident report
   - Record audit trail ID from response
   - Update ticketing system

---

## 7. Compliance Operations

### 7.1 Compliance Alert Handling

**When Alert Received:**

1. **Review Alert Details**
   - Transaction ID
   - Alert type (sanctions, AML, KYC, FATF, OFAC)
   - Risk score
   - Flagged entities

2. **Investigate**
   - Pull full transaction details
   - Review beneficiary information
   - Check against compliance databases

3. **Decision**
   - **Clear**: Remove hold and process
   - **Block**: Reject transaction and notify
   - **Escalate**: Send to senior compliance officer

### 7.2 Manual Compliance Override

**Procedure:**

1. **Document Justification**
   - Reason for override
   - Supporting documentation
   - Approver signatures

2. **Execute Override**
   ```bash
   curl -X POST "https://jpm.korenet.cloud/api/jpm/compliance/override" \
     -H "Authorization: Bearer $JWT_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{
       "transactionId": "<TRANSACTION_ID>",
       "overrideType": "COMPLIANCE_CLEAR",
       "justification": "Manual review completed, false positive",
       "approvedBy": "compliance.officer@korenet.cloud",
       "documentationRef": "TICKET-12345"
     }'
   ```

---

## 8. Incident Response

### 8.1 Severity Classification

| Severity | Description | Response Time | Examples |
|----------|-------------|---------------|----------|
| P1 | Critical | 15 min | Service down, data breach |
| P2 | High | 1 hour | Payment failures > 1% |
| P3 | Medium | 4 hours | Single payment stuck |
| P4 | Low | 24 hours | Minor issues, cosmetic |

### 8.2 P1 Incident Response

1. **Acknowledge** (within 5 min)
   - Page on-call engineer
   - Create incident channel
   - Notify stakeholders

2. **Assess** (within 15 min)
   - Identify scope of impact
   - Determine root cause
   - Identify mitigation options

3. **Mitigate** (ASAP)
   - Implement temporary fix
   - Restore service
   - Monitor for recurrence

4. **Resolve**
   - Implement permanent fix
   - Verify resolution
   - Close incident

5. **Post-Mortem** (within 48 hours)
   - Document timeline
   - Identify root cause
   - Define preventive actions

### 8.3 Common Issues and Resolutions

| Issue | Symptoms | Resolution |
|-------|----------|------------|
| Pod CrashLoopBackOff | Pods restarting | Check logs, increase resources |
| High Latency | P95 > 1s | Scale pods, check dependencies |
| Payment Failures | Error rate > 1% | Check compliance service, ledger |
| Callback Failures | Webhooks not delivered | Check callback URLs, retry |

---

## 9. Escalation Procedures

### 9.1 Escalation Matrix

| Level | Contact | When to Escalate |
|-------|---------|------------------|
| L1 | Operations Team | Initial contact |
| L2 | Senior Operations | L1 unable to resolve in 30 min |
| L3 | Engineering | Technical issues requiring code changes |
| L4 | Management | Business impact, customer escalation |

### 9.2 Contact Information

| Role | Contact | Hours |
|------|---------|-------|
| Operations | ops@korenet.cloud | 24/7 |
| Engineering | eng@korenet.cloud | Business hours |
| Compliance | compliance@korenet.cloud | Business hours |
| Security | security@korenet.cloud | 24/7 |
| Executive | executive@korenet.cloud | Escalation only |

---

## 10. Appendices

### Appendix A: API Quick Reference

| Operation | Endpoint | Method |
|-----------|----------|--------|
| Process Payment | /api/jpm/payment | POST |
| Get Status | /api/jpm/payment/status | GET |
| Generate PACS.008 | /api/jpm/payment/pacs008 | POST |
| Create Sandbox | /api/jpm/sandbox/create | POST |
| Reset Sandbox | /api/jpm/sandbox/{id}/reset | POST |
| Diagnose Stuck | /api/jpm/diagnostic/stuck-ledger | POST |
| Force Release | /api/jpm/diagnostic/force-release | POST |
| Get Trace Logs | /api/jpm/diagnostic/trace/{id} | GET |

### Appendix B: Environment Variables

| Variable | Description |
|----------|-------------|
| JWT_TOKEN | Authentication token |
| LICK_HMAC_KEY | LICK authentication key |
| JPM_API_URL | JPM module base URL |
| KORENET_API_URL | KoreNet API base URL |

### Appendix C: Useful kubectl Commands

```bash
# Get JPM pods
kubectl get pods -n korenet -l app.kubernetes.io/name=jpm

# View logs
kubectl logs -n korenet -l app.kubernetes.io/name=jpm -f

# Describe pod
kubectl describe pod -n korenet <POD_NAME>

# Port forward for local testing
kubectl port-forward -n korenet svc/jpm 8080:8080

# Scale deployment
kubectl scale deployment jpm -n korenet --replicas=5
```

---

**Document Control**

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 77777.7.7 | Dec 2024 | Kore Collective | Initial release |

---

*This document is the property of Kore Collective Pty Ltd (Reg: 2020/118214/07). Unauthorized distribution is prohibited.*
