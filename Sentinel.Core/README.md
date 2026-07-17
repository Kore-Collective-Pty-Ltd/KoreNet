# Sentinel.Core - Treasury Genesis Enforcement

KRPT (Kore Response Protocol Trigger) infrastructure for Treasury Genesis operational enablement enforcement.

## Overview

This module provides the trigger and handler infrastructure for Treasury Genesis enforcement events. It integrates with the Azure Logic App workflow to process enforcement decisions and manage human acknowledgment gates.

## Components

### KRPT Configuration

**File:** `Config/krpt/treasury_genesis_enforcement.yaml`

Defines the KRPT event type `TREASURY_GENESIS_ENFORCEMENT` with:
- Event schema for bank, status, reason codes, and required actions
- Trigger conditions for BLOCKED and GENESIS_COMPLETE statuses
- Audit configuration with 7-year retention
- Human ACK gate configuration
- Security requirements (LICK signatures)

### Trigger

**File:** `Triggers/TreasuryGenesisEnforcementTrigger.cs`

The trigger fires when:
- A bank is **BLOCKED** during pre-genesis checks
- A bank reaches **GENESIS_COMPLETE** status

Actions performed:
1. Evaluates trigger conditions
2. Writes audit record to KoreLedger/CoreLedger
3. Determines if human ACK is required
4. Returns trigger result with status

### Handler

**File:** `Handlers/TreasuryGenesisEnforcementHandler.cs`

Processes incoming events and coordinates:
1. Trigger evaluation and execution
2. Human ACK gate management for BLOCKED status
3. Success notifications for GENESIS_COMPLETE status
4. Audit logging throughout the process

## Event Types

### TREASURY_GENESIS_ENFORCEMENT

```json
{
  "bank": "string",
  "status": "PRE-GENESIS | GENESIS_COMPLETE | BLOCKED",
  "reasonCodes": ["array of reason codes"],
  "requiredBankActions": ["array of required actions"],
  "escalationTarget": "string (if blocked)",
  "correlationId": "guid",
  "timestamp": "ISO 8601"
}
```

## Status Flow

```
PENDING -> PRE-GENESIS -> GENESIS_COMPLETE
              |
              v
           BLOCKED (requires Human ACK)
```

## Human ACK Gate

When a bank is BLOCKED, the system creates a Human ACK request:

1. **Gate:** `EXECUTE_WITH_HUMAN_ACK`
2. **Timeout:** 1 hour
3. **Escalation Path:** Treasury Office -> Sovereign Controller
4. **Notification Channels:** Email, Teams, Sentinel Dashboard

### Authorized Acknowledgers

- `LICK.V3[BRYAN_W_MAIDEN]` - Sovereign Controller
- `LICK.V3[GENERAL_BENJII]` - General Benjii
- `LICK.V3[KORE_SOCIETY_DAO]` - Kore Society DAO
- `LICK.V3[NOTARY_PUBLIC]` - Notary Public

## Integration

### With Logic App

The Logic App (`treasury-genesis-enforcer`) emits KRPT events to this module via:
```
POST https://api.korenet.cloud/api/v1/krpt/events
```

### With KoreLedger

Audit records are written to KoreLedger with 2,555-day (7-year) retention.

### With Fabric.Data

Events are propagated to Fabric.Data for persistence in the `krpt_triggers` and `krpt_events` tables.

## Usage

### Arming the Trigger

```csharp
var trigger = new TreasuryGenesisEnforcementTrigger(logger, krptBlockService, auditLogService);
await trigger.RegisterTriggerAsync();
```

### Processing Events

```csharp
var handler = new TreasuryGenesisEnforcementHandler(
    logger, trigger, krptBlockService, auditLogService, alertService);

var result = await handler.HandleAsync(eventPayload);
```

### Processing Human ACK

```csharp
var result = await handler.ProcessHumanAckAsync(
    ackRequestId,
    acknowledgedBy: "LICK.V3[BRYAN_W_MAIDEN]",
    approved: true,
    comments: "Approved after bank provided required contacts"
);
```

## Testing

### Test Trigger Evaluation

```csharp
var eventPayload = new TreasuryGenesisEnforcementEvent
{
    Bank = "ABSA",
    Status = TreasuryGenesisStatus.Blocked,
    ReasonCodes = new[] { "OPS_CONTACT_MISSING" },
    RequiredBankActions = new[] { "Provide named Treasury Operations contact" },
    EscalationTarget = "treasury.escalation@absa.co.za"
};

var shouldFire = await trigger.ShouldFireAsync(eventPayload);
// Expected: true
```

### Test Handler

```csharp
var result = await handler.HandleAsync(eventPayload);
// Expected: result.Success = true, result.HumanAckRequired = true
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `KRPT_AUDIT_RETENTION_DAYS` | Audit record retention | 2555 |
| `KRPT_HUMAN_ACK_TIMEOUT_SECONDS` | Human ACK timeout | 3600 |
| `KRPT_NOTIFICATION_CHANNELS` | Notification channels | email,teams |

### appsettings.json

```json
{
  "Sentinel": {
    "Krpt": {
      "TreasuryGenesis": {
        "Enabled": true,
        "AuditRetentionDays": 2555,
        "HumanAckTimeoutSeconds": 3600,
        "NotificationChannels": ["email", "teams", "sentinel-dashboard"]
      }
    }
  }
}
```

## Security

- All events require LICK signature validation
- Human ACK requires authorized authority
- Audit records are immutable and blockchain-anchored
- 7-year retention for regulatory compliance

## Support

For issues or questions, contact Treasury Office at treasury@korecollective.co.za
