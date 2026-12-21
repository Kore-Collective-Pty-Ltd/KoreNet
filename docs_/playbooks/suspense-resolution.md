# Playbook: Suspense Resolution

## Trigger
A transaction is stuck in PENDING or HELD status beyond the expected SLA window (default: 240 minutes).

## Investigation

1. **Check Posting Evidence**
   - Query evidence by `transactionId` or `uetr`.
   - If status is HELD, check `ReasonCode` for the specific hold reason.
   - If status is PENDING, verify that evidence items have been submitted but evaluation is incomplete.

2. **Check Connector Governance**
   - Confirm the connector handling this corridor is in `EXECUTION_ENABLED` mode.
   - If `MONITOR_ONLY` or `DISABLED`, the connector was demoted. Check the rolling SLA score.

3. **Check Scorecard**
   - Query `/api/v1/dashboard/connectors/{connectorId}/scorecard` for the current score.
   - If below 85 (global minimum), the connector cannot execute.
   - If below corridor-specific minimum, the connector is blocked for that corridor.

4. **Check Rolling SLA**
   - Query the rolling SLA engine for the connector's sliding window score.
   - If below 90, the connector was auto-demoted from EXECUTION_ENABLED to MONITOR_ONLY.
   - If below 70, the connector was auto-demoted to DISABLED.

## Resolution

| Scenario | Action |
|----------|--------|
| HELD with reason code | Address the specific reason (e.g., compliance hold, evidence gap). Re-evaluate after fix. |
| PENDING with missing evidence | Trigger evidence collection via instruction processor. |
| Connector demoted | Fix underlying issues (latency, error rate, etc.). Score must recover above threshold for auto-promotion. |
| SLA breach | File SLA breach report. Escalate to Tier 3. |

## Escalation
Suspense items older than 2x the SLA window automatically escalate to Tier 3 via the escalation dispatcher.

## Monitoring
- Dashboard KPI: `activeHolds` and `pendingReconciliations` track suspense volume.
- Set alerts on dead-letter queue depth >= 100 (unhealthy threshold).
