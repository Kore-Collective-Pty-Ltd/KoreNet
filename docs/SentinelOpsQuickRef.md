# Sentinel Ops Quick Reference

## Tier Summary

| Tier | Name | SLA | Auto | Document | Human Gate |
|------|------|-----|------|----------|------------|
| 0 | Observation | 24h | Yes | - | No |
| 1 | Tech Nudge | 48h | Yes | Optional | No |
| 2 | Ops Escalation | 72h | Yes | Mandatory | No |
| 3 | Compliance Notice | 120h | Yes | Mandatory | No |
| 4 | Executive Notice | 168h | Yes | Mandatory | No |
| 5 | Regulatory Ready | - | **NO** | Mandatory | **Bryan Only** |

## States

```
CASE_OPEN → TIER_0 → TIER_1 → TIER_2 → TIER_3 → TIER_4 → TIER_5_DRAFT
                                                              ↓
                                                    READY_FOR_SUBMISSION
                                                    
Any Tier → CLOSED_ACK_RECEIVED
Any Tier → CLOSED_WRITTEN_POSITION  
Any Tier → CLOSED_REMEDIATED
Any Tier → ABORTED_ROLLBACK (Bryan only)
Any Tier → ERROR_REQUIRES_HUMAN
```

## Key Endpoints

```bash
# Process action
POST /sentinel/escalation/v1/case/action

# Get case
GET /sentinel/case/v1/{koreId}

# Dashboard
GET /sentinel/dashboard/v1/view/OpsCockpit
GET /sentinel/dashboard/v1/view/BoardView

# Export (RegulatorView is export-only)
POST /sentinel/export/v1/view/{viewName}

# Health
GET /sentinel/health

# OpenAPI
GET /openapi/v1/sentinel.json
```

## Action Types

| Action | Description | Human Gate |
|--------|-------------|------------|
| `ENTER_TIER` | Escalate to tier | No (except T5) |
| `CLOSE_CASE` | Close case | No |
| `PREP_TIER5_REGULATORY_PACK` | Prepare T5 pack | No |
| `MARK_READY_FOR_SUBMISSION` | Authorize T5 | **Bryan Only** |
| `ABORT_AND_ROLLBACK` | Abort case | **Bryan Only** |

## Evidence Requirements

**Mandatory** (blocks escalation if missing):
- `case.kore_id`
- `case.correlation_id`
- `case.posted_at_utc`
- `case.ledger_hash_sha256`
- `action.evidence.absence_of_ack_proof`

**Optional**:
- `case.uetr`
- `action.evidence.lick_signature_hash`
- `action.evidence.uv_event_chain`

## Human Gate Template (Bryan Only)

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
      "ack_timestamp_utc": "2026-01-07T10:00:00Z"
    }
  }
}
```

## Dashboard Views

| View | Access | Export |
|------|--------|--------|
| OpsCockpit | ops, admin | PDF, CSV |
| BoardView | exec, admin | PDF, CSV |
| RegulatorView | export only | PDF, CSV |

## Incident Severity

| Event | Severity | Action |
|-------|----------|--------|
| Config hash change | SEV-1 | Notify Bryan immediately |
| Abort/Rollback | SEV-1 | Logged for audit |
| Document failure | SEV-2 | Fix before escalation |
| Timer failure | SEV-2 | Restart service |

## Daily Checklist

- [ ] Check Tier 2+ count
- [ ] Review overdue SLAs
- [ ] Verify ACK ingestion health
- [ ] Check tier distribution
- [ ] Export BoardView if T3+ HIGH cases
- [ ] Review T4+ cases for human gate

## Contact

Bryan Maiden: bryan@korenet.cloud
