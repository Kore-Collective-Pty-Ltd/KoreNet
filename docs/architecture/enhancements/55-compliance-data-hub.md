# Rank 54 · #42 — Compliance Data Hub

**TITLE:** Compliance Data Hub
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
A governed, single source of compliance-relevant data (screenings, decisions, cases, reports)
for reporting (#46), dashboards (#59), and audit (#43) — no more stitching data across systems
at audit time. Consistent, reconciled, query-ready.

## B. Technical Purpose
Consolidate compliance events/records into a query-optimized store (with lineage #80), feeding
regulatory reporting, dashboards, and the audit API.

## C. Architecture Design
- **Control plane:** ingestion + reconciliation.
- **Data plane:** consolidated compliance data store (Postgres + optional Fabric).
- **Compliance:** dominant.
- **Observability:** data-freshness + reconciliation status.

```mermaid
C4Component
  title Compliance Data Hub
  ContainerQueue(sb,"Compliance events","","AML/KYC/Sanctions/Decisions")
  Container(ing,"Ingestor","","normalize + reconcile")
  ContainerDb(hub,"Compliance Store","PG/Fabric","query-ready")
  Container(cons,"Consumers","","#46/#59/#43")
  Rel(sb,ing,"consume")
  Rel(ing,hub,"upsert")
  Rel(cons,hub,"query")
```

## D. Components
Ingestor (peek-lock consumer), normalizer, reconciliation job (cross-source consistency),
consolidated store, lineage capture (#80).

## E. APIs
```
GET  /api/v1/complihub/query           # governed compliance query (ABAC)
GET  /api/v1/complihub/reconciliation  # cross-source consistency status
```

## F. Event Contracts
Consumes compliance-domain events; emits `korenet.complihub.reconciliation.mismatch.v1`.

## G. Data Models
```sql
CREATE TABLE compliance.hub_fact (
  fact_id UUID PRIMARY KEY, fact_type TEXT, subject TEXT, correlation_id UUID,
  data JSONB, source TEXT, lineage_ref UUID, as_of TIMESTAMPTZ);
```

## H. Security Controls
Writes via Fabric route where applicable; reads ABAC + classification-gated; PII minimized.

## I. Governance Controls
Reconciliation mismatch alerts (fail-closed for reporting — don't report unreconciled data);
lineage mandatory (#80).

## J. Audit Controls
Every fact carries source + lineage; reconciliation status auditable.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** ingest screening + decision events into consolidated store.
**Phase 2 — Production:** reconciliation job; feed reporting (#46) + dashboards (#59).
**Phase 3 — Scale:** KYC/case data; lineage (#80); Fabric integration for analytics.
**Phase 4 — Enterprise:** cross-border data zones (#50); regulator data marts.

## L. Test Strategy
Events land as facts; reconciliation detects mismatch; reporting reads only reconciled data;
ABAC on query.

## M. Rollout Strategy
Screenings/decisions → cases/KYC → analytics.

## N. Risk Analysis
Reporting from unreconciled/inconsistent data → wrong regulatory filing — **HIGH**.

## O. Safer Alternative
Reporting (#46) blocks on unreconciled data (fail-closed); dual-source reconciliation before any
fact is marked report-eligible; lineage required for every fact.
