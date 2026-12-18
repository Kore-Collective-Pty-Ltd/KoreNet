# Microsoft Fabric Integration — Omega 10 Autonomous Incident Commander

> Read-only analytics landing for AIC incident intelligence. Fabric consumes
> AIC's signed events off Service Bus / Event Grid; it never writes back to AIC
> and never participates in any execution path.

---

## 1. Flow

```mermaid
flowchart LR
  AIC["Omega 10 AIC"] -->|aic.report.generated| SB["Service Bus\nsentinel-events"]
  SB --> ES["Fabric Eventstream\naic-events"]
  ES -->|filter aic.report.generated| BR[("Bronze\naic_report_raw")]
  ES -->|derived: sev1_count>0| ACT["Activator\nSEV1 alert"]
  BR --> SI["Silver\naic_incident"]
  SI --> GO[("Gold\naic_incident_daily")]
  GO --> PBI["Power BI /\nFabricIQ semantic model"]
```

## 2. Eventstream wiring

- **Source**: Service Bus topic `sentinel-events`, subscription `fabric-aic`.
- **Filter**: `korenet_event.eventType == "aic.report.generated"` → destination `aic_report_raw` (Bronze, KQL/Lakehouse).
- **Derived stream**: `korenet_event.data.sev1Count > 0` → **Activator** rule fires a Teams alert (mirrors the AIC proactive card) — alerting only, no execution.

## 3. Medallion tables

| Layer | Table | Grain | Key columns |
|---|---|---|---|
| Bronze | `aic_report_raw` | one row per event | `eventType`, `correlationId`, `timestamp`, `data` (JSON) |
| Silver | `aic_incident` | one row per incident | `incidentId`, `severity`, `category`, `state`, `commanderRole`, `valueAtRisk` (decimal), `correlationId`, `generatedAt` |
| Gold | `aic_incident_daily` | day × category × severity | `day`, `category`, `severity`, `incident_count`, `open_count`, `sev1_count`, `peak_value_at_risk` |

`valueAtRisk` is stored as `decimal(38,2)` throughout — never a float. All amounts flow through Fabric unrounded.

## 4. FabricIQ / Power BI semantic model

- Model name: **KoreNet Incident Intelligence**.
- Fact: `aic_incident` (measures: `Open Incidents`, `SEV1 Incidents`, `Total Value At Risk`, `Mean Detection→Triage (s)`).
- Dimensions: `Date` (from `generatedAt`), `Category`, `Severity`, `Commander Role`, `Service`.
- Natural-language questions supported via FabricIQ: "how many SEV1 incidents today", "which category has the highest value at risk this week", "open incidents by commander role".

## 5. Governance

Fabric receives only signed, correlation-tagged events. No PII or secrets are present in AIC events. The analytics layer is strictly downstream and read-only — it cannot influence incident classification, escalation, or runbook proposal.
