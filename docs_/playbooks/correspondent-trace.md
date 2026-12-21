# Playbook: Correspondent Trace

## Trigger
A correspondent bank or payment network requires trace information for a transaction, or an internal audit requires full transaction lineage.

## Investigation

1. **Locate Transaction**
   - Search by `transactionId`, `uetr`, `koreId`, or `correlationId`.
   - All four identifiers should be present on the `PostingEvidence` record.

2. **Retrieve Evidence Chain**
   - Pull all `EvidenceItem` records for the transaction.
   - Each item includes: `ItemId`, `Source`, `Type`, `ReferenceUrl`, `CapturedAt`, `ExpiresAt`, `Hash`.
   - Verify the `LedgerHash` on the posting evidence matches the expected ledger state.

3. **Retrieve UV Visibility History**
   - Pull the `UvVisibilityRecord` for the transaction's `koreId`.
   - Check `TransitionHistory` for full state progression with timestamps and evidence references.

4. **Retrieve Orchestrator Workflow**
   - Pull the workflow record from the orchestrator.
   - Map each step token to its corresponding operation and result.

5. **Retrieve Connector Telemetry**
   - Pull telemetry events for the connector that processed this transaction.
   - Confirm latency, success/failure, and SLA compliance for the specific operation.

## Trace Report Format

Compile the following into a structured trace report:

| Field | Source |
|-------|--------|
| Transaction ID | PostingEvidence.TransactionId |
| UETR | PostingEvidence.Uetr |
| Kore ID | PostingEvidence.KoreId |
| Correlation ID | PostingEvidence.CorrelationId |
| Posting Status | PostingEvidence.Status |
| Reason Code | PostingEvidence.Reason |
| Evidence Items | EvidenceItem[] with hashes |
| Ledger Hash | PostingEvidence.LedgerHash |
| LICK Signature | PostingEvidence.LickSignatureHash |
| UV State | UvVisibilityRecord.CurrentState |
| UV History | UvVisibilityRecord.TransitionHistory |
| Connector ID | Telemetry source |
| Connector Score | ScorecardResult |
| SLA Compliance | RollingSlaEngine result |

## Escalation
Correspondent trace requests from regulators escalate to Tier 5 (Human Gate) immediately. *(mandatory: regulator-facing disclosure — what evidence leaves the estate is a compliance/legal decision; role: Compliance/Legal; resume automation: never.)* Standard correspondent traces are handled at Tier 2.

## Monitoring
- All trace data is available via the Dashboard API endpoints.
- App Insights provides correlated telemetry via `correlationId`.
