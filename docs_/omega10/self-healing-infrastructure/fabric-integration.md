# SHI — Microsoft Fabric integration

SHI reads platform health signals and writes its own health-intelligence records
to PostgreSQL (`shi` schema). For fleet-wide trend, MTTR, and remediation
effectiveness analytics it mirrors reports into Microsoft Fabric via the Fabric
gateway (`fabric-proxy-mcp`) — never direct DDL against shared tables.

```mermaid
flowchart LR
  SHI[Self-Healing Infrastructure] -->|read-only| HAPI[Platform Health API]
  SHI -->|owned schema writes| PG[(PostgreSQL shi.*)]
  SHI -->|routed write| FP[fabric-proxy-mcp]
  FP -->|governed| FAB[(Microsoft Fabric Lakehouse)]
  FAB --> PBI[Power BI / FabricIQ]
  SHI -->|sentinel-events| ES[Eventstream] --> FAB
```

## Fabric lakehouse tables (bronze → gold)

| Layer  | Table                          | Source                                   |
|--------|--------------------------------|------------------------------------------|
| Bronze | `shi_report_raw`               | `sentinel-events` (Eventstream filter)   |
| Bronze | `shi_service_health_raw`       | `shi.service_health` CDC / batch         |
| Silver | `shi_report`                   | parsed report JSON, one row per run       |
| Silver | `shi_service_health`           | flattened per-service health + reasons    |
| Gold   | `shi_platform_health_daily`    | daily overall score + unhealthy counts    |
| Gold   | `shi_rootcause_trend`          | root-cause category frequency over time   |
| Gold   | `shi_remediation_effectiveness`| runbook attempts / resolved / avg MTTR    |

## Eventstream wiring

`sentinel-events` (Service Bus) → Eventstream source → Filter
`eventType == 'shi.health.report.generated'` → Lakehouse Delta destination
`shi_report_raw`. A derived stream routes `overallState == 'CRITICAL'` to an
Activator alert (Teams + Event Grid).

## Power BI / FabricIQ

Gold tables feed a `SHI Platform Health` semantic model exposing measures:
`Overall Health`, `Unhealthy Services`, `MTTR (s)`, `Remediation Success Rate`,
`Root-Cause Mix`. Operators query it in natural language via FabricIQ.
