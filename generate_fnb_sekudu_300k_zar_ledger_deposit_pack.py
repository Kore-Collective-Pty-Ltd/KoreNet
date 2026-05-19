# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB ZAR 300,000 - Comprehensive INTERNAL ledger deposit pack (Daniel Sekudu).

Produces:
  00_INTERNAL_VERIFIABLE/   ledger.csv, manifest.json, verification.md, runbook.md
  01_SYSTEM_LEDGER_READY/   KoreNet internal certificate, POR, PDF (pending bank evidence)
  02_ON_FILE_MANUAL_DEPOSIT/ manual merge JSON/XML + mirror artifacts
  MASTER_INDEX.json

NOT bank proof: no fabricated POP, MT103, or bank confirmation text.
KoreNet KoreID/UETR are internal correlation IDs only.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

try:
    from PIL import Image as PILImage
    from PIL import ImageDraw, ImageFont

    PIL_OK = True
except ImportError:
    PIL_OK = False

REPO = Path(__file__).resolve().parent
AMOUNT = Decimal("300000.00")
AMOUNT_WORDS = "THREE HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY"
BEN = {
    "account_name": "Daniel Sekudu",
    "account_number": "63068325498",
    "account_masked": "****5498",
    "branch_code": "PENDING_CONFIRMATION",
    "swift_bic": "FIRNZAJJ",
    "swift_bic_11": "FIRNZAJJXXX",
    "bank_name": "First National Bank",
    "bank_legal": "FirstRand Bank Limited (trading as First National Bank)",
}
BANK_REFERENCE = "Kore Collective for ledger beneficiary"
SYS = {
    "origin": "KoreNet Sovereign System Ledger",
    "entity": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "ledger_account": "KORENET-SYS-LEDGER-ZAR-POOL",
    "corridor": "ZA-DOMESTIC-LEDGER-DEPOSIT",
    "gfo": "GFO-777",
}
LINE = "=" * 78
DLINE = "-" * 78
DISCLAIMER = (
    "INTERNAL KORENET LEDGER PACK ONLY. Not a bank deposit slip, POP, or SWIFT confirmation. "
    "Bank POP and statement line required before external verification."
)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_uetr_v4() -> str:
    return str(uuid.uuid4())


def assert_uetr_v4(uetr: str) -> None:
    if uuid.UUID(uetr).version != 4:
        raise ValueError(f"UETR must be UUID v4: {uetr}")


def make_ids(ts: datetime) -> Dict[str, str]:
    tag = uuid.uuid4().hex[:8].upper()
    d = ts.strftime("%Y%m%d")
    uetr = new_uetr_v4()
    assert_uetr_v4(uetr)
    return {
        "entry_id": f"INT-LED-{d}-{tag}",
        "kore_id": f"KORE-LEDGER-FNB-SEKUDU-{d}-{tag}",
        "uetr": uetr,
        "trn": f"FNB-LEDGER-300K-SEKUDU-{d}-{tag}",
        "cert": f"KORE-CERT-FNB-SEKUDU-300K-{d}-{tag}",
        "merge_ref": f"MERGE-FNB-{BEN['account_number'][-6:]}-{d}-{tag}",
        "ledger_post_ref": f"LPOST-SEKUDU-{d}-{tag}",
        "blockchain_anchor": hashlib.sha256(f"FNB-SEKUDU-300K-{tag}".encode()).hexdigest(),
        "verification_hash": hashlib.sha256(
            f"{BEN['account_number']}-300000-{BANK_REFERENCE}-{tag}".encode()
        ).hexdigest(),
    }


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def banner(title: str) -> str:
    return f"\n{LINE}\n{title.center(78)}\n{LINE}\n"


def cert_txt(ids: Dict[str, str], ts: datetime, mode: str, merged: bool) -> str:
    if merged:
        status = "INTERNAL POSTED - MERGED (KORENET)"
    else:
        status = "INTERNAL CERTIFIED ON FILE - PENDING BANK EVIDENCE"
    return f"""{banner('FNB - INTERNAL SYSTEM LEDGER DEPOSIT CERTIFICATE')}
{DISCLAIMER}
DOCUMENT TYPE:           Internal System Ledger Deposit Certificate (KoreNet)
CERTIFICATE NUMBER:      {ids['cert']}
LEDGER ENTRY ID:         {ids['entry_id']}
KORE ID:                 {ids['kore_id']}
UETR (internal):         {ids['uetr']}
PACK MODE:               {mode}
ISSUE DATE:              {ts.strftime('%d %B %Y')}
ISSUE TIME:              {ts.strftime('%H:%M:%S')} UTC
DEPOSIT STATUS:          {status}
{DLINE}
BENEFICIARY / DEPOSIT ACCOUNT
Account Holder:          {BEN['account_name']}
Account Number:          {BEN['account_number']}
Branch Code:             {BEN['branch_code']}
Bank:                    {BEN['bank_name']}
SWIFT/BIC:               {BEN['swift_bic']} / {BEN['swift_bic_11']}
{DLINE}
BANK REFERENCE (operator supplied)
Reference:               {BANK_REFERENCE}
{DLINE}
SYSTEM LEDGER SOURCE
Origin:                  {SYS['origin']}
Entity:                  {SYS['entity']} ({SYS['registration']})
Ledger Pool:             {SYS['ledger_account']}
Corridor:                {SYS['corridor']}
GFO:                     {SYS['gfo']}
{DLINE}
DEPOSIT INSTRUCTION
Amount:                  R {AMOUNT:,.2f}
Words:                   {AMOUNT_WORDS}
Internal TRN:            {ids['trn']}
Merge Ref:               {ids['merge_ref']}
Verify SHA-256:          {ids['verification_hash']}
Blockchain Anchor:       {ids['blockchain_anchor']}
{DLINE}
BANK EVIDENCE REQUIRED BEFORE EXTERNAL USE
- Official POP / deposit receipt (filename to be recorded)
- Bank statement line (date + description as shown by bank)
{LINE}
END CERTIFICATE
"""


def instructions_txt(ids: Dict[str, str], ts: datetime, merged: bool) -> str:
    note = (
        "INTERNAL: KoreNet ledger merge recorded. Attach bank POP/statement to verifiable pack."
        if merged
        else "MANUAL: Present JSON/XML at FNB only after internal approval; attach bank POP when available."
    )
    return f"""{banner('FNB - INTERNAL LEDGER DEPOSIT AND MERGE INSTRUCTIONS')}
{DISCLAIMER}
KORE ID: {ids['kore_id']}  |  ENTRY: {ids['entry_id']}
MERGE REF: {ids['merge_ref']}  |  AMOUNT: R {AMOUNT:,.2f}
BANK REF: {BANK_REFERENCE}
{note}
{DLINE}
SECTION A - INTERNAL LEDGER DEPOSIT
1. Verify beneficiary {BEN['account_name']} / FNB account ending {BEN['account_masked']}.
2. Confirm bank reference matches: {BANK_REFERENCE}
3. Present internal certificate and merge ref {ids['merge_ref']} (not a bank POP).
4. Request system ledger credit R {AMOUNT:,.2f}; post ref {ids['ledger_post_ref']}.
5. Obtain and file official bank POP + statement line; append to 00_INTERNAL_VERIFIABLE.
{DLINE}
SECTION B - PROOF OF RESERVES (INTERNAL BLACKSCREEN)
Internal hash {ids['verification_hash'][:32]}... UETR {ids['uetr']}
{DLINE}
SECTION C - EFT NARRATIVE (if bank movement required)
Reference text: {BANK_REFERENCE}
Internal TRN: {ids['trn']}
{LINE}
"""


def por_txt(ids: Dict[str, str], ts: datetime, merged: bool) -> str:
    st = "INTERNAL MERGED" if merged else "ON FILE - PENDING BANK EVIDENCE"
    return f"""
{LINE}
FNB INTERNAL PROOF OF RESERVES - SYSTEM LEDGER BLACKSCREEN
{DISCLAIMER}
Timestamp: {ts.isoformat()}
Account:   {BEN['account_number']}  {BEN['account_name']} ({BEN['account_masked']})
Branch:    {BEN['branch_code']}  SWIFT: {BEN['swift_bic']}
Amount:    R {AMOUNT:,.2f} ZAR
Bank Ref:  {BANK_REFERENCE}
Status:    {st}
Entry:     {ids['entry_id']}
KoreID:    {ids['kore_id']}
UETR:      {ids['uetr']}
MergeRef:  {ids['merge_ref']}
SHA256:    {ids['verification_hash']}
{LINE}
"""


def por_png(path: Path, ids: Dict[str, str], ts: datetime, merged: bool) -> None:
    if not PIL_OK:
        return
    w, h = 2560, 1440
    img = PILImage.new("RGB", (w, h), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    for fp in (
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        if os.path.exists(fp):
            font = ImageFont.truetype(fp, 20)
            break
    st = "INTERNAL MERGED" if merged else "PENDING BANK EVIDENCE"
    lines = [
        "FNB INTERNAL SYSTEM LEDGER - BLACKSCREEN",
        "NOT BANK PROOF",
        f"TIME: {ts.strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"ACCT: {BEN['account_masked']}  {BEN['account_name']}",
        f"AMOUNT: R {AMOUNT:,.2f}",
        f"BANK REF: {BANK_REFERENCE[:50]}",
        f"STATUS: {st}",
        f"ENTRY: {ids['entry_id']}",
        f"KORE: {ids['kore_id']}",
        f"HASH: {ids['verification_hash'][:48]}",
    ]
    y = 80
    for line in lines:
        draw.text((60, y), line, fill=(0, 255, 100), font=font)
        y += 44
    img.save(str(path), format="PNG")


def manual_json(ids: Dict[str, str], ts: datetime) -> Dict[str, Any]:
    return {
        "documentType": "KoreNet.SystemLedgerDeposit.ManualMerge",
        "depositStatus": "CERTIFIED_ON_FILE_PENDING_BANK_EVIDENCE",
        "disclaimer": DISCLAIMER,
        "issuedAt": ts.isoformat(),
        "entryId": ids["entry_id"],
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "transactionReference": ids["trn"],
        "certificateNumber": ids["cert"],
        "mergeReference": ids["merge_ref"],
        "ledgerPostReference": ids["ledger_post_ref"],
        "bankReference": BANK_REFERENCE,
        "amount": {"currency": "ZAR", "value": str(AMOUNT)},
        "beneficiary": {
            "name": BEN["account_name"],
            "accountNumber": BEN["account_number"],
            "branchCode": BEN["branch_code"],
            "bankName": BEN["bank_name"],
            "bic": BEN["swift_bic"],
        },
        "verification": {
            "sha256": ids["verification_hash"],
            "blockchainAnchor": ids["blockchain_anchor"],
        },
        "bankEvidence": {
            "popFilenames": [],
            "statementLineRef": "",
            "status": "MISSING",
        },
    }


def manual_xml(ids: Dict[str, str], ts: datetime) -> str:
    root = ET.Element("KoreNetLedgerDeposit", xmlns="urn:korenet:ledger:deposit:1.0")
    for tag, val in [
        ("IssuedAt", ts.isoformat()),
        ("DepositStatus", "CERTIFIED_ON_FILE_PENDING_BANK_EVIDENCE"),
        ("EntryId", ids["entry_id"]),
        ("KoreId", ids["kore_id"]),
        ("UETR", ids["uetr"]),
        ("TransactionReference", ids["trn"]),
        ("MergeReference", ids["merge_ref"]),
        ("BankReference", BANK_REFERENCE),
        ("InstructedAmount", f"{AMOUNT:.2f}"),
        ("BeneficiaryName", BEN["account_name"]),
        ("BeneficiaryAccount", BEN["account_number"]),
        ("BranchCode", BEN["branch_code"]),
        ("BIC", BEN["swift_bic"]),
        ("VerificationHash", ids["verification_hash"]),
    ]:
        ET.SubElement(root, tag).text = val
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")


def ledger_csv_row(ids: Dict[str, str], ts: datetime) -> Tuple[str, str]:
    canonical = "|".join(
        [
            ids["entry_id"],
            ts.isoformat(),
            "CREDIT",
            str(AMOUNT),
            "ZAR",
            BEN["account_name"],
            BEN["bank_name"],
            BEN["account_number"],
            "UNSPECIFIED",
            "UNSPECIFIED",
            "UNSPECIFIED",
            BANK_REFERENCE,
            "",
            "",
            "PENDING_BANK_EVIDENCE",
        ]
    )
    row_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    header = (
        "entry_id,recorded_at_utc,entry_type,amount,currency,beneficiary_name,"
        "beneficiary_bank,beneficiary_account,beneficiary_account_masked,method,"
        "payment_purpose,internal_approval_ref,bank_reference,bank_pop_filenames,"
        "bank_statement_line_ref,evidence_status,row_sha256"
    )
    row = (
        f'{ids["entry_id"]},{ts.isoformat()},CREDIT,{AMOUNT},ZAR,{BEN["account_name"]},'
        f'{BEN["bank_name"]},{BEN["account_number"]},{BEN["account_masked"]},'
        f'UNSPECIFIED,UNSPECIFIED,UNSPECIFIED,"{BANK_REFERENCE}",,,'
        f"PENDING_BANK_EVIDENCE,{row_hash}"
    )
    return header + "\n" + row + "\n", row_hash


def write_verifiable_pack(root: Path, ids: Dict[str, str], ts: datetime) -> Path:
    d = root / "00_INTERNAL_VERIFIABLE"
    d.mkdir(parents=True, exist_ok=True)
    csv_body, row_hash = ledger_csv_row(ids, ts)
    (d / "ledger.csv").write_text(csv_body, encoding="utf-8")

    verification = f"""# Verification - FNB ZAR 300k (Daniel Sekudu)

## Pack type: INTERNAL VERIFIABLE LEDGER

{DISCLAIMER}

### Verify row hash
Canonical pipe fields: see `runbook.md`. Expected `row_sha256`: `{row_hash}`

### Verify files
Recompute SHA-256 of each file; compare to `manifest.json`.

### Bank evidence (required)
| Item | Status |
|------|--------|
| POP / receipt | MISSING |
| Statement line | MISSING |
| Method | UNSPECIFIED |
| Approval ref | UNSPECIFIED |

### Bank reference on file
`{BANK_REFERENCE}`

### Signature (optional)
Operator name / role / date / PGP fingerprint
"""
    runbook = f"""# Runbook - Comprehensive Internal Ledger Deposit Pack

1. Generate pack via `generate_fnb_sekudu_300k_zar_ledger_deposit_pack.py`
2. Never edit `ledger.csv` in place; append correction rows only
3. File bank POP under `00_INTERNAL_VERIFIABLE/evidence/` when received
4. Update manifest hashes after any append
5. Do not treat KoreID/UETR as bank SWIFT fields

Beneficiary: {BEN['account_name']} | FNB | {BEN['account_masked']}
Amount: R {AMOUNT:,.2f}
Bank ref: {BANK_REFERENCE}
"""
    (d / "verification.md").write_text(verification, encoding="utf-8")
    (d / "runbook.md").write_text(runbook, encoding="utf-8")
    evidence_dir = d / "evidence"
    evidence_dir.mkdir(exist_ok=True)
    (evidence_dir / "README.txt").write_text(
        "Place official bank POP and statement exports here. Do not fabricate filenames.\n",
        encoding="utf-8",
    )

    files_meta = []
    for rel in ["ledger.csv", "verification.md", "runbook.md", "evidence/README.txt"]:
        p = d / rel
        files_meta.append({"name": rel.replace("\\", "/"), "sha256": sha256_file(p)})

    manifest: Dict[str, Any] = {
        "pack_id": f"fnb_sekudu_300k_zar_{ts.strftime('%Y%m%d_%H%M%S')}",
        "pack_type": "INTERNAL_VERIFIABLE_LEDGER",
        "generated_at_utc": ts.isoformat(),
        "bank_evidence_status": "MISSING_POP_AND_STATEMENT",
        "disclaimer": DISCLAIMER,
        "entry_id": ids["entry_id"],
        "kore_id": ids["kore_id"],
        "uetr": ids["uetr"],
        "row_sha256": row_hash,
        "bank_reference": BANK_REFERENCE,
        "beneficiary": {
            "name": BEN["account_name"],
            "bank": BEN["bank_name"],
            "account_masked": BEN["account_masked"],
        },
        "amount": {"value": str(AMOUNT), "currency": "ZAR"},
        "files": files_meta,
    }
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["files"].append(
        {"name": "manifest.json", "sha256": sha256_file(d / "manifest.json")}
    )
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return d


def pdf_pack(
    pdf_path: Path, png_path: Path, ids: Dict[str, str], ts: datetime, title: str, merged: bool
) -> None:
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontSize=14, alignment=TA_CENTER)
    body = styles["Normal"]
    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4, rightMargin=18 * mm, leftMargin=18 * mm
    )
    story = [
        Paragraph("INTERNAL - NOT BANK PROOF", title_s),
        Paragraph("FIRST NATIONAL BANK", title_s),
        Paragraph(title, title_s),
        Spacer(1, 8),
        Paragraph(DISCLAIMER, body),
        Spacer(1, 12),
    ]
    rows = [
        ["Beneficiary", BEN["account_name"]],
        ["Account", f"{BEN['account_number']} ({BEN['account_masked']})"],
        ["Branch", BEN["branch_code"]],
        ["SWIFT", BEN["swift_bic"]],
        ["Amount", f"R {AMOUNT:,.2f}"],
        ["Bank ref", BANK_REFERENCE],
        ["Entry ID", ids["entry_id"]],
        ["KoreID", ids["kore_id"]],
        ["Status", "INTERNAL MERGED" if merged else "PENDING BANK EVIDENCE"],
    ]
    tbl = Table(rows, colWidths=[42 * mm, 125 * mm])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
    story += [tbl, Spacer(1, 12)]
    if png_path.exists():
        story.append(Paragraph("Internal blackscreen", styles["Heading2"]))
        story.append(Image(str(png_path), width=170 * mm, height=95 * mm))
    story.append(PageBreak())
    story.append(Paragraph("Instructions (excerpt)", styles["Heading2"]))
    for line in instructions_txt(ids, ts, merged).splitlines()[:28]:
        if line.strip():
            story.append(Paragraph(line[:110], body))
    doc.build(story)


def write_artifact_pack(
    root: Path, folder: str, merged: bool, ids: Dict[str, str], ts: datetime
) -> Path:
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    pre = "FNB_300K_ZAR_SEKUDU"
    mode = "SYSTEM_LEDGER_READY" if merged else "ON_FILE_MANUAL_DEPOSIT"
    (d / f"{pre}_Ledger_Deposit_Certificate.txt").write_text(
        cert_txt(ids, ts, mode, merged), encoding="utf-8"
    )
    (d / f"{pre}_Deposit_and_Merge_Instructions.txt").write_text(
        instructions_txt(ids, ts, merged), encoding="utf-8"
    )
    (d / f"{pre}_Proof_of_Reserves_Blackscreen.txt").write_text(
        por_txt(ids, ts, merged), encoding="utf-8"
    )
    png = d / f"{pre}_Proof_of_Reserves_Blackscreen_Enhanced.png"
    por_png(png, ids, ts, merged)
    summary = manual_json(ids, ts)
    if merged:
        summary["depositStatus"] = "INTERNAL_POSTED_MERGED_KORENET"
    (d / f"execution_summary_{ts.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    if not merged:
        (d / "ledger_deposit_manual_merge.json").write_text(
            json.dumps(manual_json(ids, ts), indent=2), encoding="utf-8"
        )
        (d / "ledger_deposit_manual_merge.xml").write_text(
            manual_xml(ids, ts), encoding="utf-8"
        )
    title = (
        "300K ZAR Internal Ledger - System Ready"
        if merged
        else "300K ZAR Internal Ledger - Manual Merge On File"
    )
    pdf_pack(d / f"{pre}_Final_Pack.pdf", png, ids, ts, title, merged)
    (d / "README.txt").write_text(
        f"FNB 300K ZAR comprehensive pack ({mode})\n"
        f"Beneficiary: {BEN['account_name']}\n"
        f"Account: {BEN['account_masked']} (full in secure store)\n"
        f"Bank ref: {BANK_REFERENCE}\n"
        f"Entry: {ids['entry_id']}\n"
        f"KoreID: {ids['kore_id']}\n"
        f"UETR: {ids['uetr']}\n"
        f"{DISCLAIMER}\n",
        encoding="utf-8",
    )
    return d


def build_master_manifest(root: Path) -> None:
    all_files: List[Dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.name != "PACK_MANIFEST.json":
            rel = str(path.relative_to(root)).replace("\\", "/")
            all_files.append({"path": rel, "sha256": sha256_file(path)})
    (root / "PACK_MANIFEST.json").write_text(
        json.dumps({"files": all_files, "file_count": len(all_files)}, indent=2),
        encoding="utf-8",
    )


def main() -> None:
    ts = now_utc()
    ids = make_ids(ts)
    out = REPO / "docs" / "ledger_deposits" / f"fnb_sekudu_300k_zar_{ts.strftime('%Y%m%d_%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    ver_dir = write_verifiable_pack(out, ids, ts)
    ready_dir = write_artifact_pack(out, "01_SYSTEM_LEDGER_READY", True, ids=ids, ts=ts)
    manual_dir = write_artifact_pack(out, "02_ON_FILE_MANUAL_DEPOSIT", False, ids=ids, ts=ts)

    idx = {
        "generatedAt": ts.isoformat(),
        "correlationId": str(uuid.uuid4()),
        "packType": "COMPREHENSIVE_INTERNAL_LEDGER_DEPOSIT",
        "disclaimer": DISCLAIMER,
        "amountZAR": str(AMOUNT),
        "bankReference": BANK_REFERENCE,
        "beneficiary": {**BEN, "account_number_full": BEN["account_number"]},
        "entryId": ids["entry_id"],
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "bankEvidenceStatus": "MISSING_POP_AND_STATEMENT",
        "verifiablePack": str(ver_dir),
        "systemLedgerReadyPack": str(ready_dir),
        "manualPack": str(manual_dir),
    }
    (out / "MASTER_INDEX.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")
    build_master_manifest(out)

    print("Output:", out)
    print(" Verifiable:", ver_dir)
    print(" Ready:", ready_dir)
    print(" Manual:", manual_dir)
    print(" KoreID:", ids["kore_id"])
    print(" Entry:", ids["entry_id"])


if __name__ == "__main__":
    main()
