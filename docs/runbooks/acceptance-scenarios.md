# KoreNet Ops Control Plane - Acceptance Scenarios

This document describes the three primary acceptance scenarios for the KoreNet Ops Control Plane, demonstrating the complete flow from initial event through final resolution.

## Scenario 1: SLA Breach Escalation Flow

**Description**: Transaction sent but provider goes silent, triggering SLA breach, escalation, evidence collection, and CRM case creation.

### Flow Diagram

```
CREATED → SENT → [silence] → SLA_BREACH → ESCALATED → EVIDENCE_PACK → CRM_CASE → RESOLVED → CLOSED
```

### Step-by-Step Execution

#### Step 1: Transaction Created and Sent
- **Event**: `TxnSent`
- **State Transition**: `CREATED` → `SENT`
- **Sentinel Action**: Record state entry time, compute SLA deadline based on BankProfile

```json
{
  "eventId": "evt-001-txn-sent",
  "eventType": "TxnSent",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T10:00:00Z",
  "source": "korenet-api",
  "severity": "INFO",
  "koreId": "050126TX/12345678-1234-1234-1234-123456789012",
  "correlationId": "corr-001",
  "payload": {
    "amount": "150000.00",
    "currency": "ZAR",
    "bankCode": "FNB",
    "providerId": "wise-za"
  }
}
```

#### Step 2: SLA Timer Fires (No Provider ACK)
- **Trigger**: 15 minutes elapsed without `ProviderAck` event
- **Sentinel Rule**: `SLA_BREACH_PROVIDER_ACK`
- **State Transition**: `SENT` → `ESCALATED`
- **Actions**:
  - Increase escalation level to 1
  - Queue Teams notification
  - Create CRM case

#### Step 3: Escalation Notification Sent
- **Event**: `CaseCreated`
- **Sentinel Action**: Outbox dispatcher sends Teams notification

```json
{
  "eventId": "evt-002-case-created",
  "eventType": "CaseCreated",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T10:15:30Z",
  "source": "crm-case-automation",
  "severity": "WARNING",
  "koreId": "050126TX/12345678-1234-1234-1234-123456789012",
  "correlationId": "corr-001",
  "payload": {
    "caseId": "CRM-2026-001234",
    "priority": "MEDIUM",
    "assignedTeam": "ops-fnb",
    "reason": "Provider ACK SLA breach"
  }
}
```

#### Step 4: Evidence Pack Requested
- **Trigger**: Escalation level reached
- **Logic App**: Evidence Pack Builder
- **Actions**:
  - Fetch transaction state
  - Fetch timeline
  - Fetch all events
  - Compute SHA256 hash
  - Store in blob storage

#### Step 5: Evidence Pack Ready
- **Event**: `EvidencePackReady`

```json
{
  "eventId": "evt-003-evidence-ready",
  "eventType": "EvidencePackReady",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T10:16:00Z",
  "source": "evidence-pack-builder",
  "severity": "INFO",
  "koreId": "050126TX/12345678-1234-1234-1234-123456789012",
  "correlationId": "corr-001",
  "payload": {
    "packId": "pack-001",
    "contentHash": "sha256:abc123...",
    "blobPath": "/evidence-packs/050126TX/pack-001.json"
  }
}
```

#### Step 6: Human Resolution
- **Trigger**: Ops team investigates, contacts provider
- **Event**: `CaseResolved` (manual trigger via Transaction Command Center)
  *(mandatory: case resolution is the investigator's disposition decision —
  an auto-close would erase an unresolved exception; role: ops investigator;
  resume automation: never — the scenario asserts the transition exists, not
  that a human types it; any automation would still need investigator signoff.)*
- **State Transition**: `ESCALATED` → `RESOLVED`

#### Step 7: Case Closed
- **Event**: `CaseClosed`
- **State Transition**: `RESOLVED` → `CLOSED`

### Verification Points
- [ ] State machine correctly transitions through all states
- [ ] SLA timer fires at correct interval
- [ ] Escalation level increases appropriately
- [ ] Teams notification delivered
- [ ] CRM case created with correct priority
- [ ] Evidence pack contains all required items
- [ ] Evidence pack hash is immutable
- [ ] Final state is CLOSED

---

## Scenario 2: Reconciliation Mismatch Resolution

**Description**: Bank credit observed but internal posting missing, causing mismatch, requiring approval workflow to resolve.

### Flow Diagram

```
SENT → PROVIDER_ACKED → BANK_CREDIT_OBSERVED → INTERNAL_POSTED → MISMATCH → APPROVAL_REQUESTED → APPROVAL_GRANTED → RESOLVED → CLOSED
```

### Step-by-Step Execution

#### Step 1: Transaction Sent and Acknowledged
- **Events**: `TxnSent`, `ProviderAck`
- **State Transitions**: `CREATED` → `SENT` → `PROVIDER_ACKED`

#### Step 2: Bank Credit Observed
- **Event**: `BankCreditObserved` (from Bank Feed Ingest Logic App)
- **State Transition**: `PROVIDER_ACKED` → `BANK_CREDIT_OBSERVED`

```json
{
  "eventId": "evt-010-bank-credit",
  "eventType": "BankCreditObserved",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T11:30:00Z",
  "source": "bank-feed-ingest",
  "severity": "INFO",
  "koreId": "050126TX/22222222-2222-2222-2222-222222222222",
  "correlationId": "corr-002",
  "payload": {
    "bankCode": "ABSA",
    "amount": "250000.00",
    "currency": "ZAR",
    "valueDate": "2026-01-05",
    "reference": "REF-ABSA-001"
  }
}
```

#### Step 3: Internal Posting (with Amount Mismatch)
- **Event**: `InternalPosted`
- **State Transition**: `BANK_CREDIT_OBSERVED` → `INTERNAL_POSTED`
- **Issue**: Internal amount (249500.00) differs from bank amount (250000.00)

#### Step 4: Reconciliation Detects Mismatch
- **Logic App**: Reconciliation Router
- **Event**: `ReconciliationMismatch`
- **State Transition**: `INTERNAL_POSTED` → `MISMATCH`

```json
{
  "eventId": "evt-011-mismatch",
  "eventType": "ReconciliationMismatch",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T11:35:00Z",
  "source": "reconciliation-router",
  "severity": "WARNING",
  "koreId": "050126TX/22222222-2222-2222-2222-222222222222",
  "correlationId": "corr-002",
  "payload": {
    "mismatchType": "AMOUNT",
    "internalAmount": "249500.00",
    "bankAmount": "250000.00",
    "difference": "500.00",
    "currency": "ZAR"
  }
}
```

#### Step 5: Approval Requested
- **Sentinel Action**: Request approval for mismatch resolution
- **Logic App**: Approval Orchestrator
- **Event**: `ApprovalRequested`

```json
{
  "eventId": "evt-012-approval-req",
  "eventType": "ApprovalRequested",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T11:35:30Z",
  "source": "sentinel-worker",
  "severity": "INFO",
  "koreId": "050126TX/22222222-2222-2222-2222-222222222222",
  "correlationId": "corr-002",
  "payload": {
    "approvalType": "MISMATCH_RESOLUTION",
    "approvalChain": ["OPS", "COMPLIANCE"],
    "reason": "Amount mismatch of ZAR 500.00"
  }
}
```

#### Step 6: Approval Granted
- **Trigger**: OPS and COMPLIANCE approve
- **Event**: `ApprovalGranted`
- **State Transition**: `MISMATCH` → `RESOLVED`

```json
{
  "eventId": "evt-013-approval-granted",
  "eventType": "ApprovalGranted",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T12:00:00Z",
  "source": "approval-orchestrator",
  "severity": "INFO",
  "koreId": "050126TX/22222222-2222-2222-2222-222222222222",
  "correlationId": "corr-002",
  "payload": {
    "approvalId": "appr-001",
    "auditHash": "sha256:def456...",
    "approvers": [
      {"role": "OPS", "approvedAt": "2026-01-05T11:45:00Z"},
      {"role": "COMPLIANCE", "approvedAt": "2026-01-05T12:00:00Z"}
    ]
  }
}
```

#### Step 7: Case Closed
- **Event**: `CaseClosed`
- **State Transition**: `RESOLVED` → `CLOSED`

### Verification Points
- [ ] Bank feed correctly parsed and event emitted
- [ ] Reconciliation router detects amount mismatch
- [ ] Approval chain follows OPS → COMPLIANCE sequence
- [ ] Approval audit hash is immutable
- [ ] State transitions are logged in timeline
- [ ] Final state is CLOSED

---

## Scenario 3: Beneficiary Change Freeze Flow

**Description**: Beneficiary details changed on high-value transaction, triggering freeze request, dual approval, release, and closure.

### Flow Diagram

```
SENT → PROVIDER_ACKED → [beneficiary_change] → FREEZE_REQUESTED → FROZEN → APPROVAL_GRANTED → FREEZE_RELEASED → RESOLVED → CLOSED
```

### Step-by-Step Execution

#### Step 1: Transaction in Progress
- **State**: `PROVIDER_ACKED`
- **Context**: R500,000 transfer to beneficiary

#### Step 2: Beneficiary Change Detected
- **Event**: `BeneficiaryChanged`
- **Sentinel Rule**: `BENEFICIARY_CHANGE_FREEZE`
- **Action**: Request freeze (amount > R100,000)

```json
{
  "eventId": "evt-020-beneficiary-change",
  "eventType": "BeneficiaryChanged",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T14:00:00Z",
  "source": "korenet-api",
  "severity": "WARNING",
  "koreId": "050126TX/33333333-3333-3333-3333-333333333333",
  "correlationId": "corr-003",
  "payload": {
    "amount": "500000.00",
    "currency": "ZAR",
    "previousBeneficiary": {
      "name": "Original Beneficiary",
      "accountNumber": "****1234"
    },
    "newBeneficiary": {
      "name": "New Beneficiary",
      "accountNumber": "****5678"
    },
    "changedBy": "user@korenet.cloud"
  }
}
```

#### Step 3: Freeze Requested
- **Logic App**: Freeze/Kill Switch Control
- **Event**: `FreezeActivated`
- **State Transition**: `PROVIDER_ACKED` → `FROZEN`

```json
{
  "eventId": "evt-021-freeze-activated",
  "eventType": "FreezeActivated",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T14:00:30Z",
  "source": "freeze-kill-switch-control",
  "severity": "CRITICAL",
  "koreId": "050126TX/33333333-3333-3333-3333-333333333333",
  "correlationId": "corr-003",
  "payload": {
    "controlType": "FREEZE",
    "reason": "Beneficiary change detected on high-value transaction",
    "approvalId": "appr-freeze-001"
  }
}
```

#### Step 4: Dual Approval for Release
- **Logic App**: Approval Orchestrator (via Freeze/Kill Switch Control)
- **Approval Chain**: OPS_LEAD → COMPLIANCE_OFFICER
- **Event**: `ApprovalGranted`

#### Step 5: Freeze Released
- **Event**: `FreezeReleased`
- **State Transition**: `FROZEN` → `RESOLVED`

```json
{
  "eventId": "evt-022-freeze-released",
  "eventType": "FreezeReleased",
  "eventVersion": "1.0",
  "timestampUtc": "2026-01-05T15:00:00Z",
  "source": "freeze-kill-switch-control",
  "severity": "INFO",
  "koreId": "050126TX/33333333-3333-3333-3333-333333333333",
  "correlationId": "corr-003",
  "payload": {
    "controlType": "FREEZE",
    "reason": "Beneficiary change verified and approved",
    "approvalId": "appr-freeze-001",
    "releasedBy": "compliance@korenet.cloud"
  }
}
```

#### Step 6: Case Closed
- **Event**: `CaseClosed`
- **State Transition**: `RESOLVED` → `CLOSED`

### Verification Points
- [ ] Beneficiary change rule triggers on amount > R100,000
- [ ] Freeze is applied immediately
- [ ] Dual approval required (OPS_LEAD + COMPLIANCE_OFFICER)
- [ ] Freeze cannot be released without both approvals
- [ ] All notifications sent (Teams, Email, SMS)
- [ ] Evidence pack generated for audit
- [ ] Final state is CLOSED

---

## Summary

| Scenario | Key States | Key Events | Approvals Required |
|----------|------------|------------|-------------------|
| 1. SLA Breach | SENT → ESCALATED → RESOLVED → CLOSED | TxnSent, CaseCreated, EvidencePackReady, CaseResolved | None (auto-escalation) |
| 2. Mismatch | INTERNAL_POSTED → MISMATCH → RESOLVED → CLOSED | ReconciliationMismatch, ApprovalRequested, ApprovalGranted | OPS, COMPLIANCE |
| 3. Freeze | PROVIDER_ACKED → FROZEN → RESOLVED → CLOSED | BeneficiaryChanged, FreezeActivated, FreezeReleased | OPS_LEAD, COMPLIANCE_OFFICER |

## Testing Instructions

1. **Deploy Sentinel Worker** to AKS cluster
2. **Configure Bank Profiles** with appropriate SLA timings
3. **Seed Sentinel Rules** from `SentinelRuleSeedData.cs`
4. **Publish test events** to `sentinel-events` Service Bus topic
5. **Monitor state transitions** via `/ops/timeline/{koreId}` API
6. **Verify notifications** in Teams channels
7. **Check evidence packs** in blob storage
8. **Validate audit hashes** for immutability
