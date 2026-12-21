# Microsoft Fabric Integration — Config Drift Intelligence

The config-drift-intelligence service is a KoreNet write-through observability
component. Following KoreNet doctrine, **all durable writes route through
Microsoft Fabric**; the local `config_drift.cfg_report` table is an append-only
audit mirror, not the system of record.

## Data flow

```
config API ──▶ omega20-config-drift-intelligence ──▶ LICK-signed DriftReport
                              │
                              ├─▶ sentinel-events (cfg.report.generated)
                              ├─▶ korenet-infrastructure-errors (fail-closed)
                              └─▶ config_drift.cfg_report (append-only audit mirror)
                                        │
                                        ▼
                              Microsoft Fabric (Lakehouse / Eventhouse)
```

## Fabric landing

1. **Eventstream** subscribes to the `sentinel-events` topic
   (subscription `korenet-cfg-consumer`) and filters
   `eventType == 'cfg.report.generated'`.
2. Events land in a **Bronze** Delta table `omega20_cfg_report_bronze` in the
   Lakehouse (raw envelope + `data` payload).
3. A **Silver** transform flattens per-resource assessments into
   `omega20_cfg_assessment_silver` (one row per resource) keyed by
   `report_id` + `namespace` + `name`, retaining `state`, `drift_fraction`,
   and `sensitive_drift`.
4. A **Gold** aggregate `omega20_cfg_drift_gold` tracks daily
   drifted / unmanaged / reconcile-stale counts and worst-severity by namespace
   for the estate-wide configuration-hygiene posture.

## Suggested Gold KQL / SQL (Eventhouse)

```kql
omega20_cfg_report_bronze
| extend d = todynamic(data)
| summarize
    reports = count(),
    drifted = sum(toint(d.driftedCount)),
    unmanaged = sum(toint(d.unmanagedCount)),
    reconcileStale = sum(toint(d.reconcileStaleCount))
  by bin(timestamp, 1d)
```

## Provenance & signing

- Each report carries a LICK signature (`keyId`, `timestamp`, `nonce`,
  HMAC-SHA256). Fabric pipelines should persist the signature alongside the
  payload so downstream consumers can verify integrity and anchor provenance.
- The append-only `config_drift.cfg_report` mirror provides a local,
  tamper-evident audit trail (UPDATE/DELETE blocked) that reconciles against the
  Fabric Bronze table by `report_id`.

## Identity

Fabric connections use Workload Identity / service principals with least
privilege; no connection strings are embedded. The service's own PostgreSQL
mirror uses `KORENET_PG_CONNECTION_STRING` sourced from Key Vault.
