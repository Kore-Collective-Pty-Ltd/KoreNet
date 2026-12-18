# Microsoft Fabric Integration — KYC / CDD Lifecycle Intelligence

The kyc-intelligence service is a KoreNet write-through observability component.
Following KoreNet doctrine, **all durable writes route through Microsoft
Fabric**; the local `kyc.kyc_report` table is an append-only audit mirror, not
the system of record.

## Data flow

```
KYC API ──▶ omega30-kyc-intelligence ──▶ LICK-signed KycReport
                          │
                          ├─▶ sentinel-events (kyc.report)
                          ├─▶ korenet-compliance-errors (fail-closed)
                          └─▶ kyc.kyc_report (append-only audit mirror)
                                    │
                                    ▼
                          Microsoft Fabric (Lakehouse / Eventhouse)
```

## Fabric landing

1. **Eventstream** subscribes to the `sentinel-events` topic
   (subscription `korenet-kyc-consumer`) and filters `eventType == 'kyc.report'`.
2. Events land in a **Bronze** Delta table `omega30_kyc_report_bronze` in the
   Lakehouse (raw envelope + `data` payload).
3. A **Silver** transform flattens per-case assessments into
   `omega30_kyc_case_silver` (one row per case) keyed by `correlation_id` +
   `customer`, retaining `status`, `severity`, `riskRating`, and `daysToReview`.
4. A **Gold** aggregate `omega30_kyc_lifecycle_gold` tracks daily
   EDD-required / review-overdue / doc-expired counts and worst-severity by risk
   band for the estate-wide CDD-hygiene posture.

## Suggested Gold KQL / SQL (Eventhouse)

```kql
omega30_kyc_report_bronze
| extend d = todynamic(data)
| summarize
    reports = count(),
    edd = sum(toint(d.eddRequiredCount)),
    overdue = sum(toint(d.reviewOverdueCount)),
    docExpired = sum(toint(d.docExpiredCount))
  by bin(timestamp, 1d)
```

## Provenance & signing

- Each report carries a LICK signature (`keyId`, `timestamp`, `nonce`,
  HMAC-SHA256). Fabric pipelines should persist the signature alongside the
  payload so downstream consumers can verify integrity and anchor provenance.
- The append-only `kyc.kyc_report` mirror provides a local, tamper-evident audit
  trail (UPDATE/DELETE blocked) that reconciles against the Fabric Bronze table
  by `correlation_id`.

## Identity & PII

Fabric connections use Workload Identity / service principals with least
privilege; no connection strings are embedded. Because the service is
PII-minimised, only opaque customer references and labels flow into Fabric — no
names, ID numbers, or document contents.
