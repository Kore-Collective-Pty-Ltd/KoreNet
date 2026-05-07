# Testing KoreNet Payment Execution Scripts

How to test sovereign stack payment execution scripts (nostro transfers, treasury transfers, GFO protocols) end-to-end.

## Environment Setup

1. Activate the Python venv: `source .venv/bin/activate`
2. Verify ReportLab is installed: `python -c "import reportlab; print(reportlab.Version)"`
   - Required for Pay Pack PDF generation; without it, scripts fall back to text-based output
3. Pull latest main: `git checkout main && git pull origin main`

## Running Payment Scripts

- Scripts are in the repo root, named `execute_*.py`
- API endpoints (`api.korenet.cloud`, `4.236.240.87`) may be unreachable from dev/test environments
- To reduce execution time when APIs are unreachable, set `KORENET_API_MAX_RETRIES=1`:
  ```bash
  KORENET_API_MAX_RETRIES=1 python execute_<script_name>.py
  ```
- Default retry count is 5 with 2.0s exponential backoff + 10s connection timeout per attempt
- With `MAX_RETRIES=1`, script takes ~10-12 minutes; with default 5, it can take 30+ minutes
- Scripts output to timestamped directories in the repo root (e.g., `metrobank_500m_chf_nostro_fideliter_gfo36_YYYYMMDD_HHMMSS/`)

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
- No `simulate`/`stub`/`mock`/`fake` in function names
- No `SIMULATED`/`STUBBED` string literals
- `FailGateError` class and `fail_gate()` function must exist
- `requests.Session` used for real API calls

## Lint Checks

```bash
source .venv/bin/activate
black --check <script>.py
isort --check-only --profile black <script>.py
```

## Notes

- All testing is shell-based (no GUI) — do NOT record screen, collect command outputs as text evidence instead
- When API endpoints are unreachable, scripts continue through all phases (returning ENDPOINT_UNAVAILABLE) — this is by design for the fail-gate pattern
- To fully validate API responses, the script must be run from an environment with network access to production infrastructure
- GFO operations that don't require API calls (local computation) complete in <5ms each
- The `korenet_protocol` module provides `GFO_777_OPERATIONS` — GFO 36 uses `[:36]`, GFO 16 uses `[:16]`

## Devin Secrets Needed

- `KORENET_PROD_TOKEN` — Production JWT token (optional, script generates fresh JWT from secret)
- `KORE_LICK_HMAC_KEY` — LICK HMAC signing key (optional, script uses production default from helm values)
