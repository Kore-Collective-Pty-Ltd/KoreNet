# -*- coding: utf-8 -*-
"""Generate internal ledger pack - no bank proof fabrication."""
import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "zar_300k_sekudu_fnb_20260519"
ROOT.mkdir(parents=True, exist_ok=True)

AMOUNT = "300000.00"
CURRENCY = "ZAR"
BEN_NAME = "Daniel Sekudu"
BEN_BANK = "FNB"
BEN_ACCOUNT = "63068325498"
BEN_ACCOUNT_MASKED = "****5498"
BANK_REF = "Kore Collective for ledger beneficiary"
METHOD = "UNSPECIFIED"
PURPOSE = "UNSPECIFIED"
APPROVAL_REF = "UNSPECIFIED"
POP_FILES = ""
STMT_REF = ""

entry_id = f"INT-LED-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
ts = datetime.now(timezone.utc).isoformat()

canonical = "|".join(
    [
        entry_id,
        ts,
        "CREDIT",
        AMOUNT,
        CURRENCY,
        BEN_NAME,
        BEN_BANK,
        BEN_ACCOUNT,
        METHOD,
        PURPOSE,
        APPROVAL_REF,
        BANK_REF,
        POP_FILES,
        STMT_REF,
        "PENDING_BANK_EVIDENCE",
    ]
)
row_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

csv_header = (
    "entry_id,recorded_at_utc,entry_type,amount,currency,beneficiary_name,"
    "beneficiary_bank,beneficiary_account,beneficiary_account_masked,method,"
    "payment_purpose,internal_approval_ref,bank_reference,bank_pop_filenames,"
    "bank_statement_line_ref,evidence_status,row_sha256"
)
csv_row = (
    f'{entry_id},{ts},CREDIT,{AMOUNT},{CURRENCY},{BEN_NAME},{BEN_BANK},'
    f'{BEN_ACCOUNT},{BEN_ACCOUNT_MASKED},{METHOD},{PURPOSE},{APPROVAL_REF},'
    f'"{BANK_REF}",{POP_FILES},{STMT_REF},PENDING_BANK_EVIDENCE,{row_hash}'
)
(ROOT / "ledger.csv").write_text(csv_header + "\n" + csv_row + "\n", encoding="utf-8")

verification_md = """# Verification - Internal ZAR 300k Ledger Pack (Daniel Sekudu / FNB)

## Status: BANK EVIDENCE INCOMPLETE

This pack is an **internal append-only ledger record** only. It is **not** bank proof.

### Verifiable today

1. Row integrity: recompute SHA-256 per `runbook.md` canonical string; compare to `row_sha256`.
2. File integrity: SHA-256 each file; compare to `manifest.json`.

### NOT verifiable yet

| Evidence | Status |
|----------|--------|
| Bank POP / deposit receipt | **MISSING** |
| Bank statement line | **MISSING** |
| Method | **UNSPECIFIED** |
| Payment purpose | **UNSPECIFIED** |
| Internal approval ref | **UNSPECIFIED** |

### Cross-check when evidence arrives

1. Amount = ZAR 300,000.00
2. Payee = Daniel Sekudu (FNB formatting allowed)
3. Account ends in **5498**
4. Reference matches: Kore Collective for ledger beneficiary
5. New append row only; new manifest version

### Signature (optional)

Name / Role / Date / PGP fingerprint
"""

runbook_md = """# Runbook - Internal Ledger Pack (ZAR 300k)

## Controls

- Append-only ledger.csv
- No fabricated UETR, TRN, MT, or POP text
- Treasury attaches bank evidence; ops records ledger row

## Intake (partial)

- ZAR 300,000.00 credit
- Daniel Sekudu, FNB, account ****5498
- Bank ref: Kore Collective for ledger beneficiary

## Blocked

POP filename(s) and statement line required before external verification.

## Canonical hash fields (pipe-delimited)

entry_id|recorded_at_utc|entry_type|amount|currency|beneficiary_name|beneficiary_bank|beneficiary_account|method|payment_purpose|internal_approval_ref|bank_reference|bank_pop_filenames|bank_statement_line_ref|evidence_status
"""

(ROOT / "verification.md").write_text(verification_md, encoding="utf-8")
(ROOT / "runbook.md").write_text(runbook_md, encoding="utf-8")

file_hashes = []
for name in ["ledger.csv", "verification.md", "runbook.md"]:
    h = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    file_hashes.append({"name": name, "sha256": h})

manifest = {
    "pack_id": "zar_300k_sekudu_fnb_internal_20260519",
    "pack_type": "INTERNAL_LEDGER_ONLY",
    "generated_at_utc": ts,
    "bank_evidence_status": "MISSING_POP_AND_STATEMENT",
    "amount": {"value": AMOUNT, "currency": CURRENCY},
    "beneficiary": {
        "name": BEN_NAME,
        "bank": BEN_BANK,
        "account_masked": BEN_ACCOUNT_MASKED,
    },
    "bank_reference": BANK_REF,
    "entry_id": entry_id,
    "row_sha256": row_hash,
    "files": file_hashes,
}
(ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
mh = hashlib.sha256((ROOT / "manifest.json").read_bytes()).hexdigest()
manifest["files"].append({"name": "manifest.json", "sha256": mh})
(ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(entry_id)
print(row_hash)
