# Sentinel Visibility Watchdog - Operational Runbook

## Overview

The Sentinel Visibility Watchdog is a production-grade system that auto-escalates when a payment is settled/credited in KoreNet but beneficiary visibility is not confirmed within SLA.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    KoreNet Event Sources                         │
│  (TransferCompleted, CreditConfirmed, BankAckReceived, POP)     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│              Visibility Watchdog Service                         │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │ Event Ingestion │  │   SLA Engine    │  │   Escalation    │  │
│  │   (Idempotent)  │  │  (1-min loop)   │  │   Orchestrator  │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Escalation Channels                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐ │
│  │  Teams   │  │  Email   │  │   CRM    │  │   Service Bus    │ │
│  │ Webhook  │  │  SMTP/   │  │   Case   │  │ EscalationRaised │ │
│  │          │  │ SendGrid │  │ Creation │  │     Message      │ │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Escalation Ladder

The default escalation ladder (configurable per rail+bank):

| Level | Time After Credit Confirmed | Channels | Description |
|-------|----------------------------|----------|-------------|
| 1 | 10 minutes | Teams | Initial alert to #ops-payments |
| 2 | 30 minutes | Teams, Email | Escalate to ops team + bank liaison |
| 3 | 60 minutes | Teams, Email, CRM | Create CRM case, notify management |
| 4 | 120 minutes | Teams, Email, CRM, ServiceBus | Critical escalation, publish event |

### Rail-Specific Ladders

| Rail | L1 | L2 | L3 | L4 | Notes |
|------|----|----|----|----|-------|
| EFT | 10m | 30m | 60m | 120m | South African EFT default |
| SWIFT | 15m | 45m | 90m | 180m | International wire transfers |
| SEPA | 10m | 30m | 60m | 120m | European payments |
| FEDWIRE | 5m | 15m | 30m | 60m | US real-time gross settlement |
| RTP | 5m | 15m | 30m | 60m | Real-time payments |
| ACH | 30m | 60m | 120m | 240m | Batch processing, longer SLA |

## Database Tables

### payment_visibility_state

Tracks the visibility state of each payment:

| Column | Type | Description |
|--------|------|-------------|
| id | BIGINT | Primary key |
| kore_id | UUID | Unique KoreNet transaction ID |
| transfer_id | VARCHAR(100) | External transfer reference |
| rail | VARCHAR(20) | Payment rail (EFT, SWIFT, etc.) |
| bank | VARCHAR(50) | Bank SWIFT BIC |
| settlement_status | VARCHAR(30) | INITIATED, SUBMITTED, SETTLED, CREDIT_CONFIRMED |
| visibility_status | VARCHAR(20) | UNKNOWN, NOT_CONFIRMED, CONFIRMED |
| escalation_level | INT | Current escalation level (0-4) |
| next_escalation_at | TIMESTAMPTZ | When next escalation fires |
| evidence_refs | JSONB | UETR, EFT confirmation, POP ID, etc. |

### escalation_event_log

Audit log of all escalation actions:

| Column | Type | Description |
|--------|------|-------------|
| id | BIGINT | Primary key |
| kore_id | UUID | Related payment |
| level | INT | Escalation level |
| channel | VARCHAR(30) | Teams, Email, CRM, ServiceBus |
| result | VARCHAR(20) | SUCCESS, FAILED, PARTIAL |
| reference_id | VARCHAR(200) | Channel-specific reference |

## Operations

### Confirming Visibility

When a beneficiary confirms they can see the funds:

**Via API:**
```bash
curl -X POST https://sentinel.korenet.cloud/api/v1/visibility/confirm \
  -H "Content-Type: application/json" \
  -d '{
    "koreId": "550e8400-e29b-41d4-a716-446655440000",
    "confirmedBy": "ops-agent@korenet.cloud",
    "channel": "Phone",
    "note": "Beneficiary confirmed via phone call at 14:30 UTC"
  }'
```

**Via Sentinel UI:**
1. Navigate to https://sentinel.korenet.cloud/visibility/{koreId}
2. Click "Confirm Visibility"
3. Enter confirmation details
4. Submit

### Checking Visibility Status

```bash
curl https://sentinel.korenet.cloud/api/v1/visibility/{koreId}
```

### Anti-Duplicate Guardrail

The system prevents payment replay/resend when:
- Settlement status is `CREDIT_CONFIRMED`
- Visibility status is `NOT_CONFIRMED`

This ensures the escalation workflow is followed rather than blindly resending payments.

## Monitoring

### Key Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `visibility_watchdog_payments_due` | Payments awaiting escalation | > 100 |
| `visibility_watchdog_escalations_sent` | Escalations sent per minute | Baseline + 50% |
| `visibility_watchdog_escalation_failures` | Failed escalation attempts | > 5/min |
| `visibility_watchdog_avg_confirmation_time` | Time to visibility confirmation | > 60 min |

### Health Check

```bash
curl https://sentinel.korenet.cloud/health
```

### Logs

```bash
kubectl logs -l app=sentinel-worker -n default --tail=100 -f
```

Filter for visibility watchdog:
```bash
kubectl logs -l app=sentinel-worker -n default | grep "VisibilityWatchdog"
```

## Troubleshooting

### Escalations Not Firing

1. Check if watchdog is enabled:
   ```bash
   kubectl get configmap sentinel-worker-visibility-watchdog -o yaml
   ```

2. Verify database connectivity:
   ```bash
   kubectl exec -it deploy/sentinel-worker -- dotnet ef database update --dry-run
   ```

3. Check for payments due:
   ```sql
   SELECT COUNT(*) FROM payment_visibility_state 
   WHERE visibility_status != 'CONFIRMED' 
   AND next_escalation_at <= NOW();
   ```

### Teams Notifications Not Arriving

1. Verify webhook URL is configured
2. Check escalation event log for errors:
   ```sql
   SELECT * FROM escalation_event_log 
   WHERE channel = 'Teams' AND result = 'FAILED' 
   ORDER BY sent_at DESC LIMIT 10;
   ```

### Email Escalations Failing

1. Check SendGrid API key is valid
2. Verify sender email is verified in SendGrid
3. Check email escalation logs

### High Escalation Volume

1. Check for systemic issues with receiving banks
2. Review if SLA timings are appropriate
3. Consider adjusting ladder for specific rails/banks

## Configuration Changes

### Adjusting SLA Timings

Update the ConfigMap:
```yaml
visibilityWatchdog:
  sla:
    rails:
      eft:
        escalationLadderMinutes: [15, 45, 90, 180]  # Adjusted timings
```

Apply:
```bash
helm upgrade sentinel-worker ./charts/sentinel-worker -f values-visibility-watchdog.yaml
```

### Adding Bank-Specific Configuration

```yaml
visibilityWatchdog:
  sla:
    bankConfigs:
      "EFT:NEWBANK":
        escalationLadderMinutes: [20, 60, 120, 240]
```

### Disabling Watchdog (Emergency)

```yaml
visibilityWatchdog:
  enabled: false
```

## Recovery Procedures

### Database Recovery

If the visibility state table is corrupted:

1. Stop the watchdog worker
2. Restore from backup
3. Re-process events from Service Bus dead-letter queue
4. Restart watchdog worker

### Clearing Stuck Escalations

```sql
-- Reset escalation for specific payment
UPDATE payment_visibility_state 
SET escalation_level = 0, 
    next_escalation_at = NOW() + INTERVAL '10 minutes'
WHERE kore_id = '550e8400-e29b-41d4-a716-446655440000';
```

### Bulk Visibility Confirmation

For known good payments (e.g., after bank confirmation):

```sql
UPDATE payment_visibility_state 
SET visibility_status = 'CONFIRMED',
    visibility_confirmed_at = NOW(),
    confirmed_by = 'bulk-ops',
    confirmation_channel = 'BankStatement',
    next_escalation_at = NULL
WHERE kore_id IN ('...', '...');
```

## Contacts

| Role | Contact | Escalation |
|------|---------|------------|
| Ops Team | ops-payments@korenet.cloud | L1-L2 |
| Bank Liaison | bank-liaison@korenet.cloud | L2-L3 |
| Management | ops-management@korenet.cloud | L3-L4 |
| On-Call | +27 XXX XXX XXXX | L4 |

## Change Log

| Date | Version | Change |
|------|---------|--------|
| 2026-01-06 | 1.0.0 | Initial release |
