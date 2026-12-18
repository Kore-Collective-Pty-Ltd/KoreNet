# Rank 17 · #34 — Sanctions Screening

**TITLE:** Sanctions Screening Service (OFAC/EU/UN/UK)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.15

## A. Business Value
Real-time screening of all parties against sanctions lists (OFAC SDN, EU, UN, UK HMT) with
the 50%-ownership rule — a hard legal gate. A single missed hit is a criminal-liability event;
automation makes it deterministic and evidenced.

## B. Technical Purpose
Fuzzy-match parties + beneficial owners against curated, versioned sanctions datasets;
resolve ownership graphs for the 50% rule; block on any confirmed match.

## C. Architecture Design
- **Control plane:** screening service + list-ingestion pipeline.
- **Data plane:** party events → match → block/clear.
- **Compliance:** dominant hard gate.
- **Security:** list integrity verified; screening deterministic + replayable.

```mermaid
sequenceDiagram
  participant P as Payment/Deal path
  participant S as Sanctions Service
  participant L as List Store (versioned)
  participant G as Ownership Graph
  P->>S: screen(party+owners, correlationId)
  S->>L: fuzzy match (name/alias/DOB/BIC)
  S->>G: resolve control (50% rule)
  alt match
    S-->>P: BLOCK (fail-closed) + case
  else no match
    S-->>P: CLEAR (evidenced, list version pinned)
  end
```

## D. Components
List-ingestion pipeline (versioned, signed), fuzzy matcher (name/alias/DOB/BIC/IBAN),
ownership-graph resolver, block gate, false-positive review (HITL).

## E. APIs
```
POST /api/v1/sanctions/screen      # party -> {match, listVersion, decision}
GET  /api/v1/sanctions/lists       # loaded list versions + digests
POST /api/v1/sanctions/review/{id} # analyst clears a false positive (gated)
```

## F. Event Contracts
`korenet.sanctions.screened.v1`, `korenet.sanctions.block.v1` (CRITICAL → compliance topic),
`korenet.sanctions.list.updated.v1`.

## G. Data Models
```sql
CREATE TABLE compliance.sanctions_list (
  list_version TEXT PRIMARY KEY, source TEXT, digest BYTEA, loaded_at TIMESTAMPTZ, active BOOLEAN);
CREATE TABLE compliance.sanctions_screening (
  screening_id UUID PRIMARY KEY, correlation_id UUID, party_ref TEXT, list_version TEXT,
  match BOOLEAN, match_score NUMERIC, decision TEXT, screened_at TIMESTAMPTZ);
```

## H. Security Controls
List datasets signed + integrity-verified on load; screening pins the exact list version for
replay; no clear without a recorded list version.

## I. Governance Controls
Match → hard BLOCK (fail-closed, cannot be auto-overridden); false-positive clearance requires
analyst + SoD + anchor.

## J. Audit Controls
Every screening records list version + score → deterministic replay; blocks + clearances anchored.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** OFAC SDN exact + basic fuzzy match on primary party.
**Phase 2 — Production:** EU/UN/UK lists; alias/DOB/BIC matching; block gate on payment path.
**Phase 3 — Scale:** ownership graph + 50% rule; false-positive review workflow.
**Phase 4 — Enterprise:** continuous list-update automation; cross-corridor screening; #46 reporting.

## L. Test Strategy
Known SDN entity → BLOCK; alias variant matched; 50%-owned entity → BLOCK; clean → CLEAR with
pinned version; list-tamper → load rejected.

## M. Rollout Strategy
Screen-and-alert (never auto-clear) → enforcing block, list by list.

## N. Risk Analysis
Missed match = criminal liability — **CRITICAL**; over-blocking stalls legit flows — MEDIUM.

## O. Safer Alternative
Fail-closed: no current signed list loaded → block all high-risk screening; tune fuzzy
thresholds toward false-positives (review) over false-negatives; never auto-clear a match.
