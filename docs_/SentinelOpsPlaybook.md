# Sentinel Ops Playbook

## Overview

Sentinel is KoreNet's 6-tier escalation workflow system for monitoring transaction acknowledgments and managing non-response scenarios. It provides automated escalation, document generation, and regulatory readiness capabilities while maintaining strict audit trails and compliance requirements.

### What Sentinel Does

Sentinel monitors posted transactions for acknowledgment (ACK) responses from counterparty banks. When a transaction is posted to the KoreNet ledger but no ACK is received within the defined SLA window, Sentinel automatically escalates the case through progressively more formal tiers until resolution is achieved or regulatory readiness is reached.

The system operates on these core principles:
- **Monotonic Escalation**: Cases can only move forward through tiers (0 → 1 → 2 → 3 → 4 → 5), never backward
- **Evidence Required**: Every escalation requires documented proof of non-response
- **Human Gate for Tier 5**: Regulatory submission requires explicit Bryan approval
- **Immutable Audit**: All actions are logged with SHA256 hashes for audit purposes
- **No Accusations**: Documents record facts only, never accuse counterparties

---

## Daily Operations Checklist

### Morning Review (09:00 UTC)

1. **Check Tier 2+ Case Count**
   ```
   GET /sentinel/dashboard/v1/view/OpsCockpit?page=1&pageSize=100
   ```
   Filter for `current_tier >= 2`. Any cases at Tier 2 or above require attention.

2. **Review Overdue SLA Deadlines**
   Check the OpsCockpit dashboard for cases where `is_overdue = true`. These cases have breached their SLA and will auto-escalate on the next timer cycle.

3. **Verify ACK Ingestion Health**
   ```
   GET /sentinel/health
   ```
   Confirm `DatabaseStatus: connected` and check `PendingTimers` count. A sudden spike in pending timers may indicate ACK ingestion issues.

4. **Check Tier Distribution**
   Review the `TierDistribution` in the health response. Normal distribution should have most cases at Tier 0-1. Elevated Tier 3+ counts warrant investigation.

### Afternoon Review (15:00 UTC)

1. **Export BoardView for Executive Review**
   ```
   POST /sentinel/export/v1/view/BoardView
   { "format": "PDF" }
   ```
   Share with executive team if any HIGH materiality cases exist at Tier 3+.

2. **Review Tier 4+ Cases**
   Any case at Tier 4 or above requires immediate attention. Check for pending human gate actions.

3. **Verify Document Generation**
   Confirm that evidence packs are being generated for escalating cases. Check `evidence_pack_uris` in case details.

---

## Case Lifecycle

### How a Case is Created

A case is created when the KRPT system detects a `LEDGER.POSTED` event with `ACK_MISSING` status:

1. Transaction posts to KoreNet ledger
2. KRPT trigger fires `LEDGER.POSTED` event
3. Sentinel creates case at `TIER_0_OBSERVATION`
4. SLA timer starts based on bank's SLA profile
5. Case enters monitoring state

### How a Case Closes

Cases can close through several paths:

1. **ACK Received** (`CLOSED_ACK_RECEIVED`)
   - KRPT fires `ACK.RECEIVED` event
   - Case automatically closes
   - All pending timers cancelled

2. **Written Position** (`CLOSED_WRITTEN_POSITION`)
   - Counterparty provides formal written response
   - Ops team processes `CLOSE_CASE` action
   - Case closes with documented position

3. **Remediation** (`CLOSED_REMEDIATED`)
   - Issue resolved through intervention
   - Case closes after confirmation

4. **Abort/Rollback** (`ABORTED_ROLLBACK`)
   - Bryan-only action
   - Used for exceptional circumstances
   - Requires human gate acknowledgment

---

## Tier Definitions

### Tier 0: Observation
- **Trigger**: Transaction posted, ACK missing
- **SLA**: 24 hours (default)
- **Actions**: Start timer, correlate IDs, passive monitoring
- **Exit**: ACK received → Close | SLA breach → Tier 1

### Tier 1: Technical Nudge
- **Trigger**: Tier 0 SLA breach
- **SLA**: 48 hours
- **Actions**: Generate technical inquiry pack, light ops notification
- **Document**: TECHNICAL_INQUIRY_PACK (optional)
- **Exit**: ACK received → Close | No response → Tier 2

### Tier 2: Operations Escalation
- **Trigger**: Tier 1 no response
- **SLA**: 72 hours
- **Actions**: Compile ops evidence pack, request classification
- **Document**: OPS_EVIDENCE_PACK (mandatory)
- **Exit**: Classification received → Evaluate | Silence → Tier 3

### Tier 3: Compliance Notice
- **Trigger**: Unexplained non-response
- **SLA**: 120 hours (5 days)
- **Actions**: Generate compliance notice, log for audit
- **Document**: COMPLIANCE_NOTICE (mandatory)
- **Exit**: Written position → Close | Silence → Tier 4

### Tier 4: Executive Notice
- **Trigger**: Prolonged non-response
- **SLA**: 168 hours (7 days)
- **Actions**: Generate executive brief, notify executive channel
- **Document**: EXECUTIVE_BRIEF (mandatory)
- **Exit**: Intervention → Close | Denial/Silence → Tier 5

### Tier 5: Regulatory Readiness (PREP ONLY)
- **Trigger**: Material obstruction (NOT AUTO)
- **Human Gate**: REQUIRED - Bryan only
- **Actions**: Assemble regulatory pack, freeze replay actions
- **Document**: REGULATORY_READINESS_PACK (mandatory)
- **Exit**: Bryan human ACK → READY_FOR_SUBMISSION

---

## Document Generation

### How PDFs are Produced

1. **Trigger**: Case enters a tier requiring documentation
2. **Template Selection**: System selects template based on tier
3. **Data Population**: Case data populates template sections
4. **PDF Rendering**: QuestPDF renders document with:
   - Kore Collective letterhead
   - Bryan signature (if configured)
   - Confidentiality footer
5. **Hash Computation**: SHA256 hash computed for PDF
6. **Manifest Creation**: hash-manifest.json created with:
   - PDF hash
   - Template ID
   - Input payload hash
   - Ledger hash reference
7. **Storage**: Both files stored in Azure Blob Storage
8. **Case Update**: URIs added to case `evidence_pack_uris`

### Document Storage Location

Documents are stored in Azure Blob Storage:
```
sentinel/{kore_id}/{DOCUMENT_TYPE}_{timestamp}.pdf
sentinel/{kore_id}/{DOCUMENT_TYPE}_{timestamp}_hash-manifest.json
```

### Accessing Documents

All document URIs returned by the API are time-limited signed URLs (15-minute expiry). Request fresh URLs if needed:
```
GET /sentinel/case/v1/{koreId}
```

---

## Regulator Pack Export

### When to Export

Export RegulatorView for cases at Tier 3 or above when:
- Preparing for regulatory inquiry
- Documenting compliance posture
- Creating audit trail for external review

### How to Export

```bash
POST /sentinel/export/v1/view/RegulatorView
Content-Type: application/json

{
  "format": "PDF",
  "filters": {
    "tier": 3
  }
}
```

Response includes:
- `export_id`: Unique export identifier
- `uri`: Signed URL to download export
- `sha256`: Hash for verification

### Export Formats

- **PDF**: Formatted report with all case details
- **CSV**: Raw data for analysis

---

## Tier 5 Ready: What It Means (and Doesn't)

### What "Tier 5 Ready" Means

- Regulatory readiness pack has been prepared
- All evidence has been compiled and hashed
- Case is in `TIER_5_REGULATORY_READY_DRAFT` state
- System is WAITING for Bryan human gate approval

### What "Tier 5 Ready" Does NOT Mean

- Pack has NOT been submitted to any regulator
- No external communication has occurred
- Case is NOT in `READY_FOR_SUBMISSION` state
- Bryan has NOT yet approved the submission

### Moving to READY_FOR_SUBMISSION

Only Bryan can move a case from `TIER_5_REGULATORY_READY_DRAFT` to `READY_FOR_SUBMISSION`:

```bash
POST /sentinel/escalation/v1/case/action
Content-Type: application/json

{
  "request_id": "REQ-{uuid}",
  "timestamp_utc": "2026-01-07T10:00:00Z",
  "actor": {
    "type": "HUMAN",
    "email": "bryan@korenet.cloud"
  },
  "human_gate": {
    "required": true,
    "mode": "SINGLE_STEP",
    "allowed_actors": ["bryan@korenet.cloud"],
    "ack": {
      "present": true,
      "actor": "bryan@korenet.cloud",
      "action": "AUTHORIZE_REGULATORY_SUBMISSION",
      "ack_timestamp_utc": "2026-01-07T10:00:00Z"
    }
  },
  "case": { ... case details ... },
  "action": {
    "type": "MARK_READY_FOR_SUBMISSION",
    "reason": "Regulatory submission authorized by Bryan"
  }
}
```

---

## Bryan-Only Human Gate Process

### Generating the Human ACK Payload

1. Retrieve current case state:
   ```
   GET /sentinel/case/v1/{koreId}
   ```

2. Verify case is in correct state for the action:
   - `MARK_READY_FOR_SUBMISSION`: Requires `TIER_5_REGULATORY_READY_DRAFT`
   - `ABORT_AND_ROLLBACK`: Any non-terminal state

3. Construct the request with human gate acknowledgment:
   ```json
   {
     "human_gate": {
       "required": true,
       "mode": "SINGLE_STEP",
       "allowed_actors": ["bryan@korenet.cloud"],
       "ack": {
         "present": true,
         "actor": "bryan@korenet.cloud",
         "action": "AUTHORIZE_REGULATORY_SUBMISSION",
         "ack_timestamp_utc": "{current_utc_timestamp}"
       }
     }
   }
   ```

### Submitting the Human ACK

```bash
POST /sentinel/escalation/v1/case/action
Authorization: Bearer {bryan_jwt_token}
Content-Type: application/json

{request_body}
```

### Verifying the Action Took Effect

1. Check response `ok: true`
2. Verify `case.state` changed to expected state
3. Check `events` array contains the action event
4. Retrieve case to confirm:
   ```
   GET /sentinel/case/v1/{koreId}
   ```

---

## Incident Response

### Config Hash Change (SEV-1)

**Symptom**: `SentinelEscalationEvent` emitted with severity SEV-1, message indicates config hash change.

**Cause**: Configuration files were modified at runtime.

**Response**:
1. IMMEDIATELY notify Bryan
2. Do NOT process any new escalations
3. Compare current config hash with startup hash
4. Identify which config file changed
5. Determine if change was authorized
6. If unauthorized: rollback config, restart service
7. If authorized: document change, update baseline hash

### Document Engine Failure

**Symptom**: Cases escalate but `evidence_pack_uris` remains empty.

**Cause**: PDF generation or storage failure.

**Response**:
1. Check service logs for QuestPDF errors
2. Verify Azure Blob Storage connectivity
3. Check storage container permissions
4. Verify letterhead/signature assets exist
5. Manually trigger document generation if needed
6. Do NOT proceed with escalation until documents generate

### ACK Ingestion Downtime

**Symptom**: Cases not closing despite ACKs being received externally.

**Cause**: KRPT trigger not firing or ACK events not reaching Sentinel.

**Response**:
1. Check KRPT service health
2. Verify Service Bus connectivity
3. Check for message backlog in dead-letter queue
4. Manually process pending ACKs if needed
5. Cases may need manual closure

### Timer Scheduler Failure

**Symptom**: Cases not auto-escalating despite SLA breach.

**Cause**: `SentinelTimerService` not processing timers.

**Response**:
1. Check `PendingTimers` count in health endpoint
2. Verify background service is running
3. Check database connectivity
4. Review timer table for stuck timers
5. Restart service to rehydrate timers

---

## Rollback/Abort Procedure (Bryan-Only)

### When to Use

- Case was created in error
- External resolution occurred outside system
- Regulatory/legal requirement to halt escalation

### Procedure

1. **Verify Authority**: Only Bryan can execute abort
2. **Document Reason**: Prepare detailed justification
3. **Execute Abort**:
   ```bash
   POST /sentinel/escalation/v1/case/action
   {
     "actor": { "type": "HUMAN", "email": "bryan@korenet.cloud" },
     "human_gate": {
       "required": true,
       "mode": "SINGLE_STEP",
       "allowed_actors": ["bryan@korenet.cloud"],
       "ack": {
         "present": true,
         "actor": "bryan@korenet.cloud",
         "action": "ABORT_AND_ROLLBACK"
       }
     },
     "action": {
       "type": "ABORT_AND_ROLLBACK",
       "reason": "Detailed justification for abort"
     }
   }
   ```
4. **Verify**: Confirm case state is `ABORTED_ROLLBACK`
5. **Document**: Event logged as SEV-1 for audit

---

## Troubleshooting Matrix

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Case stuck at Tier 0 | Timer not firing | Check timer service, verify SLA deadline |
| Documents not generating | Storage/template issue | Check blob connectivity, verify templates |
| Escalation rejected | Missing evidence | Ensure `absence_of_ack_proof` provided |
| Tier downgrade rejected | Monotonic violation | Cannot go backward, close and reopen if needed |
| Human gate rejected | Wrong actor | Only Bryan can execute gated actions |
| Export returns empty | RegulatorView is export-only | Use export endpoint, not GET |
| Config validation fails | Invalid YAML | Check config syntax, validate against schema |
| Health returns 503 | Database disconnected | Check SQL Server connectivity |

---

## API Quick Reference

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/sentinel/escalation/v1/case/action` | POST | Process case actions |
| `/sentinel/case/v1/{koreId}` | GET | Get case details |
| `/sentinel/dashboard/v1/view/{viewName}` | GET | Get dashboard data |
| `/sentinel/export/v1/view/{viewName}` | POST | Export dashboard |
| `/sentinel/health` | GET | Health check |
| `/openapi/v1/sentinel.json` | GET | OpenAPI spec |

---

## Contact

For escalation or questions:
- **Primary**: Bryan Maiden (bryan@korenet.cloud)
- **System**: Sentinel API (sentinel.korenet.cloud)
