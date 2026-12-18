# How to ACK Tier A Actions

This document describes how to acknowledge (ACK) Tier A actions that require human approval.

## Overview

Tier A actions are high-risk operations that require explicit human acknowledgment before execution. When a Tier A action is requested, the system pauses and waits for human approval.

## Tier A Actions

The following actions always require human ACK:

- `DISSOLVE` - Dissolve vault or escrow
- `WIPE` - Wipe ledger entries
- `VAULT_UNLOCK` - Unlock vault
- `TREASURY_TRANSFER` - Treasury transfer

Additionally, any action with an amount exceeding $1,000,000 USD equivalent is escalated to Tier A.

## ACK Flow

1. **Action Requested**: An executor (Python orchestrator or .NET service) requests authorization for a Tier A action
2. **Gate Returns REQUIRE_ACK**: Sentinel Gate API returns `decision: "REQUIRE_ACK"` with a `decisionToken`
3. **Executor Pauses**: The executor stores the pending ACK and pauses execution
4. **Human Reviews**: The human approver reviews the action details
5. **Human ACKs**: The human approver submits an ACK via the approved channel
6. **Gate Returns ALLOW**: Sentinel Gate API validates the ACK and returns `decision: "ALLOW"` with an `ackToken`
7. **Executor Resumes**: The executor resumes execution with the `ackToken`

## ACK Methods

### MANUAL_UI

The default ACK method using the Sentinel UI.

1. Navigate to Sentinel Gate UI
2. Find the pending action by `actionId`
3. Review action details (type, tier, amount, context)
4. Click "Approve" or "Deny"
5. Enter your name and confirm

### CLI

Command-line ACK for automated workflows.

```bash
# Using curl
curl -X POST https://sentinel.korenet.cloud/api/gate/ack \
  -H "Content-Type: application/json" \
  -d '{
    "actionId": "<action_id>",
    "decisionToken": "<decision_token>",
    "humanApprover": "Bryan Maiden",
    "humanAckMethod": "CLI"
  }'
```

### SIGNATURE

ACK with LICK signature for highest security.

```bash
# Generate LICK signature for the action
SIGNATURE=$(lick-sign --action-id <action_id> --key-id <key_id>)

# Submit ACK with signature
curl -X POST https://sentinel.korenet.cloud/api/gate/ack \
  -H "Content-Type: application/json" \
  -d '{
    "actionId": "<action_id>",
    "decisionToken": "<decision_token>",
    "humanApprover": "Bryan Maiden",
    "humanAckMethod": "SIGNATURE",
    "humanAckSignature": "'$SIGNATURE'"
  }'
```

## Python ACK

```python
from korenet_gating import create_gated_orchestrator

gated = create_gated_orchestrator()

# Execute action that requires ACK
result = gated.execute(
    action_type="TREASURY_TRANSFER",
    payload={"amount": 2000000, "currency": "USD"},
    action_fn=lambda: do_treasury_transfer()
)

if result.waiting_for_ack:
    print(f"Action {result.action_id} requires human ACK")
    print(f"Tier: {result.decision.tier}")
    print(f"Reason: {result.decision.reason}")
    
    # After human approval, acknowledge the action
    ack_result = gated.acknowledge(
        action_id=result.action_id,
        approver="Bryan Maiden",
        ack_method="MANUAL_UI"
    )
    
    if ack_result.success:
        print("ACK successful, action can now execute")
    else:
        print(f"ACK failed: {ack_result.error}")
```

## .NET ACK

```csharp
using Common.Fabric.Gating;

public class MyService
{
    private readonly IModeEnforcer _enforcer;
    
    public async Task ExecuteWithAck()
    {
        var result = await _enforcer.ExecuteActionAsync(
            ActionTypes.TreasuryTransfer,
            new { Amount = 2000000, Currency = "USD" },
            async () => await DoTreasuryTransfer()
        );
        
        if (result.WaitingForAck)
        {
            Console.WriteLine($"Action {result.ActionId} requires human ACK");
            Console.WriteLine($"Tier: {result.Decision.Tier}");
            
            // After human approval
            var ackResult = await _enforcer.AcknowledgeActionAsync(
                result.ActionId,
                approver: "Bryan Maiden",
                ackMethod: "MANUAL_UI"
            );
            
            if (ackResult.Success)
            {
                Console.WriteLine("ACK successful");
            }
        }
    }
}
```

## Viewing Pending ACKs

### Python

```python
gated = create_gated_orchestrator()
pending = gated.get_pending_acks()

for action_id, decision in pending.items():
    print(f"Action: {action_id}")
    print(f"  Type: {decision.action_type}")
    print(f"  Tier: {decision.tier}")
    print(f"  Expires: {decision.expires_at}")
```

### .NET

```csharp
var pending = _enforcer.GetPendingAcks();

foreach (var (actionId, decision) in pending)
{
    Console.WriteLine($"Action: {actionId}");
    Console.WriteLine($"  Type: {decision.ActionType}");
    Console.WriteLine($"  Tier: {decision.Tier}");
}
```

### API

```bash
# Get status of a specific action
curl https://sentinel.korenet.cloud/api/gate/status/<action_id>
```

## Token Expiry

Decision tokens and ACK tokens have expiry times:

- Decision tokens: 15 minutes
- ACK tokens: 5 minutes

If a token expires before use, the action must be re-authorized.

## Audit Trail

All ACK events are logged to the audit trail:

- `actionId` - Unique action identifier
- `actionType` - Type of action
- `tier` - Action tier
- `humanApprover` - Name of approver
- `humanAckMethod` - Method used for ACK
- `timestamp` - Time of ACK
- `auditRef` - Audit reference ID

## Required Approver

The `REQUIRED_HUMAN_APPROVER` environment variable specifies who can ACK Tier A actions.

Default: `Bryan Maiden`

To change:
```bash
export REQUIRED_HUMAN_APPROVER="Your Name"
```

## Troubleshooting

### ACK Denied

If ACK is denied, check:
1. Approver name matches `REQUIRED_HUMAN_APPROVER`
2. Decision token is valid and not expired
3. Action ID matches the pending action

### Token Expired

If token has expired:
1. Re-request authorization for the action
2. Complete ACK within the token validity period

### Action Not Found

If action is not found:
1. Verify the action ID is correct
2. Check if the action was already acknowledged or denied
3. Check if the action expired
