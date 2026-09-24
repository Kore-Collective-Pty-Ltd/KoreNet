# korenet-orchestration

Event-driven, compliance-first Azure orchestration platform for KoreNet SARB/SAMOS RTGS and SWIFT payment and settlement operations.

---

## Platform Summary

All financial commands flow through a schema-validated, rail-separation-enforced executor before any operation is performed. Every failure and compliance breach is routed to a dedicated Service Bus error topic for automated remediation. No error is ever silently dropped. A Sentinel kill-switch can halt the entire platform within seconds of a High or Critical security incident.

---

## Folder Structure

```
korenet-orchestration/
├── infra/
│   └── servicebus.bicep               # Service Bus namespace, 7 topics, subscriptions
├── workflows/
│   ├── executor.logicapp.json          # Central command processor + compliance gate
│   ├── containment.logicapp.json       # Sentinel kill-switch playbook
│   ├── compensation.logicapp.json      # Saga compensating transaction handler
│   ├── compliance-approval.logicapp.json # Human-in-the-loop compliance gate
│   └── vault-security.logicapp.json    # Key Vault incident responder
├── compliance/
│   ├── event-schemas.json              # JSON Schema draft-07 payload contracts
│   ├── sarb-swift-controls.md          # SARB/SWIFT compliance controls (audit reference)
│   └── evidence-pack-template.md       # 7-section evidence pack template
├── security/
│   ├── sentinel-analytics.kql          # 7 KQL Sentinel analytics rules
│   └── sentinel-playbooks.logicapp.json # Sentinel → containment automation bridge
└── docs/
    └── architecture.md                 # Full architecture, event flow diagram, deployment guide
```

---

## SARB/SWIFT Rail Separation (Hard Control)

| Rail             | UETR       | Violation on breach               |
|------------------|:----------:|-----------------------------------|
| `SAMOS_RTGS`     | Must be absent | `UETR_PRESENT_ON_SAMOS_RAIL` |
| `SWIFT_MT103`    | UUID v4 required | `UETR_MISSING_ON_SWIFT_RAIL` |
| `SWIFT_MX_PACS008` | UUID v4 required | `UETR_MISSING_ON_SWIFT_RAIL` |
| Mixed rails      | —          | `RAIL_SEPARATION_BREACH`         |

A rail violation is a **HARD STOP**: the executor publishes a `ComplianceErrorEvent` and dead-letters the message. No financial operation executes.

---

## Deployment

> See [docs/architecture.md](docs/architecture.md) for the full 11-step deployment guide.

**Quick steps:**

```bash
# 1. Deploy Service Bus infrastructure
az deployment group create \
  --resource-group korenet-rg \
  --template-file infra/servicebus.bicep \
  --parameters location=southafricanorth

# 2. Deploy Logic Apps (repeat for each workflow)
az deployment group create \
  --resource-group korenet-rg \
  --template-file workflows/executor.logicapp.json \
  --parameters orchestratorApiBaseUrl=https://orchestrator.korenet.internal \
               logAnalyticsWorkspaceId=/subscriptions/.../workspaces/korenet-laws

# 3. Import Sentinel analytics rules
# Open sentinel-analytics.kql, create each rule block as a
# Scheduled Analytics Rule in the Microsoft Sentinel portal.

# 4. Create Sentinel Automation Rule
# On incident create/update, severity High or Critical → run korenet-sentinel-playbook
```

**RBAC requirements per Logic App MSI:**

| Logic App            | Required Role                        | Scope              |
|----------------------|--------------------------------------|--------------------|
| executor             | Azure Service Bus Data Owner         | Service Bus namespace |
| containment          | Azure Service Bus Data Owner         | Service Bus namespace |
| containment          | Logic Apps Contributor               | executor resource  |
| compensation         | Azure Service Bus Data Owner         | Service Bus namespace |
| compliance-approval  | Azure Service Bus Data Owner         | Service Bus namespace |
| vault-security       | Azure Service Bus Data Owner         | Service Bus namespace |
| sentinel-playbook    | Logic Apps Operator                  | containment Logic App |

---

## Compliance Posture

- Every command → at least one `korenet-events` message (success or failure)
- Every compliance violation → `ComplianceErrorEvent` before hard stop
- Every approval decision → audit artefact event in `korenet-events`
- Every containment → `ContainmentActivatedEvent` with action checklist
- Log retention: compliance workflows 365 days; all others 90 days minimum
- Evidence pack template: `compliance/evidence-pack-template.md`
- Authoritative controls document: `compliance/sarb-swift-controls.md`
- Payload schema contracts: `compliance/event-schemas.json`

---

## Security Controls

- All Logic App HTTP calls use `ManagedServiceIdentity` — no stored credentials
- Service Bus: `disableLocalAuth=true`, no SAS keys
- Sentinel monitors 7 threat categories (velocity, beneficiary deviation, privilege escalation, Key Vault anomalies, infra drift, mixed-rail violations, SWIFT UETR integrity)
- Containment trigger URL stored in Key Vault — never in workflow definitions
- All API calls proxy through `orchestratorApiBaseUrl` — Logic Apps never call downstream services directly

---

## Key References

- [Architecture & event flow diagram](docs/architecture.md)
- [SARB/SWIFT compliance controls](compliance/sarb-swift-controls.md)
- [Evidence pack template](compliance/evidence-pack-template.md)
- [Event payload schemas](compliance/event-schemas.json)
- [Sentinel analytics rules](security/sentinel-analytics.kql)
