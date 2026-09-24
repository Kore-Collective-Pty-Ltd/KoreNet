# Regulatory Reporting Intelligence ↔ Microsoft Fabric Integration

The Omega 30 #35 Regulatory Reporting Intelligence service is **read-only /
propose-only**. It reads a reporting snapshot (obligations + their filings across
regulatory frameworks), scores deterministic completeness & timeliness findings,
and persists LICK-signed reports. It **files nothing, submits nothing to any
regulator, and executes nothing**. Microsoft Fabric consumes those signed reports
as a downstream analytics + governance surface — never as an execution path.

## Data flow

```mermaid
flowchart LR
  subgraph REG[omega30-regreporting-intelligence]
    E[RegEngine\ncompleteness + timeliness scoring]
    P[(reg.reg_report\nappend-only, no PII)]
  end
  E -->|LICK-signed report| P
  E -->|reg.report event| SB[(Service Bus\nsentinel-events)]
  E -->|KoreNet.Reg.* CloudEvents| EG[(Event Grid\nkorenet-omega30-reg)]
  P -->|OneLake shortcut / mirroring| BRZ[Fabric: bronze.reg_reports]
  SB --> ES[Eventstream]
  EG --> ES
  ES --> BRZ
  BRZ --> SLV[silver.reg_obligation_findings]
  SLV --> GLD[gold.reg_completeness_kpis]
  GLD --> PBI[Power BI / reporting-officer dashboards]
```

## Medallion layout

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.reg_reports` | Raw LICK-signed `RegReport` rows mirrored from `reg.reg_report` (JSONB payload + signature envelope). |
| Silver | `silver.reg_obligation_findings` | Exploded per-obligation rows: `obligation`, `status`, `score`, `finding`, `weight`, `completenessRatio`, `lateRatio`, `reportedValueTotal`, `correlationId`, `generatedAt`. |
| Gold | `gold.reg_completeness_kpis` | Aggregated KPIs: field-completeness ratio by framework/jurisdiction, late-submission rate, coverage-gap count, and ALERT/MONITOR trend. |

## Governance

- **Read-only in Fabric.** Any mutation that a Fabric notebook or pipeline needs
  to raise back into KoreNet goes through the Fabric proxy MCP
  (`fabric_query` for reads; `fabric_execute` / `fabric_confirmRoute` for
  audited, gated writes). This service is never in a write path.
- **Exact arithmetic.** Reported values are `Decimal` in the engine and serialized
  as strings; model Fabric monetary columns as `DECIMAL`/`NUMERIC`, never `FLOAT`,
  to preserve materiality thresholds.
- **LICK verification.** Downstream consumers should verify the `lickSignature`
  envelope (HMAC-SHA256) before trusting a report; the same key that signs is
  used to verify.
- **No PII.** Only obligation labels, framework codes, filing identifiers,
  jurisdictions, scores, and finding labels cross the boundary — no names,
  addresses, or account holders. Do not join Fabric tables that would
  re-identify a reporting subject.
- **correlationId** is the join key across bronze/silver/gold and back to the
  Service Bus / Event Grid audit trail.
