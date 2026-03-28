# JPMorgan Chase Bank Integration
## Sandbox Architecture Documentation
### KoreNet Financial Infrastructure

---

**Document Version:** 77777.7.7  
**Classification:** TECHNICAL - INTERNAL USE  
**Prepared by:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Date:** December 2024

---

## Table of Contents

1. Overview
2. Architecture Design
3. Component Details
4. Simulation Capabilities
5. Diagnostic Tools
6. Integration Points
7. Configuration Reference
8. API Reference
9. Best Practices
10. Appendices

---

## 1. Overview

### 1.1 Purpose

The JPM Sandbox Simulation Engine provides a complete, isolated environment for testing JPMorgan Chase Bank payment flows without affecting production systems. It enables:

- Payment flow validation before production deployment
- Integration testing with realistic scenarios
- Training and demonstration environments
- Diagnostic testing for stuck ledger scenarios
- Compliance workflow validation

### 1.2 Key Features

| Feature | Description |
|---------|-------------|
| Ledger Simulation | Complete ledger posting simulation with configurable latency and failure rates |
| Nostro/Vostro Mirror | Simulated correspondent banking accounts with reconciliation |
| Stuck Ledger Diagnostics | Tools to diagnose and resolve stuck transactions |
| Forced Release | Authorized release of stuck transactions with audit trail |
| Callback Simulation | Webhook notification testing with retry logic |
| Trace Logging | Comprehensive logging for debugging and audit |

### 1.3 Design Principles

1. **Isolation**: Sandbox operations never affect production data
2. **Realism**: Simulations accurately reflect production behavior
3. **Configurability**: All parameters are adjustable for testing scenarios
4. **Observability**: Complete visibility into all operations
5. **Security**: Same authentication and authorization as production

---

## 2. Architecture Design

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        JPM Sandbox Engine                               │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │
│  │    Sandbox      │  │    Ledger       │  │   Nostro/Vostro │         │
│  │   Controller    │──│   Simulator     │──│     Mirror      │         │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘         │
│           │                   │                    │                    │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │
│  │    Stuck        │  │    Forced       │  │    Callback     │         │
│  │   Diagnostic    │──│    Release      │──│    Simulator    │         │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘         │
│           │                   │                    │                    │
│  ┌─────────────────────────────────────────────────────────────┐       │
│  │                    Trace Logger                              │       │
│  └─────────────────────────────────────────────────────────────┘       │
│                                                                         │
├─────────────────────────────────────────────────────────────────────────┤
│                        In-Memory Data Store                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐   │
│  │  Sandboxes  │  │   Ledger    │  │  Diagnostics │  │ Trace Logs  │   │
│  │   Config    │  │   Entries   │  │    Cache    │  │    Cache    │   │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Interactions

```
Client Request
      │
      ▼
┌─────────────┐
│ JpmController│
└─────────────┘
      │
      ▼
┌─────────────────┐
│ JpmSandboxEngine │
└─────────────────┘
      │
      ├──────────────────┬──────────────────┬──────────────────┐
      ▼                  ▼                  ▼                  ▼
┌───────────┐    ┌───────────┐    ┌───────────┐    ┌───────────┐
│  Ledger   │    │ Nostro/   │    │  Stuck    │    │ Callback  │
│ Simulator │    │  Vostro   │    │ Diagnostic│    │ Simulator │
└───────────┘    └───────────┘    └───────────┘    └───────────┘
      │                  │                  │                  │
      └──────────────────┴──────────────────┴──────────────────┘
                                  │
                                  ▼
                         ┌───────────────┐
                         │ Trace Logger  │
                         └───────────────┘
```

### 2.3 Data Model

```
Sandbox Configuration
├── SandboxId (unique identifier)
├── Environment (SANDBOX, TEST, UAT)
├── CreatedAt (timestamp)
├── EnableLedgerSimulation (boolean)
├── EnableNostroVostroMirror (boolean)
├── SimulatedLatencyMs (integer)
├── SimulatedFailureRate (decimal)
├── AccountBalances (dictionary)
└── EnabledFeatures (list)

Ledger Entry
├── EntryId (unique identifier)
├── AccountId (account reference)
├── AccountType (NOSTRO, VOSTRO, INTERNAL, SETTLEMENT)
├── TransactionId (transaction reference)
├── DebitAmount (decimal)
├── CreditAmount (decimal)
├── Currency (ISO 4217)
├── RunningBalance (decimal)
├── Narrative (description)
├── ValueDate (date)
├── BookingDate (date)
├── Status (PENDING, POSTED, REVERSED)
├── CreatedAt (timestamp)
└── Metadata (dictionary)

Nostro/Vostro Mirror
├── MirrorId (unique identifier)
├── NostroAccountId (nostro account reference)
├── VostroAccountId (vostro account reference)
├── CorrespondentBank (bank name)
├── CorrespondentBIC (SWIFT BIC)
├── Currency (ISO 4217)
├── NostroBalance (decimal)
├── VostroBalance (decimal)
├── ExpectedBalance (decimal)
├── Variance (decimal)
├── ReconciliationStatus (MATCHED, VARIANCE, UNKNOWN)
└── LastReconciled (timestamp)

Stuck Ledger Diagnostic
├── DiagnosticId (unique identifier)
├── TransactionId (transaction reference)
├── StuckReason (description)
├── StuckLocation (pipeline stage)
├── StuckDuration (timespan)
├── CanForceRelease (boolean)
├── BlockingConditions (list)
├── RequiredApprovals (list)
├── RecommendedAction (description)
├── DiagnosedAt (timestamp)
└── DiagnosticData (dictionary)

Trace Log
├── TraceId (unique identifier)
├── TransactionId (transaction reference)
├── Operation (operation name)
├── Component (component name)
├── Level (INFO, WARN, ERROR, DEBUG)
├── Message (log message)
├── Data (dictionary)
└── Timestamp (timestamp)
```

---

## 3. Component Details

### 3.1 Sandbox Controller

**Purpose:** Manages sandbox lifecycle and configuration.

**Responsibilities:**
- Create new sandbox environments
- Configure sandbox parameters
- Reset sandbox to initial state
- Retrieve sandbox configuration

**Key Methods:**
- `CreateSandboxAsync(request)`: Creates a new sandbox with specified configuration
- `ResetSandboxAsync(sandboxId)`: Resets sandbox to initial state
- `ConfigureSandboxAsync(sandboxId, config)`: Updates sandbox configuration
- `GetSandboxConfigAsync(sandboxId)`: Retrieves current configuration

### 3.2 Ledger Simulator

**Purpose:** Simulates ledger posting operations with configurable behavior.

**Responsibilities:**
- Simulate debit/credit postings
- Maintain account balances
- Apply configurable latency and failure rates
- Generate ledger entries

**Key Methods:**
- `SimulateLedgerPostingAsync(sandboxId, amount, currency)`: Simulates a ledger posting
- `GetLedgerEntriesAsync(accountId, fromDate, toDate)`: Retrieves ledger entries
- `GetAccountBalanceAsync(accountId, currency)`: Gets current balance

**Configuration:**
| Parameter | Default | Description |
|-----------|---------|-------------|
| SimulatedLatencyMs | 0 | Artificial delay in milliseconds |
| SimulatedFailureRate | 0 | Probability of simulated failure (0-1) |

### 3.3 Nostro/Vostro Mirror

**Purpose:** Simulates correspondent banking account relationships.

**Responsibilities:**
- Maintain nostro/vostro account pairs
- Simulate balance movements
- Perform reconciliation
- Track variances

**Key Methods:**
- `SimulateNostroVostroAsync(sandboxId, operation, amount)`: Simulates N/V operation
- `GetNostroVostroStatusAsync(nostroAccountId)`: Gets mirror status
- `ReconcileNostroVostroAsync(mirrorId)`: Performs reconciliation

**Supported Operations:**
- `CREDIT_NOSTRO`: Credit nostro account
- `DEBIT_NOSTRO`: Debit nostro account
- `CREDIT_VOSTRO`: Credit vostro account
- `DEBIT_VOSTRO`: Debit vostro account
- `RECONCILE`: Perform reconciliation

### 3.4 Stuck Ledger Diagnostic

**Purpose:** Diagnoses transactions stuck in the processing pipeline.

**Responsibilities:**
- Analyze transaction status
- Identify stuck location
- Determine blocking conditions
- Recommend resolution actions

**Key Methods:**
- `DiagnoseStuckLedgerAsync(request)`: Performs diagnostic analysis

**Diagnostic Output:**
- Stuck reason and location
- Duration of stuck state
- Whether forced release is available
- Required approvals for release
- Recommended action

### 3.5 Forced Release

**Purpose:** Enables authorized release of stuck transactions.

**Responsibilities:**
- Validate authorization
- Verify approver requirements
- Execute release operations
- Generate audit trail

**Key Methods:**
- `ForceReleaseLedgerAsync(request)`: Executes forced release

**Requirements:**
- Minimum 2 authorized approvers
- Documented reason
- Transaction must be eligible for release

### 3.6 Callback Simulator

**Purpose:** Simulates webhook notification delivery.

**Responsibilities:**
- Register callback URLs
- Deliver notifications with retry logic
- Track delivery status
- Maintain callback history

**Key Methods:**
- `SendPaymentCallbackAsync(callback)`: Sends callback notification
- `RegisterCallbackUrlAsync(transactionId, callbackUrl)`: Registers URL
- `GetCallbackHistoryAsync(transactionId)`: Gets callback history
- `RetryFailedCallbackAsync(callbackId)`: Retries failed callback

**Retry Policy:**
- Maximum 3 attempts
- Delays: 1s, 5s, 15s

### 3.7 Trace Logger

**Purpose:** Provides comprehensive logging for all sandbox operations.

**Responsibilities:**
- Log all operations with context
- Maintain trace history per transaction
- Support multiple log levels
- Enable debugging and audit

**Log Levels:**
- `INFO`: Normal operation events
- `WARN`: Potential issues
- `ERROR`: Failures
- `DEBUG`: Detailed debugging

---

## 4. Simulation Capabilities

### 4.1 Payment Flow Simulation

The sandbox can simulate complete payment flows:

1. **Payment Initiation**: Validate request, generate instruction
2. **Compliance Check**: Simulate sanctions/AML screening
3. **PACS.008 Generation**: Create ISO 20022 message
4. **Ledger Posting**: Simulate debit/credit entries
5. **ULL Broadcast**: Simulate Universal Liquidity Ledger update
6. **Escrow Creation**: Simulate escrow smart contract
7. **Callback Notification**: Deliver status updates

### 4.2 Failure Simulation

Configure failure scenarios for testing:

| Scenario | Configuration |
|----------|---------------|
| Random Failures | Set `SimulatedFailureRate` to desired probability |
| Latency Issues | Set `SimulatedLatencyMs` to desired delay |
| Compliance Holds | Trigger with specific beneficiary names |
| Balance Failures | Set insufficient account balances |

### 4.3 Stuck Transaction Simulation

Simulate stuck transactions for diagnostic testing:

1. Create sandbox with specific configuration
2. Initiate payment that will get stuck
3. Run diagnostic to analyze
4. Test forced release procedures

---

## 5. Diagnostic Tools

### 5.1 Stuck Ledger Diagnostic

**Input:**
```json
{
  "transactionId": "TXN-123456",
  "includeLedgerAnalysis": true,
  "includeNostroVostroCheck": true
}
```

**Output:**
```json
{
  "success": true,
  "diagnostic": {
    "diagnosticId": "DIAG-789",
    "transactionId": "TXN-123456",
    "stuckReason": "Transaction pending in processing queue",
    "stuckLocation": "PROCESSING_QUEUE",
    "stuckDuration": "00:45:00",
    "canForceRelease": true,
    "blockingConditions": [
      "Awaiting compliance clearance",
      "Pending settlement confirmation"
    ],
    "requiredApprovals": [
      "Compliance Officer",
      "Operations Manager"
    ],
    "recommendedAction": "Force release available - obtain required approvals"
  }
}
```

### 5.2 Trace Log Analysis

**Query:**
```bash
GET /api/jpm/diagnostic/trace/{transactionId}
```

**Response:**
```json
{
  "transactionId": "TXN-123456",
  "logs": [
    {
      "traceId": "TRC-001",
      "operation": "PAYMENT_INITIATED",
      "component": "JpmOrchestrationService",
      "level": "INFO",
      "message": "Payment initiated for 100000 USD",
      "timestamp": "2024-12-01T10:00:00Z"
    },
    {
      "traceId": "TRC-002",
      "operation": "COMPLIANCE_CHECK",
      "component": "JpmComplianceService",
      "level": "INFO",
      "message": "Compliance check passed",
      "timestamp": "2024-12-01T10:00:01Z"
    }
  ],
  "count": 2
}
```

---

## 6. Integration Points

### 6.1 KoreNet Fabric Integration

| Service | Protocol | Purpose |
|---------|----------|---------|
| Fabric.Data | gRPC | Data persistence (production only) |
| KoreVault | HTTP/gRPC | Vault operations |
| KoreLedger | HTTP/gRPC | Ledger management |
| Sentinel | HTTP | Security monitoring |

### 6.2 External Integrations

| System | Integration Type | Purpose |
|--------|------------------|---------|
| OmniView | HTTP API | Operational visibility |
| UV LICK | HTTP API | Liquidity authentication |
| ULL | Event-based | Universal Liquidity Ledger |

### 6.3 Callback Integration

The sandbox supports webhook callbacks to external systems:

- **Event Types**: PAYMENT_ACCEPTED, PAYMENT_REJECTED, PAYMENT_SETTLED, PAYMENT_FAILED, COMPLIANCE_ALERT, STATUS_UPDATE
- **Delivery**: HTTP POST with JSON payload
- **Security**: HMAC-SHA256 signature in headers
- **Retry**: 3 attempts with exponential backoff

---

## 7. Configuration Reference

### 7.1 Sandbox Configuration

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| Environment | string | SANDBOX | Environment identifier |
| EnableLedgerSimulation | bool | true | Enable ledger simulation |
| EnableNostroVostroMirror | bool | true | Enable N/V mirror |
| SimulatedLatencyMs | int | 0 | Artificial latency |
| SimulatedFailureRate | decimal | 0 | Failure probability |
| AccountBalances | dict | (defaults) | Initial account balances |
| EnabledFeatures | list | (all) | Enabled features |

### 7.2 Default Account Balances

| Account | Default Balance |
|---------|-----------------|
| SANDBOX-JPM-MAIN-USD | 100,000,000 |
| SANDBOX-JPM-NOSTRO-USD | 50,000,000 |
| SANDBOX-JPM-VOSTRO-USD | 50,000,000 |
| SANDBOX-SETTLEMENT-USD | 25,000,000 |
| SANDBOX-TEST-ACCOUNT-1 | 10,000,000 |
| SANDBOX-TEST-ACCOUNT-2 | 10,000,000 |

### 7.3 Feature Flags

| Feature | Default | Description |
|---------|---------|-------------|
| LEDGER_SIMULATION | true | Ledger posting simulation |
| NOSTRO_VOSTRO_MIRROR | true | N/V account mirroring |
| STUCK_LEDGER_DIAGNOSTICS | true | Diagnostic tools |
| FORCED_RELEASE | true | Forced release capability |
| CALLBACK_SIMULATION | true | Webhook simulation |
| TRACE_LOGGING | true | Comprehensive logging |
| COMPLIANCE_SIMULATION | true | Compliance check simulation |
| SETTLEMENT_SIMULATION | true | Settlement simulation |

---

## 8. API Reference

### 8.1 Sandbox Management

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/jpm/sandbox/create | POST | Create sandbox |
| /api/jpm/sandbox/{id} | GET | Get configuration |
| /api/jpm/sandbox/{id}/configure | PUT | Update configuration |
| /api/jpm/sandbox/{id}/reset | POST | Reset sandbox |

### 8.2 Simulation

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/jpm/sandbox/{id}/simulate/ledger | POST | Simulate ledger posting |
| /api/jpm/sandbox/{id}/simulate/nostro-vostro | POST | Simulate N/V operation |

### 8.3 Diagnostics

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/jpm/diagnostic/stuck-ledger | POST | Diagnose stuck ledger |
| /api/jpm/diagnostic/force-release | POST | Force release |
| /api/jpm/diagnostic/trace/{id} | GET | Get trace logs |

---

## 9. Best Practices

### 9.1 Testing Best Practices

1. **Isolate Tests**: Create a new sandbox for each test suite
2. **Reset Between Tests**: Reset sandbox between test cases
3. **Use Realistic Data**: Use production-like data for accurate testing
4. **Test Failure Scenarios**: Configure failure rates to test error handling
5. **Verify Callbacks**: Always verify callback delivery in tests

### 9.2 Performance Testing

1. **Configure Latency**: Set realistic latency for load testing
2. **Monitor Resources**: Watch memory usage during high-volume tests
3. **Clean Up**: Reset sandboxes after performance tests

### 9.3 Security Testing

1. **Test Authorization**: Verify multi-signature requirements
2. **Test Compliance**: Verify compliance checks are enforced
3. **Test Audit Trail**: Verify all operations are logged

---

## 10. Appendices

### Appendix A: Error Codes

| Code | Description |
|------|-------------|
| SANDBOX_NOT_FOUND | Sandbox ID does not exist |
| INSUFFICIENT_BALANCE | Account has insufficient funds |
| AUTHORIZATION_REQUIRED | Multi-signature authorization needed |
| RELEASE_NOT_ELIGIBLE | Transaction cannot be force released |
| CALLBACK_DELIVERY_FAILED | Webhook delivery failed |

### Appendix B: Sample Requests

**Create Sandbox:**
```json
{
  "config": {
    "environment": "SANDBOX",
    "enableLedgerSimulation": true,
    "enableNostroVostroMirror": true,
    "simulatedLatencyMs": 100,
    "simulatedFailureRate": 0.01
  },
  "initialBalances": {
    "TEST-ACCOUNT-1": 1000000,
    "TEST-ACCOUNT-2": 500000
  }
}
```

**Force Release:**
```json
{
  "transactionId": "TXN-123456",
  "reason": "Manual review completed",
  "authorizedBy": "operator@korenet.cloud",
  "approvers": ["General Benjii", "BW Maiden"],
  "bypassComplianceCheck": false,
  "bypassBalanceCheck": false
}
```

---

**Document Control**

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 77777.7.7 | Dec 2024 | Kore Collective | Initial release |

---

*This document is the property of Kore Collective Pty Ltd (Reg: 2020/118214/07). Unauthorized distribution is prohibited.*
