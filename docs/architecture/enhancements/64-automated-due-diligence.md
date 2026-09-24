# Rank 63 · #36 — Automated Due Diligence

**TITLE:** Automated Due Diligence
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.60

## A. Business Value
Orchestrates and evidences the full DD checklist (financials, legal, adverse media, references,
document verification) for a qualified deal — consistent depth, faster turnaround, complete
audit pack. Reduces manual DD effort and missed checks.

## B. Technical Purpose
A checkpointed workflow (#20) that runs DD tasks (some automated connectors, some human), tracks
completion, and produces a DD report + evidence into the Deal Evidence Locker (#38).

## C. Architecture Design
- **Control plane:** DD orchestrator + checklist templates.
- **Data plane:** DD task execution + document collection.
- **Compliance:** feeds deal approval.
- **Observability:** DD completion + SLA.

```mermaid
sequenceDiagram
  participant Q as Qualified deal (#31)
  participant DD as DD Orchestrator
  participant Auto as Automated checks
  participant Hum as Human tasks (HITL)
  participant EL as Evidence Locker (#38)
  Q->>DD: start DD (deal type template)
  DD->>Auto: financials/media/docs
  DD->>Hum: judgment tasks
  DD->>EL: file evidence + DD report
```

## D. Components
DD orchestrator, checklist templates (per deal type), automated connectors (financial data,
adverse media, document verification), human-task manager, DD report + evidence bridge (#38).

## E. APIs
```
POST /api/v1/dd/cases                    # start (deal type -> checklist)
GET  /api/v1/dd/cases/{id}               # progress + findings
POST /api/v1/dd/cases/{id}/tasks/{t}     # complete a task (evidence attached)
```

## F. Event Contracts
`korenet.dd.started.v1`, `korenet.dd.task.completed.v1`, `korenet.dd.completed.v1`,
`korenet.dd.finding.adverse.v1`.

## G. Data Models
```sql
CREATE TABLE deals.dd_case (
  case_id UUID PRIMARY KEY, deal_id UUID, template TEXT, state TEXT, findings JSONB,
  started_at TIMESTAMPTZ, completed_at TIMESTAMPTZ);
CREATE TABLE deals.dd_task (
  case_id UUID, task_id TEXT, type TEXT, status TEXT, evidence_id UUID, completed_by TEXT,
  PRIMARY KEY(case_id, task_id));
```

## H. Security Controls
DD documents classified + WORM (#41); connector creds in KV; findings access ABAC-gated.

## I. Governance Controls
Mandatory tasks must complete before deal approval (#40); adverse finding escalates (#39);
templates governed.

## J. Audit Controls
Every task + finding + document anchored → DD section of evidence locker (#38).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** checklist templates + manual task tracking + evidence attach.
**Phase 2 — Production:** automated connectors (media/financials); completion gate for approval.
**Phase 3 — Scale:** checkpointed workflow (#20); SLA + escalation (#39); DD report.
**Phase 4 — Enterprise:** deal-type template library; AI-assisted finding summarization (governed #45).

## L. Test Strategy
Mandatory task incomplete blocks approval; adverse finding escalates; evidence filed; connector
failure surfaces (not silently skipped).

## M. Rollout Strategy
Manual checklist → automated connectors → workflow orchestration.

## N. Risk Analysis
Incomplete DD approved as complete → bad deal / audit gap — **HIGH**.

## O. Safer Alternative
Completion computed from mandatory-task status (not manual "done" flag); connector failures block
task completion (never auto-pass); adverse findings force human review.
