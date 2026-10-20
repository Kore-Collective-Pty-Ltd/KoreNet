# Testing KoreNet Infrastructure Ecosystem

## Overview
The `korenet_infrastructure/` package includes a Python library, REST API (FastAPI), and real-time dashboard. Testing covers pytest unit tests, API endpoint verification, and dashboard UI validation.

## Prerequisites
- Python 3.10+ with virtual environment at `.venv/`
- No external services required for volatile in-memory mode (default)
- For Azure SQL mode: `KORENET_SQL_CONNECTION_STRING` env var from Azure Key Vault

## Running Tests

```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest tests/test_korenet_infrastructure.py -v
```

Expected: 387+ infrastructure tests pass. The full repo suite runs with `python -m pytest -q`.

## Starting the API Server

```bash
cd ~/repos/KoreNet && source .venv/bin/activate && uvicorn korenet_infrastructure.api.app:app --port 8000 --host 0.0.0.0
```

- Swagger UI: http://localhost:8000/api/docs
- Dashboard: http://localhost:8000/dashboard
- Health check: GET http://localhost:8000/api/v1/health

## API Endpoint Testing Order

Endpoints should be tested in this order (later endpoints depend on data from earlier ones):

1. **Health**: `GET /api/v1/health` → expect `{"status": "OPERATIONAL"}`
2. **Onboarding**: `POST /api/v1/onboarding/sa-banks` → creates 6 SA bank records
3. **Onboarding list**: `GET /api/v1/onboarding` → returns `{records: [...], dashboard: {...}}`
4. **Onboarding by BIC**: `GET /api/v1/onboarding/SBZAZAJJ` → Standard Bank record
5. **SADC corridors**: `POST /api/v1/topology/sadc` → creates 15 SADC corridors
6. **International corridors**: `POST /api/v1/topology/international` → creates 8 international corridors
7. **Corridor list**: `GET /api/v1/topology/corridors` → returns `{corridors: [...], dashboard: {...}}`
8. **SWIFT health**: `GET /api/v1/swift/health` → connectivity_status: INTEGRATION_READY
9. **SWIFT trackers**: `GET /api/v1/swift/trackers` → empty until SWIFT payment processed
10. **Database stats**: `GET /api/v1/database/statistics` → includes onboarding_dashboard, topology_dashboard
11. **Payment**: `POST /api/v1/payments` → processes payment through interceptor pipeline
12. **Dashboard data**: `GET /dashboard/data` → JSON feed for dashboard polling

## Payment Request Requirements

The payment endpoint requires specific fields. Common validation failures:

- **Missing `sender_account`**: Required field, not optional
- **Missing `receiver_bic`**: Field is `receiver_bic` NOT `beneficiary_bic`
- **Missing branch codes**: `sender_branch` and `beneficiary_branch` are validated by rail connectors
- **Wrong Capitec branch**: Capitec universal branch code is `[REDACTED SECRET]` (not `450105`)
- **Standard Bank branch**: Use `051001`

Payment example (replace `[REDACTED SECRET]` placeholders with actual values from Devin Secrets):
```bash
curl -X POST http://localhost:8000/api/v1/payments \
  -H "Content-Type: application/json" \
  -d '{
    "amount": 10.00,
    "currency": "ZAR",
    "sender_name": "Kore Collective Treasury",
    "sender_bic": "SBZAZAJJ",
    "sender_account": "000123456789",
    "sender_branch": "051001",
    "beneficiary_name": "Capiteus Pty Ltd",
    "beneficiary_account": "1051305969",
    "beneficiary_branch": "[REDACTED SECRET]",
    "beneficiary_bank": "Capitec Bank",
    "receiver_bic": "[REDACTED SECRET]",
    "beneficiary_country": "ZA",
    "payment_type": "RTGS",
    "banking_rail": "SAMOS_RTGS"
  }'
```

## Dashboard UI Verification

The dashboard at `/dashboard` should show these panels:
1. **Top stats bar**: Total Transactions, Settled, Failed, Success Rate, Rail Connectors
2. **Recent Transactions**: Table with Kore ID, State, Amount, Sender, Beneficiary, Type, Time
3. **Banking Rail Connectors**: Grid of 6 SA banks with BIC and CONNECTED status
4. **State Distribution**: Bar chart of transaction states
5. **Bank Onboarding**: Phase/status breakdown (requires POST /api/v1/onboarding/sa-banks first)
6. **Payment Corridors**: Status/region breakdown (requires POST topology endpoints first)
7. **SWIFT gpi Trackers**: Tracker counts and list
8. **Database Statistics**: Transaction/ledger/audit counts from SQLite persistence layer

Note: Database Statistics panel shows counts from the SQLite persistence layer, not the in-memory interceptor. Transaction data appears in the "Recent Transactions" section and top-level stats.

## End-to-End: Genesis Transaction

The Genesis Transaction executor validates all 7 minimum success criteria:

```python
from korenet_infrastructure.genesis.genesis_executor import GenesisTransactionExecutor
import tempfile

executor = GenesisTransactionExecutor(output_dir=tempfile.mkdtemp())
result = executor.execute()
assert result['success_criteria']['all_criteria_met'] == True
assert result['genesis_transaction']['status'] == 'GENESIS_COMPLETE'
```

The 7 criteria verified:
1. `real_bank_payment` - transaction reaches FINAL_SETTLED
2. `payment_confirmation_slip` - bank slip captured (KID-SLP-...)
3. `kore_id` - assigned in KID-TXN-UUID format
4. `uetr` - UUID v4 assigned
5. `paypack_7_7_7` - PayPack JSON file written to disk
6. `ledger_record` - at least 1 ledger entry (typically 2: debit + credit)
7. `visibility_broadcast` - broadcast event emitted

## Key Verification Points

### Corridor Extraction
For domestic ZA transactions, verify `route['corridor'] == 'ZA-ZA'`. BIC country code from positions 4-5 per ISO 9362.

### FAIL CLOSED Policy
- Invalid BICs (including ABOR pattern) -> transaction FAILED immediately
- Any single Omega check failure -> BLOCKED (not OMEGA_READY)
- Empty ledger merge -> status NO_DATA (not MERGED)
- Rail dispatch rejection -> escrow CANCELLED with reason

### State Machine
The full lifecycle has 31 transitions from CREATED to FINAL_SETTLED. Access via `result['transaction']['state_history']`.

### Transaction Dict Keys
When accessing the transaction dict from `result['transaction']`, use:
- `current_state` (not `state`) for the final state
- `state_history` (not `state_machine.history`) for transition records
- `route` for routing info including `corridor`

### SWIFT Tracker Counts
- Active count excludes rejected trackers (status != RJCT AND is_complete == False)
- Total = active + completed + rejected

### Dashboard Data Endpoint
`GET /dashboard/data` returns JSON with keys: `timestamp`, `total_transactions`, `settled_count`, `failed_count`, `state_distribution`, `rail_distribution`, `recent_transactions`, `rail_health`, `onboarding`, `topology`, `swift_trackers`, `database`, `system_status`

## Common Issues
- PayPack output directory must exist or be auto-created
- The API server runs on port 8000 by default
- Dashboard polls `/dashboard/data` every 5 seconds via AJAX
- Branch code validation is strict per bank connector (Capitec: [REDACTED SECRET], Standard Bank: 051001)
- The `receiver_bic` field (not `beneficiary_bic`) is used in the PaymentRequest model

## Testing Governance Engines (e.g. GlobalChangeGovernanceEngine)

Governance engines under `korenet_infrastructure/governance/` are standalone Python classes that can be tested directly without spinning up the FastAPI server. This is the preferred testing approach since `app.py` might have merge conflicts or other issues that prevent `uvicorn` from starting.

### Direct import testing pattern
```python
from korenet_infrastructure.governance.global_change_governance import (
    GlobalChangeGovernanceEngine,
    GOVERNANCE_AUTHORITY,
    ORCHESTRATOR_LISTEN_EVENTS,
    EVENTBUS_TOPICS,
    SAFEGUARDS,
    VERSION,
)

engine = GlobalChangeGovernanceEngine()
status = engine.get_status()  # Verify all layers configured
```

### Key methods to exercise
- `evaluate(change_dict)` — policy gate; returns `APPROVAL_REQUIRED` or `WITHIN_SCOPE`
- `route_event(event_name, payload)` — orchestrator routing; recognized events → `APPROVAL_REQUIRED`, unrecognized → `PASS_THROUGH`
- `record_decision(request_id, decision, decided_by=None)` — approval/rejection; `YES` → `APPROVED`, `NO` → `REJECTED`, other → `INVALID_DECISION`
- `get_pending()` / `get_audit_trail()` / `get_dashboard()` — state inspection

### Expected warnings (not failures)
- `[WARNING] azure-servicebus SDK not found` — EventBus fail-gate active (no Azure SDK in test env). Engine continues with graceful degradation.
- `[TEAMS] No TEAMS_WEBHOOK_URL configured` — Teams Adaptive Card not delivered. Engine skips notification without error.
- These are correct behavior per the fail-gate pattern in AGENTS.md.

### Test lifecycle order
1. Init verification (constants, counters at zero)
2. Submit unapproved change → verify `APPROVAL_REQUIRED`, pending state
3. Approve → verify `APPROVED`, moved to approved list, audit trail populated
4. Submit another → Reject → verify `REJECTED`, moved to rejected list
5. Submit within-scope change → verify `WITHIN_SCOPE`, no pending created
6. Route recognized/unrecognized events → verify correct status
7. Edge cases: invalid decision (`MAYBE`), non-existent request ID
8. Dashboard structure: orchestrator flow, eventbus enforce config, statistics

### Common pitfalls
- The `record_decision` method defaults `decided_by` to the governance authority when not specified — don't assume it will be empty.
- Request IDs use `GCG-{12_hex_uppercase}` format — assert prefix, not exact value.
- Engine state is cumulative within a single instance — clean up pending requests between routing tests to keep counts predictable.
- If `app.py` has merge conflicts (check line ~2430), test the engine directly rather than via HTTP endpoints. The API endpoints are thin pass-through wrappers.

### Testing TeamsApprovalFullIntegration (Central Approval Queue)

The `teams_approval_integration.py` module contains two approval paths:
- **BryanApprovalSystem** (section 3): action_id + Adaptive Card buttons
- **CentralApprovalQueue** (section 3b): traceId + text commands ("YES TRACE-123")

#### Direct import testing pattern
```python
from korenet_infrastructure.governance.teams_approval_integration import (
    CentralApprovalQueue, parse_bryan_command, process_bryan_reply,
    TeamsApprovalFullIntegration, BRYAN_EMAIL, EXECUTION_ROUTES,
)

# Standalone queue testing
q = CentralApprovalQueue()
rec = q.create_approval_record(trace_id="TRACE-001", system="NCD", action="reissue")
assert rec.status == "PENDING"
result = q.resolve(trace_id="TRACE-001", decision="YES", approver_email="bryan@korenet.cloud")
assert result["status"] == "ROUTED" and result["flow"] == "run_ncd_reissue_flow"

# Full integration testing
tafi = TeamsApprovalFullIntegration()
tafi.queue_approval(trace_id="T-1", system="TRADE", action="recovery")
result = tafi.receive_bryan_text_reply("YES T-1", "bryan@korenet.cloud")
assert result["status"] == "ROUTED"
```

#### Key methods to exercise
- `CentralApprovalQueue.create_approval_record(trace_id, system, action, ...)` — queues approval
- `CentralApprovalQueue.resolve(trace_id, decision, approver_email)` — governance-locked resolve
- `CentralApprovalQueue.get_pending_approvals()` — returns PENDING records
- `parse_bryan_command("YES TRACE-123")` — parses text commands, returns dict or None
- `process_bryan_reply(message, approver_email, queue)` — end-to-end text reply handler
- `TeamsApprovalFullIntegration.receive_bryan_text_reply(message, email)` — integrated entry point
- `TeamsApprovalFullIntegration.queue_approval(...)` — enqueue via integration
- `TeamsApprovalFullIntegration.get_pending_queue_approvals()` — pending visibility

#### Governance lock behavior
- Only `bryan@korenet.cloud` can resolve approvals
- Wrong email or empty email → `status=BLOCKED` + critical event to compliance-errors
- Record remains PENDING after unauthorized attempts (can still be resolved by Bryan later)

#### Execution routing
Valid systems: NCD, TRADE, KNM1, DIRECTORY, SYSTEM → each maps to a `run_*_flow` name.
Unknown system → `status=NO_ROUTE`.

#### Edge cases
- Double resolve → `status=SKIPPED, message="Already processed"`
- Nonexistent traceId → `status=ERROR, message="Approval not found"`
- Rejection (NO) → `status=BLOCKED`, record marked REJECTED, no execution routing

#### Expected warnings (not failures)
- `FAIL-GATE [teams_approval_integration]: event_bus_singleton import failed` — EventBus unavailable (no fastapi/azure SDK). Module degrades gracefully.
- `FAIL-GATE ... _eb_publish dropped topic=...` — Events not published. This is correct fail-gate behavior.

#### Test lifecycle order
1. Init CentralApprovalQueue (or TeamsApprovalFullIntegration)
2. Create approval record → verify PENDING
3. Attempt unauthorized resolve → verify BLOCKED, record still PENDING
4. Resolve with Bryan email YES → verify ROUTED + correct flow name
5. Resolve with NO → verify BLOCKED + REJECTED in audit trail
6. Test all 5 execution routes + UNKNOWN
7. Edge cases: duplicate resolve, nonexistent traceId
8. Integration wiring: get_status (3b_central_queue section), get_audit_trail, get_dashboard

#### Common pitfalls
- Queue state is cumulative within a single instance — use separate instances per test group
- `parse_bryan_command` uppercases the input, so trace IDs in results are always uppercase
- Rejection returns `status=BLOCKED` (not REJECTED) — check audit trail for actual REJECTED status

## Devin Secrets Needed
- `KORENET_SQL_CONNECTION_STRING` - Only needed for Azure SQL mode (from Azure Key Vault). Volatile in-memory mode works without any secrets.
- `TEAMS_WEBHOOK_URL` - Only needed to verify Teams Adaptive Card delivery (governance approval flow). Engine works without it (graceful skip).
- `SERVICE_BUS_CONNECTION_STRING` - Only needed to verify EventBus publish. Engine uses fail-gate pattern without it.
