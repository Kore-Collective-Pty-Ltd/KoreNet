# OPERATOR GUIDE

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

Mode: SHADOW_ONLY

## Operator Workflow

1. Validate runbook ID and version.
2. Confirm executeMode=false and armed=false.
3. Run shadow preparation sequence.
4. Publish EventBus registration messages.
5. Capture evidence templates.
6. Escalate SOURCE_GAP items.

## Failure Handling

- If any control plane is degraded, stop and emit RUNBOOK_EXECUTION_REJECTED.
- If phase 23 is referenced as executable, reject immediately.
- If correlationId is missing, reject output publishing.

## Promotion Rule

This runbook cannot be promoted to armed execution in-place. A separately governed armed runbook is required.
