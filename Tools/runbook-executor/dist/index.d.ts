/**
 * KoreNet Runbook Executor MCP Server
 *
 * The ONLY interface for state-changing operations in KoreNet.
 *
 * Security model:
 * - Requires exact confirmation phrase: "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * - Every execution attempt (success or rejection) emits an audit event to Service Bus
 * - Every failed/rejected/error event and every HIGH/CRITICAL event also posts a Teams alert
 * - No execution without confirmation; no exceptions
 *
 * INVARIANT: confirmationPhrase must match "CONFIRM RUNBOOK EXECUTION: <runbookId>"
 * exactly. Any deviation results in immediate rejection + audit event.
 */
export {};
//# sourceMappingURL=index.d.ts.map