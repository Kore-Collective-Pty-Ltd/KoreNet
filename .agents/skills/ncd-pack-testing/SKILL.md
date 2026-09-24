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
6. **CRITICAL**: Check `_create_branding_overlay_page()` fallback values — they must reference `ISSUER_CONFIG` dynamically, not hardcoded strings
7. Check manifest `pack_type` strings for hardcoded bank/currency names
8. Use `rg USD generate_<bank>_ncd_pack.py` after all edits to verify no hardcoded currency remains

## CUSIP/ISIN Generation Rules (Canadian Securities)

**CRITICAL**: For Canadian (CA) securities, the CUSIP and ISIN are structurally linked. A Canadian ISIN has the format: `CA` + 9-digit CUSIP + 1 ISIN check digit = 12 characters. You must ALWAYS follow this order:

1. **Generate CUSIP first** using `generate_numeric_cusip()` — produces 8 random digits + 1 mod-10 check digit = 9-digit CUSIP
2. **Pass CUSIP as `nsin_base`** to `register_isin_for_ncd(ncd_cfg, cusip)` which threads it through `ISINRegistry.register_or_reissue_isin(..., nsin_base=cusip)` → `generate_valid_isin(country_code, nsin_base=cusip)`
3. **Verify match** with assertion: `assert isin_record["isin"][2:11] == cusip`
4. **Populate registry** — `searchable_identifiers.cusip` must be set to the CUSIP value, NOT left empty

**NEVER:**
- Generate CUSIP and ISIN independently — they will mismatch
- Extract CUSIP from an ISIN that was generated with random NSIN digits — the extracted value won't have a valid CUSIP check digit
- Use `ncd_cfg.get("cusip", "")` for the registry — NCD_CONFIGS doesn't contain a cusip key; it must be passed explicitly

**CUSIP Check Digit Algorithm** (mod-10 double-add-double):
- The `_cusip_check_digit(cusip8)` helper in the generator computes it
- For each of the 8 characters: digits use face value, letters use A=10..Z=35
- Odd-indexed characters (0-based) are doubled
- Sum digit-by-digit (e.g., 14 → 1+4=5), then check = (10 - sum%10) % 10

**Euroclear BIC**: Always use `MGTCBEBEECL` (Euroclear Bank SA/NV, Belgium). Never use `MABORBEAXXX` (old French intermediary).

## Pay Pack Generation
Pay Pack v77777.7.7 generators use the locked template from `scripts/pay_pack_v7_7_7_locked_template.py`. Create a new file `generate_pay_pack_v777_<amount>_<currency>_<beneficiary>.py` with transaction config dict.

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
   - **ISIN/CUSIP Registration page**: Verify CUSIP matches ISIN[2:11] and check digit is valid
5. Check branding: AUTHORISED stamp with KoreID + date, KC stamp bottom-right with signature, seal bottom-right

## Deploying Download Page
Create a simple HTML page in `~/pdf_serve/index.html` with download links, then use the `deploy` tool with `command: 'expose'` and `port: 8888` to get a public URL.

## NCD Portal Local Testing

The NCD portal (`services/ncd-portal/app.py`) is a self-contained Flask app serving an embedded HTML/JS template.

### Setup
```bash
# Create data directories (Flask app expects /data to exist)
sudo mkdir -p /data/packs && sudo chmod 777 /data /data/packs

# Install dependencies and run
cd ~/repos/KoreNet
pip install flask reportlab qrcode
python services/ncd-portal/app.py
# Runs on http://localhost:5555 — no auth required
```

### Key Endpoints
- `GET /` — Portal UI (Issue Instrument form + Instrument Registry tab)
- `GET /health` — Health check
- `GET /api/instruments` — Registry JSON
- `POST /api/generate` — Generate NCD pack from form data
- `GET /api/download/<filename>` — Download generated pack ZIP

### Testing Workflow
1. Verify server health: `curl http://localhost:5555/health`
2. Open Chrome to `http://localhost:5555`
3. Test **tab switching**: Click "INSTRUMENT REGISTRY" — should load table with instruments
4. Test **NCD generation**: Fill form (Bank Name, SWIFT, Amount required), click "GENERATE NCD PACK"
5. Verify ISIN is exactly **12 characters** (ISO 6166: 2 country + 9 NSIN + 1 check)
6. Switch to registry and verify new instrument appears with all action buttons
7. Test **delete dialog**: Click trash icon, verify confirm() dialog shows multiline text

### Common Issues
- **JS escape sequences in Python templates**: The portal uses a Python triple-quoted string (`PORTAL_HTML`) containing embedded JavaScript. Backslash escapes behave differently in Python vs JS:
  - `\'` in Python renders as `'` (Python escape) — use `\\'` to get `\'` in JS output
  - `\n` in Python renders as a literal newline — use `\\n` to get `\n` (JS newline escape)
  - `\s` triggers Python SyntaxWarning — use `\\s` for JS regex `\s`
  - **Tip**: Extract the rendered `<script>` block and validate with `node --check` to catch parse errors
- **Permission denied on /data**: The Flask app writes to `/data/ncd_registry.json` and `/data/packs/`. Create these with `sudo mkdir -p` and `chmod 777`
- **ISIN length**: Standard is 12 chars. If seeing 13-char ISINs, check `generate_isin()` — NSIN should use `range(9)` not `range(10)`

## Common Pitfalls
- **CUSIP/ISIN mismatch**: Always generate CUSIP first, embed in ISIN via `nsin_base`. Never generate them independently. See "CUSIP/ISIN Generation Rules" above
- **Empty CUSIP in registry**: `searchable_identifiers.cusip` must be set explicitly with the derived CUSIP, not pulled from `ncd_cfg` (which doesn't have it)
- **Copy-paste currency bug**: When adapting a generator for a different currency, `rg` for the old currency code (e.g. `USD`) — there are typically 30+ references scattered across certificate, PACS008 XML (`Ccy=` attribute), MT103 FIN (Field 32A), balance sheet, black screen, registration certificates, and screenshots
- **Branding overlay fallbacks**: The `_create_branding_overlay_page()` function has fallback values for bank name, SWIFT, and jurisdiction. These must reference `ISSUER_CONFIG` dynamically, not hardcoded strings

## Devin Secrets Needed
None — the NCD portal runs locally without authentication.
