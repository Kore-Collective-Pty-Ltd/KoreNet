# Testing Grant Pack Generation Scripts

## Overview
Grant pack scripts (e.g., `generate_ecb_1_7t_eur_sovereign_grant_pack.py`) generate complete sovereign grant documentation including cover letters, PACS.008, blackscreen PNGs, vault ops manuals, vault pack certificates, and sovereign binders. All testing is shell-based — no browser UI.

## Prerequisites

```bash
cd ~/repos/KoreNet && source .venv/bin/activate
```

The `.venv` should already have all dependencies (pypdf, reportlab, python-docx, Pillow, etc.). LibreOffice must be available for DOCX→PDF conversion.

## Running the Script

```bash
python generate_ecb_1_7t_eur_sovereign_grant_pack.py
```

Output goes to `ecb_1_7t_sovereign_grant_pack_{timestamp}/`. The script prints step counters like `[1/6]`, `[2/6]`, etc.

## Devin Secrets Needed

- `LICK_HMAC_SECRET` — Used for LICK cryptographic signing (HMAC-SHA512). The script falls back gracefully if not set but production-grade output requires it.

## Key Verification Points

### 1. Script Execution
- Exit code must be 0
- Step counter format: `[X/6]` (6 steps total)
- All 7 vault pack certificates should print as generated

### 2. Certificate PDFs
Expect exactly 7 certificate PDFs in the output dir, each >400KB:
- `ECB_Vault_Certificate_*.pdf`
- `ECB_Settlement_Certificate_*.pdf`
- `ECB_Compliance_Certificate_*.pdf`
- `ECB_Custody_Certificate_*.pdf`
- `ECB_Authorization_Certificate_*.pdf`
- `ECB_Blockchain_Anchor_Certificate_*.pdf`
- `ECB_KIP_Integration_Certificate_*.pdf`

If any cert PDF is <400KB or missing, LibreOffice conversion may have failed.

### 3. Manifest JSON
Check `manifest_*.json` for:
- `vault_pack_certificates` — exactly 7 entries, all ending `.pdf`
- `vault.vault_id` — starts with `KV-ECB-SOVEREIGN-`
- `vault.escrow_id` — starts with `ESC-ECB-`
- `vault.paired_accounts` — exactly 2 (Primary Treasury + Settlement Nostro)
- `vault.paired_wallets` — exactly 2 (M0 + M1), addresses are 42-char Ethereum format (`0x` + 40 hex)

### 4. Sovereign Binder
- Page count should be ~39 pages (TOC 3 + cover 4 + PACS 4 + manual 7 + 7 certs × 3p)
- Branding overlay (`apply_branding_overlay`) applies Kore Nation crest/seal/stamp to **every page**
- Use pypdf to verify page count:
```python
from pypdf import PdfReader
reader = PdfReader('path/to/ECB_1_7T_EUR_Sovereign_Grant_Pack_Kore_Nation_*.pdf')
print(len(reader.pages))  # Should be >= 36
```

### 5. Common Regressions to Check
- `multi_sig_threshold` must be 4 (not 3) to match all "4-of-4" references
- Step counters must be `[X/6]` — if you see `[X/7]`, the denominator is wrong
- Contract addresses must be 42 chars total (`0x` + 40 hex chars)
- LICK signing should not raise RuntimeError

## Quick Verification Script

```bash
OUTPUT_DIR=$(ls -dt ecb_1_7t_sovereign_grant_pack_* | head -1)

# Count cert PDFs
ls "$OUTPUT_DIR"/ECB_*Certificate*.pdf | wc -l  # Should be 7

# Check sizes (all should be >400000)
for f in "$OUTPUT_DIR"/ECB_*Certificate*.pdf; do
  stat -c"%s %n" "$f"
done

# Check manifest
python3 -c "
import json
with open('$OUTPUT_DIR/manifest_*.json') as f:
    m = json.load(f)
print('Vault certs:', len(m.get('vault_pack_certificates', {})))
print('Paired accounts:', len(m.get('vault', {}).get('paired_accounts', [])))
print('Paired wallets:', len(m.get('vault', {}).get('paired_wallets', [])))
"

# Check binder page count
python3 -c "
from pypdf import PdfReader
import glob
binder = glob.glob('$OUTPUT_DIR/ECB_1_7T_*Kore_Nation*.pdf')[0]
print('Pages:', len(PdfReader(binder).pages))
"
```

## Notes
- The blackscreen PNG is listed in the binder TOC but not merged into the PDF (it's a PNG, not PDF) — this is by design
- Individual certificate PDFs are generated from the Kore Collective DOCX template via LibreOffice conversion
- The sovereign binder merges all PDFs first (unbranded), then applies branding overlay to every page
- All documents require four-signatory digital notarization (${AccountHolder} Governor, Kore Society Sovereign DAO Cooperative, General Benjii, Notary Public)
