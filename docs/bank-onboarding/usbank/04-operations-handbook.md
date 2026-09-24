# US Bank — Operations Handbook

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777

> Day-2 operations for the US Bank tenant. Read/observe actions are safe anytime;
> every state-changing action is gated (confirmation phrase + PNR preflight).

---

## 1. Roles & responsibilities (least-privilege, role-decomposed)

| Role bundle | Can | Cannot (without separate approval) |
|---|---|---|
| `USBANK_TENANT_READER` | View dashboards, SITREP, SLA, reconciliation | Any write / execution |
| `USBANK_OPS_OPERATOR` | Raise requests, drive shadow-mode rehearsals, prepare instructions | Execute money movement, grant roles |
| `USBANK_APPROVER` | Approve tenant requests, participate in gates | Self-approve own request (dual control) |
| `USBANK_AUDIT_REVIEWER` | Read audit trail, evidence packs | Mutate records |

No blanket admin, never Global Admin. Elevated roles are JIT + PIM, time-boxed.

## 2. Daily operating rhythm

1. **Health check:** portal `/healthz` + `/readyz`, SLA status, exception queue depth.
2. **Reconciliation review:** confirm `pacs.002`/reporting matched; triage mismatches
   (→ `korenet-settlement-errors`).
3. **Exception triage:** work the exception queue; escalate stuck items.
4. **Alert review:** Teams tenant channel (two-way, auditable); every alert has a
   `correlationId`.

## 3. Standard procedures

### 3.1 Raise a payment instruction (gated)
1. Prepare the `pacs.008` instruction (exact decimal amounts; verified beneficiary).
2. Run a **shadow-mode rehearsal** (no money moves) and review the attestation.
3. Obtain approver sign-off (dual control).
4. Execute via runbook-executor: `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight.
5. Confirm `pacs.002` status + reconciliation; post outcome to the tenant channel.

### 3.2 Enable a new rail (gated)
Follow [06-onboarding-runbook.md](06-onboarding-runbook.md) §rail enablement — verify
identifiers, provision Key Vault refs (doc 05), self-test connector, then gated enable.

### 3.3 Add / offboard an operator (gated)
Issue/revoke KoreID + role bundle via the identity runbook; dual approval; audit-logged.

## 4. Incident response

| Symptom | First check | Escalate to |
|---|---|---|
| Payments failing | `korenet-payment-errors` DLQ + connector `AUTH_FAILED` | HardKore Team |
| Reconciliation mismatch | `korenet-settlement-errors` + `pacs.002` | Settlement recon owner |
| Auth/cert errors | `korenet-vault-errors` + mTLS/JWT/LICK | Security (Sentinel) |
| Portal/API down | ingress + pod health | Infrastructure & SRE |
| Compliance flag | `korenet-compliance-errors` | Inspector Gadget / Lex |

All incidents: preserve `correlationId`, post SITREP to the tenant channel, KoreChain-
anchor the evidence.

## 5. Compliance & audit

- Every gated action + governance decision is **KoreChain-anchored** (GENESIS-07) and
  retained by The Scribe.
- Quantum-Law matters (validity, sanctions, cross-border) route to The Jurist / Lex;
  their opinion is advisory and does not confer execution authority.
- Sanctions/AML screening is a hard precondition on any cross-border rail.

## 6. Change management

Tenant/rail/role changes ship via gated runbooks, never ad-hoc. Umbrella-managed
workloads change only by advancing the pinned GitOps revision (never autonomous).

## 7. Kill-switch

If the PNR kill-switch is armed (including auto-arm on a CRITICAL error flood), all
execution halts fail-closed regardless of any other authority. Resume only after the
incident is cleared and the switch is disarmed by the sovereign authority.
