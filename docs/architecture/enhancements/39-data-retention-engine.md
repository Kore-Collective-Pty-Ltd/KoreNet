# Rank 38 · #47 — Data Retention Engine

**TITLE:** Data Retention Engine
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.80

## A. Business Value
Enforces regulatory retention schedules (keep N years) and lawful deletion (GDPR erasure)
across all data stores — avoiding both under-retention penalties and over-retention liability.
Automated, provable, per-data-class.

## B. Technical Purpose
Apply retention policies per data classification, driving archival, expiry, and gated deletion,
respecting legal holds (#48) and immutability windows (#41).

## C. Architecture Design
- **Control plane:** retention policy engine + scheduler.
- **Data plane:** archival + deletion executors per store.
- **Compliance:** dominant.
- **Security:** deletion gated + irreversible → highest controls.

```mermaid
sequenceDiagram
  participant Sch as Retention Scheduler
  participant Pol as Retention Policy
  participant Hold as Legal Hold (#48)
  participant Store as Data Store
  Sch->>Pol: due-for-action items
  Pol->>Hold: on hold?
  alt not held & expired
    Pol->>Store: archive/delete (gated runbook)
  else held
    Note over Pol: skip, alert if past-retention
  end
```

## D. Components
Retention policy registry (per class), scheduler, archival executor, gated deletion executor,
legal-hold checker (#48), retention audit report.

## E. APIs
```
GET  /api/v1/retention/policies
GET  /api/v1/retention/due            # items due for action
POST /api/v1/retention/execute        # gated (runbook) archive/delete batch
```

## F. Event Contracts
`korenet.retention.archived.v1`, `korenet.retention.deleted.v1`,
`korenet.retention.blocked_by_hold.v1`.

## G. Data Models
```sql
CREATE TABLE compliance.retention_policy (
  data_class TEXT PRIMARY KEY, retain_years INT, action_on_expiry TEXT CHECK (action_on_expiry IN ('ARCHIVE','DELETE')),
  jurisdiction TEXT);
CREATE TABLE compliance.retention_action (
  action_id UUID PRIMARY KEY, data_ref TEXT, data_class TEXT, action TEXT,
  executed_by TEXT, executed_at TIMESTAMPTZ);
```

## H. Security Controls
Deletion is a gated runbook (irreversible → high quorum); WORM windows (#41) respected;
legal hold overrides deletion.

## I. Governance Controls
Retention policies are governance-as-code (#22); no deletion without hold check + evidence.

## J. Audit Controls
Every archive/delete anchored; retention posture report for regulators; past-retention items alert.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** policy registry + due-report (no auto-delete).
**Phase 2 — Production:** archival executor; gated deletion runbook; legal-hold check.
**Phase 3 — Scale:** per-store executors; scheduling; retention posture reporting.
**Phase 4 — Enterprise:** GDPR erasure workflow; cross-border residency (#50); crypto-shredding.

## L. Test Strategy
Held item never deleted; expired unheld archived/deleted only via gate; WORM window blocks
early delete; erasure request honoured (minus held).

## M. Rollout Strategy
Report-only → archival → gated deletion.

## N. Risk Analysis
Erroneous deletion of records under (undetected) hold — **CRITICAL**.

## O. Safer Alternative
Two-key deletion (hold-check + quorum); soft-delete + quarantine window before hard delete;
deletion of financial/audit records forbidden until anchored copy proven (#70).
