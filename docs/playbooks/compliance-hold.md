# Playbook: Compliance Hold

## Trigger
A transaction is placed in HELD status with a compliance-related reason code (e.g., `COMPLIANCE_REVIEW`, `SANCTIONS_CHECK`, `AML_FLAG`).

## Investigation

1. **Check Posting Evidence**
   - Query evidence by `transactionId`.
   - Confirm status is HELD and the `ReasonCode` indicates a compliance trigger.
   - Check the `Reason` field for human-readable context.

2. **Check Evidence Items**
   - Verify all required evidence items are present.
   - Compliance holds require additional evidence items before release (e.g., sanctions clearance certificate, AML review sign-off).

3. **Check Escalation History**
   - Query the `korenet-escalations` queue or escalation log for this transaction.
   - Compliance holds should auto-escalate to Tier 4 (Compliance/Legal).

## Resolution

| Scenario | Action |
|----------|--------|
| Pending sanctions check | Wait for external sanctions screening result. Add clearance evidence item when received. *(automation-gap: screening-result webhook auto-records the clearance evidence item — blocked on a provider callback/feed; until then the analyst files the result. The wait itself is external, not a workaround.)* |
| AML flag | Route to compliance team. Do not release until AML review is completed and signed off. |
| False positive | Add false-positive determination as evidence item. Re-evaluate evidence. Transaction should advance to POSTED. |
| Regulatory block | Maintain HELD status. Escalate to Tier 5 (Human Gate) for manual review. *(mandatory: regulatory release is a compliance/legal authority decision — never auto-released; role: Compliance/Legal; resume automation: never.)* |

## Release Procedure

1. Obtain compliance clearance documentation.
2. Submit clearance as a new `EvidenceItem` with `Source = "ComplianceTeam"`.
3. Re-evaluate evidence via the instruction processor.
4. If all evidence is now complete and valid, status transitions to POSTED.
5. UV visibility advances through the state machine.

## Escalation
All compliance holds escalate to Tier 4 minimum. If unresolved within 24 hours, auto-escalate to Tier 5 (Human Gate).

## Monitoring
- Dashboard KPI: `activeHolds` tracks compliance hold volume.
- App Insights: Filter telemetry by reason code for compliance-specific metrics.
