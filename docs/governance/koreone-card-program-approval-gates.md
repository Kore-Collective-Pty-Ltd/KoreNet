# KoreOne card-program human-approval gates

Implements spec §15–§19: **Gate A — BIN production go-live** and **Gate B — KoreOne card
activation**. Accountable authority: Bryan Maiden. Approval platform: the existing KoreNet M365
approval engine (`KoreNet.Teams/Services/M365ApprovalService.cs`) with actionable Teams cards.

Automated readiness never equals approval. Each gate needs its own durable, explicit APPROVE,
bound to the exact configuration SHA-256. The BIN approval can never authorise card activation.

## Components

| Piece | Location |
|---|---|
| Gate orchestrator | `KoreNet.Teams/CardProgramGates/CardProgramApprovalGateService.cs` |
| Contracts, states, requirement catalogue | `KoreNet.Teams/CardProgramGates/CardProgramGateModels.cs` |
| Execution ports + fail-closed defaults | `KoreNet.Teams/CardProgramGates/CardProgramGatePorts.cs` |
| Durable gate state | `Fabric.Data/Entities/Teams/TeamsCardProgramGateEntity.cs` (`teams.card_program_gate`) |
| Evidence register | `KoreNet.Teams/CardProgramGates/CardProgramEvidenceRegister.cs` (`teams.card_program_evidence`) |
| Schema | `Fabric.Data/Migrations/20261213_TeamsCardProgramGates.mssql.sql` (apply before deploy) |
| Deployment wiring | `deploy/k8s/card-program-gates/env-patch.yaml` (approver binding and monitored program) |
| Workflow monitor (§18) | `KoreNet.Teams/CardProgramGates/CardProgramGateMonitor.cs` |
| Dashboard card (§17) | `KoreNet.Teams/CardProgramGates/CardProgramDashboardCard.cs` |
| REST façade | `Teams.Integration.Module/Controllers/CardProgramGatesController.cs` |
| Acceptance tests A–H | `KoreNet.Teams.Tests/CardProgramGates/CardProgramApprovalGateServiceTests.cs` |

## Configuration (`CardProgramGates`)

| Key | Purpose |
|---|---|
| `AuthorizedApproverAadId` | Entra object id of the accountable approver. **Required** — gates fail closed without it. |
| `AuthorizedApproverDisplayName` | Defaults to `Bryan Maiden`. |
| `RequestedByAadId` | Identity the gate raises requests as; must differ from the approver. |
| `BinApprovalValidityMinutes` / `CardApprovalValidityMinutes` | Approval expiry (default 72 h / 24 h). |
| `BinApprovedChangeScope` | BIN setting keys that may change without invalidating an approval. Empty = any change invalidates. |
| `ProgramIds` | Programs the monitor advances. Empty = monitor idle. |
| `MonitorEnabled`, `MonitorIntervalSeconds` | Workflow monitor (minimum 30 s). |
| `AutoRequestApproval`, `AutoExecuteOnApproval` | Automate the request and the post-approval execution step. |

## Adapters

Evidence comes from the evidence register (`teams.card_program_evidence`, schema
`Fabric.Data/Migrations/20261213_TeamsCardProgramEvidenceRegister.mssql.sql`). Each entry is
validated (catalogue code, `PASSED`/`FAILED`, evidence reference, 64-hex SHA-256, no PAN-like
values) and audited. Entries are append-only, and a new entry supersedes the current one for the
same requirement. The BIN configuration and activation manifest are stored as documents whose
SHA-256 is rechecked on every read; a tampered or duplicated document counts as absent.
Recording evidence never grants approval. A gate that becomes `READY` still needs its own
explicit APPROVE.

The deployment route, processor and lifecycle register default to fail-closed: execution is
refused. Register real implementations **before** `AddCardProgramApprovalGates` (the extension
uses `TryAdd`):

- `IBinProductionDeploymentRoute` — Bryan's authorized production route. Must traverse the
  runbook-executor confirmation gate, PNR preflight and kill-switch, and be idempotent on the
  supplied key.
- `ICardActivationProcessor` — approved issuer/processor interface, idempotent per card.
- `ICardLifecycleRegister` — updated only for activations with verified receipts.

## Endpoints

Base: `api/teams/card-program-gates/{programId}` (policy `M365AgentServiceAuthentication`).
`{gate}` is `BIN_GO_LIVE` or `CARD_ACTIVATION`. Send `X-Correlation-Id` to correlate.

| Control | Method and path |
|---|---|
| Dashboard (both panels) | `GET dashboard` |
| Publish dashboard card to Teams | `POST dashboard/publish` |
| Workflow pass | `POST advance` |
| Current evidence register | `GET evidence-register` |
| Record requirement evidence (re-evaluates readiness) | `POST {gate}/evidence-register` |
| Record BIN production configuration | `PUT bin-configuration` |
| Record activation batch manifest | `PUT activation-manifest` |
| Evaluate readiness | `POST {gate}/evaluate` |
| REQUEST APPROVAL | `POST {gate}/request-approval` |
| VIEW APPROVAL | `GET {gate}/approval` |
| REFRESH DECISION | `POST {gate}/refresh` |
| VIEW EVIDENCE | `GET {gate}/evidence` |
| VIEW AUDIT TRAIL | `GET {gate}/audit` |
| Execute (refused with 409 unless eligible) | `POST {gate}/execute` |

## Execution guarantees

Execution refuses unless all of the following hold: the gate's own approval exists, it is
`APPROVED` and unexpired, its configurationId matches the gate kind, it was decided by the
authorized approver (or a recorded delegate), its audit hash chain verifies, readiness is still
`READY`, and the current configuration (or batch manifest) matches the bound SHA-256 within the
approved change scope. Card activation also requires a verified BIN production receipt.

Production status changes only after the authoritative runtime confirms the receipt. Outcomes
that are unknown are reconciled by the idempotency key, approval reference and configuration
SHA-256 bound when execution was claimed. Reconciliation (lookup and verify) never sends a new
instruction, so it does not need a still-valid approval. A new instruction is sent only under a
currently valid approval, and never while an execution started less than 10 minutes ago is in
flight. Card failures are recorded per card and published in an exception report. Every step is
written to `teams.teams_audit_log`, which the Teams outbox fans out to Service Bus with its
correlationId.

The monitor raises an approval request automatically only for a gate that has never been
requested, or one whose approval was invalidated by configuration drift. After a human REJECT, or
an expired or otherwise cancelled request, a new request needs an explicit REQUEST APPROVAL.
