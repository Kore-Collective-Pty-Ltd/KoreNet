# Rank 55 · #50 — Cross-Border Compliance Layer

**TITLE:** Cross-Border Compliance Layer
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.70

## A. Business Value
Enforces data-residency, cross-border transfer rules (GDPR SCCs, data-localization laws), and
per-corridor regulatory differences — enabling KoreNet to operate globally without violating
sovereignty/residency laws. Unlocks multi-region operation compliantly.

## B. Technical Purpose
Tag data + actions with jurisdiction, evaluate transfer legality via Regulatory Mapping (#24),
and enforce residency (where data may be stored/processed) at storage + processing boundaries.

## C. Architecture Design
- **Control plane:** jurisdiction/residency policy + transfer evaluator.
- **Data plane:** residency-aware routing of storage + compute.
- **Compliance:** dominant.
- **Security:** transfer denials fail-closed.

```mermaid
sequenceDiagram
  participant Act as Action/Data flow
  participant XB as X-Border Layer
  participant Map as Reg Mapping (#24)
  Act->>XB: transfer(data, fromJx, toJx)
  XB->>Map: legality(fromJx,toJx,dataClass)
  alt legal (SCC/adequacy)
    XB-->>Act: ALLOW (residency-routed)
  else illegal
    XB-->>Act: BLOCK (fail-closed)
  end
```

## D. Components
Jurisdiction tagger, residency policy, transfer-legality evaluator (#24), residency-aware
storage/compute router, transfer register.

## E. APIs
```
POST /api/v1/xborder/evaluate      # {data, fromJx, toJx} -> {legal, basis}
GET  /api/v1/xborder/residency/{dataClass}
```

## F. Event Contracts
`korenet.xborder.transfer.allowed.v1`, `korenet.xborder.transfer.blocked.v1` → compliance topic.

## G. Data Models
```sql
CREATE TABLE compliance.residency_policy (
  data_class TEXT PRIMARY KEY, allowed_regions TEXT[], transfer_basis JSONB);
CREATE TABLE compliance.transfer_register (
  transfer_id UUID PRIMARY KEY, data_ref TEXT, from_jx TEXT, to_jx TEXT, basis TEXT,
  decision TEXT, at TIMESTAMPTZ);
```

## H. Security Controls
Residency enforced at storage layer (region-pinned stores); transfer without legal basis blocked.

## I. Governance Controls
Residency + transfer rules governed via #24/#22; block on unknown legality (fail-closed).

## J. Audit Controls
Transfer register anchored; residency compliance reportable (#46).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** jurisdiction tagging + residency policy for one data class.
**Phase 2 — Production:** transfer-legality evaluator (#24); block gate; register.
**Phase 3 — Scale:** residency-aware storage routing (multi-region); all data classes.
**Phase 4 — Enterprise:** dynamic adequacy/SCC updates; per-corridor rule packs; #96 integration.

## L. Test Strategy
Illegal transfer blocked; adequacy/SCC allows; data stored only in allowed regions; unknown
legality → block.

## M. Rollout Strategy
Tagging → evaluation → residency routing.

## N. Risk Analysis
Unlawful cross-border transfer → major regulatory penalty — **HIGH**.

## O. Safer Alternative
Default-deny transfers lacking explicit legal basis; residency enforced physically (region-pinned
storage), not just policy; evaluator fails closed on unknown jurisdiction.
