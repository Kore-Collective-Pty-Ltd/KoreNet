# NCD Pack Generation & Testing

## Overview
This skill covers generating NCD (Negotiable Certificate of Deposit) packs and Pay Packs, verifying PDF output, and deploying download pages for the user.

## Generator Pattern
NCD generators follow a copy-and-adapt pattern from the base Caisse Financial Group generator:
1. Copy `generate_caisse_financial_group_ncd_pack.py` to `generate_<bank>_ncd_pack.py`
2. Update `ISSUER_CONFIG` (bank_name, swift_code, jurisdiction, regulator, address, treasury_account)
3. Update `NCD_CONFIGS` (label, ncd_id prefix, principal, principal_words, currency)
4. **CRITICAL**: Search for ALL hardcoded currency strings (e.g. `"USD"`) and replace with `ncd_cfg['currency']`
5. **CRITICAL**: Search for ALL hardcoded bank name strings and replace with `ISSUER_CONFIG['bank_name']`
6. **CRITICAL**: Check `_create_branding_overlay_page()` fallback values — they must reference `ISSUER_CONFIG` not hardcoded strings
7. Check manifest `pack_type` strings for hardcoded bank/currency names
8. Use `rg USD generate_<bank>_ncd_pack.py` after all edits to verify no hardcoded currency remains

## Pay Pack Generation
Pay Pack v7.7.7 generators use the locked template from `scripts/pay_pack_v7_7_7_locked_template.py`. Create a new file `generate_pay_pack_v777_<amount>_<currency>_<beneficiary>.py` with transaction config dict.

## Running Generators
```bash
cd ~/repos/KoreNet && source .venv/bin/activate
python generate_<generator_name>.py
```
Output goes to timestamped directories like `abn_amro_ncds_20260309_051025/`.

## Testing PDFs
1. Copy generated PDFs to a serve directory: `cp <output_dir>/*.pdf ~/pdf_serve/`
2. Start HTTP server: `cd ~/pdf_serve && python3 -m http.server 8888`
3. Open in Chrome: `file:///home/ubuntu/pdf_serve/<filename>.pdf`
4. Key pages to verify:
   - Page 1 (TOC): Header bar shows correct bank name, SWIFT, jurisdiction
   - Page 3 (NCD Certificate): Title shows correct bank name; amount shows correct currency
   - PACS008 page (~page 10): Amount field shows correct currency
   - Registration pages: Nominal amounts show correct currency
5. Check branding: AUTHORISED stamp with KoreID + date, KC stamp bottom-right with signature, seal bottom-right

## Deploying Download Page
Create a simple HTML page in `~/pdf_serve/index.html` with download links, then use the `deploy` tool with `command: 'expose'` and `port: 8888` to get a public URL.

## Common Pitfalls
- **Copy-paste currency bug**: When adapting a generator for a different currency, `rg` for the old currency code (e.g. `USD`) — there are typically 30+ references scattered across certificate, PACS008 XML (`Ccy=` attribute), MT103 FIN (Field 32A), balance sheet, black screen, registration certificates, and screenshots
- **Branding overlay fallbacks**: The `_create_branding_overlay_page()` function has fallback values for bank name, SWIFT, and jurisdiction. These must reference `ISSUER_CONFIG` dynamically, not hardcoded strings
- **ISIN country code**: Generated ISINs use `FR` prefix regardless of actual jurisdiction. This may need manual review
- **Large PDFs**: Full packs are ~47MB each due to branding overlays. Download page deployment works but attachments may fail — always provide a download page URL as backup

## Running Tests
```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest -q
```
Tests verify generators run without exceptions but do NOT verify PDF content correctness. Visual inspection of generated PDFs is required.

## Devin Secrets Needed
No secrets required for NCD generation and testing. Repository access via git is sufficient.
