# Playbook: Channel Sync Issue

## Trigger
A payment channel (connector corridor) shows discrepancies between the source system and KoreNet's internal state — transactions appearing on the channel but not reflected in KoreNet, or vice versa.

## Investigation

1. **Check Instruction Queue**
   - Verify the `korenet-instructions` queue is processing messages.
   - Check active message count and dead-letter count via the dashboard `/api/v1/dashboard/queues` endpoint.

2. **Check Connector Health**
   - Query `/api/v1/dashboard/connectors/{connectorId}/governance` for the connector's current mode.
   - Confirm the connector passed certification (all 6 checks).

3. **Check Evidence Correlation**
   - For each transaction on the channel, verify a corresponding `PostingEvidence` record exists in KoreNet.
   - Use the `uetr` (Unique End-to-End Transaction Reference) to correlate.

4. **Check Orchestrator State**
   - Verify the orchestrator has workflow records for the affected transactions.
   - Confirm step tokens were issued and results reported.

## Resolution

| Scenario | Action |
|----------|--------|
| Messages stuck in queue | Check worker health. Restart instruction processor if needed. |
| Dead-lettered messages | Inspect message bodies. Fix malformed payloads and re-enqueue. |
| Missing evidence on KoreNet side | Trigger re-ingestion from the channel. Submit evidence via instruction processor. |
| Missing transaction on channel side | Verify the outbound posting was sent. Check connector telemetry for send failures. |
| Connector disabled | Review certification results. Re-certify after fixing failures. |

## Escalation
Channel sync issues affecting more than 10 transactions escalate to Tier 3. Issues affecting correspondent bank reconciliation escalate to Tier 4.

## Monitoring
- Dashboard queue health: all 3 queues should show `isHealthy: true`.
- Track `totalInstructionsProcessed` KPI for throughput anomalies.
