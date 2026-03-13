# Testing KoreNet Infrastructure Ecosystem

## Overview
The `korenet_infrastructure/` package is a Python library (no UI). Testing is done via pytest and programmatic execution of the Genesis Transaction.

## Prerequisites
- Python 3.10+ with virtual environment at `.venv/`
- No external services, databases, or credentials required (all in-memory)

## Running Tests

```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest tests/test_korenet_infrastructure.py -v
```

Expected: 86 infrastructure tests pass. The full repo suite (including other tests) runs with `python -m pytest -q`.

## End-to-End: Genesis Transaction

The Genesis Transaction executor validates all 7 minimum success criteria in one call:

```python
from korenet_infrastructure.genesis.genesis_executor import GenesisTransactionExecutor
import tempfile

executor = GenesisTransactionExecutor(output_dir=tempfile.mkdtemp())
result = executor.execute()

# Check success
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
For domestic ZA transactions, verify `route['corridor'] == 'ZA-ZA'`. The BIC country code is extracted from positions 4-5 per ISO 9362 (not positions 0-1).

### FAIL CLOSED Policy
- Invalid BICs (including ABOR pattern) -> transaction FAILED immediately
- Any single Omega check failure -> BLOCKED (not OMEGA_READY)
- Empty ledger merge -> status NO_DATA (not MERGED)

### State Machine
The full lifecycle has 31 transitions from CREATED to FINAL_SETTLED. Access via `result['transaction']['state_history']`.

### Transaction Dict Keys
When accessing the transaction dict from `result['transaction']`, use:
- `current_state` (not `state`) for the final state
- `state_history` (not `state_machine.history`) for transition records
- `route` for routing info including `corridor`

## Common Issues
- PayPack output directory must exist or be auto-created. The Genesis executor handles this via `os.makedirs(output_dir, exist_ok=True)`.
- All services are in-memory. No database or external connectivity needed.
- The `uuid` module's `UUID.version` property can verify UETR is UUID v4.

## Devin Secrets Needed
None - this is a fully self-contained Python library with no external dependencies.
