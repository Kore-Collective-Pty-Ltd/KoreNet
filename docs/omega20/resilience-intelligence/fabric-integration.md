# Microsoft Fabric Integration — Chaos / Resilience Intelligence

The resilience-intelligence service is a KoreNet write-through observability
component. Following KoreNet doctrine, **all durable writes route through
Microsoft Fabric**; the local `resilience.res2_report` table is an append-only
audit mirror, not the system of record.

## Data flow

```
topology API ──▶ omega20-resilience-intelligence ──▶ LICK-signed ResilienceReport
                                │
                                ├─▶ sentinel-events (res2.report.generated)
                                ├─▶ korenet-infrastructure-errors (fail-closed)
                                └─▶ resilience.res2_report (append-only audit mirror)
                                          │
                                          ▼
                                Microsoft Fabric (Lakehouse / Eventhouse)
```

## Fabric landing

1. **Eventstream** subscribes to the `sentinel-events` topic
   (subscription `korenet-res2-consumer`) and filters
   `eventType == 'res2.report.generated'`.
2. Events land in a **Bronze** Delta table `omega20_res2_report_bronze` in the
   Lakehouse (raw envelope + `data` payload).
3. A **Silver** transform flattens per-node assessments into
   `omega20_res2_assessment_silver` (one row per service) keyed by
   `report_id` + `name`, retaining `blast_radius`, `state`, and `is_spof`.
4. A **Gold** aggregate `omega20_res2_resilience_gold` tracks daily
   SPOF / high-blast-radius / drill-stale counts and worst-severity for the
   estate-wide resilience posture.

## Suggested Gold KQL / SQL (Eventhouse)

```kql
omega20_res2_report_bronze
| extend d = todynamic(data)
| summarize
    reports = count(),
    spof = sum(toint(d.spofCount)),
    highBlast = sum(toint(d.highBlastRadiusCount)),
    drillStale = sum(toint(d.drillStaleCount))
  by bin(timestamp, 1d)
```

## Provenance & signing

- Each report carries a LICK signature (`keyId`, `timestamp`, `nonce`,
  HMAC-SHA256). Fabric pipelines should persist the signature alongside the
  payload so downstream consumers can verify integrity and anchor provenance.
- The append-only `resilience.res2_report` mirror provides a local,
  tamper-evident audit trail (UPDATE/DELETE blocked) that reconciles against the
  Fabric Bronze table by `report_id`.

## Identity

Fabric connections use Workload Identity / service principals with least
privilege; no connection strings are embedded. The service's own PostgreSQL
mirror uses `KORENET_PG_CONNECTION_STRING` sourced from Key Vault.
