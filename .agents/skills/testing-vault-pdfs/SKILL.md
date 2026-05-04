---
name: testing-vault-pdfs
description: Test vault PDF generation scripts and sovereign stack account confirmation generators. Use when verifying PDF output, branding, LICK/UV authentication tables, bank stamps, barcodes, and execution summaries.
---

# Testing Vault PDF Generation

This skill covers testing the Kore Nation branded vault PDF generators and sovereign stack account confirmation scripts.

## Overview

The repo has several PDF generation scripts:
- `generate_bidvest_bca_vault_pdfs.py` — Generates consolidated PDFs for Bidvest Bank and BCA
- `generate_global_central_bank_vault_pdfs.py` — Generates PDFs for 123 central banks worldwide, packaged into a ZIP
- `generate_jukruti_account_confirmations_sovereign.py` — Generates ABSA-branded account confirmation PDFs with full sovereign stack
- Other `generate_*` or `execute_*` scripts may produce PDF outputs

Both vault scripts produce Kore Nation branded PDFs with header/footer, crest, seal, watermark, and the real Kore Collective stamp on every page. Sovereign stack scripts produce bank-branded PDFs (e.g., ABSA branding for ABSA accounts).

## Prerequisites

```bash
cd ~/repos/KoreNet
source .venv/bin/activate
```

Required packages: `reportlab`, `Pillow`, `qrcode`, `python-barcode` (all in the project's venv).

**Important**: `python-barcode` may not be installed in the default venv. Install it before testing scripts that generate barcodes:
```bash
pip install python-barcode
```

For PDF content text extraction during verification, install PyMuPDF:
```bash
pip install PyMuPDF
```

## Testing Procedure — Vault PDFs

### 1. Generate PDFs

```bash
# Bidvest & BCA (fast, ~5 seconds)
python generate_bidvest_bca_vault_pdfs.py
# Output: bidvest_bca_vault_documents_YYYYMMDD_HHMMSS/

# Global central banks (slower, ~2-3 minutes, ~233MB ZIP)
python generate_global_central_bank_vault_pdfs.py
# Output: global_central_bank_vault_documents_YYYYMMDD_HHMMSS/
```

### 2. Visual Verification

Open the generated PDFs in Chrome's built-in PDF viewer:
- Navigate to `file:///path/to/generated.pdf` in the address bar
- Chrome renders PDFs well and shows page thumbnails on the left sidebar

**Check on multiple pages (first, middle, last):**
- Real Kore Collective stamp at bottom-left with date, signature, company details
- KoreNation crest (golden eagle) in header left and right
- KoreNation seal (scales of justice) in footer
- Faint KoreLation logo watermark centered on page
- Green footer bar with page number and confidentiality notice
- Blue header bar with "KORE NATION" title

### 3. Stamp Detail Verification

Zoom into the stamp area (bottom-left, above the green footer bar) to verify:
- "KORE Collective Pty Ltd" text
- Registration number "2020/118214/07"
- Address: "70 Kruger St President Park AH Midrand 1605 South Africa"
- Signature visible
- Current date rendered above the "Date:" line

### 4. Table Content Verification

Check that tables render correctly with word-wrap (no text overflow).
Special attention to bank addresses containing `&` characters — these should render correctly thanks to XML escaping.

## Testing Procedure — Sovereign Stack Account Confirmations

These scripts (e.g., `generate_jukruti_account_confirmations_sovereign.py`) produce bank-branded PDFs with LICK/UV authentication, bank stamps, barcodes, and digital notarization. Testing is shell-only (no browser/UI needed).

### 1. Run the Script

```bash
python generate_jukruti_account_confirmations_sovereign.py
# Output: jukruti_account_confirmations_sovereign_YYYYMMDD_HHMMSS/
```

Verify:
- Exit code is 0
- Console shows correct LICK/UV counts per account (typically 24 LICK + 9 UV)
- Console shows OmniVision: ENABLED, Quantum Handshake: QU.E.S.T-v1.0.0, Sovereign Mode: ACTIVE
- Console shows "All confirmations generated successfully"

### 2. Validate Output Files

```bash
ls -la <output_dir>/
```

Expect:
- 1 PDF per account (e.g., 2 PDFs for treasury + operational)
- 1 bank stamp PNG per account
- 1 barcode PNG per account (if python-barcode installed)
- 1 `execution_summary_*.json`
- PDFs should be > 10KB (not empty/corrupt)

### 3. Validate Execution Summary JSON

Use Python to parse and validate the JSON structure:

```python
import json
with open('<output_dir>/execution_summary_*.json') as f:
    data = json.load(f)

# Key checks:
assert data['execution']['type'] == 'ACCOUNT_CONFIRMATION_SOVEREIGN_STACK'
assert data['execution']['sovereignMode'] == True
assert len(data['accounts']) == <expected_count>
assert data['authentication']['lick_variants_per_account'] == 24
assert data['authentication']['uv_variants_per_account'] == 9
assert data['authentication']['omnivision'] == True
assert data['authentication']['quantum_handshake']['protocol'] == 'QU.E.S.T-v1.0.0'
assert len(data['digital_signatures']) == 4  # 4 authorized signatories
```

### 4. Validate API Verification Logic

Check that the `api_verification` field in the JSON correctly classifies responses:
- `VERIFIED` — only for HTTP 200-299 with no error field
- `API_ERROR` — for HTTP 400+ responses (e.g., 404 when endpoint not provisioned)
- `VERIFIED_LOCALLY` — when endpoint is completely unreachable
- Should NEVER show `VERIFIED` for non-2xx responses

### 5. Validate PDF Content

Use PyMuPDF to extract text and verify key content:

```python
import fitz
doc = fitz.open('<path_to_pdf>')
text = ''.join(page.get_text() for page in doc)
page_count = doc.page_count
doc.close()

# Check for bank branding, account details, sovereign stack markers,
# signatory names, LICK/UV references, etc.
assert 'ABSA Bank Limited' in text  # or relevant bank name
assert '<account_number>' in text
assert 'SOVEREIGN STACK VERIFIED' in text
assert 'DIGITAL NOTARIZATION' in text
```

## Known Issues & Workarounds

- **`python-barcode` not in default venv**: Install with `pip install python-barcode`. Scripts handle missing barcode gracefully (skip barcode image, use text reference instead).
- **BankBridge API may return 404**: The BankBridge verify endpoint may not be provisioned in the current AKS deployment. Scripts handle this gracefully — verification falls back to API_ERROR or VERIFIED_LOCALLY status.
- **Stamp positioning**: The stamp is placed at `(10mm, 16mm)` which is just above the footer bar. On pages with dense content near the bottom, the stamp may slightly overlap body text.
- **Generated output directories are timestamped**: Each run creates a new directory. Old directories may accumulate — they are gitignored.
- **Global ZIP is large (~233MB)**: The ZIP output from the global generator is gitignored. Run on demand.
- **Exchange rates are hardcoded**: The `local_per_usd` values in the global generator will become stale over time.
- **api_call_safe status_code preservation**: When `api_call_safe` returns a JSON response, the HTTP status_code must be explicitly appended to the result dict (`result['status_code'] = resp.status_code`) since `resp.json()` doesn't include it. Without this, `verify_account_via_api` defaults to status_code=0 and can't properly classify responses.

## Branding Assets

All branding images are stored in `assets/branding/`:
- `korenation_crest.png` (519x567) — golden eagle crest
- `korenation_seal.png` (469x496) — scales of justice seal  
- `korelation_logo.png` (420x419) — KoreLation mark (used as watermark)
- `kore_collective_stamp.png` (293x138) — official stamp with signature

Note: Sovereign stack scripts use ABSA branding (color #AF0032) for ABSA accounts, NOT Kore Collective branding. Bank-specific branding should match the bank.

## Devin Secrets Needed

No secrets are required for PDF generation testing. The scripts run locally. API calls use JWT tokens generated from environment variables (fallback to development keys when env vars not set).
