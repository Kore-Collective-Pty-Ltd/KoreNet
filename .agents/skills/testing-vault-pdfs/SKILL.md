# Testing Vault PDF Generation

This skill covers testing the Kore Nation branded vault PDF generators.

## Overview

The repo has two PDF generation scripts:
- `generate_bidvest_bca_vault_pdfs.py` — Generates consolidated PDFs for Bidvest Bank and BCA
- `generate_global_central_bank_vault_pdfs.py` — Generates PDFs for 123 central banks worldwide, packaged into a ZIP

Both scripts produce Kore Nation branded PDFs with header/footer, crest, seal, watermark, and the real Kore Collective stamp on every page.

## Prerequisites

```bash
cd ~/repos/KoreNet
source .venv/bin/activate
```

Required packages: `reportlab`, `Pillow`, `qrcode`, `python-barcode` (all in the project's venv).

## Testing Procedure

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

## Known Issues & Workarounds

- **Stamp positioning**: The stamp is placed at `(10mm, 16mm)` which is just above the footer bar. On pages with dense content near the bottom, the stamp may slightly overlap body text. The `bottomMargin` could be increased to ~40mm to prevent this, but currently it's 20mm.
- **Generated output directories are timestamped**: Each run creates a new directory. Old directories may accumulate — they are gitignored via `bidvest_bca_vault_documents_*/` wildcard pattern.
- **Global ZIP is large (~233MB)**: The ZIP output from the global generator is gitignored. Run on demand.
- **Exchange rates are hardcoded**: The `local_per_usd` values in the global generator will become stale over time.

## Branding Assets

All branding images are stored in `assets/branding/`:
- `korenation_crest.png` (519x567) — golden eagle crest
- `korenation_seal.png` (469x496) — scales of justice seal  
- `korelation_logo.png` (420x419) — KoreLation mark (used as watermark)
- `kore_collective_stamp.png` (293x138) — official stamp with signature

## Devin Secrets Needed

No secrets are required for PDF generation testing. The scripts run locally with no external API calls.
