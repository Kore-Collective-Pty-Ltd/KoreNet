# SIE — Microsoft Fabric integration

Per KoreNet doctrine, all durable writes flow through the **Fabric gateway
(fabric-proxy-mcp)**; SIE reads settlement observability upstream and writes its
own intelligence records to PostgreSQL (its owned `sie` schema) and, for
analytics, mirrors reports into Microsoft Fabric via the Fabric proxy.

## Write discipline (fail-closed)

SIE never issues DDL/DML against shared settlement/ledger tables. It:

1. Reads settlement observability from the KoreNet API (read-only).
2. Writes intelligence reports + scores to `sie.*` in PostgreSQL.
3. Publishes a copy of each report to Fabric through `fabric_execute` /
   `fabric_postgresExecute` (routed, audited) so the analytics lakehouse can
   run cross-window trend, calibration, and drift analysis.

```mermaid
flowchart LR
  SIE[Settlement Intelligence Engine] -->|read-only GET| API[KoreNet Settlement API]
  SIE -->|owned schema writes| PG[(PostgreSQL sie.*)]
  SIE -->|routed write| FP[fabric-proxy-mcp]
  FP -->|governed| FAB[(Microsoft Fabric Lakehouse)]
  FAB --> PBI[Power BI / FabricIQ]
```

## Fabric lakehouse tables (bronze → gold)

| Layer  | Table                         | Source                                   |
|--------|-------------------------------|------------------------------------------|
| Bronze | `sie_report_raw`              | `settlement-events` topic (Eventstream)  |
| Bronze | `sie_score_raw`               | `sie.certainty_score` CDC / batch        |
| Silver | `sie_report`                  | parsed report JSON, one row per window   |
| Silver | `sie_score`                   | flattened scores + feature drivers       |
| Gold   | `sie_sla_forecast_daily`      | daily SLA forecast vs realised           |
| Gold   | `sie_liquidity_at_risk_daily` | daily currency/corridor exposure         |
| Gold   | `sie_model_calibration`       | predicted vs realised (drift monitoring) |

## Eventstream wiring

`settlement-events` (Service Bus) → Eventstream source → Filter on
`eventType = 'sie.intelligence.report.generated'` → Lakehouse Delta destination
`sie_report_raw`. A second derived stream routes
`eventType = 'sie.sla.breach.forecast'` to an Activator alert (see Teams
integration).

## Governed write example (through the proxy, never direct)

```jsonc
// fabric_postgresExecute — routed + audited by fabric-proxy-mcp
{
  "operation": "upsert",
  "target": "lakehouse.sie_report",
  "correlationId": "<uuid>",
  "payload": { "window": "...", "report": { /* signed report */ } }
}
```

## FabricIQ / Power BI

Gold tables feed a Power BI semantic model (`SIE Settlement Intelligence`)
exposing measures: `Mean Certainty`, `At-Risk Value`, `Forecast Breaches`,
`Liquidity At Risk (USD)`, `Model Calibration Error`. Business users query it in
natural language through FabricIQ.
