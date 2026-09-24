# Rank 91 · #73 — Context Retention Policies

**TITLE:** Context Retention Policies
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.15

## A. Business Value
Controls how long agent context/memory is retained per classification and purpose — minimizing
data footprint (privacy + cost) while retaining what's needed for continuity and audit.
Enforces data-minimization mandates in the AI layer.

## B. Technical Purpose
Apply retention rules to memory (#71) entries by classification/purpose, expiring or archiving
context, integrated with retention engine (#47) and legal hold (#48).

## C. Architecture Design
- **Control plane:** context retention policy.
- **Data plane:** memory expiry/archival.
- **Compliance:** data minimization.

```mermaid
C4Component
  title Context Retention
  Container(pol,"Context Retention Policy","","per class/purpose TTL")
  Container(mem,"Memory (#71)","","apply expiry")
  Container(hold,"Legal Hold (#48)","","override")
  Rel(pol,mem,"expire/archive")
  Rel(pol,hold,"check")
```

## D. Components
Context retention policy, memory expiry scheduler, archival, legal-hold check (#48),
minimization enforcer.

## E. APIs
```
GET  /api/v1/context/retention/policies
POST /api/v1/context/retention/apply    # gated batch expiry
```

## F. Event Contracts
`korenet.context.expired.v1`, `korenet.context.archived.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.context_retention (
  classification TEXT, purpose TEXT, ttl_days INT, action TEXT, PRIMARY KEY(classification, purpose));
```

## H. Security Controls
Expiry honours legal hold (#48); deletion gated for regulated context; minimization enforced on write.

## I. Governance Controls
Policies governed (#22); default short TTL for high-classification transient context.

## J. Audit Controls
Expiry/archival anchored; retention posture for memory auditable.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** TTL-based expiry for transient context.
**Phase 2 — Production:** classification/purpose policies; hold check (#48); archival.
**Phase 3 — Scale:** integrate retention engine (#47); minimization enforcement.
**Phase 4 — Enterprise:** purpose-limitation automation; per-tenant retention.

## L. Test Strategy
Expired context not recalled; held context retained; regulated deletion gated; minimization on write.

## M. Rollout Strategy
TTL → classification policies → minimization.

## N. Risk Analysis
Over-retention (privacy/cost) or premature expiry (continuity/audit loss) — **MEDIUM**.

## O. Safer Alternative
Hold-check before every expiry; regulated/audit context never expired until anchored (#70);
default minimize, widen retention only by explicit policy.
