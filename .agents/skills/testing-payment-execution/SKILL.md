---
name: testing-payment-execution
description: Test KoreNet sovereign-stack payment execution scripts and approval helper CLIs end-to-end. Use when verifying fail-gated payment scripts, operator approval helpers, Key Vault secret paths, GFO protocols, and payment artifact generation.
---
# Testing KoreNet Payment Execution Scripts

How to test sovereign stack payment execution scripts (nostro transfers, treasury transfers, GFO protocols) end-to-end.

## Environment Setup

1. Activate the Python venv: `source .venv/bin/activate`
2. Install required Python packages if missing:
   ```bash
   pip install PyJWT reportlab azure-identity azure-keyvault-secrets pyyaml
   ```
   - `reportlab` is required for PDF generation; without it, scripts fall back to `.txt` output
   - `PyYAML` is needed for YAML config validation tests
   - `PyJWT` is needed for JWT generation in scripts
3. Verify ReportLab is installed: `python -c "import reportlab; print(reportlab.Version)"`
4. Verify Azure CLI auth before Key Vault-backed tests:
   ```bash
   az login --service-principal -u "$AZURE_CLIENT_ID" -p "$AZURE_CLIENT_SECRET" -t "$AZURE_TENANT_ID" --allow-no-subscriptions
   az account set --subscription "$AZURE_SUBSCRIPTION_ID"
   ```
5. If a script import warns that `azure-servicebus` is missing, restore it from the repo requirements file before retesting:
   ```bash
   python -m pip install -r deploy/korenet-prod/requirements.txt
   ```
6. Pull latest main only when starting a new testing branch. Do not switch away from the PR branch under active test.

### Bypassing Key Vault When Azure Credentials Are Unavailable

Many payment scripts call `_fetch_credentials_from_keyvault()` at module load time. This call is typically guarded:
```python
if not KORENET_PROD_TOKEN or not LICK_HMAC_SECRET:
    _fetch_credentials_from_keyvault()
```
Set both env vars to bypass the Key Vault call entirely:
```bash
export KORENET_PROD_TOKEN="test-token-for-testing"
export KORE_LICK_HMAC_KEY="test-hmac-key-32bytes-padding!!"
export LICK__HmacKey="test-hmac-key-32bytes-padding!!"
```
This allows the script to load and run until it hits infrastructure calls (constructors, API dispatches). Without these env vars, the script crashes at `DefaultAzureCredential` before reaching any pipeline logic.

## Running Payment Scripts

- Scripts are in the repo root or under domain folders such as `scripts/citibank/`.
- API endpoints (`api.korenet.cloud`, `4.236.240.87`) may be unreachable from dev/test environments.
- To reduce execution time when APIs are unreachable, set `KORENET_API_MAX_RETRIES=1`:
  ```bash
  KORENET_API_MAX_RETRIES=1 python execute_<script_name>.py
  ```
- Default retry count is 5 with 2.0s exponential backoff + 10s connection timeout per attempt.
- With `MAX_RETRIES=1`, script takes ~10-12 minutes; with default 5, it can take 30+ minutes.
- Scripts output to timestamped directories in the repo root or configured artifacts folders.

## Testing Approval Helper CLIs

Approval helper CLIs should be tested without initiating payment dispatch. Use deterministic non-production test inputs for shell verification, and redact generated signatures from reports.

Before running a helper, verify the script exists on the branch under test. Some helper scripts may live only on an open feature PR until that PR merges:

```bash
APPROVAL_HELPER="scripts/citibank/<actual-approval-helper-script>.py"
test -f "$APPROVAL_HELPER"
```

Example for Citibank-style approval helpers when the branch includes a helper script:

```bash
source .venv/bin/activate
APPROVAL_HELPER="scripts/citibank/<actual-approval-helper-script>.py"
test -f "$APPROVAL_HELPER"
export CITIBANK_OPERATOR_APPROVAL_SECRET_NAME=CITIBANK-OPERATOR-APPROVAL-SECRET
export ELAINE_D_PAPA_ATTORNEY_ACCOUNT=123456789
python "$APPROVAL_HELPER" \
  --kore-id KID-TXN-test \
  --uetr 7aee8400-e29b-41d4-a716-446655440000 \
  --approval-id APR-CITI-test
```

Expected assertions:
- The command exits 0 and prints `# Review this approval payload before exporting.`
- The payload line includes the exact Kore ID, UETR, amount, currency, sender account, beneficiary account, actor, approval ID, and `pacs.008.001.08`.
- Exactly five `export CITIBANK_...` lines are emitted.
- `CITIBANK_OPERATOR_APPROVAL_SIGNATURE` is a 64-character lowercase hex HMAC; redact it in user-facing evidence.
- The helper does not call CitiConnect and does not dispatch funds.

Key Vault existence check:

```bash
APPROVAL_HELPER="scripts/citibank/<actual-approval-helper-script>.py"
test -f "$APPROVAL_HELPER"
export CITIBANK_OPERATOR_APPROVAL_SECRET_NAME=CITIBANK-OPERATOR-APPROVAL-SECRET
python "$APPROVAL_HELPER" --ensure-keyvault-secret
```

Expected: `Key Vault secret exists: <vault>/<secret>` or `Key Vault secret created: <vault>/<secret>`. If a saved secret-name env var fails Azure Key Vault naming rules, explicitly override to the code default secret name and report the misconfiguration.

Fail-gate check:

```bash
APPROVAL_HELPER="scripts/citibank/<actual-approval-helper-script>.py"
test -f "$APPROVAL_HELPER"
python "$APPROVAL_HELPER" \
  --kore-id KID-TXN-test \
  --uetr 7AEE8400-E29B-41D4-A716-446655440000 \
  --approval-id APR-CITI-test
```

Expected: nonzero exit with `FAIL-GATE: invalid UETR: UETR must be canonical lowercase UUIDv4`.

## Key Test Assertions

### 1. Script Execution (stdout)
- LICK Signatures count (e.g., "24 variants" for full sovereign stack)
- UV Acknowledgments count (e.g., "9 variants")
- GFO Operations count (e.g., "36/36 COMPLETED" for GFO 36)
- Orchestrator phases (e.g., "33/33 COMPLETED")
- Bank Documents count (e.g., "6 retrieved")
- Pay Pack filename ends in `.pdf` (not `.txt` fallback)
- Final message: "No stubs. No fallback. Fail-gate enforced."
- Exit code: 0

### 2. Output File Verification
- Bank text files: MT103, POP, Deposit Slip, SWIFT Screen, MT910, Statement Extract
  - Verify each contains expected keywords (SWIFT code, account numbers, amounts)
- Pay Pack PDF: Check `%PDF-` header and file size > 10KB
- Execution summary JSON: Parse and verify key fields:
  - `execution.type`, `amount.value`, `amount.currency`
  - `beneficiary.name`, `beneficiary.account`
  - `authentication.lick_variants`, `authentication.uv_variants`
  - `gfo_protocol.operations_completed`, `gfo_protocol.operations_total`
- Index file: Lists all output files

### 3. No Stubs/Simulation Check
- No `simulate`/`stub`/`mock`/`fake` in function names, except in tests
- No `SIMULATED`/`STUBBED` string literals
- Fail-gate helpers must exist for scripts that can block execution
- Real API clients such as `requests.Session` should be used for production call paths

## Focused Runtime Checks

For emergency payroll approval gate PRs, run shell-only focused checks without initiating bank dispatch:

```bash
source .venv/bin/activate
python -c "import reportlab; print(reportlab.Version)"
pytest tests/test_emergency_payroll_run.py -q
dotnet test KoreOps.PNR.Module.Tests/KoreOps.PNR.Module.Tests.csproj --filter PnrEmergencyPayrollOrchestratorApprovalTests
```

Expected assertions:
- Python emergency payroll tests pass and include a fail-closed case where a weak written approval statement such as `APPROVED` produces `WRITTEN_APPROVAL_REQUIRED`.
- C# PNR approval tests pass and verify approval refs preserve `APPROVED FOR EMERGENCY PAYROLL RELEASE` statements for both required authorities.
- `PROCESS_ACK` remains an operational acknowledgement and should not require an approval statement unless policy changes.
- If approval statements are serialized into envelope hashes, treat older envelopes without that field as requiring regeneration/re-approval unless policy explicitly permits legacy verification.
- Do not record a screen video for these checks because validation is shell-only; collect command outputs as text evidence.

For Citibank connector/helper PRs, run:

```bash
source .venv/bin/activate
python -m pytest tests/test_korenet_infrastructure.py -q -k 'CitibankConnector or RailDispatcher'
CHANGED_FILES="korenet_infrastructure/banking_rails/citibank_connector.py Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py tests/test_korenet_infrastructure.py"
if [ -n "${APPROVAL_HELPER:-}" ] && [ -f "$APPROVAL_HELPER" ]; then
  CHANGED_FILES="$CHANGED_FILES $APPROVAL_HELPER"
fi
black --check $CHANGED_FILES
isort --check-only --profile black $CHANGED_FILES
```

## API Signature Verification

Before trusting a new payment script, verify its constructor and method calls match the actual `korenet_infrastructure` module signatures. Scripts may be generated with hallucinated API signatures. Use `inspect.signature()` to check:

```python
import inspect
from korenet_infrastructure.banking_rails.standard_bank_connector import StandardBankConnector
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.engines.escrow_manager import EscrowManager
from korenet_infrastructure.engines.atomic_settlement import AtomicSettlementEngine
from korenet_infrastructure.banking_rails.base import PaymentRequest

# Check each class constructor
for cls in [StandardBankConnector, RailDispatcher, EscrowManager, AtomicSettlementEngine]:
    print(f"{cls.__name__}: {list(inspect.signature(cls.__init__).parameters.keys())}")

# Check PaymentRequest dataclass fields
import dataclasses
print(f"PaymentRequest fields: {[f.name for f in dataclasses.fields(PaymentRequest)]}")
```

Known correct patterns (reference: `Scripts/execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py`):
- `StandardBankConnector(rail_type=BankingRailType.SAMOS_RTGS)` — NOT `(api_base_url=..., auth_token=..., hmac_key=...)`
- `RailDispatcher()` — no constructor args
- `dispatcher.dispatch_payment(request)` — NOT `.dispatch(request)`
- `EscrowManager()` — no constructor args
- `escrow_mgr.open_escrow(kore_id, uetr, amount, currency, sender_account, receiver_account)` — NOT `(escrow_id=..., kore_id=...)`
- `engine.execute_settlement(...)` — NOT `.settle(...)`
- `escrow_mgr.release_escrow(escrow_id)` — NOT `(escrow_id=..., kore_id=...)`
- `PaymentRequest` dataclass uses: `kore_id, uetr, sender_name, sender_account, sender_bic, sender_branch, sender_bank, beneficiary_name, beneficiary_account, beneficiary_bic, ...` — NOT `trn, source_account, purpose_code, value_date, settlement_type, authorized_signers`
- `korenet_infrastructure.fabric_client` module may not exist; verify before testing

Module paths:
- Connectors: `korenet_infrastructure.banking_rails.<bank>_connector`
- Engines: `korenet_infrastructure.engines.escrow_manager`, `korenet_infrastructure.engines.atomic_settlement`
- Base types: `korenet_infrastructure.banking_rails.base`

## Isolated Step Testing

When the full pipeline cannot execute (e.g. due to API signature mismatches or missing credentials), test artifact generation steps in isolation:

1. Load the script with Key Vault call patched out (set env vars as above)
2. Instantiate the pipeline class
3. Pre-populate `pipeline.steps` list with dummy entries (it's a `List[Dict]`, not a `Dict`)
4. Override `pipeline.evidence_dir` to a temp directory
5. Call individual step methods: `step_11_generate_pacs008()`, `step_12_generate_pacs002()`, `step_13_generate_pop_pdf()`, `step_14_generate_deposit_slip_pdf()`, `step_17_save_execution_summary()`

Note: `step_12_generate_pacs002()` references `self.steps[10]` (0-indexed), so at least 11 entries must be pre-populated in the steps list.

## Notes

- All testing is shell-based unless the script has a real GUI; do NOT record screen for shell-only tests. Collect command outputs as text evidence instead.
- When API endpoints are unreachable, scripts may continue through all phases with endpoint-unavailable statuses if that is the documented fail-gate pattern for that script.
- To fully validate live API responses, the script must be run from an environment with network access and production credentials.
- GFO operations that don't require API calls (local computation) complete in <5ms each.
- The `korenet_protocol` module provides `GFO_777_OPERATIONS` — GFO 36 uses `[:36]`, GFO 16 uses `[:16]`.
- Never paste or attach unredacted HMAC signatures or secret values in user-facing reports.
- LICK/UV variant counts should be verified against the actual list definitions, not just the script's claimed counts. The actual lists may have fewer entries than documented.
- The `FAIL-GATE` warnings about `event_bus_singleton` and `fastapi` during import are non-blocking; they indicate event publishing is disabled but do not prevent script execution.
- When running no-stubs checks via grep, exclude docstrings and comments to avoid false positives (e.g. "NO STUBS" in a docstring header is not a stub pattern).

## Devin Secrets Needed

- `AZURE_CLIENT_ID` — Azure service principal client ID for Key Vault access.
- `AZURE_CLIENT_SECRET` — Azure service principal secret for Key Vault access.
- `AZURE_TENANT_ID` — Azure tenant ID for service principal auth.
- `AZURE_SUBSCRIPTION_ID` — Azure subscription for Key Vault context when required.
- `CITIBANK_OPERATOR_APPROVAL_KEYVAULT_NAME` — Azure Key Vault containing the operator approval secret.
- `CITIBANK_OPERATOR_APPROVAL_SECRET_NAME` — Operator approval HMAC secret name; default is `CITIBANK-OPERATOR-APPROVAL-SECRET`.
- `KORENET_PROD_TOKEN` — Production JWT token (optional, script may generate fresh JWT from secret).
- `KORE_LICK_HMAC_KEY` — LICK HMAC signing key.
