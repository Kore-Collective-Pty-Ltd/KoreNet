---
name: testing-payment-packs
description: Test payment pack PDF generator scripts end-to-end. Use when verifying Final Pack PDFs, standalone POP/deposit slips, black screens, and SWIFT message artifacts.
---

# Testing Payment Pack Generators

Covers testing the cross-border SWIFT payment pack generator scripts that produce Final Pack PDFs, standalone POPs, deposit slips, bank slip black screens, and SWIFT messages (MT103/PACS.008/MT910/MT199).

## Prerequisites

```bash
cd ~/repos/KoreNet
pip install reportlab  # Required dependency for PDF generation
```

No external API calls or secrets needed — scripts run entirely locally.

## Testing Procedure

### 1. Run the Generator Script

```bash
python3 generate_<bank>_<beneficiary>_<amount>_final_pack.py
```

The script creates a timestamped output directory under `docs/` containing 9 files:
- Final Pack PDF (multi-page, sender bank branded)
- Standalone POP PDF (sender bank branded)
- Standalone Deposit Slip PDF (receiver bank branded)
- Bank Slip Black Screen PDF (terminal-style dark UI)
- MT103, PACS.008, MT910, MT199 (SWIFT messages)
- execution_summary.json (all transaction IDs)

Verify exit code is 0 and all 9 files exist.

### 2. UETR Format Validation

```bash
python3 -c "
import json
with open('docs/<output_dir>/execution_summary_*.json') as f:
    d = json.load(f)
uetr = d['transaction']['uetr']
print(f'UETR: {uetr}')
print(f'Length: {len(uetr)}')
import re
print(f'Valid ISO 20022 UETR: {bool(re.fullmatch(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}", uetr))}')
"
```

**Critical checks:**
- UETR is an ISO 20022 UUID: exactly 36 characters in `8-4-4-4-12` hyphenated hexadecimal form (the generators use `uuid.uuid4()` — hyphens are REQUIRED, not a defect)
- UETR must be consistent across MT103 Block 3 Tag 108, PACS.008 `<UETR>`, MT199 :79 field, and execution_summary.json

### 3. SWIFT Message Content Validation

Verify via shell (grep/cat) before opening PDFs:

**MT103:**
- Field :32A — correct currency and amount (e.g., `USD2700000,00`)
- Field :50K — originator name and account
- Field :52A — sender BIC (e.g., `SBZAZAJJXXX`)
- Field :57A — receiver BIC (e.g., `CBAFUGKAXXX`)
- Field :59 — beneficiary account number and name
- Field :70 — KoreID reference
- Field :72 — `/ACK/REQUEST ACKNOWLEDGMENT`
- Block 3 Tag 108 — UETR present

**PACS.008:**
- `<SttlmMtd>INGA</SttlmMtd>` for cross-border (NOT `BOOK` for internal)
- For non-SEPA source banks (e.g., Standard Bank ZA), must NOT be labeled SEPA
- `<Ctry>` codes correct for debtor/creditor
- `<BICFI>` codes match sender/receiver

**MT910:**
- Receiver BIC in Block 1
- Correct account number in :25 field
- Amount matches in :32A field

**MT199:**
- References beneficiary name, account, UETR
- Settlement type (T+0), GFO protocol, corridor

### 4. Visual PDF Inspection (Recorded)

Open PDFs in Chrome's built-in viewer (`file:///path/to/file.pdf`). Start a screen recording before inspecting.

**Final Pack PDF:**
- Front page: Sender bank header (e.g., "THE STANDARD BANK OF SOUTH AFRICA LIMITED")
- APO flags: CREDITED, RELEASED, SPENDABLE, SETTLEMENT CONFIRMED
- Key info table: KoreID, UETR, TRN, Amount, Settlement, Corridor, GFO
- Deposit slip section: Receiver bank branded (e.g., "NCBA BANK UGANDA LIMITED")
- MT103 section: Monospace format with banking barcode
- PACS.008 section: Full XML rendered
- Digital notarization: 4 signatories (${AccountHolder}, DAO Cooperative, General Benjii, Notary Public)
- Final page: END OF FINAL PACK with summary

**Standalone POP:**
- Sender bank branded header
- Code128 barcode at bottom
- All transaction details correct

**Standalone Deposit Slip:**
- Receiver bank branded header
- Code128 barcode at bottom
- Regulated-by footer (e.g., Bank of Uganda)

**Bank Slip Black Screen:**
- Dark background with green/amber monospace text
- All fields: source bank, destination bank, account, amount, UETR, KoreID, GFO, settlement, corridor, blockchain anchor

### 5. Dual Branding Verification

Payment packs use dual branding:
- **Sender-branded documents**: Final Pack overall, standalone POP → source bank header/footer
- **Receiver-branded documents**: Deposit slip section, standalone deposit slip → beneficiary bank header/footer

Verify each PDF uses the correct bank's branding.

## Known Issues & Tips

- `reportlab` might not be installed in the default Python environment — install with `pip install reportlab`
- Each script run generates a new timestamped directory with fresh UETRs/KoreIDs (uuid4-based)
- Pre-commit hooks may modify SWIFT .txt/.xml files to add trailing newlines — this is expected
- For non-SEPA corridors (e.g., ZA→UG), PACS.008 must use INGA settlement, not SEPA designation
- Black screen PDFs use ReportLab canvas with dark backgrounds — verify colors render correctly in Chrome
- Generator scripts are self-contained Python files at the repo root, named `generate_<bank>_<beneficiary>_<amount>_final_pack.py`

## Devin Secrets Needed

No secrets required. All scripts run locally with no external API calls.
