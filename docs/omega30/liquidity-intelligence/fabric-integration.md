# Liquidity Risk Intelligence ↔ Microsoft Fabric Integration

The Omega 30 #34 Liquidity Risk Intelligence service is **read-only /
propose-only**. It reads a liquidity snapshot (currency buckets + their intraday
flow windows and LCR/NSFR inputs), scores deterministic liquidity findings, and
persists LICK-signed reports. It **moves no funds, reserves no liquidity, and
executes no transfer**. Microsoft Fabric consumes those signed reports as a
downstream analytics + governance surface — never as an execution path.

## Data flow

```mermaid
flowchart LR
  subgraph LIQ[omega30-liquidity-intelligence]
    E[LiqEngine\nLCR/NSFR + buffer + funding-gap scoring]
    P[(liq.liq_report\nappend-only, no PII)]
  end
  E -->|LICK-signed report| P
  E -->|liq.report event| SB[(Service Bus\nsentinel-events)]
  E -->|KoreNet.Liq.* CloudEvents| EG[(Event Grid\nkorenet-omega30-liq)]
  P -->|OneLake shortcut / mirroring| BRZ[Fabric: bronze.liq_reports]
  SB --> ES[Eventstream]
  EG --> ES
  ES --> BRZ
  BRZ --> SLV[silver.liq_bucket_findings]
  SLV --> GLD[gold.liq_posture_kpis]
  GLD --> PBI[Power BI / treasury-officer dashboards]
```

## Medallion layout

| Layer | Table | Contents |
|---|---|---|
| Bronze | `bronze.liq_reports` | Raw LICK-signed `LiqReport` rows mirrored from `liq.liq_report` (JSONB payload + signature envelope). |
| Silver | `silver.liq_bucket_findings` | Exploded per-bucket rows: `currency`, `status`, `score`, `finding`, `weight`, `lcr`, `nsfr`, `projectedBuffer`, `minBuffer`, `peakUsage`, `netOutflowTotal`, `correlationId`, `generatedAt`. |
| Gold | `gold.liq_posture_kpis` | Aggregated KPIs: LCR/NSFR distribution by currency/tier, buffer-breach forecast rate, funding-gap count, intraday peak-usage trend, and ALERT/MONITOR trend. |

## Governance

- **Read-only in Fabric.** Any mutation that a Fabric notebook or pipeline needs
  to raise back into KoreNet goes through the Fabric proxy MCP
  (`fabric_query` for reads; `fabric_execute` / `fabric_confirmRoute` for
  audited, gated writes). This service is never in a write path.
- **Exact arithmetic.** Monetary values and ratios are `Decimal` in the engine
  and serialized as strings; model Fabric monetary/ratio columns as
  `DECIMAL`/`NUMERIC`, never `FLOAT`, to preserve LCR/NSFR floors and
  materiality thresholds.
- **LICK verification.** Downstream consumers should verify the `lickSignature`
  envelope (HMAC-SHA256) before trusting a report; the same key that signs is
  used to verify.
- **No PII.** Only currency codes, bucket tiers, flow categories, venue labels,
  scores, ratios, and finding labels cross the boundary — no counterparty names,
  account holders, or transaction references. Do not join Fabric tables that
  would re-identify a counterparty.
- **correlationId** is the join key across bronze/silver/gold and back to the
  Service Bus / Event Grid audit trail.
