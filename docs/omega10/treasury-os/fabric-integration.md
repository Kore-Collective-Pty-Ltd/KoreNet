# TOS — Microsoft Fabric integration

TOS reads treasury observability and stores its report projections in
PostgreSQL (`tos` schema). For treasury analytics and reporting it mirrors
reports into Microsoft Fabric via the Fabric gateway (`fabric-proxy-mcp`) —
never direct DDL against shared tables. It also feeds the Settlement
Intelligence Engine's liquidity-at-risk view.

```mermaid
flowchart LR
  TOS[Treasury Operating System] -->|read-only| API[KoreNet Treasury API]
  TOS -->|owned schema writes| PG[(PostgreSQL tos.*)]
  TOS -->|routed write| FP[fabric-proxy-mcp]
  FP -->|governed| FAB[(Microsoft Fabric Lakehouse)]
  FAB --> PBI[Power BI / FabricIQ]
  TOS -->|settlement-events| ES[Eventstream] --> FAB
  TOS -. liquidity context .-> SIE[Settlement Intelligence Engine]
```

## Fabric lakehouse tables (bronze → gold)

| Layer  | Table                        | Source                                    |
|--------|------------------------------|-------------------------------------------|
| Bronze | `tos_report_raw`             | `settlement-events` (Eventstream filter)  |
| Silver | `tos_position`               | flattened per-currency positions          |
| Silver | `tos_funding_gap`            | funding gaps per window                    |
| Gold   | `tos_lcr_daily`              | daily LCR + compliance                     |
| Gold   | `tos_liquidity_by_currency`  | available liquidity by currency (base)     |
| Gold   | `tos_concentration_daily`    | concentration risk over time              |
| Gold   | `tos_funding_effectiveness`  | proposed vs executed funding outcomes      |

## Eventstream wiring

`settlement-events` → Eventstream source → Filter
`eventType == 'tos.treasury.report.generated'` → Lakehouse Delta destination
`tos_report_raw`. A derived stream routes `lcrCompliant == false` to an
Activator alert (Teams + Event Grid `korenet.tos.liquidity.breach`).

## FabricIQ / Power BI

Gold tables feed a `KoreNet Treasury` semantic model with measures: `LCR`,
`Available Liquidity (base)`, `Funding Gap`, `Concentration (max share)`,
`Funding Success Rate`. Treasury operators query it in natural language.
