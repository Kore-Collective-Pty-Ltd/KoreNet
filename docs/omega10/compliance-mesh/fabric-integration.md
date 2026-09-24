# ACM — Microsoft Fabric integration

ACM reads compliance observability and stores its report projections in
PostgreSQL (`acm` schema). For compliance analytics, regulatory reporting, and
audit it mirrors reports into Microsoft Fabric via the Fabric gateway
(`fabric-proxy-mcp`) — never direct DDL against shared tables.

```mermaid
flowchart LR
  ACM[AI Compliance Mesh] -->|read-only| API[KoreNet Compliance API]
  ACM -->|owned schema writes| PG[(PostgreSQL acm.*)]
  ACM -->|routed write| FP[fabric-proxy-mcp]
  FP -->|governed| FAB[(Microsoft Fabric Lakehouse)]
  FAB --> PBI[Power BI / FabricIQ]
  ACM -->|sentinel-events| ES[Eventstream] --> FAB
```

## Fabric lakehouse tables (bronze → gold)

| Layer  | Table                       | Source                                    |
|--------|-----------------------------|-------------------------------------------|
| Bronze | `acm_report_raw`            | `sentinel-events` (Eventstream filter)    |
| Silver | `acm_screening_hit`         | flattened sanctions/PEP hits              |
| Silver | `acm_monitoring_alert`      | flattened monitoring alerts               |
| Gold   | `acm_risk_daily`            | daily overall-risk distribution           |
| Gold   | `acm_screening_summary`     | screening hits by list type over time     |
| Gold   | `acm_alert_by_rule`         | monitoring alerts by rule                 |
| Gold   | `acm_obligation_status`     | regulatory obligation compliance          |

## Eventstream wiring

`sentinel-events` → Eventstream source → Filter
`eventType == 'acm.compliance.report.generated'` → Lakehouse Delta destination
`acm_report_raw`. A derived stream routes `overallRisk == 'CRITICAL'` (sanctions
hit) to an Activator alert (Teams + Event Grid `korenet.acm.sanctions.hit`).

## FabricIQ / Power BI

Gold tables feed a `KoreNet Compliance` semantic model with measures:
`Overall Risk`, `Screening Hits`, `Monitoring Alerts (by rule)`, `KYC Flagged`,
`Overdue Obligations`. Compliance officers query it in natural language.

## Regulatory reporting note

ACM produces **posture intelligence** only. Actual regulatory filings (SAR/STR,
prudential returns) are performed by authorised humans + gated runbooks — the
Fabric gold tables support the analyst's review, never an automated filing.
