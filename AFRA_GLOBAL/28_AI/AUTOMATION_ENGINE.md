# Automation Engine

| Field | Value |
|---|---|
| **Title** | Automation Engine — Triggers, Bounds and the Line It Cannot Cross |
| **Document ID** | AFRA-28-AUTOMATION-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document what runs unattended, what triggers it, and why no trigger reaches an irreversible action. |
| **Scope** | Unattended execution and triggers. Excludes workflow state ([WORKFLOW_ENGINE.md](WORKFLOW_ENGINE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. THE LINE

**No trigger, of any kind, executes a Tier-2 action.**

Automation reaches the gate and stops. A schedule, an event, a threshold breach
and a human clicking a button are all *inputs*; none is a confirmation. There is
no trigger configuration that grants execution authority, and adding one would be
a gated governance change.

This is the single most important sentence in this document, because "it fired
automatically" is how an unreviewed payment happens.

---

## 2. TRIGGER TYPES

| Trigger | Source | Max tier |
|---|---|---|
| Schedule | Cron | 1 |
| Event | Service Bus topic | 1 |
| Threshold | Risk engine breach | 1 (escalate only) |
| Webhook | Graph, GitHub — signature-verified | 1 |
| Manual | Operator request | 1, or 2 **with phrase + preflight** |
| Health | Watchdog, heartbeat staleness | 1 |

Only the manual row can reach Tier 2, and only when a human supplies the exact
phrase and preflight passes at execution time.

### 2.1 Webhook verification

Inbound webhooks are verified before any business logic runs:

- GitHub — HMAC-SHA256 over the raw body against `GITHUB_WEBHOOK_SECRET`.
- Graph — validation token handshake and subscription state.

An unverified or replayed delivery is rejected and audited. Verification precedes
parsing, so a malformed hostile payload never reaches the parser.

---

## 3. WHAT RUNS UNATTENDED

| Category | Examples |
|---|---|
| Observability | Health checks, heartbeat collection, SLA sampling |
| Diagnostics | Q.U.E.S.T. silence and staleness detection |
| Build and test | Compilation, tests, SBOM, candidate images |
| Documentation | Register regeneration, PDF export, link validation |
| Reconciliation **reporting** | Detecting and reporting mismatch |
| Memory maintenance | Decay, reinforcement, distillation — `dryRun` default |
| Escalation | Routing errors and anomalies to EventBus and Teams |

Reconciliation *reporting* is automated. Reconciliation *correction* is not — a
correction changes ledger state.

---

## 4. WHAT NEVER RUNS UNATTENDED

1. Payment, settlement, ledger or vault mutation.
2. Bank or counterparty instruction.
3. Production deployment or infrastructure deletion.
4. Live-fire arming.
5. Agent authority, tool grant, RBAC or gate-logic change.
6. Any action whose reversibility is uncertain.
7. External publication of a claim touching Charter Appendix B.

---

## 5. SELF-HEALING — AND ITS LIMIT

Automated remediation is permitted only where the action is **Tier 0 or 1 and
demonstrably reversible**:

| Permitted | Not permitted |
|---|---|
| Restart a failed read-only pod | Delete a StatefulSet or PVC |
| Re-queue an abandoned message | Replay a settlement instruction |
| Refresh a cache | Mutate ledger state |
| Re-run a failed report | Re-run a failed payment |
| Reopen a closed connection | Rotate a production credential |

Remediation attempts are capped. On exhaustion the engine **stops and escalates**
rather than escalating its own privileges — the failure mode where a self-healing
system responds to repeated failure by trying progressively more drastic actions.

---

## 6. KILL SWITCH

When the Owner's kill switch is armed — including PNR auto-arm on a CRITICAL
error flood on `korenet-payment-errors` or `korenet-settlement-errors` — **all**
automation halts. No trigger fires. No exception, no allowlist, no "read-only
tasks may continue".

Halting is fail-closed: if the engine cannot determine kill-switch state, it
treats it as armed.

---

## 7. AUDIT

Every automated action emits, with `correlationId` and LICK signature: trigger
identity and type, action, tier, outcome, and evidence. An action that cannot be
attributed to a named trigger is a defect.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Tier model | [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md) §2 |
| Gate | [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) |
| Workflow state | [WORKFLOW_ENGINE.md](WORKFLOW_ENGINE.md) |
| Kill switch / PNR | `KoreOps.PNR.Module` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Agent Architecture](AGENT_ARCHITECTURE.md)
3. `AGENTS.md` §"Confirmation Gate Protocol"
4. [Risk Engine](RISK_ENGINE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Technology Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [WORKFLOW_ENGINE.md](WORKFLOW_ENGINE.md) | Automation triggers workflows |
| [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) | Gates every Tier-2 boundary |
| [../29_Operations/README.md](../29_Operations/README.md) | Operational consumer |

## APPENDIX A — WHY A SCHEDULE IS NOT AN AUTHORISATION

A cron entry is written once and runs forever, usually outliving the person who
wrote it and the reason it existed. Treating it as standing authorisation to move
money means the authorisation cannot be reviewed, revoked in practice, or attached
to anyone accountable.

The gate requires a human at the moment of execution precisely so that
authorisation is contemporaneous with the action, not inherited from a decision
nobody remembers making.
