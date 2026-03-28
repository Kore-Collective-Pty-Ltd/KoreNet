# Payment Finality & Posting Orchestrator - Failure Mode Analysis

## Overview

This document analyzes potential failure modes in the Payment Finality & Posting Orchestrator and defines the system's response to each failure scenario. The system is designed with the principle that **no failure should ever result in money appearing to exist when it doesn't**.

## Failure Categories

### 1. Settlement Failures

#### 1.1 Interbank Settlement Not Confirmed

**Scenario:** Payment instruction sent but no MT202/CHIPS/Fedwire confirmation received.

| Aspect | Detail |
|--------|--------|
| Detection | Settlement Sentinel monitors for confirmation within SLA |
| Impact | Payment stuck at INSTRUCTION_ACCEPTED state |
| System Response | Auto-escalate, block downstream, generate ops incident |
| Customer Impact | Funds NOT visible, NOT spendable |
| Recovery | Manual investigation, resubmission, or reversal |

**State Machine Behavior:**
```
INSTRUCTION_ACCEPTED → [BLOCKED] → Cannot proceed to INTERBANK_SETTLED
```

#### 1.2 Nostro Credit Not Confirmed

**Scenario:** Interbank settlement confirmed but nostro account credit not verified.

| Aspect | Detail |
|--------|--------|
| Detection | Settlement Sentinel monitors nostro statements |
| Impact | Payment stuck at INTERBANK_SETTLED state |
| System Response | Auto-escalate, request nostro reconciliation |
| Customer Impact | Funds NOT visible, NOT spendable |
| Recovery | Nostro reconciliation, correspondent bank inquiry |

### 2. Posting Failures

#### 2.1 GL Posting Failure

**Scenario:** Treasury booking complete but GL posting fails.

| Aspect | Detail |
|--------|--------|
| Detection | Posting Sentinel monitors GL credits |
| Impact | Payment stuck at TREASURY_BOOKED state |
| System Response | Auto-escalate to treasury + ops, freeze customer status |
| Customer Impact | Funds NOT visible, NOT spendable |
| Recovery | GL system investigation, manual posting |

**Critical Rule:** No client balance changes without GL backing.

#### 2.2 Sub-ledger Posting Failure

**Scenario:** GL posted but sub-ledger posting fails.

| Aspect | Detail |
|--------|--------|
| Detection | Posting Sentinel monitors sub-ledger updates |
| Impact | Payment stuck at GL_POSTED state |
| System Response | Auto-escalate, freeze customer status, audit log |
| Customer Impact | Funds NOT visible in portal, NOT spendable |
| Recovery | Sub-ledger system investigation, manual posting |

### 3. Reconciliation Failures

#### 3.1 Nostro vs GL Mismatch

**Scenario:** Nostro balance does not equal GL balance.

| Aspect | Detail |
|--------|--------|
| Detection | Reconciliation Engine continuous verification |
| Impact | Payment cannot proceed to RECONCILED state |
| System Response | Create exception record, start aging timer, immutable audit log |
| Customer Impact | Funds NOT economically final |
| Recovery | Investigate break, adjust entries, re-reconcile |

**Reconciliation Rule:**
```
Nostro Balance = GL Balance (tolerance: 0.01)
```

#### 3.2 GL vs Sub-ledger Mismatch

**Scenario:** GL balance does not equal sum of sub-ledgers.

| Aspect | Detail |
|--------|--------|
| Detection | Reconciliation Engine continuous verification |
| Impact | Payment cannot proceed to RECONCILED state |
| System Response | Create exception record, start aging timer, immutable audit log |
| Customer Impact | Funds NOT economically final |
| Recovery | Investigate break, adjust entries, re-reconcile |

**Reconciliation Rule:**
```
GL Balance = Σ(Sub-ledger Balances) (tolerance: 0.01)
```

#### 3.3 Missing Settlement Artifact

**Scenario:** No external settlement proof available.

| Aspect | Detail |
|--------|--------|
| Detection | Reconciliation Engine artifact verification |
| Impact | Payment cannot be reconciled |
| System Response | Exception record, escalation |
| Customer Impact | Funds NOT economically final |
| Recovery | Obtain settlement artifact from correspondent/rail |

**Critical Rule:** No GL without external settlement proof.

### 4. Classification Failures

#### 4.1 Unknown Booking Classification

**Scenario:** Payment cannot be automatically classified.

| Aspect | Detail |
|--------|--------|
| Detection | Booking Classification Engine |
| Impact | Payment routed to SUSPENSE (HARD ALERT) |
| System Response | Block finality, trigger human review, permanent log |
| Customer Impact | Funds NOT economically final until classified |
| Recovery | Human review, manual classification |

**Critical Rule:** No silent suspense allowed.

#### 4.2 Wrong Classification Detected

**Scenario:** Payment classified incorrectly.

| Aspect | Detail |
|--------|--------|
| Detection | Human review or automated validation |
| Impact | Finality blocked |
| System Response | Block finality, trigger human review, permanent log |
| Customer Impact | Funds NOT economically final until corrected |
| Recovery | Reclassify, adjust GL entries, re-reconcile |

### 5. Economic Finality Gate Failures

#### 5.1 Client Cannot Withdraw

**Scenario:** All posting complete but withdrawal blocked.

| Aspect | Detail |
|--------|--------|
| Detection | Economic Finality Gate check |
| Impact | Payment stuck at RECONCILED state |
| System Response | Investigate withdrawal block, escalate |
| Customer Impact | Funds visible but NOT spendable |
| Recovery | Remove withdrawal block, verify conditions |

#### 5.2 Legal Ownership Not Established

**Scenario:** All posting complete but legal ownership unclear.

| Aspect | Detail |
|--------|--------|
| Detection | Economic Finality Gate check |
| Impact | Payment stuck at RECONCILED state |
| System Response | Escalate to legal/compliance |
| Customer Impact | Funds visible but NOT legally owned |
| Recovery | Establish legal ownership, document |

### 6. System Failures

#### 6.1 Database Unavailable

**Scenario:** Azure PostgreSQL unavailable.

| Aspect | Detail |
|--------|--------|
| Detection | Connection failure, health check |
| Impact | All operations blocked |
| System Response | Retry with exponential backoff, failover |
| Customer Impact | No new payments processed |
| Recovery | Database recovery, replay queued events |

#### 6.2 Message Bus Failure

**Scenario:** Azure Service Bus unavailable.

| Aspect | Detail |
|--------|--------|
| Detection | Connection failure, health check |
| Impact | Event-driven processing blocked |
| System Response | 3-tier failover (Service Bus → Redis → gRPC) |
| Customer Impact | Delayed processing |
| Recovery | Message bus recovery, replay queued events |

#### 6.3 Sentinel Service Failure

**Scenario:** Settlement or Posting Sentinel unavailable.

| Aspect | Detail |
|--------|--------|
| Detection | Health check, monitoring |
| Impact | SLA monitoring disabled |
| System Response | Alert ops, manual monitoring |
| Customer Impact | Potential delayed escalation |
| Recovery | Service recovery, catch-up monitoring |

## Failure Response Matrix

| Failure Type | State Blocked | Customer Sees | Auto-Escalate | Human Gate |
|--------------|---------------|---------------|---------------|------------|
| Settlement not confirmed | INSTRUCTION_ACCEPTED | Nothing | Yes | Tier 5 |
| Nostro not confirmed | INTERBANK_SETTLED | Nothing | Yes | Tier 5 |
| GL not posted | TREASURY_BOOKED | Nothing | Yes | Tier 3 |
| Sub-ledger not posted | GL_POSTED | Nothing | Yes | Tier 3 |
| Nostro ≠ GL | SUBLEDGER_POSTED | Pending | Yes | Tier 4 |
| GL ≠ Σ Sub-ledgers | SUBLEDGER_POSTED | Pending | Yes | Tier 4 |
| Unknown classification | NOSTRO_CONFIRMED | Nothing | Yes | Tier 2 |
| Cannot withdraw | RECONCILED | Visible | Yes | Tier 3 |
| No legal ownership | RECONCILED | Visible | Yes | Tier 4 |

## Recovery Procedures

### Standard Recovery Flow

```
1. Detect failure (Sentinel/Engine)
2. Create exception record
3. Start aging timer
4. Auto-escalate per tier
5. Generate evidence pack
6. Human review (if required)
7. Apply correction
8. Re-verify conditions
9. Resume state machine
10. Audit log completion
```

### Emergency Recovery Flow

```
1. Detect critical failure
2. Freeze all affected payments
3. Notify executive channel
4. Assemble regulatory pack
5. Human gate required
6. Apply emergency correction
7. Full audit trail
8. Post-incident review
```

## Monitoring and Alerting

### Key Metrics

| Metric | Threshold | Alert Level |
|--------|-----------|-------------|
| Payments stuck > 1 hour | > 10 | WARNING |
| Payments stuck > 4 hours | > 5 | CRITICAL |
| Reconciliation breaks | > 0 | WARNING |
| Aged breaks > 24 hours | > 0 | CRITICAL |
| SLA breaches | > 0 | WARNING |
| Unknown classifications | > 0 | WARNING |

### Health Checks

```
GET /health/finality
{
  "status": "healthy",
  "components": {
    "database": "healthy",
    "settlementSentinel": "healthy",
    "postingSentinel": "healthy",
    "reconciliationEngine": "healthy",
    "bookingClassification": "healthy"
  },
  "metrics": {
    "pendingPayments": 42,
    "slaBreaches": 0,
    "reconciliationBreaks": 0,
    "unknownClassifications": 0
  }
}
```

## Invariants (Never Violated)

1. **No payment marked successful based on rail alone**
2. **No silent suspense**
3. **No manual ops for finality**
4. **No client balance changes without GL backing**
5. **No GL without external settlement proof**
6. **No skipping states in the 9-state machine**
7. **No "success" before ECONOMICALLY_FINAL**

---

*Kore Collective (Pty) Ltd - Registration: 2020/118214/07*
*Version 7777.7.7*
