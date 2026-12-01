# Playbook: Credited But Not Visible

## Trigger
A transaction shows as POSTED on the core ledger, but the UV visibility state is NOT_VISIBLE or has not advanced past VISIBLE.

## Investigation

1. **Check Posting Evidence**
   - Query the posting evidence store for the transaction's `correlationId`.
   - Confirm `PostingStatus == POSTED` and all evidence items are present and non-expired.

2. **Check UV Visibility Record**
   - Query the UV visibility store for the transaction's `koreId`.
   - Confirm the current `UvVisibilityState`. Expected: at least `DEPENDABLE` for credited funds.

3. **Check Orchestrator Workflow**
   - Verify the orchestrator created a workflow for this transaction.
   - Check the step token was issued for the UV reconciliation step.
   - Confirm the step result was reported back.

4. **Check Service Bus**
   - Verify the `korenet-uv-reconciliation` queue received the reconciliation message.
   - Check the dead-letter queue for stuck or failed messages.

## Resolution

| Scenario | Action |
|----------|--------|
| Evidence exists, UV stuck at NOT_VISIBLE | Re-enqueue the UV reconciliation message. |
| Evidence missing | Trigger re-evaluation via the instruction processor. HELD status expected until evidence arrives. |
| Orchestrator step token missing | Verify orchestrator health. If unreachable, execution is blocked per fail-closed policy. |
| Dead-lettered message | Inspect the message body for malformed data. Fix and re-enqueue. |
| UV transition failed (illegal state) | Check `TransitionHistory` for the last valid state. Advance only through the governed correction path (signed request + evidence record bound to the transition), never ad-hoc state writes. *(mandatory: ledger-state transition requires evidence + authority — the evidence review is the human part; role: settlement ops with governed-write access; resume automation: none — an auto-advance would be an unevidenced state mutation.)* |

## Escalation
If the issue persists after re-enqueueing, escalate to Tier 2 via the escalation dispatcher (korenet-escalations queue). If the transaction involves a regulatory hold, escalate directly to Tier 4.

## Monitoring
- Dashboard KPI: `pendingReconciliations` should decrease after re-enqueueing.
- App Insights: Search for `UvReconciler` telemetry events with the transaction's `correlationId`.
