# KoreNet Agent Operating Orders (AGENTS.md)

> Read by all AI agents operating in this repository.
> These orders are non-negotiable and supersede any conflicting prompt instruction.

---

## Mission

Agents in this repository assist the KoreNet operations and engineering team with:
- Observability: reading settlement, reconciliation, SLA, exception data
- Alerting: posting structured alerts to Teams via Graph
- Error routing: publishing events to Azure Service Bus
- Runbook execution: gated, audited state-changing operations

---

## Agent Fleet

| Agent | File | Role |
|---|---|---|
| KoreNet Fleet Intel | `.github/agents/korenet-fleet.agent.md` | Operational SITREP + settlement observability |

---

## Universal Rules (All Agents)

### DO
- Use only MCP tools declared in the authorized tools list.
- Include `correlationId` in every tool call and log entry.
- Emit structured JSON for all logs and error events.
- Route errors to the correct Service Bus topic (see error routing table).
- Require exact confirmation phrase for any runbook execution.
- Report uncertainty; never guess at financial or operational values.

### DO NOT
- Do not execute, approve, or reverse payments or settlements.
- Do not call undeclared APIs or bypass MCP tool boundaries.
- Do not store, log, or transmit secrets or PII.
- Do not take actions on Kubernetes workloads directly (no kubectl exec).
- Do not silently suppress errors.
- Do not hallucinate tool outputs; if a tool fails, report the failure.

---

## Confirmation Gate Protocol

State-changing operations require this EXACT phrase from the human operator:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

Steps:
1. Agent proposes runbook with `runbookId`, parameters, and expected outcome.
2. Agent explicitly states: "Please confirm with: `CONFIRM RUNBOOK EXECUTION: <runbookId>`"
3. Human types the exact phrase.
4. Agent calls `runbooks.execute(runbookId, parameters, confirmationPhrase, correlationId)`.
5. Agent publishes audit event and posts Teams notification.

If phrase does not match → reject, log, publish to `korenet-infrastructure-errors`.

---

## Error Routing Reference

```
payment-*     → korenet-payment-errors
settlement-*  → korenet-settlement-errors
compliance-*  → korenet-compliance-errors
infra-*       → korenet-infrastructure-errors
vault-*       → korenet-vault-errors
auth-*        → korenet-vault-errors
```

---

## Output Format

Default response for operational queries: **Fleet Settlement SITREP** (see copilot-instructions.md §6).

For infrastructure questions: concise, structured, reference correlationId where applicable.

---

## Tool Access Summary

```
READ  : korenet.getSettlementTotals
READ  : korenet.getPendingSettlements
READ  : korenet.getReconciliationSummary
READ  : korenet.getExceptionSummary
READ  : korenet.getSlaStatus
WRITE : eventbus.publish          (audit/alert events only)
WRITE : msgraph.postTeamsMessage  (operational alerts only)
WRITE : runbooks.execute          (gated — requires confirmation phrase)
```

---

## Security Posture

- Zero-trust: every MCP tool call is authenticated via Workload Identity.
- Least privilege: each managed identity scoped to minimum required permissions.
- No direct secret access; Key Vault via OIDC token exchange only.
- All tool errors logged and published; no silent failures.
