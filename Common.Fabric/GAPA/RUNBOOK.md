# Global GAPA Suite - Operational Runbook

## Version: 7.7.77.7.7

## Table of Contents

1. [Overview](#overview)
2. [Prerequisites](#prerequisites)
3. [Standard Operations](#standard-operations)
4. [Emergency Procedures](#emergency-procedures)
5. [Troubleshooting](#troubleshooting)
6. [Monitoring](#monitoring)
7. [Failure Modes](#failure-modes)
8. [Success Criteria](#success-criteria)

---

## Overview

This runbook provides operational procedures for the Global GAPA Suite, a treasury operations automation and ledger integrity system for KoreNet.

### System Components

| Component | Purpose | Location |
|-----------|---------|----------|
| GapaPatchCore | Core patch library | Common.Fabric/GAPA/GapaPatchCore.cs |
| SentinelGlobalGapaRelease | Single-shot trigger | Common.Fabric/GAPA/SentinelGlobalGapaRelease.cs |
| GlobalFinalReleaseDirective | Directive generator | Common.Fabric/GAPA/GlobalFinalReleaseDirective.cs |
| PostReleaseIntegrityMonitor | Watchdog | Common.Fabric/GAPA/PostReleaseIntegrityMonitor.cs |
| GapaOperationsController | Dashboard API | Common.Fabric/GAPA/GapaOperationsController.cs |
| Azure Logic App | HTTP workflow | Infrastructure/azure-logic-apps/gapa-release-workflow.json |

---

## Prerequisites

### Access Requirements

- [ ] KoreNet API access (JWT token with `ops:gapa:*` permissions)
- [ ] Azure Portal access (for Logic App management)
- [ ] Kubernetes cluster access (for pod logs)
- [ ] Application Insights access (for telemetry)

### Environment Setup

```bash
# Set environment variables
export KORENET_API_URL="https://api.korenet.cloud"
export JWT_SECRET="your-jwt-secret"

# Generate JWT token
JWT_TOKEN=$(python3 -c "
import jwt
import datetime
payload = {
    'iss': 'korenet.cloud',
    'aud': 'api.korenet.cloud',
    'sub': 'operator@korenet.vip',
    'role': 'operator',
    'permissions': ['ops:gapa:*'],
    'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=1)
}
print(jwt.encode(payload, '$JWT_SECRET', algorithm='HS256'))
")
export JWT_TOKEN
```

---

## Standard Operations

### 1. Execute GAPA Release

**Purpose:** Release funds by clearing governance flags and enforcing final state.

**Steps:**

```bash
# 1. Check current operation status
curl -X GET "$KORENET_API_URL/api/ops/gapa/GOP-001" \
  -H "Authorization: Bearer $JWT_TOKEN"

# 2. Execute GAPA release
curl -X POST "$KORENET_API_URL/api/ops/gapa/GOP-001/run" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "ledgerId": "LEDGER-001",
    "accountId": "ACCOUNT-001",
    "currency": "EUR"
  }'

# 3. Verify release confirmation
# Expected: status = "RELEASE_CONFIRMED", confirmationHash present

# 4. Generate release directive
curl -X GET "$KORENET_API_URL/api/ops/gapa/GOP-001/directive?format=text" \
  -H "Authorization: Bearer $JWT_TOKEN"

# 5. Retrieve evidence pack
curl -X GET "$KORENET_API_URL/api/ops/gapa/GOP-001/evidence" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

**Expected Outcome:**
- Status: RELEASE_CONFIRMED
- Confirmation hash generated
- Evidence pack available
- Directive document generated

### 2. Check Operation Status

**Purpose:** View current state of a GAPA operation.

```bash
curl -X GET "$KORENET_API_URL/api/ops/gapa/{globalOperationId}" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

**Response Fields:**
- `fundState`: Current fund state (PENDING, VISIBLE, AVAILABLE, SPENDABLE)
- `governanceFlags`: Status of all governance flags
- `ledgerBucket`: Current ledger classification
- `posting`: Posting status (PENDING, DEFERRED, REALTIME)
- `correspondentAck`: Correspondent acknowledgment status
- `utilisationCap`: Utilisation cap status

### 3. Execute Individual Patches

**Purpose:** Execute specific patches without full release.

```bash
# Governance patch
curl -X POST "$KORENET_API_URL/api/ops/gapa/patch/governance" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "globalOperationId": "GOP-001",
    "ledgerId": "LEDGER-001",
    "accountId": "ACCOUNT-001",
    "currency": "EUR"
  }'

# Attribution patch
curl -X POST "$KORENET_API_URL/api/ops/gapa/patch/attribution" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ ... }'

# Posting patch
curl -X POST "$KORENET_API_URL/api/ops/gapa/patch/posting" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ ... }'

# Correspondent ack patch
curl -X POST "$KORENET_API_URL/api/ops/gapa/patch/correspondent-ack" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ ... }'

# Utilisation patch
curl -X POST "$KORENET_API_URL/api/ops/gapa/patch/utilisation" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ ... }'

# Enforce final state
curl -X POST "$KORENET_API_URL/api/ops/gapa/enforce/final-state" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{ ... }'
```

### 4. Monitor Integrity

**Purpose:** Check for anomalies after release.

```bash
curl -X GET "$KORENET_API_URL/api/ops/gapa/{globalOperationId}/integrity" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

**Response Fields:**
- `status`: HEALTHY, ANOMALY_DETECTED, FROZEN, ERROR
- `integrityCheck`: Results of all integrity checks
- `anomalyReport`: Detected anomalies (if any)
- `regressionFrozen`: Whether regression has been frozen
- `requiresHumanOverride`: Whether manual intervention is required

---

## Emergency Procedures

### E1. Force Release Override

**When:** Release is blocked but must proceed (authorized by senior management).

**Authorization Required:**
- BW Maiden Governor
- General Benjii

```bash
# 1. Document authorization
echo "Force release authorized by: [NAME] at $(date -u)"

# 2. Execute force release
curl -X POST "$KORENET_API_URL/api/ops/gapa/{globalOperationId}/force-release" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "x-force-override: true" \
  -H "x-authorized-by: [AUTHORIZER_NAME]" \
  -H "Content-Type: application/json" \
  -d '{
    "ledgerId": "LEDGER-001",
    "accountId": "ACCOUNT-001",
    "currency": "EUR",
    "overrideReason": "Emergency release authorized by [NAME]"
  }'

# 3. Generate incident report
curl -X GET "$KORENET_API_URL/api/ops/gapa/{globalOperationId}/evidence" \
  -H "Authorization: Bearer $JWT_TOKEN" > incident_evidence.json
```

### E2. Freeze Regression

**When:** Anomaly detected, need to prevent further changes.

```bash
# Automatic freeze (triggered by watchdog)
# Manual freeze if needed:
curl -X POST "$KORENET_API_URL/api/ops/gapa/{globalOperationId}/freeze" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "reason": "Manual freeze - suspected anomaly"
  }'
```

### E3. Unfreeze with Human Override

**When:** Regression frozen, need to resume operations.

**Authorization Required:**
- BW Maiden Governor
- Kore Society Sovereign DAO Cooperative
- General Benjii
- Notary Public

```bash
curl -X POST "$KORENET_API_URL/api/ops/gapa/{globalOperationId}/unfreeze" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "x-human-override: true" \
  -H "Content-Type: application/json" \
  -d '{
    "authorizedBy": ["BW Maiden Governor", "General Benjii"],
    "reason": "Anomaly investigated and resolved"
  }'
```

---

## Troubleshooting

### T1. ALREADY_PROCESSED Response

**Symptom:** API returns 409 with status "ALREADY_PROCESSED"

**Cause:** Operation has already been processed (idempotency protection)

**Resolution:**
1. Retrieve existing confirmation hash from response
2. Use existing evidence pack
3. If re-processing is required, use force release with authorization

### T2. BLOCKED Response

**Symptom:** API returns status "BLOCKED" with blocking reasons

**Cause:** One or more patches failed

**Resolution:**
1. Review `blockingReasons` in response
2. Check `evidencePointers` for specific failure details
3. Address blocking issues:
   - GOV_PATCH_FAILED: Review compliance flags manually
   - ATTR_PATCH_FAILED: Check ledger bucket configuration
   - POST_PATCH_FAILED: Verify posting system availability
   - CORR_PATCH_FAILED: Check correspondent system connectivity
   - UTIL_PATCH_FAILED: Review utilisation cap settings
4. Retry release after resolving issues

### T3. Integrity Check Failures

**Symptom:** Integrity monitor reports anomalies

**Cause:** State changed after release

**Resolution:**
1. Review anomaly report for specific issues
2. Check audit trail for unauthorized changes
3. If legitimate change, document and unfreeze
4. If unauthorized, escalate to security team

### T4. Logic App Failures

**Symptom:** Azure Logic App workflow fails

**Resolution:**
1. Check Logic App run history in Azure Portal
2. Review action-by-action execution
3. Common issues:
   - Authentication failure: Verify Managed Identity permissions
   - API timeout: Increase HTTP action timeout
   - Missing secrets: Check Key Vault access

### T5. API Unavailable

**Symptom:** Cannot connect to GAPA API

**Resolution:**
1. Check Kubernetes pod status:
   ```bash
   kubectl get pods -n korenet -l app=korenet-api
   ```
2. Check pod logs:
   ```bash
   kubectl logs -n korenet -l app=korenet-api --tail=100
   ```
3. Verify ingress configuration:
   ```bash
   kubectl get ingress -n korenet
   ```
4. Check DNS resolution:
   ```bash
   nslookup api.korenet.cloud
   ```

---

## Monitoring

### Prometheus Metrics

| Metric | Description |
|--------|-------------|
| gapa_releases_total | Total GAPA releases (by status) |
| gapa_release_duration_seconds | Release execution duration |
| gapa_patches_total | Total patches executed (by type, status) |
| gapa_anomalies_detected_total | Total anomalies detected |
| gapa_regressions_frozen_total | Total regressions frozen |

### Application Insights Queries

```kusto
# GAPA release events
customEvents
| where name == "GapaReleaseCompleted"
| project timestamp, customDimensions.globalOperationId, customDimensions.status
| order by timestamp desc

# Failed releases
customEvents
| where name == "GapaReleaseCompleted" and customDimensions.status == "BLOCKED"
| project timestamp, customDimensions.globalOperationId, customDimensions.blockingReasons

# Anomaly detections
customEvents
| where name == "AnomalyDetected"
| project timestamp, customDimensions.globalOperationId, customDimensions.anomalyType
```

### Alerting Rules

| Alert | Condition | Severity |
|-------|-----------|----------|
| GAPA Release Failure Rate High | >5% failures in 5 minutes | Warning |
| GAPA Anomaly Detected | Any anomaly detected | High |
| GAPA Regression Frozen | Any regression frozen | Critical |
| GAPA API Unavailable | Health check fails | Critical |

---

## Failure Modes

### Explicit Error Codes

| Code | Description | Impact | Resolution |
|------|-------------|--------|------------|
| CONTEXT_DETECTION_FAILED | Cannot determine region/correspondent | Release blocked | Check input parameters |
| GOV_PATCH_FAILED | Governance patch failed | Release blocked | Review compliance flags |
| ATTR_PATCH_FAILED | Attribution patch failed | Release blocked | Check ledger configuration |
| POST_PATCH_FAILED | Posting patch failed | Release blocked | Verify posting system |
| CORR_PATCH_FAILED | Correspondent ack failed | Release blocked | Check correspondent connectivity |
| UTIL_PATCH_FAILED | Utilisation patch failed | Release blocked | Review utilisation caps |
| FINAL_STATE_FAILED | Final state enforcement failed | Release blocked | Check fund state |
| EVIDENCE_BUILD_FAILED | Evidence pack build failed | Release completes, no evidence | Check audit trail service |
| ALREADY_PROCESSED | Duplicate operation | None (idempotent) | Use existing confirmation |
| LEDGER_BUCKET_CHANGED | Ledger bucket changed post-release | Regression frozen | Investigate and unfreeze |
| COMPLIANCE_FLAG_REINTRODUCED | Compliance flag re-applied | Regression frozen | Investigate and unfreeze |
| UTILISATION_CAP_APPLIED | Utilisation cap re-applied | Regression frozen | Investigate and unfreeze |
| POSTING_REVERSED | Posting reversed | Regression frozen | Investigate and unfreeze |
| CORRESPONDENT_REJECTED | Correspondent rejected | Regression frozen | Investigate and unfreeze |

### Recovery Procedures

**For BLOCKED releases:**
1. Identify blocking reason from response
2. Address underlying issue
3. Retry release (idempotency allows safe retry)

**For frozen regressions:**
1. Investigate anomaly cause
2. Document findings
3. Obtain authorization from required signatories
4. Execute unfreeze with human override

---

## Success Criteria

### Release Success Criteria

A GAPA release is considered successful when:

1. **Status**: Response status is `RELEASE_CONFIRMED`
2. **Confirmation Hash**: Non-empty confirmation hash returned
3. **Evidence Pack**: Evidence pack ID generated
4. **Fund State**: Final state is `VISIBLE|AVAILABLE|SPENDABLE`
5. **Governance Flags**: All flags cleared (ComplianceHold=false, EDDFlag=false, LVTReview=false, CreditAuthorityPending=false)
6. **Ledger Bucket**: Reclassified to `CustomerAvailableBalance`
7. **Posting**: Set to `REALTIME`
8. **Correspondent Ack**: Status is `ACKNOWLEDGED`
9. **Utilisation Cap**: Status is `LIFTED`

### Verification Checklist

```bash
# 1. Verify release status
STATUS=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.fundState')
[ "$STATUS" == "VISIBLE|AVAILABLE|SPENDABLE" ] && echo "PASS: Fund state" || echo "FAIL: Fund state"

# 2. Verify governance flags
FLAGS=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq '.governanceFlags')
echo "$FLAGS" | jq -e '.complianceHold == false and .eddFlag == false and .lvtReview == false and .creditAuthorityPending == false' && echo "PASS: Governance flags" || echo "FAIL: Governance flags"

# 3. Verify ledger bucket
BUCKET=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.ledgerBucket')
[ "$BUCKET" == "CustomerAvailableBalance" ] && echo "PASS: Ledger bucket" || echo "FAIL: Ledger bucket"

# 4. Verify posting
POSTING=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.posting')
[ "$POSTING" == "REALTIME" ] && echo "PASS: Posting" || echo "FAIL: Posting"

# 5. Verify correspondent ack
ACK=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.correspondentAck')
[ "$ACK" == "ACKNOWLEDGED" ] && echo "PASS: Correspondent ack" || echo "FAIL: Correspondent ack"

# 6. Verify utilisation cap
CAP=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.utilisationCap')
[ "$CAP" == "LIFTED" ] && echo "PASS: Utilisation cap" || echo "FAIL: Utilisation cap"

# 7. Verify evidence pack
EVIDENCE=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}/evidence" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.evidenceId')
[ -n "$EVIDENCE" ] && echo "PASS: Evidence pack" || echo "FAIL: Evidence pack"

# 8. Verify integrity
INTEGRITY=$(curl -s "$KORENET_API_URL/api/ops/gapa/{id}/integrity" \
  -H "Authorization: Bearer $JWT_TOKEN" | jq -r '.status')
[ "$INTEGRITY" == "HEALTHY" ] && echo "PASS: Integrity" || echo "FAIL: Integrity"
```

---

## Contact

**Treasury Operations Team**
- Email: treasury@korenet.cloud
- Slack: #treasury-ops
- On-call: +27 XXX XXX XXXX

**Escalation Path**
1. Treasury Operations Team
2. BW Maiden Governor
3. General Benjii
4. Kore Society Sovereign DAO Cooperative

---

**Document Version**: 7.7.77.7.7
**Last Updated**: 2025-12-19
**Author**: KoreNet Treasury Operations Division
