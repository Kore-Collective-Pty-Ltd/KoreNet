# Rank 20 · #40 — Deal Lifecycle State Machine

**TITLE:** Deal Lifecycle State Machine
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.10

## A. Business Value
A single, explicit, auditable state model for every financial deal (origination → screening →
approval → execution → settlement → closed) — no deal can skip a control or reach settlement
without passing every gate. The backbone that all deal-pipeline enhancements attach to.

## B. Technical Purpose
Enforce legal state transitions with guard conditions (KYC #37, AML #33, sanctions #34,
approvals #25), emitting events at every transition and refusing illegal jumps.

## C. Architecture Design
- **Control plane:** deal state service.
- **Data plane:** deal record + transition log.
- **Governance:** transitions gated by guard conditions.
- **Compliance:** each state change evidenced.

```mermaid
stateDiagram-v2
  [*] --> Originated
  Originated --> Screening: submit
  Screening --> Qualified: KYC+AML+Sanctions clear
  Screening --> Rejected: any gate fail
  Qualified --> PendingApproval: request approval (#25)
  PendingApproval --> Approved: quorum met (#25/#27)
  PendingApproval --> Rejected: denied
  Approved --> Executing: gated runbook (PNR)
  Executing --> Settled: settlement finality
  Settled --> Closed
  Rejected --> [*]
  Closed --> [*]
```

## D. Components
State machine engine, guard-condition evaluators (integrate #33/#34/#37/#25), transition log,
event emitter, timeout/escalation hooks (#39).

## E. APIs
```
POST /api/v1/deals                         # create (Originated)
POST /api/v1/deals/{id}/transition         # {toState} guard-checked
GET  /api/v1/deals/{id}                     # state + history
```

## F. Event Contracts
`korenet.deal.state.changed.v1` (with `from`,`to`,`guards`), `korenet.deal.rejected.v1`.

## G. Data Models
```sql
CREATE TABLE deals.deal (
  deal_id UUID PRIMARY KEY, counterparty_ref TEXT, amount NUMERIC(38,4), currency TEXT,
  corridor TEXT, state TEXT NOT NULL, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ);
CREATE TABLE deals.deal_transition (
  deal_id UUID, seq INT, from_state TEXT, to_state TEXT, guards JSONB, actor_sub TEXT,
  at TIMESTAMPTZ, PRIMARY KEY(deal_id, seq));
```
Amounts use `NUMERIC` (exact decimal) — never float.

## H. Security Controls
Transition authorization via ABAC (#61); execution transition requires gated runbook + PNR.

## I. Governance Controls
Illegal transition rejected; guard failure → cannot advance (fail-closed); no skip to Settled.

## J. Audit Controls
Full transition log + guard evidence anchored (#70) → evidence fabric (#41).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** state model + transition API with legal-transition enforcement.
**Phase 2 — Production:** wire guards (KYC/AML/sanctions/approval); transition events.
**Phase 3 — Scale:** timeout/escalation (#39); settlement finality integration (S.A.T.O.S.H.I).
**Phase 4 — Enterprise:** deal-type-specific state variants; tenant workflows.

## L. Test Strategy
Illegal jump rejected; guard-fail blocks advance; concurrency (double-transition) safe;
settlement only reachable via Executing with a consumed runbook token.

## M. Rollout Strategy
Model + enforcement in shadow (log intended) → enforce transitions → enforce guards on money.

## N. Risk Analysis
Guard bypass reaches settlement — **CRITICAL**.

## O. Safer Alternative
Guards evaluated server-side only (never trust client `toState`); Executing→Settled requires
proof of finality event; optimistic-concurrency version on `deal.state`.
