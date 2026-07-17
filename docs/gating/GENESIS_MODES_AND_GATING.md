# Genesis Modes and Gating

This document describes the defense-in-depth gating system for KoreNet Genesis orchestration.

## Overview

The Genesis gating system provides mandatory authorization gates for all execution actions. It enforces fail-closed security with Sentinel as the single source of truth for tier decisions and token issuance.

## Environment Variables

### Core Modes

| Variable | Values | Default | Description |
|----------|--------|---------|-------------|
| `GENESIS_MODE` | `EXECUTE_WITH_HUMAN_GATE`, `VALIDATE_ONLY`, `DRY_RUN` | `VALIDATE_ONLY` | Controls execution behavior |
| `KRPT_MODE` | `LISTEN_ONLY`, `ARMED` | `LISTEN_ONLY` | Controls KRPT autonomous firing |
| `LICK_MODE` | `VALIDATION_ONLY`, `FULL` | `VALIDATION_ONLY` | Controls LICK signature operations |

### Sentinel Gate Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_GATE_URL` | `https://sentinel.korenet.cloud` | Sentinel Gate API URL |
| `SENTINEL_GATE_TIMEOUT` | `10` | Request timeout in seconds |
| `SENTINEL_GATE_REQUIRED` | `true` | Whether gate authorization is required |

### Key Vault Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `KEYVAULT_REQUIRED_FOR_EXEC` | `true` | Require Key Vault for execution |
| `DEV_ALLOW_LOCAL_KEYS` | `false` | Allow local keys in dev mode |
| `FAIL_CLOSED_ON_KEYVAULT_ERROR` | `true` | Block execution on Key Vault failure |

### Human ACK Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `HUMAN_ACK_REQUIRED` | `true` | Require human ACK for Tier A |
| `REQUIRED_HUMAN_APPROVER` | `Bryan Maiden` | Required approver name |
| `HUMAN_ACK_CHANNEL` | `MANUAL_UI` | ACK method |

### Audit Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `AUDIT_LEVEL` | `INFO` | Audit logging level |
| `AUDIT_PATH` | `/audit/genesis/` | Audit log path |
| `PROOF_PACK_PATH` | `/audit/proofpacks/` | Proof pack storage path |

## Genesis Modes

### EXECUTE_WITH_HUMAN_GATE

Full execution mode with mandatory human gates for Tier A actions.

- All actions require Sentinel gate authorization
- Tier A actions require human ACK before execution
- Key Vault LICK key must be available
- Fail-closed on any security failure

### VALIDATE_ONLY

Validation mode that checks authorization but does not execute.

- Actions are validated against gate policies
- No actual execution occurs
- Useful for testing and dry runs
- Key Vault not required

### DRY_RUN

Simulation mode that logs what would happen.

- Actions are logged but not executed
- No gate authorization required
- Useful for development and testing

## KRPT Modes

### LISTEN_ONLY

Safe mode where KRPT emits events but does not trigger autonomous execution.

- Events are logged and emitted
- No downstream automated actions triggered
- KRPT-fireable actions are suppressed

### ARMED

Active mode where KRPT can trigger autonomous execution.

- Requires Sentinel gate authorization for KRPT_FIRE actions
- Downstream automated actions are allowed
- Use with caution in production

## LICK Modes

### VALIDATION_ONLY

Restricted mode that only allows signature verification.

- Signature verification is allowed
- Destructive actions (DISSOLVE, WIPE, NET, REBALANCE) are blocked
- No execution signatures generated

### FULL

Full mode that allows all LICK operations.

- Requires Key Vault LICK key retrieval success
- All signature operations allowed
- Destructive actions permitted with gate authorization

## Tier Structure

| Tier | Actions | Amount Threshold (USD) |
|------|---------|------------------------|
| A | DISSOLVE, WIPE, VAULT_UNLOCK, TREASURY_TRANSFER | $1,000,000+ |
| B | RELEASE_TO_BENEFICIARY, ESCROW_RELEASE, BRIDGE_TRANSFER | $100,000 - $1,000,000 |
| C | POST_LEDGER, SETTLE, RESEND, SWIFT_SEND, MT103_SEND, MT910_CONFIRM, KRPT_FIRE | $10,000 - $100,000 |
| D | NET, REBALANCE, GENESIS_EXECUTE | < $10,000 |

Tier escalation occurs based on transaction amount regardless of base action tier.

## Action Types

### Tier A (Always Require Human ACK)

- `DISSOLVE` - Dissolve vault or escrow
- `WIPE` - Wipe ledger entries
- `VAULT_UNLOCK` - Unlock vault
- `TREASURY_TRANSFER` - Treasury transfer

### Tier B (High Value)

- `RELEASE_TO_BENEFICIARY` - Release funds to beneficiary
- `ESCROW_RELEASE` - Release escrow
- `BRIDGE_TRANSFER` - Cross-chain bridge transfer

### Tier C (Standard Operations)

- `POST_LEDGER` - Post to ledger
- `SETTLE` - Settlement
- `RESEND` - Resend transaction
- `SWIFT_SEND` - Send SWIFT message
- `MT103_SEND` - Send MT103
- `MT910_CONFIRM` - Confirm MT910
- `KRPT_FIRE` - KRPT fire event

### Tier D (Low Risk)

- `NET` - Netting operation
- `REBALANCE` - Rebalance
- `GENESIS_EXECUTE` - Genesis execution

### Destructive Actions

These actions require `LICK_MODE=FULL`:

- `DISSOLVE`
- `WIPE`
- `NET`
- `REBALANCE`

### KRPT-Fireable Actions

These actions are suppressed in `KRPT_MODE=LISTEN_ONLY`:

- `KRPT_FIRE`
- `RELEASE_TO_BENEFICIARY`
- `SETTLE`
- `TREASURY_TRANSFER`

## Gate API Endpoints

### POST /gate/authorize

Request authorization for an action.

Request:
```json
{
  "actionType": "POST_LEDGER",
  "tierHint": "AUTO",
  "intentHash": "<sha256>",
  "context": {
    "runId": "<genesis_run_id>",
    "koreId": "<optional>",
    "uetr": "<optional>",
    "amount": "<optional>",
    "currency": "<optional>",
    "service": "python-orchestrator"
  }
}
```

Response:
```json
{
  "decision": "ALLOW|DENY|REQUIRE_ACK",
  "tier": "A|B|C|D",
  "decisionToken": "<signed JWT>",
  "expiresAt": "<utc iso>",
  "reason": "<string>",
  "actionId": "<uuid>"
}
```

### POST /gate/ack

Acknowledge a Tier A action.

Request:
```json
{
  "actionId": "<string>",
  "decisionToken": "<token from authorize>",
  "humanApprover": "Bryan Maiden",
  "humanAckMethod": "MANUAL_UI",
  "humanAckSignature": "<optional>"
}
```

Response:
```json
{
  "decision": "ALLOW|DENY",
  "ackToken": "<signed JWT>",
  "expiresAt": "<utc iso>",
  "auditRef": "<id>"
}
```

### GET /gate/status/{actionId}

Get status of a gate decision.

Response:
```json
{
  "actionId": "<string>",
  "actionType": "<string>",
  "tier": "A|B|C|D",
  "decision": "ALLOW|DENY|REQUIRE_ACK",
  "isAcknowledged": true|false,
  "ackApprover": "<string>"
}
```

## Python Usage

```python
from korenet_gating import create_gated_orchestrator, ActionType

# Create gated orchestrator from environment
gated = create_gated_orchestrator()

# Execute a gated action
result = gated.execute(
    action_type=ActionType.POST_LEDGER.value,
    payload={"amount": 1000, "currency": "USD"},
    action_fn=lambda: do_post_ledger(),
    run_id="ULTRA-RUN-123",
    amount=1000,
    currency="USD"
)

if result.waiting_for_ack:
    print(f"Waiting for ACK: {result.action_id}")
    # Handle human ACK requirement
elif result.success:
    print("Action executed successfully")
else:
    print(f"Action failed: {result.error}")
```

## .NET Usage

```csharp
using Common.Fabric.Gating;

// Inject IModeEnforcer
public class MyService
{
    private readonly IModeEnforcer _enforcer;
    
    public MyService(IModeEnforcer enforcer)
    {
        _enforcer = enforcer;
    }
    
    public async Task ExecuteAction()
    {
        var result = await _enforcer.ExecuteActionAsync(
            ActionTypes.PostLedger,
            new { Amount = 1000, Currency = "USD" },
            async () => await DoPostLedger(),
            new GateContext { RunId = "ULTRA-RUN-123" }
        );
        
        if (result.WaitingForAck)
        {
            // Handle human ACK requirement
        }
        else if (result.Success)
        {
            // Action executed successfully
        }
    }
}
```

## Security Considerations

1. **Fail-Closed**: If Key Vault LICK key retrieval fails, execution is blocked
2. **No Local Fallback**: Local keys are forbidden for execution modes
3. **Token Verification**: All tokens are verified for signature, expiry, and intent hash
4. **Audit Trail**: All gate decisions and ACKs are logged
5. **Defense-in-Depth**: Gates enforced at both Python orchestrator and .NET services
