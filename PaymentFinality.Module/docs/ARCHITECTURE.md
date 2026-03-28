# Payment Finality & Posting Orchestrator - System Architecture

## CEO-Level Truth

**This is not a payments system. This is a financial truth enforcement system.**

Its job is not to move money. Its job is to prevent the company from lying to itself about money.

> "If it's not in the GL and the sub-ledger, it didn't happen.
> If it's not reconciled, it's a bug.
> If it's not economically usable, it's not money."

## Overview

The Payment Finality & Posting Orchestrator is a unified, system-wide component that guarantees no payment is considered complete, successful, or economically real until it has:

1. **Settled at the interbank layer**
2. **Been posted to the correct internal General Ledger (GL) account**
3. **Been credited to the correct customer sub-ledger with legal ownership**

The system operates across all payment rails, all products, and all orchestrators, with zero exceptions.

## System Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        PAYMENT FINALITY ORCHESTRATOR                             │
│                     (Financial Truth Enforcement System)                         │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                    CANONICAL API LAYER                                   │    │
│  │                                                                          │    │
│  │   GET /payment/{id}/finality                                            │    │
│  │   ├── Rail Settlement Status                                            │    │
│  │   ├── GL Posting Status                                                 │    │
│  │   ├── Sub-ledger Posting Status                                         │    │
│  │   ├── Reconciliation State                                              │    │
│  │   ├── Economic Finality Flag (THE ULTIMATE TRUTH)                       │    │
│  │   └── Legal Ownership State                                             │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                      │                                           │
│                                      ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                    9-STATE FINALITY MACHINE                              │    │
│  │                                                                          │    │
│  │   INITIATED ──► INSTRUCTION_ACCEPTED ──► INTERBANK_SETTLED              │    │
│  │        │                                         │                       │    │
│  │        │                                         ▼                       │    │
│  │        │              NOSTRO_CONFIRMED ◄────────┘                       │    │
│  │        │                     │                                           │    │
│  │        │                     ▼                                           │    │
│  │        │              TREASURY_BOOKED                                    │    │
│  │        │                     │                                           │    │
│  │        │                     ▼                                           │    │
│  │        │                GL_POSTED                                        │    │
│  │        │                     │                                           │    │
│  │        │                     ▼                                           │    │
│  │        │             SUBLEDGER_POSTED                                    │    │
│  │        │                     │                                           │    │
│  │        │                     ▼                                           │    │
│  │        │                RECONCILED                                       │    │
│  │        │                     │                                           │    │
│  │        │                     ▼                                           │    │
│  │        └──────────► ECONOMICALLY_FINAL (Money is REAL)                  │    │
│  │                                                                          │    │
│  │   ⚠️  NO SKIPPING STATES. NO "SUCCESS" BEFORE ECONOMICALLY_FINAL.       │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                      │                                           │
│          ┌───────────────────────────┼───────────────────────────┐              │
│          ▼                           ▼                           ▼              │
│  ┌───────────────┐          ┌───────────────┐          ┌───────────────┐        │
│  │  SETTLEMENT   │          │   POSTING     │          │ RECONCILIATION│        │
│  │   SENTINEL    │          │   SENTINEL    │          │    ENGINE     │        │
│  │               │          │               │          │               │        │
│  │ Monitors:     │          │ Monitors:     │          │ Ensures:      │        │
│  │ • MT202       │          │ • MT910/MT950 │          │ • Nostro = GL │        │
│  │ • CHIPS       │          │ • GL Credits  │          │ • GL = ΣSL    │        │
│  │ • Fedwire     │          │ • Sub-ledger  │          │ • No aged     │        │
│  │ • Nostro      │          │   Updates     │          │   breaks      │        │
│  │               │          │               │          │               │        │
│  │ Actions:      │          │ Actions:      │          │ Produces:     │        │
│  │ • Auto-       │          │ • Auto-       │          │ • Exception   │        │
│  │   escalate    │          │   escalate    │          │   records     │        │
│  │ • Block       │          │ • Freeze      │          │ • Aging       │        │
│  │   downstream  │          │   customer    │          │   timers      │        │
│  │ • Generate    │          │   status      │          │ • Immutable   │        │
│  │   ops incident│          │ • Audit log   │          │   audit logs  │        │
│  └───────────────┘          └───────────────┘          └───────────────┘        │
│          │                           │                           │              │
│          └───────────────────────────┼───────────────────────────┘              │
│                                      ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                    BOOKING CLASSIFICATION ENGINE                         │    │
│  │                                                                          │    │
│  │   ┌─────────────────┬─────────────────┬─────────────────┐               │    │
│  │   │ Customer Deposit│     Escrow      │ Treasury Invest │               │    │
│  │   │   → Retail GL   │   → Trust GL    │  → Treasury GL  │               │    │
│  │   └─────────────────┴─────────────────┴─────────────────┘               │    │
│  │   ┌─────────────────┬─────────────────────────────────────┐             │    │
│  │   │  Intercompany   │           UNKNOWN                   │             │    │
│  │   │   → House GL    │   → Suspense (HARD ALERT!)         │             │    │
│  │   └─────────────────┴─────────────────────────────────────┘             │    │
│  │                                                                          │    │
│  │   Wrong classification → Block finality + Human review + Permanent log  │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                      │                                           │
│                                      ▼                                           │
│  ┌─────────────────────────────────────────────────────────────────────────┐    │
│  │                    ECONOMIC FINALITY GATE                                │    │
│  │                                                                          │    │
│  │   A payment can ONLY be marked ECONOMICALLY_FINAL if:                   │    │
│  │                                                                          │    │
│  │   ✓ Client can withdraw funds                                           │    │
│  │   ✓ Client can pledge/collateralize                                     │    │
│  │   ✓ Funds are visible in client portal                                  │    │
│  │   ✓ Funds are not reversible                                            │    │
│  │   ✓ Legal ownership is established                                      │    │
│  │                                                                          │    │
│  │   If ANY of the above fail → status remains NOT FINAL                   │    │
│  │                                                                          │    │
│  └─────────────────────────────────────────────────────────────────────────┘    │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## Core Components

### 1. Payment Finality Service

The central orchestrator that manages the 9-state payment finality machine.

**Key Responsibilities:**
- Initiate payments in the finality state machine
- Manage state transitions with strict ordering (no skipping)
- Track all evidence for each state transition
- Provide canonical finality status via API

### 2. Settlement Sentinel

Continuously monitors interbank settlement.

**Monitors:**
- MT202 / CHIPS / Fedwire reports
- Nostro balances
- External settlement confirmations

**Actions on SLA Breach:**
- Auto-escalate (6-tier escalation system)
- Block downstream assumptions
- Generate ops incident

### 3. Posting Sentinel

Continuously monitors GL and sub-ledger posting.

**Monitors:**
- MT910 / MT950
- Core banking GL credits
- Customer sub-ledger updates

**Actions on SLA Breach:**
- Auto-escalate to treasury + ops
- Freeze customer-facing status
- Generate audit log entry

### 4. Booking Classification Engine

Classifies every payment into booking categories.

| Class | Destination GL |
|-------|---------------|
| Customer deposit | Retail GL |
| Escrow | Trust GL |
| Treasury investment | Treasury GL |
| Intercompany | House GL |
| Unknown | Suspense (HARD ALERT) |

**Wrong classification triggers:**
- Block finality
- Human review
- Permanent logging

### 5. Reconciliation Engine

Ensures continuous balance verification.

**Verifies:**
- Nostro balance = GL balance
- GL balance = Sum of sub-ledgers
- No aged breaks > defined SLA

**Produces:**
- Exception records
- Aging timers
- Immutable audit logs

### 6. Economic Finality Gate

The final checkpoint before money becomes "real."

**Conditions (ALL must be true):**
- Client can withdraw funds
- Client can pledge/collateralize
- Funds are visible in client portal
- Funds are not reversible
- Legal ownership is established

## Data Model

### PaymentFinalityEntity

Core entity tracking payment finality state.

```
┌─────────────────────────────────────────────────────────────┐
│                    PaymentFinalityEntity                     │
├─────────────────────────────────────────────────────────────┤
│ id: UUID (PK)                                               │
│ kore_id: string (unique)                                    │
│ correlation_id: UUID                                        │
│ uetr: UUID (SWIFT GPI tracking)                            │
│ trn: string (Transaction Reference Number)                  │
│ rail: string (SWIFT, FEDWIRE, CHIPS, SEPA, TARGET2)        │
│ amount: decimal(38,4)                                       │
│ currency: string(3)                                         │
│ current_state: string (9-state machine)                     │
│ economically_final: boolean                                 │
│                                                             │
│ -- Settlement tracking --                                   │
│ interbank_settled: boolean                                  │
│ settlement_reference: string                                │
│ settlement_system: string                                   │
│ nostro_confirmed: boolean                                   │
│ nostro_account_ref: string                                  │
│                                                             │
│ -- Posting tracking --                                      │
│ treasury_booked: boolean                                    │
│ gl_posted: boolean                                          │
│ gl_posting_ref: string                                      │
│ subledger_posted: boolean                                   │
│ subledger_posting_ref: string                               │
│                                                             │
│ -- Reconciliation tracking --                               │
│ reconciled: boolean                                         │
│ nostro_gl_balanced: boolean                                 │
│ gl_subledger_balanced: boolean                              │
│                                                             │
│ -- Economic finality conditions --                          │
│ client_can_withdraw: boolean                                │
│ client_can_pledge: boolean                                  │
│ funds_visible_in_portal: boolean                            │
│ funds_not_reversible: boolean                               │
│ legal_ownership_established: boolean                        │
│                                                             │
│ -- SLA tracking --                                          │
│ sla_breached: boolean                                       │
│ escalation_level: int (0-5)                                 │
│                                                             │
│ -- Audit --                                                 │
│ created_at: timestamp                                       │
│ updated_at: timestamp                                       │
│ audit_hash: string                                          │
└─────────────────────────────────────────────────────────────┘
```

### PaymentFinalityTransitionEntity

Immutable audit trail for state transitions.

```
┌─────────────────────────────────────────────────────────────┐
│               PaymentFinalityTransitionEntity                │
├─────────────────────────────────────────────────────────────┤
│ id: UUID (PK)                                               │
│ payment_finality_id: UUID (FK)                              │
│ kore_id: string                                             │
│ correlation_id: UUID                                        │
│ from_state: string                                          │
│ to_state: string                                            │
│ transition_reason: string                                   │
│ transitioned_at: timestamp                                  │
│ triggered_by: string                                        │
│ evidence_json: jsonb                                        │
│ lick_signature: string (HMAC-SHA256)                        │
│ audit_hash: string (SHA256)                                 │
│ created_at: timestamp                                       │
└─────────────────────────────────────────────────────────────┘
```

## API Contract

### Canonical Finality Endpoint

```
GET /payment/{id}/finality

Response:
{
  "koreId": "KORE-20260126-ABC123DEF456",
  "uetr": "550e8400-e29b-41d4-a716-446655440000",
  "rail": "SWIFT",
  "amount": 1000000.00,
  "currency": "USD",
  "currentState": "ECONOMICALLY_FINAL",
  
  "railSettlementStatus": {
    "settled": true,
    "settledAt": "2026-01-26T10:30:00Z",
    "settlementReference": "MT202-REF-123",
    "settlementSystem": "SWIFT",
    "nostroConfirmed": true,
    "nostroAccountRef": "INVESTEC-NOSTRO-MARJORIE-20B"
  },
  
  "glPostingStatus": {
    "posted": true,
    "postedAt": "2026-01-26T10:35:00Z",
    "postingReference": "GL-KORE-20260126-ABC123DEF456",
    "account": "GL-RETAIL-1000"
  },
  
  "subledgerPostingStatus": {
    "posted": true,
    "postedAt": "2026-01-26T10:36:00Z",
    "postingReference": "SL-KORE-20260126-ABC123DEF456",
    "account": "CUSTOMER-12345"
  },
  
  "reconciliationState": {
    "reconciled": true,
    "reconciledAt": "2026-01-26T10:40:00Z",
    "nostroGLBalanced": true,
    "glSubledgerBalanced": true
  },
  
  "economicallyFinal": true,
  
  "legalOwnershipState": {
    "established": true,
    "establishedAt": "2026-01-26T10:41:00Z",
    "ownershipClass": "CUSTOMER",
    "ownershipRef": "LEGAL-OWN-123"
  },
  
  "slaStatus": {
    "breached": false,
    "escalationLevel": 0
  }
}
```

## Hard Constraints

The system MUST:

1. **Never mark a payment successful based on rail alone**
2. **Never allow silent suspense**
3. **Never rely on manual ops for finality**
4. **Never allow client balance changes without GL backing**
5. **Never allow GL without external settlement proof**

## Escalation Tiers

| Tier | Name | SLA | Action |
|------|------|-----|--------|
| 0 | OBSERVATION | 24h | Start timer, correlate IDs |
| 1 | TECHNICAL_NUDGE | 48h | Generate inquiry pack, notify ops |
| 2 | OPERATIONS_ESCALATION | 72h | Compile evidence, request classification |
| 3 | COMPLIANCE_NOTICE | 120h | Generate compliance notice, audit log |
| 4 | EXECUTIVE_NOTICE | 168h | Generate executive brief |
| 5 | REGULATORY_READINESS | Human gate | Assemble regulatory pack |

## Integration Points

The Payment Finality Orchestrator integrates with:

- **All payment processors** (SWIFT, Fedwire, CHIPS, SEPA, TARGET2)
- **All treasury systems** (KoreTreasury)
- **All core banking systems** (GL, Sub-ledgers)
- **All compliance engines** (KYC/AML, Sanctions)
- **All customer-facing systems** (Portals, APIs)
- **Universal Ledger Link (ULL)** for global synchronization
- **Azure Service Bus** for event-driven messaging
- **Azure PostgreSQL** for persistent storage

## Success Criteria

This system is successful if:

**It is impossible for any human, system, or product to believe money exists unless it is:**
- Settled
- Posted
- Reconciled
- Legally owned
- And economically usable

---

*Kore Collective (Pty) Ltd - Registration: 2020/118214/07*
*Version 7777.7.7*
