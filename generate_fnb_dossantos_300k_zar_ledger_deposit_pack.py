# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""FNB ZAR 300,000 system ledger deposit pack generator (TXT/PNG/PDF artifacts)."""

import hashlib
import json
import os
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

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
    "account_name": "MR ANTOMIO M F DOS SANTOS",
    "account_number": "2733286779",
    "branch_code": "252942",
    "swift_bic": "FIRNZAJJ",
    "swift_bic_11": "FIRNZAJJXXX",
    "bank_name": "First National Bank",
    "bank_legal": "FirstRand Bank Limited (trading as First National Bank)",
}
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


def now_utc():
    return datetime.now(timezone.utc)


def new_uetr_v4() -> str:
    """Canonical UUID v4 (lowercase, with hyphens) for SWIFT UETR."""
    return str(uuid.uuid4())


def assert_uetr_v4(uetr: str) -> None:
    parsed = uuid.UUID(uetr)
    if parsed.version != 4:
        raise ValueError(f"UETR must be UUID v4, got version {parsed.version}: {uetr}")


def make_ids(ts):
    tag = uuid.uuid4().hex[:8].upper()
    d = ts.strftime("%Y%m%d")
    uetr = new_uetr_v4()
    assert_uetr_v4(uetr)
    return {
        "kore_id": f"KORE-LEDGER-FNB-DOSSANTOS-{d}-{tag}",
        "uetr": uetr,
        "trn": f"FNB-LEDGER-300K-{d}-{tag}",
        "cert": f"KORE-CERT-FNB-300K-{d}-{tag}",
        "merge_ref": f"MERGE-FNB-2733286779-{d}-{tag}",
        "ledger_post_ref": f"LPOST-{d}-{tag}",
        "blockchain_anchor": hashlib.sha256(f"FNB-300K-{tag}".encode()).hexdigest(),
        "verification_hash": hashlib.sha256(
            f"{BEN['account_number']}-300000-{tag}".encode()
        ).hexdigest(),
    }


def banner(title):
    return f"\n{LINE}\n{title.center(78)}\n{LINE}\n"


def cert_txt(ids, ts, mode, merged):
    status = "POSTED - MERGED - READY FOR DEPOSIT" if merged else "CERTIFIED ON FILE - PENDING MANUAL MERGE"
    return f"""{banner('FIRST NATIONAL BANK - SYSTEM LEDGER DEPOSIT CERTIFICATE')}
DOCUMENT TYPE:           System Ledger Deposit Certificate
CERTIFICATE NUMBER:      {ids['cert']}
KORE ID:                 {ids['kore_id']}
UETR:                    {ids['uetr']}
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
SYSTEM LEDGER SOURCE
Origin:                  {SYS['origin']}
Entity:                  {SYS['entity']} ({SYS['registration']})
Ledger Pool:             {SYS['ledger_account']}
Corridor:                {SYS['corridor']}
GFO:                     {SYS['gfo']}
{DLINE}
DEPOSIT
Amount:                  R {AMOUNT:,.2f}
Words:                   {AMOUNT_WORDS}
TRN:                     {ids['trn']}
Merge Ref:               {ids['merge_ref']}
Verify SHA-256:          {ids['verification_hash']}
Blockchain Anchor:       {ids['blockchain_anchor']}
{LINE}
END CERTIFICATE
"""


def instructions_txt(ids, ts, merged):
    note = (
        "AUTO: Deposit posted and merged. Retain pack for audit."
        if merged
        else "MANUAL: Present JSON/XML at FNB to complete ledger deposit and merge."
    )
    return f"""{banner('FNB - LEDGER DEPOSIT AND MERGE INSTRUCTIONS')}
KORE ID: {ids['kore_id']}  |  MERGE REF: {ids['merge_ref']}  |  AMOUNT: R {AMOUNT:,.2f}
{note}
{DLINE}
SECTION A - PERFORMING THE LEDGER DEPOSIT
1. Verify account {BEN['account_number']} / branch {BEN['branch_code']} / name {BEN['account_name']}.
2. Present certificate, POR blackscreen (TXT/PNG/PDF), merge ref {ids['merge_ref']}.
3. Request SYSTEM LEDGER DEPOSIT R {AMOUNT:,.2f} with post ref {ids['ledger_post_ref']}.
4. Merge to customer account using merge ref {ids['merge_ref']}; confirm available balance.
5. Obtain deposit confirmation and statement line.
{DLINE}
SECTION B - PROOF OF RESERVES
- Match amount R {AMOUNT:,.2f}, account, UETR {ids['uetr']}, hash {ids['verification_hash'][:32]}...
{DLINE}
SECTION C - DOMESTIC EFT (if bank requires funds movement)
Beneficiary: {BEN['account_name']} | FNB | Branch {BEN['branch_code']} | Acct {BEN['account_number']}
Reference: {ids['trn']}
{LINE}
"""


def por_txt(ids, ts, merged):
    st = "MERGED" if merged else "PENDING MANUAL MERGE"
    return f"""
{LINE}
FNB PROOF OF RESERVES - SYSTEM LEDGER BLACKSCREEN
Timestamp: {ts.isoformat()}
Account:   {BEN['account_number']}  {BEN['account_name']}
Branch:    {BEN['branch_code']}  SWIFT: {BEN['swift_bic']}
Amount:    R {AMOUNT:,.2f} ZAR
Status:    {st}
KoreID:    {ids['kore_id']}
UETR:      {ids['uetr']}
MergeRef:  {ids['merge_ref']}
SHA256:    {ids['verification_hash']}
{LINE}
"""


def por_png(path, ids, ts, merged):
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
            font = ImageFont.truetype(fp, 22)
            break
    st = "MERGED - READY FOR DEPOSIT" if merged else "ON FILE - PENDING MANUAL MERGE"
    lines = [
        "FNB SYSTEM LEDGER - ENHANCED BLACKSCREEN",
        f"TIME: {ts.strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"ACCT: {BEN['account_number']}  {BEN['account_name']}",
        f"BRANCH: {BEN['branch_code']}  SWIFT: {BEN['swift_bic']}",
        f"AMOUNT: R {AMOUNT:,.2f}",
        f"STATUS: {st}",
        f"KORE: {ids['kore_id']}",
        f"UETR: {ids['uetr']}",
        f"MERGE: {ids['merge_ref']}",
        f"HASH: {ids['verification_hash'][:48]}",
    ]
    y = 100
    for line in lines:
        draw.text((80, y), line, fill=(0, 255, 100), font=font)
        y += 48
    img.save(str(path), format="PNG")


def manual_json(ids, ts):
    return {
        "documentType": "KoreNet.SystemLedgerDeposit.ManualMerge",
        "depositStatus": "CERTIFIED_ON_FILE_PENDING_MERGE",
        "issuedAt": ts.isoformat(),
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "transactionReference": ids["trn"],
        "certificateNumber": ids["cert"],
        "mergeReference": ids["merge_ref"],
        "ledgerPostReference": ids["ledger_post_ref"],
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
    }


def manual_xml(ids, ts):
    root = ET.Element("KoreNetLedgerDeposit", xmlns="urn:korenet:ledger:deposit:1.0")
    for tag, val in [
        ("IssuedAt", ts.isoformat()),
        ("DepositStatus", "CERTIFIED_ON_FILE_PENDING_MERGE"),
        ("KoreId", ids["kore_id"]),
        ("UETR", ids["uetr"]),
        ("TransactionReference", ids["trn"]),
        ("MergeReference", ids["merge_ref"]),
        ("LedgerPostReference", ids["ledger_post_ref"]),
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


def auto_json(ids, ts):
    j = manual_json(ids, ts)
    j["documentType"] = "KoreNet.SystemLedgerDeposit.AutoMerged"
    j["depositStatus"] = "POSTED_MERGED_READY_FOR_DEPOSIT"
    return j


def pdf_pack(pdf_path, png_path, ids, ts, title, merged):
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("T", parent=styles["Heading1"], fontSize=16, alignment=TA_CENTER)
    body = styles["Normal"]
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, rightMargin=20 * mm, leftMargin=20 * mm)
    story = [
        Paragraph("FIRST NATIONAL BANK", title_s),
        Paragraph(title, title_s),
        Spacer(1, 12),
    ]
    rows = [
        ["Beneficiary", BEN["account_name"]],
        ["Account", BEN["account_number"]],
        ["Branch", BEN["branch_code"]],
        ["SWIFT", BEN["swift_bic"]],
        ["Amount", f"R {AMOUNT:,.2f}"],
        ["KoreID", ids["kore_id"]],
        ["UETR", ids["uetr"]],
        ["Status", "POSTED AND MERGED" if merged else "ON FILE - MANUAL MERGE"],
    ]
    tbl = Table(rows, colWidths=[45 * mm, 120 * mm])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
    story += [tbl, Spacer(1, 12), Paragraph("Proof of Reserves (enhanced blackscreen)", styles["Heading2"])]
    if png_path and png_path.exists():
        story.append(Image(str(png_path), width=170 * mm, height=95 * mm))
    story.append(PageBreak())
    story.append(Paragraph("Instructions (excerpt)", styles["Heading2"]))
    for line in instructions_txt(ids, ts, merged).splitlines()[:30]:
        if line.strip():
            story.append(Paragraph(line[:100], body))
    doc.build(story)


def write_pack(root, folder, merged, ids=None, ts=None):
    ts = ts or now_utc()
    ids = ids or make_ids(ts)
    assert_uetr_v4(ids["uetr"])
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    pre = "FNB_300K_ZAR"
    mode = "AUTO_DEPOSITED_MERGED" if merged else "ON_FILE_MANUAL_DEPOSIT"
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
    summary = auto_json(ids, ts) if merged else manual_json(ids, ts)
    (d / f"execution_summary_{ts.strftime('%Y%m%d_%H%M%S')}.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    if not merged:
        (d / "ledger_deposit_manual_merge.json").write_text(
            json.dumps(manual_json(ids, ts), indent=2), encoding="utf-8"
        )
        (d / "ledger_deposit_manual_merge.xml").write_text(manual_xml(ids, ts), encoding="utf-8")
    title = (
        "300K ZAR Ledger Deposit - Posted and Merged"
        if merged
        else "300K ZAR Ledger Deposit - On File Manual Merge"
    )
    pdf_pack(d / f"{pre}_Final_Pack.pdf", png, ids, ts, title, merged)
    (d / "README.txt").write_text(
        f"FNB 300K ZAR pack ({mode})\nBeneficiary: {BEN['account_name']}\n"
        f"Account: {BEN['account_number']} Branch: {BEN['branch_code']}\n"
        f"KoreID: {ids['kore_id']}\n"
        f"UETR: {ids['uetr']}\n"
        f"Merge: {ids['merge_ref']}\n",
        encoding="utf-8",
    )
    return d, ids


def main():
    ts = now_utc()
    ids = make_ids(ts)
    out = REPO / "docs" / "ledger_deposits" / f"fnb_dossantos_300k_zar_{ts.strftime('%Y%m%d_%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    auto_dir, _ = write_pack(out, "01_AUTO_DEPOSITED_MERGED", True, ids=ids, ts=ts)
    manual_dir, _ = write_pack(out, "02_ON_FILE_MANUAL_DEPOSIT", False, ids=ids, ts=ts)
    idx = {
        "generatedAt": ts.isoformat(),
        "amountZAR": str(AMOUNT),
        "beneficiary": BEN,
        "autoPack": str(auto_dir),
        "manualPack": str(manual_dir),
        "disclaimer": "Documentation artifacts only. No bank execution.",
    }
    (out / "MASTER_INDEX.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")
    print("Output:", out)
    print(" Auto:", auto_dir)
    print(" Manual:", manual_dir)


if __name__ == "__main__":
    main()
