# Microsoft Fabric Integration — Secret & Certificate Lifecycle Intelligence

The secrets-intelligence service is a KoreNet write-through observability
component. Following KoreNet doctrine, **all durable writes route through
Microsoft Fabric**; the local `secrets.sec_report` table is an append-only audit
mirror, not the system of record.

## Data flow

```
inventory API ──▶ omega20-secrets-intelligence ──▶ LICK-signed SecretsReport
                                │
                                ├─▶ sentinel-events (sec.report.generated)
                                ├─▶ korenet-infrastructure-errors (fail-closed)
                                └─▶ secrets.sec_report (append-only audit mirror)
                                          │
                                          ▼
                                Microsoft Fabric (Lakehouse / Eventhouse)
```

## Fabric landing

1. **Eventstream** subscribes to the `sentinel-events` topic
   (subscription `korenet-sec-consumer`) and filters `eventType == 'sec.report.generated'`.
2. Events land in a **Bronze** Delta table `omega20_sec_report_bronze` in the
   Lakehouse (raw envelope + `data` payload).
3. A **Silver** transform flattens per-item assessments into
   `omega20_sec_assessment_silver` (one row per secret/cert) keyed by
   `report_id` + `name`.
4. A **Gold** aggregate `omega20_sec_lifecycle_gold` tracks daily
   exposed/expired/expiring/rotation-stale counts and worst-severity by source
   vault for the estate-wide certificate & secret posture.

## Suggested Gold KQL / SQL (Eventhouse)

```kql
omega20_sec_report_bronze
| extend d = todynamic(data)
| summarize
    reports = count(),
    exposed = sum(toint(d.exposedCount)),
    expired = sum(toint(d.expiredCount)),
    expiring = sum(toint(d.expiringCount)),
    stale = sum(toint(d.rotationStaleCount))
  by bin(timestamp, 1d)
```

## Provenance & signing

- Each report carries a LICK signature (`keyId`, `timestamp`, `nonce`,
  HMAC-SHA256). Fabric pipelines should persist the signature alongside the
  payload so downstream consumers can verify integrity and anchor provenance.
- The append-only `secrets.sec_report` mirror provides a local, tamper-evident
  audit trail (UPDATE/DELETE blocked) that reconciles against the Fabric
  Bronze table by `report_id`.

## Identity

Fabric connections use Workload Identity / service principals with least
privilege; no connection strings are embedded. The service's own PostgreSQL
mirror uses `KORENET_PG_CONNECTION_STRING` sourced from Key Vault.
