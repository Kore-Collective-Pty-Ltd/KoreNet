# Rank 45 · #24 — Regulatory Mapping Engine

**TITLE:** Regulatory Mapping Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.75

## A. Business Value
Maps every action/data-type/jurisdiction to the specific regulatory obligations that apply
(SARB, FCA, ECB, OFAC, PCI-DSS, GDPR, Basel, MiFID) — so the Compliance Decision Engine (#23)
always knows *which rules* to enforce. Keeps the platform current as regulations change.

## B. Technical Purpose
A versioned knowledge base of regulation→obligation→control mappings, queryable by context,
maintained as governance-as-code (#22).

## C. Architecture Design
- **Control plane:** mapping knowledge base + resolver.
- **Data plane:** obligation resolution on decision path.
- **Compliance:** dominant.
- **Observability:** obligation-coverage + change-tracking.

```mermaid
C4Component
  title Regulatory Mapping
  ContainerDb(kb,"Mapping KB","PG","reg->obligation->control")
  Container(res,"Obligation Resolver","","context -> obligations")
  Container(cde,"Compliance Engine (#23)","","consumes obligations")
  Rel(res,kb,"lookup")
  Rel(cde,res,"resolve(context)")
```

## D. Components
Mapping knowledge base, obligation resolver (jurisdiction × action × data-class), regulation
change tracker, control-linkage (obligation→enforcing control).

## E. APIs
```
GET  /api/v1/regmap/obligations?jurisdiction=..&action=..&dataClass=..
GET  /api/v1/regmap/regulations/{id}
POST /api/v1/regmap/mappings          # gated update (governance-as-code)
```

## F. Event Contracts
`korenet.regmap.updated.v1`, `korenet.regmap.gap.detected.v1` (obligation with no enforcing control).

## G. Data Models
```sql
CREATE TABLE compliance.regulation (
  regulation_id TEXT PRIMARY KEY, name TEXT, jurisdiction TEXT, version TEXT, effective_from DATE);
CREATE TABLE compliance.obligation (
  obligation_id TEXT PRIMARY KEY, regulation_id TEXT, description TEXT,
  applies_to JSONB, enforcing_control TEXT);
```

## H. Security Controls
Mapping changes gated + versioned; effective-date aware (no premature enforcement).

## I. Governance Controls
Every obligation must link to an enforcing control; unlinked obligation = gap alert (fail-closed
toward most-restrictive).

## J. Audit Controls
Mapping versions anchored; gap detections tracked to closure.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** KB for sanctions + AML obligations; resolver for payment context.
**Phase 2 — Production:** multi-jurisdiction; control-linkage; gap detection.
**Phase 3 — Scale:** full obligation catalog; change tracker; effective-date handling.
**Phase 4 — Enterprise:** regulatory-feed ingestion; automated impact analysis on new rules.

## L. Test Strategy
Correct obligations per context; unmapped context → most-restrictive; gap (obligation w/o
control) detected; effective-date respected.

## M. Rollout Strategy
Core obligations → full catalog → automated feeds.

## N. Risk Analysis
Missing/incorrect mapping → wrong obligations enforced — **HIGH**.

## O. Safer Alternative
Unknown/unmapped context resolves to the most-restrictive obligation set (fail-closed);
mapping changes require compliance-officer approval + simulation (#30).
