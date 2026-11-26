# Operational Runbooks — Continental Bridge / Ledger Live / Arena

Operational procedures for the unified fabric. All state-changing steps are
governed: they go through the runbook-executor (`CONFIRM RUNBOOK EXECUTION:
<runbookId>`) after PNR preflight — never executed ad hoc from these pages.
Arena GOVERNED actions produce proposals that reach the same executor.

Every procedure assumes: fleet-authenticated operator, Arena access, and a
correlationId for the subject. Where a check returns UNAVAILABLE, that is the
answer — do not improvise a value.

---

## RB-BRIDGE-DOWN — Bridge Down

**Symptom:** `GET /api/v1/arena/status` → `continentalBridge.available=false`;
bridge liveness probe failing.

1. Check pod health: `kubectl get pods -l app=continental-bridge`.
2. Read `/readyz` — note which check failed (`catalogsLoaded`,
   `authEnforced`, `jwtKeyProvisioned`).
3. If `catalogsLoaded=false` → catalog volume/ConfigMap missing; restore
   `BRIDGE_CATALOG_DIR` mount.
4. If auth check failed → verify `KORENET_JWT_PUBLIC_KEY` CSI projection.
5. If pods crash-looping → check image digest + events; propose rollback via
   governed runbook.
6. Record incident via Arena `open-incident` (CASE action).
7. Verify recovery on `/api/v1/bridge/health` + `/api/v1/bridge/status`.

## RB-BANK-AGENT-DOWN — Bank Agent Down

**Symptom:** `bridge.node` heartbeat absent/OFFLINE for a `BANK_AGENT`.

1. `GET /api/v1/bridge/discovery` — confirm last heartbeat + hosting class.
2. `GET /api/v1/bridge/nodes/catalog` — node status.
3. If `KORENET_HOSTED` → check the KoreNet-side workload; if `BANK_HOSTED` →
   escalate to bank contact (Arena `escalate-exception`), do not attempt
   remote remediation. *(mandatory: hosting-class separation of duties —
   BANK_HOSTED infrastructure is the institution's responsibility; role:
   bank ops contact via Arena escalation; resume automation: none —
   remote remediation of bank-hosted nodes is outside KoreNet authority.)*
4. Emit `bridge.connector.degraded` correlation via heartbeat resync.
5. If a payment depends on the agent, mark the corridor DEGRADED in Arena —
   never reroute by editing state; use `POST /routes/decide` for a new
   decision.

## RB-EDGE-NODE-DOWN — Edge Node Down

1. `GET /api/v1/bridge/discovery` — scope blast radius (which banks/agents
   hang off the edge node).
2. KoreNet-hosted edge nodes: check AKS workload (`kubectl get pods -n
   <edge-ns>`); propose restart via governed `retry-connector` /
   `RB-CONNECTOR-RECOVERY` runbook if non-stateful.
3. Verify heartbeat restoration via `/api/v1/bridge/discovery`.

## RB-BANK-NODE-DOWN — Bank Node Down

1. Determine hosting class — `BANK_HOSTED` nodes are the institution's
   responsibility; KoreNet can only observe + escalate.
2. Open incident; notify bank ops channel via the Arena `escalate-exception`
   path (same mechanism as RB-BANK-AGENT-DOWN step 3 — the escalation record
   and notification are emitted by the workflow, not a manual message).
3. Mark dependent routes degraded in Arena (routes decide *around* the node
   via the policy engine — no manual state edit).

## RB-LEDGER-FEED-DOWN — Ledger Feed Down

**Symptom:** `GET /ledger/health` → sources registered but no events arriving;
ledger lag climbing.

1. `GET /ledger/sources` — identify which source stopped.
2. `GET /watch/status` — watcher state.
3. Check the transport leg: Service Bus subscription (peek DLQ), bank file
   drop (SFTP), API poller.
4. If transport down → RB-SERVICE-BUS-FAILURE.
5. If bank-side feed down → escalate to bank; mark source degraded. Do NOT
   fabricate the missing events.

## RB-LEDGER-LAG — Ledger Lag

**Symptom:** events arriving but `ReceivedTimestamp` far behind
`TransactionTimestamp`.

1. `GET /ledger/events?paymentId=…` — confirm lag window.
2. Check outbox: `POST /ledger/outbox/flush` (idempotent) then
   `GET /ledger/health` outbox stats.
3. If lag is bank-side (event produced late) → SLA breach; Arena `sla`
   workspace records it, exception case opens automatically.
4. If lag is KoreNet-side → check outbox/DLQ depth, Service Bus health.

## RB-RECONCILIATION-FAILURE — Reconciliation Failure

**Symptom:** `ledger.reconciliation.failed` event; run marked FAILED.

1. `GET /api/v1/arena/cases?kind=EXCEPTION` — locate the case.
2. Re-run via Arena `request-reconciliation` (OBSERVE — recomputes, does not
   force matches).
3. Inspect `reconciliation.ReconciliationItems` with state `UNMATCHED` /
   `PROPOSED` — proposals need human review, never auto-accept.
   *(mandatory: evidence-gated match rule — no match may be accepted without
   an evidence record; role: reconciliation analyst; resume automation when a
   deterministic re-match rule exists with evidence + reason, per
   RB-PAYMENT-UNMATCHED step 4.)*
4. Persistent mismatch → `assign-investigation` to reconciliation analyst.
   *(mandatory: separation of duties — investigator is not the proposer;
   role: reconciliation analyst; resume automation: none — investigation
   assignment is the exception path itself.)*

## RB-NOSTRO-BREAK — Nostro Break

**Symptom:** `ledger.nostro.break` event; `NOSTRO_BREAK` exception.

1. `POST /nostro/positions/reconcile` — get expected vs reported per account.
2. Identify the missing side: EXPECTED without REPORTED (bank hasn't shown it)
   vs REPORTED without EXPECTED (bank shows something we didn't expect).
3. Check value-date windows first — timing differences are the common case.
4. Real breaks (not timing): escalate to treasury ops; do not net them away.
   *(mandatory: financial judgement on non-timing nostro variance — netting or
   write-off is a treasury decision, never an agent action; role: treasury ops;
   resume automation: none within this runbook — escalation IS the control.)*
5. Materiality threshold is configured per account — verify before declaring
   a breach.

## RB-PAYMENT-UNMATCHED — Payment Unmatched

**Symptom:** `ledger.payment.unmatched`; payment tracked but no counterpart.

1. `GET /payments/{id}/ledger-truth` — what authority level exists?
2. `GET /ledger/events?paymentId=…` — which legs evidenced.
3. Arena `request-bank-status` (OBSERVE) — requests a bank status report.
4. If evidence exists under a different reference → deterministic re-match
   via `POST /ledger/reconcile`; manual match only with evidence + reason.
5. Never mark matched without an evidence record.

## RB-SETTLEMENT-UNCONFIRMED — Settlement Unconfirmed

1. `GET /payments/{id}/ledger-truth` — authority level. Below 7 → genuinely
   unconfirmed at external level.
2. Check for `ledger.source.conflict` events.
3. Confirm clearing rail status (bridge `status`/connector state).
4. If KoreNet-submitted but no external evidence → stays
   `PENDING_EXTERNAL_CONFIRMATION`. Do NOT upgrade on internal signals.
5. `escalate-exception` for settlement ops investigation.

## RB-CONFLICTING-EVIDENCE — Conflicting Ledger Evidence

**Symptom:** `ledger.source.conflict` event; truth decision lists Conflicts.

1. `GET /payments/{id}/ledger-truth` — read `conflicts[]` + which sources
   disagree.
2. Check source registration caps — a source claiming above its max is a
   cap violation, recorded as conflict.
3. The decision keeps the *proved* state; conflicts block finality.
4. `assign-investigation`; document resolution — resolution writes a new
   decision superseding the conflicted one, never edits history.
   *(mandatory: conflict resolution is judgement on divergent evidence —
   role: investigator via Arena `assign-investigation`; resume automation:
   none — automated conflict resolution would silently pick a source of truth.)*

## RB-SERVICE-BUS-FAILURE — Service Bus Failure

**Symptom:** `transport=DISABLED_FAIL_CLOSED` / `BROKER_REJECTED`; events
accumulating in outbox.

1. Check `SERVICE_BUS_FQDN`/connection-string projection (Key Vault CSI).
2. Verify namespace health + identity permissions (DefaultAzureCredential).
3. Outbox is durable — events are not lost; `POST /ledger/outbox/flush` after
   transport recovery.
4. Arena transport tile shows `arena.operations.events` state.

## RB-DLQ-RECOVERY — DLQ Recovery

1. `eventbus_peek` on the DLQ subscription — inspect poison messages.
2. Classify: malformed payload vs handler bug vs transport timeout.
3. Safe replay: only observational events on the allowlist via Arena
   `replay-safe-event`. Anything financial-effecting → governed proposal.
4. `eventbus_deadletter`/`abandon`/`complete` per message after triage.
5. Record handling in the exception case.

## RB-CONNECTOR-AUTH-FAILURE — Connector Authentication Failure

**Symptom:** connector `healthCheck` fails with auth error; 401s upstream.

1. `GET /api/v1/bridge/connectors/state` — which connector, which auth method.
2. Check Key Vault secret rotation — never read or print the secret; verify
   the CSI mount timestamp.
3. Bank-side credential expiry → escalate to bank (it's their credential).
4. After rotation: `refresh-connector-health` (OBSERVE) to re-probe.
5. Never paste credentials into tickets, logs, or chat.

## RB-BANK-API-OUTAGE — Bank API Outage

1. Connector state shows UNREACHABLE/HTTP 5xx — circuit breaker may be open
   (honest `UPSTREAM_CIRCUIT_OPEN` in Arena responses).
2. Confirm scope: single connector vs institution-wide.
3. Route decisions automatically weight degraded connectors lower —
   `POST /routes/decide` returns alternatives with rejection reasons.
4. Escalate to bank; SLA breach records automatically.
5. Do not mark the connector restored without a successful healthCheck.

## RB-CORE-LEDGER-UNAVAILABLE — Core Ledger Unavailable

**Symptom:** bank core ledger connector unreachable; level-5/6 evidence stops.

1. Stop-gap: truth decisions continue on remaining evidence — they degrade to
   `AWAITING AUTHORITATIVE EVIDENCE`, never to a lower-confidence "fine".
2. Escalate to bank; the core ledger is bank-side infrastructure.
3. Payments depending on that ledger can't reach SETTLED+ display until
   evidence resumes — Arena shows `PENDING_EXTERNAL_CONFIRMATION`.
4. On recovery: statement/backfill ingestion reconciles the gap window via
   `POST /ledger/statements/swift` or connector pull.

---

## Common safety notes

- **Never** auto-resubmit a financial instruction. `retry-payment` is GOVERNED
  and refuses when ledger truth shows ACCEPTED-or-beyond.
- **Never** display SETTLED/CREDITED/FINAL below authority threshold.
- **Never** create financial records, confirmations, or balances manually.
- All escalations carry correlationId; every operator action is on the Arena
  hash-chained audit trail.
