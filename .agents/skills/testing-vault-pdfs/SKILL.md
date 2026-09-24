---
name: testing-vault-pdfs
description: Test vault PDF generation scripts, sovereign stack account confirmation generators, and institutional wallet custody pack PDFs. Use when verifying PDF output, branding, LICK/UV authentication tables, bank stamps, redacted custody manifests, and execution summaries.
---

# Testing Vault PDF Generation

This skill covers testing the Kore Nation branded vault PDF generators, sovereign stack account confirmation scripts, and institutional wallet custody pack PDFs.

## Overview

The repo has several PDF generation scripts:
- `generate_bidvest_bca_vault_pdfs.py` — Generates consolidated PDFs for Bidvest Bank and BCA
- `generate_global_central_bank_vault_pdfs.py` — Generates PDFs for 123 central banks worldwide, packaged into a ZIP
- `generate_jukruti_account_confirmations_sovereign.py` — Generates ABSA-branded account confirmation PDFs with full sovereign stack
- `scripts/generate_institutional_wallet_custody_pack.py` — Generates a redacted institutional wallet custody PDF with public deposit addresses and API access metadata
- Other `generate_*` or `execute_*` scripts may produce PDF outputs

Both vault scripts produce Kore Nation branded PDFs with header/footer, crest, seal, watermark, and the real Kore Collective stamp on every page. Sovereign stack scripts produce bank-branded PDFs (e.g., ABSA branding for ABSA accounts). The institutional wallet custody pack produces KoreNet-branded public custody documentation and must never expose private keys, seed phrases, encrypted ciphertext, API secrets, or bearer tokens in the public PDF/manifest.

## Devin Secrets Needed

- Azure service principal secrets may be needed when using the org-provided `$HOME/.korenet/load-koreconfigsa-secrets.sh` loader for production-like KoreNet runtime secrets.
- For institutional custody pack testing, use a controlled non-production `LICK_HMAC_KEY` unless the user explicitly asks for production custody generation. Do not print or commit real `LICK_HMAC_KEY` values.

## Prerequisites

```bash
cd ~/repos/KoreNet
source .venv/bin/activate
```

Required packages for most PDF scripts: `reportlab`, `Pillow`, `qrcode`, `python-barcode` (usually in the project's venv).

**Important**: `python-barcode` may not be installed in the default venv. Install it before testing scripts that generate barcodes:
```bash
pip install python-barcode
```

For PDF content text extraction during verification, install PyMuPDF if it is not already available:
```bash
pip install PyMuPDF
```

## Testing Procedure — Institutional Wallet Custody Pack

Use this when validating `scripts/generate_institutional_wallet_custody_pack.py` or `korenet_infrastructure/koresafe/wallet_provisioner.py` changes.

### 1. Generate the custody pack

Use a controlled non-production authority environment. Keep output under `.tmp/` so generated keystores/manifests are not committed.

```bash
cd ~/repos/KoreNet
OUT_DIR="$PWD/.tmp/institutional_wallet_e2e_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$PWD/.tmp"
export LICK_HMAC_KEY="0xabababababababababababababababababababababababababababababababab"
export KORENET_SOVEREIGN_AUTHORITY="ASSERTED"
export KORENET_GODMODE_TOGGLE="ON"
export KORENET_MTLS_CLIENT_FINGERPRINT="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
export KORENET_MTLS_ALLOWED_FINGERPRINTS="$KORENET_MTLS_CLIENT_FINGERPRINT"
export KORENET_JWT_SUPERADMIN_SUBJECT="sovereign-principal@example.invalid"
export KORENET_JWT_SUPERADMIN_ALLOWLIST="sovereign-principal@example.invalid"
export KORENET_QUANTUM_HANDSHAKE_NONCE="nonproduction-test-nonce-32-chars-minimum"
export KORENET_SOVEREIGN_EVIDENCE_DIR="$OUT_DIR/evidence"
.venv/bin/python scripts/generate_institutional_wallet_custody_pack.py --force --output-dir "$OUT_DIR" | tee "$OUT_DIR.stdout.json"
```

Verify stdout JSON contains `pdf_path`, `manifest_path`, `wallet_manifest_path`, `wallet_count`, and `pack_id`, and `wallet_count` is exactly `4`.

### 2. Verify public manifests and keystore segregation

Parse the generated custody manifest and wallet manifest. Expected public chains are exactly `BTC`, `ETH`, `KORECHAIN`, and `TRON`.

Key checks:
- BTC address starts with `bc1q` and has `address_type == "BTC_P2WPKH"`.
- ETH address starts with `0x` and length is 42.
- KORECHAIN address starts with `0x`, length is 42, and `chain_id == 7777`.
- TRON address starts with `T` and length is 34.
- Public custody manifest and wallet manifest do not contain forbidden tokens: `private_key`, `ciphertext_b64`, `seed phrase`, `api_secret`, `bearer token`, `encrypted_private_key`.
- Adjacent `keystore.json` exists and contains `encrypted_private_key.ciphertext_b64` entries, with no top-level plaintext `private_key` / `priv_key` fields.
- PDF bytes should not contain literal `<br/>` or `&lt;br/&gt;` text.

### 3. Visual verification in Chrome

Open the generated PDF in Chrome's built-in PDF viewer:

```text
file:///absolute/path/to/generated_custody_pack.pdf
```

If Chrome cannot open a PDF from a hidden `.tmp` path, copy that same PDF to `/home/ubuntu/` and open the copy. Keep the original `.tmp` artifact for scripted assertions.

Verify visually:
- Page 1 shows `Institutional Multi-Rail Wallet Custody Pack`.
- Page 1 warning states no private keys, seed phrases, API secrets, bearer tokens, or decryptable credentials are contained in the PDF.
- `Public Deposit Addresses` table contains `BTC`, `ETH`, `KORECHAIN`, and `TRON` rows.
- Wallet evidence cells show `KOREID-...` and `SHA256 ...` on separate lines, with no visible literal `<br/>` or `&lt;br/&gt;`.
- Page 2 shows `API Access Register` with `KORENET_INST_WALLET_READ`, `KORENET_INST_DEPOSIT_INITIATE`, and `KORENET_INST_TREASURY_APPROVER`.
- API key IDs start with `ak_` and secret delivery text is redacted / secure-channel-only.
- `Redacted Key Custody Attestation` says wallet private keys are encrypted in KoreSafe keystore and API secrets are redacted.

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
- PDFs should be non-empty/corrupt-free; prefer opening them visually over relying on arbitrary byte-size thresholds.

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
- `VERIFIED` — only for successful API response AND required fields found
- `CLIENT_ERROR` — 4xx HTTP responses
- `SERVER_ERROR` — 5xx HTTP responses
- `API_UNAVAILABLE` — timeouts/connection errors

Important: Do NOT rely only on `api_verified: false`. Check the reason/status detail.

### 5. Visual Spot Check

Use PyMuPDF for text extraction when validating generated account-confirmation PDFs:

```python
import fitz
doc = fitz.open("<path_to_pdf>")
text = "".join(page.get_text() for page in doc)
page_count = doc.page_count
doc.close()

assert page_count >= 1
assert "SOVEREIGN STACK VERIFIED" in text
assert "DIGITAL NOTARIZATION" in text
```

Open PDFs and verify:
- Bank branding/header matches the target script (Kore Nation vs bank-branded)
- LICK and UV authentication tables are present
- Barcodes render if expected
- Bank stamps/signatures render and are legible
- No placeholder text like `TODO`, `PLACEHOLDER`, `DUMMY`, or unresolved template variables remains

## Known Issues & Workarounds

- **`python-barcode` not in default venv**: Install with `pip install python-barcode`. Scripts handle missing barcode gracefully by rendering a text reference instead.
- **BankBridge API may return 404**: Some verification endpoints may not be provisioned in the current environment. Check the exact `api_verification` reason/status instead of relying only on `api_verified: false`.
- **Stamp positioning**: Dense PDFs can place body text near the stamp/footer area. Verify visually in Chrome after automated checks.
- **Generated output directories are timestamped**: Old directories can accumulate, but generated `.tmp/institutional_wallet_e2e_*` custody-pack artifacts are gitignored.
- **Global ZIP is large**: The global central-bank vault ZIP output is gitignored and should be generated on demand.
- **Exchange rates are static in some generators**: Confirm current rates before using generated examples as live financial documentation.

## Common Issues

- `python-barcode` missing: install with `pip install python-barcode`
- PyMuPDF missing: install with `pip install PyMuPDF` if text extraction is required
- Fonts/visual layout can differ slightly across environments; verify content and no overflow, not exact pixel matching
- For any PDF opened from a hidden workspace path, Chrome might fail with `ERR_FILE_NOT_FOUND`; copying the same generated PDF to `/home/ubuntu/` can be a practical visual-inspection workaround
