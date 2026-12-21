# KoreNet Orchestration Platform — Architecture

## Overview

KoreNet Orchestration is an event-driven, compliance-first Azure platform for processing SARB/SAMOS RTGS and SWIFT payment and settlement commands. All commands flow through a schema-validated executor that enforces SARB rail-separation rules before any financial operation is executed. Every failure, compliance breach, and security event is routed to a dedicated Service Bus topic for automated remediation. No error is ever silently dropped.

---

## Event Flow Diagram

```
 ┌─────────────────────────────────────────────────────────────────────┐
 │                        COMMAND ISSUERS                              │
 │   KoreNet API / Admin Portal / Orchestrator Service                 │
 └─────────────────────────┬───────────────────────────────────────────┘
                           │  CommandMessage (JSON, signed)
                           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │              Service Bus Topic: korenet-commands                    │
 │              TTL: PT10M | Ordering: true | Sub: executor-sub        │
 └─────────────────────────┬───────────────────────────────────────────┘
                           │  peek-lock (30s interval)
                           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │                  EXECUTOR Logic App                                 │
 │  1. Schema validation (JSON Schema draft-07)                        │
 │  2. Rail-separation gate (SAMOS / SWIFT — NEVER mixed)             │
 │  3. UETR enforcement:                                               │
 │     • SAMOS_RTGS  → UETR MUST be absent                            │
 │     • SWIFT_*     → UETR MUST be a valid UUID v4                   │
 │  4. Route by commandType → POST /api/{domain}/execute               │
 │                                                                     │
 │  Violation → ComplianceErrorEvent → korenet-compliance-errors       │
 │              + HARD STOP (message dead-lettered)                    │
 │  Runtime error → ExecutorErrorEvent → korenet-{domain}-errors      │
 └───┬──────────────────────────────────────────┬────────────────────--┘
     │ Success: complete message                 │ Failure: dead-letter
     │                                           ▼
     │                          ┌────────────────────────────────────┐
     │                          │  Error Topics (by domain):         │
     │                          │  • korenet-payment-errors          │
     │                          │  • korenet-settlement-errors       │
     │                          │  • korenet-compliance-errors       │
     │                          │  • korenet-infra-errors            │
     │                          │  • korenet-vault-errors            │
     │                          └──┬──────────┬──────────┬───────────┘
     │                             │          │          │
     │                             ▼          ▼          ▼
     │                    COMPENSATION  COMPLIANCE  VAULT-SECURITY
     │                    Logic App     APPROVAL    Logic App
     │                                 Logic App
     ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │              Service Bus Topic: korenet-events                      │
 │  • PaymentExecutedEvent      • ComplianceErrorEvent                 │
 │  • ComplianceApproved        • ComplianceRejected                   │
 │  • ContainmentActivated      • VaultError                           │
 │  Sub: audit-sub (P7D)        Sub: sentinel-sub (P7D)               │
 └─────────────────────────────────────────────────────────────────────┘
                           │
                           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │              Microsoft Sentinel + Log Analytics                     │
 │  7 KQL Analytics Rules (see sentinel-analytics.kql)                │
 │  • Payment Velocity Anomaly (High)                                  │
 │  • Beneficiary Deviation (High)                                     │
 │  • Privilege Escalation (Critical)                                  │
 │  • Key Vault Access Anomaly (High)                                  │
 │  • Infrastructure Drift (Medium)                                    │
 │  • Mixed-Rail Violation (Critical)                                  │
 │  • SWIFT Missing/Invalid UETR (High)                                │
 └─────────────────────────┬───────────────────────────────────────────┘
                           │ Incident (High/Critical)
                           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │              SENTINEL PLAYBOOK Logic App                            │
 │  Invokes korenet-containment trigger URL                            │
 └─────────────────────────┬───────────────────────────────────────────┘
                           │
                           ▼
 ┌─────────────────────────────────────────────────────────────────────┐
 │              CONTAINMENT Logic App                                  │
 │  1. Disable Executor Logic App (ARM API)                            │
 │  2. POST /api/payments/containment/activate                         │
 │  3. POST /api/settlements/containment/activate                      │
 │  4. POST /api/identity/containment/revoke-sessions                  │
 │  5. Emit ContainmentActivatedEvent → korenet-events                 │
 │  6. Post executive Teams alert                                      │
 └─────────────────────────────────────────────────────────────────────┘
```

---

## Components

### `infra/servicebus.bicep`
Azure Service Bus Premium namespace with:
- Zone-redundant, MSI-only auth (`disableLocalAuth=true`), private endpoint ready
- 7 topics with purpose-specific TTLs, partitioning, and dead-lettering
- Diagnostic settings → Log Analytics

### `workflows/executor.logicapp.json`
The central command processor. Consumes from `korenet-commands`. Enforces:
1. JSON Schema validation against `event-schemas.json` contracts
2. Rail-separation and UETR rules (SARB hard controls)
3. Routes by `commandType` to the orchestrator API
4. On violation → `ComplianceErrorEvent` + dead-letter (hard stop, no partial execution)
5. On runtime error → `ExecutorErrorEvent` → domain error topic + dead-letter

### `workflows/containment.logicapp.json`
Sentinel kill-switch. Triggered by Sentinel webhooks. Gate: severity must be High or Critical. Executes four containment actions sequentially (each runs regardless of prior step result), emits a `ContainmentActivatedEvent`, and alerts the executive Teams channel. Any partial failure is itself published to `korenet-infra-errors` — incomplete containment is never silent.

### `workflows/compensation.logicapp.json`
Saga compensating transactions. Triggered by `korenet-payment-errors`. Reverses the transaction, flags the ledger entry, locks the beneficiary, notifies finance and executive channels. All three compensation steps run regardless of prior step outcome. Dead-letters on scope failure.

### `workflows/compliance-approval.logicapp.json`
Human-in-the-loop compliance gate. Triggered by `korenet-compliance-errors` (session-based subscription). Pauses the operation, sends a Teams Adaptive Card with a configurable timeout (default 60 min). Approve → resume + audit artefact. Reject → cancel + audit artefact. Timeout/unknown → auto-cancel + `COMPLIANCE_APPROVAL_TIMEOUT` error published + dead-letter. **There is no implicit approval path.**

### `workflows/vault-security.logicapp.json`
Key Vault incident responder. Rotates affected keys, revokes compromised identities, emits `VaultErrorEvent` to `korenet-events`. Dead-letters on unrecoverable failure.

### `security/sentinel-analytics.kql`
Seven Scheduled Analytics Rules. High and Critical rules create incidents. See SARB/SWIFT Rail Separation section below for rules 6 and 7.

### `security/sentinel-playbooks.logicapp.json`
Sentinel automation bridge. Receives incident webhooks from Sentinel automation rules, gates on High/Critical severity, and invokes the containment Logic App trigger. Updates the incident with the playbook result.

---

## SARB/SWIFT Rail Separation

This is the single most critical compliance control in the platform. A violation is a HARD STOP — no financial operation may proceed.

| Rail            | UETR Required | UETR on SAMOS | Violation Code                    |
|-----------------|:-------------:|:-------------:|-----------------------------------|
| SAMOS_RTGS      | ❌ Must be absent | N/A        | `UETR_PRESENT_ON_SAMOS_RAIL`     |
| SWIFT_MT103     | ✅ UUID v4    | —             | `UETR_MISSING_ON_SWIFT_RAIL`     |
| SWIFT_MX_PACS008| ✅ UUID v4    | —             | `UETR_MISSING_ON_SWIFT_RAIL`     |
| Mixed rails     | —             | —             | `RAIL_SEPARATION_BREACH`         |

A valid UETR matches: `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`

The executor enforces these rules in the `Compliance_Validation_Scope` → `Rail_Separation_Check` action block before any routing occurs. A ComplianceErrorEvent is published to `korenet-compliance-errors` and the message is dead-lettered. The compliance-approval workflow then picks up the alert and routes it to the human-in-the-loop approval process.

---

## Error Routing Strategy

| Event                         | Error Topic                   | Subscriber Workflow          |
|-------------------------------|-------------------------------|------------------------------|
| Payment execution failure     | `korenet-payment-errors`      | `compensation`               |
| Settlement execution failure  | `korenet-settlement-errors`   | `compensation`               |
| Compliance violation          | `korenet-compliance-errors`   | `compliance-approval`        |
| Infrastructure/config failure | `korenet-infra-errors`        | Sentinel (audit only)        |
| Vault security event          | `korenet-vault-errors`        | `vault-security`             |
| All successful operations     | `korenet-events`              | Audit, Sentinel              |

All error topics have dead-lettering enabled. Dead-lettered messages are surfaced in Log Analytics and trigger Sentinel alerts after a threshold.

---

## Audit and Compliance Posture

- **Every command** produces at least one event in `korenet-events` (success or error).
- **Every compliance violation** produces a `ComplianceErrorEvent` before the hard stop.
- **Every approval decision** (approve/reject/timeout) produces an audit artefact event in `korenet-events`.
- **Every containment activation** produces a `ContainmentActivatedEvent` with the list of actions attempted.
- **Log Analytics retention**: compliance workflows — 365 days; all others — 90 days minimum.
- **Diagnostic settings** on all Logic Apps stream `WorkflowRuntime` logs to the shared Log Analytics workspace.
- **Evidence pack template** (`compliance/evidence-pack-template.md`) defines the 7-section artefact required for SARB and SWIFT transactions.
- **SARB/SWIFT controls document** (`compliance/sarb-swift-controls.md`) is the primary audit reference.
- **JSON Schema contracts** (`compliance/event-schemas.json`) are the canonical payload definitions used by the executor for validation.

---

## Deployment Order

1. Deploy `infra/servicebus.bicep` — creates namespace, topics, subscriptions
2. Create API connections (Service Bus, Teams, Sentinel) in the resource group
3. Deploy `workflows/executor.logicapp.json` — note the MSI principalId from output
4. Deploy `workflows/containment.logicapp.json` — note the trigger URL
5. Deploy `workflows/compensation.logicapp.json`
6. Deploy `workflows/compliance-approval.logicapp.json`
7. Deploy `workflows/vault-security.logicapp.json`
8. Deploy `security/sentinel-playbooks.logicapp.json` — pass the containment trigger URL as `containmentWorkflowTriggerUri` (retrieve from Key Vault, never hard-code)
9. Import `security/sentinel-analytics.kql` rules into Microsoft Sentinel as Scheduled Analytics Rules
10. Create Sentinel Automation Rule: on incident create/update with severity High or Critical, run `korenet-sentinel-playbook`
11. Assign RBAC: each Logic App MSI needs `Azure Service Bus Data Sender/Receiver`, `Azure Service Bus Data Owner`, and `Contributor` scoped to the resource group for the executor and containment MSIs

---

## Key Parameters (all Logic Apps)

| Parameter                  | Description                                                   |
|----------------------------|---------------------------------------------------------------|
| `orchestratorApiBaseUrl`   | Base URL of the KoreNet Orchestrator API. All HTTP calls go here — never directly to downstream services. |
| `logAnalyticsWorkspaceId`  | ARM resource ID of the shared Log Analytics workspace.        |
| `serviceBusConnectionName` | Name of the managed API connection for Service Bus.           |
| `teamsConnectionName`      | Name of the managed API connection for Teams.                 |
| `executorLogicAppResourceId` | Full ARM resource ID of the executor (used by containment). |
| `containmentWorkflowTriggerUri` | HTTPS trigger URL of the containment Logic App (used by sentinel playbook). Store in Key Vault. |
