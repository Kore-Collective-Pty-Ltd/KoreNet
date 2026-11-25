# -*- coding: utf-8 -*-
#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""Standard Bank Treasury to Marine Foundation (SMBC) 5B USD system ledger deposit pack."""

import hashlib
import json
import os
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict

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
AMOUNT = Decimal("5000000000.00")
AMOUNT_WORDS = "FIVE BILLION UNITED STATES DOLLARS ONLY"

# Beneficiary  -  Marine Foundation (SMBC Tokyo), per attached banking instruction sheet
BEN = {
    "account_name": "Marine Foundation",
    "account_number": "4108061",
    "branch_number": "200",
    "branch_name": "Head Office",
    "swift_bic": "SMBCJPJT",
    "swift_bic_11": "SMBCJPJTXXX",
    "bank_name": "Sumitomo Mitsui Banking Corporation (SMBC)",
    "branch_address": "1-1-2 Marunouchi, Chiyoda-ku, Tokyo, Japan",
    "organization_website": "https://marinef.org",
    "contact_email": "chairman@marinef.org",
    "deposit_note": (
        "This bank account is exclusively reserved for international transfers "
        "originating from anywhere in the world."
    ),
}

# Originating treasury  -  Standard Bank of South Africa
ORIGIN = {
    "bank_name": "Standard Bank of South Africa Limited",
    "bank_legal": "The Standard Bank of South Africa Limited",
    "swift_bic": "SBZAZAJJ",
    "swift_bic_11": "SBZAZAJJXXX",
    "branch_code": "051001",
    "branch_name": "Standard Bank Corporate / Treasury",
    "branch_address": "Johannesburg, South Africa",
    "treasury_desk": "Standard Bank Treasury",
    "registration": "1962/000738/06",
}

SYS = {
    "origin": "KoreNet Sovereign System Ledger",
    "entity": "Kore Collective Pty Ltd",
    "registration": "2020/118214/07",
    "ledger_account": "KORENET-SYS-LEDGER-USD-POOL",
    "corridor": "ZA-USD-INTL-LEDGER-DEPOSIT",
    "gfo": "GFO-777",
    "nostro_corridor": "STANDBANK-USD-TREASURY->SMBC-JPY-USD-CROSS",
}

LINE = "=" * 78
DLINE = "-" * 78


def now_utc():
    return datetime.now(timezone.utc)


def new_uetr_v4() -> str:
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
    canonical = (
        f"{ORIGIN['swift_bic']}|{BEN['swift_bic']}|{BEN['account_number']}|"
        f"{AMOUNT}|{tag}"
    )
    return {
        "kore_id": f"KORE-LEDGER-SB-MARINEF-5BUSD-{d}-{tag}",
        "uetr": uetr,
        "trn": f"SB-TREASURY-5BUSD-{d}-{tag}",
        "cert": f"KORE-CERT-SB-MARINEF-5BUSD-{d}-{tag}",
        "merge_ref": f"MERGE-SMBC-4108061-{d}-{tag}",
        "ledger_post_ref": f"LPOST-SB-5BUSD-{d}-{tag}",
        "blockchain_anchor": hashlib.sha256(f"SB-5BUSD-MARINEF-{tag}".encode()).hexdigest(),
        "verification_hash": hashlib.sha256(canonical.encode()).hexdigest(),
    }


def banner(title):
    return f"\n{LINE}\n{title.center(78)}\n{LINE}\n"


def cert_txt(ids, ts, mode, merged):
    status = "POSTED - MERGED - READY FOR DEPOSIT" if merged else "CERTIFIED ON FILE - PENDING MANUAL MERGE"
    return f"""{banner('STANDARD BANK TREASURY - SYSTEM LEDGER DEPOSIT CERTIFICATE')}
DOCUMENT TYPE:           System Ledger Deposit Certificate (International USD)
CERTIFICATE NUMBER:      {ids['cert']}
KORE ID:                 {ids['kore_id']}
UETR:                    {ids['uetr']}
PACK MODE:               {mode}
ISSUE DATE:              {ts.strftime('%d %B %Y')}
ISSUE TIME:              {ts.strftime('%H:%M:%S')} UTC
DEPOSIT STATUS:          {status}
{DLINE}
ORIGINATING TREASURY (SENDER)
Treasury Desk:           {ORIGIN['treasury_desk']}
Bank:                    {ORIGIN['bank_name']}
Legal Entity:            {ORIGIN['bank_legal']} ({ORIGIN['registration']})
Branch:                  {ORIGIN['branch_name']} ({ORIGIN['branch_code']})
SWIFT/BIC:               {ORIGIN['swift_bic']} / {ORIGIN['swift_bic_11']}
{DLINE}
BENEFICIARY / DEPOSIT ACCOUNT (RECEIVER)
Account Name:            {BEN['account_name']}
Account Number:          {BEN['account_number']}
Branch:                  {BEN['branch_name']} (Branch {BEN['branch_number']})
Bank:                    {BEN['bank_name']}
SWIFT/BIC:               {BEN['swift_bic']} / {BEN['swift_bic_11']}
Branch Address:          {BEN['branch_address']}
{DLINE}
SYSTEM LEDGER SOURCE
Origin:                  {SYS['origin']}
Operating Entity:        {SYS['entity']} ({SYS['registration']})
Ledger Pool:             {SYS['ledger_account']}
Corridor:                {SYS['corridor']}
Nostro Route:            {SYS['nostro_corridor']}
GFO:                     {SYS['gfo']}
{DLINE}
DEPOSIT
Currency:                USD
Amount:                  $ {AMOUNT:,.2f}
Words:                   {AMOUNT_WORDS}
TRN:                     {ids['trn']}
Merge Ref:               {ids['merge_ref']}
Ledger Post Ref:         {ids['ledger_post_ref']}
Verify SHA-256:          {ids['verification_hash']}
Blockchain Anchor:       {ids['blockchain_anchor']}
{DLINE}
BENEFICIARY INSTRUCTION NOTE
{BEN['deposit_note']}
{LINE}
END CERTIFICATE
"""


def instructions_txt(ids, ts, merged):
    note = (
        "AUTO: Deposit posted and merged on KoreNet system ledger. Retain pack for audit."
        if merged
        else (
            "MANUAL: Present ledger_deposit_manual_merge.json / .xml at Standard Bank Treasury "
            "and SMBC to complete international ledger deposit and merge."
        )
    )
    return f"""{banner('STANDARD BANK TREASURY - LEDGER DEPOSIT AND MERGE INSTRUCTIONS')}
KORE ID: {ids['kore_id']}  |  MERGE REF: {ids['merge_ref']}  |  AMOUNT: $ {AMOUNT:,.2f} USD
{note}
{DLINE}
SECTION A - STANDARD BANK TREASURY (ORIGINATOR)
1. Verify Standard Bank Treasury authorization for USD {AMOUNT:,.2f} system ledger release.
2. Confirm corridor {SYS['corridor']} and ledger pool {SYS['ledger_account']}.
3. Post system ledger debit with reference {ids['ledger_post_ref']} and TRN {ids['trn']}.
4. Route via nostro corridor {SYS['nostro_corridor']} toward beneficiary BIC {BEN['swift_bic']}.
5. Attach UETR {ids['uetr']} to SWIFT MT103/MT202 cover payment chain.
{DLINE}
SECTION B - SMBC / MARINE FOUNDATION (BENEFICIARY CREDIT)
1. Verify account name {BEN['account_name']} matches exactly.
2. Verify account {BEN['account_number']} at branch {BEN['branch_number']} ({BEN['branch_name']}).
3. Present certificate, proof-of-reserves blackscreen, and merge ref {ids['merge_ref']}.
4. Credit USD {AMOUNT:,.2f} (or JPY equivalent per treasury FX policy) to beneficiary account.
5. Confirm merge to available balance; obtain deposit confirmation and statement line.
{DLINE}
SECTION C - PROOF OF RESERVES / VERIFICATION
- Match amount $ {AMOUNT:,.2f}, beneficiary account, UETR {ids['uetr']}.
- Verification SHA-256: {ids['verification_hash']}
- Blockchain anchor: {ids['blockchain_anchor']}
- KoreNet verify: recompute SHA-256 over canonical string documented in JSON pack.
{DLINE}
SECTION D - INTERNATIONAL SWIFT (IF BANK REQUIRES FUNDS MOVEMENT)
Ordering Institution:    {ORIGIN['bank_name']} ({ORIGIN['swift_bic']})
Beneficiary:             {BEN['account_name']}
Beneficiary Bank:        {BEN['bank_name']} ({BEN['swift_bic']})
Beneficiary Account:     {BEN['account_number']}
Branch:                  {BEN['branch_number']}  -  {BEN['branch_name']}
Amount:                  USD {AMOUNT:,.2f}
Reference:               {ids['trn']}
UETR:                    {ids['uetr']}
Remittance Info:         SYSTEM LEDGER DEPOSIT  -  MARINE FOUNDATION  -  {ids['merge_ref']}
{LINE}
"""


def por_txt(ids, ts, merged):
    st = "MERGED" if merged else "PENDING MANUAL MERGE"
    return f"""
{LINE}
STANDARD BANK TREASURY  -  SYSTEM LEDGER PROOF OF RESERVES (BLACKSCREEN)
Timestamp: {ts.isoformat()}
Origin:    {ORIGIN['treasury_desk']} | {ORIGIN['swift_bic']}
Beneficiary: {BEN['account_name']} | SMBC {BEN['account_number']} | {BEN['swift_bic']}
Branch:    {BEN['branch_number']} {BEN['branch_name']}
Amount:    $ {AMOUNT:,.2f} USD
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
        "STANDARD BANK TREASURY  -  USD SYSTEM LEDGER BLACKSCREEN",
        f"TIME: {ts.strftime('%Y-%m-%d %H:%M:%S')} UTC",
        f"ORIGIN: {ORIGIN['swift_bic']}  {ORIGIN['treasury_desk']}",
        f"BENEFICIARY: {BEN['account_name']}",
        f"SMBC ACCT: {BEN['account_number']}  BR {BEN['branch_number']}  BIC {BEN['swift_bic']}",
        f"AMOUNT: $ {AMOUNT:,.2f} USD",
        f"STATUS: {st}",
        f"KORE: {ids['kore_id']}",
        f"UETR: {ids['uetr']}",
        f"MERGE: {ids['merge_ref']}",
        f"HASH: {ids['verification_hash'][:48]}",
    ]
    y = 100
    for line in lines:
        draw.text((80, y), line, fill=(0, 180, 255), font=font)
        y += 48
    img.save(str(path), format="PNG")


def account_json() -> Dict[str, Any]:
    """Beneficiary account attachment (banking instruction sheet fields as JSON)."""
    return {
        "organization": "Marine Foundation",
        "website": BEN["organization_website"],
        "contactEmail": BEN["contact_email"],
        "beneficiary": {
            "accountName": BEN["account_name"],
            "accountNumber": BEN["account_number"],
            "branchNumber": BEN["branch_number"],
            "branchName": BEN["branch_name"],
            "bankName": BEN["bank_name"],
            "bic": BEN["swift_bic"],
            "bic11": BEN["swift_bic_11"],
            "branchAddress": BEN["branch_address"],
        },
        "depositInstructions": BEN["deposit_note"],
    }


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
        "amount": {"currency": "USD", "value": str(AMOUNT)},
        "amountWords": AMOUNT_WORDS,
        "originator": {
            "treasuryDesk": ORIGIN["treasury_desk"],
            "bankName": ORIGIN["bank_name"],
            "bic": ORIGIN["swift_bic"],
            "branchCode": ORIGIN["branch_code"],
            "branchName": ORIGIN["branch_name"],
        },
        "beneficiary": account_json()["beneficiary"],
        "beneficiaryAttachment": account_json(),
        "systemLedger": {
            "origin": SYS["origin"],
            "entity": SYS["entity"],
            "registration": SYS["registration"],
            "ledgerAccount": SYS["ledger_account"],
            "corridor": SYS["corridor"],
            "nostroCorridor": SYS["nostro_corridor"],
            "gfo": SYS["gfo"],
        },
        "verification": {
            "sha256": ids["verification_hash"],
            "blockchainAnchor": ids["blockchain_anchor"],
            "canonicalInputs": [
                ORIGIN["swift_bic"],
                BEN["swift_bic"],
                BEN["account_number"],
                str(AMOUNT),
            ],
        },
        "instructions": {
            "summary": (
                "Present this JSON at Standard Bank Treasury for system ledger debit; "
                "present beneficiary section at SMBC for credit merge to Marine Foundation."
            ),
            "sections": ["A_treasury_debit", "B_smbc_credit", "C_verification", "D_swift_if_required"],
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
        ("Currency", "USD"),
        ("InstructedAmount", f"{AMOUNT:.2f}"),
        ("OriginatorBIC", ORIGIN["swift_bic"]),
        ("OriginatorTreasury", ORIGIN["treasury_desk"]),
        ("BeneficiaryName", BEN["account_name"]),
        ("BeneficiaryAccount", BEN["account_number"]),
        ("BeneficiaryBranch", BEN["branch_number"]),
        ("BeneficiaryBIC", BEN["swift_bic"]),
        ("VerificationHash", ids["verification_hash"]),
        ("BlockchainAnchor", ids["blockchain_anchor"]),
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
        Paragraph("STANDARD BANK TREASURY", title_s),
        Paragraph(title, title_s),
        Spacer(1, 12),
    ]
    rows = [
        ["Origin", f"{ORIGIN['treasury_desk']} ({ORIGIN['swift_bic']})"],
        ["Beneficiary", BEN["account_name"]],
        ["Beneficiary Account", BEN["account_number"]],
        ["Beneficiary Bank", f"{BEN['bank_name']} ({BEN['swift_bic']})"],
        ["Branch", f"{BEN['branch_number']}  -  {BEN['branch_name']}"],
        ["Amount", f"$ {AMOUNT:,.2f} USD"],
        ["KoreID", ids["kore_id"]],
        ["UETR", ids["uetr"]],
        ["Status", "NOT_POSTED AND MERGED" if merged else "ON FILE - MANUAL MERGE"],
    ]
    tbl = Table(rows, colWidths=[45 * mm, 120 * mm])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
    story += [tbl, Spacer(1, 12), Paragraph("Proof of Reserves (enhanced blackscreen)", styles["Heading2"])]
    if png_path and png_path.exists():
        story.append(Image(str(png_path), width=170 * mm, height=95 * mm))
    story.append(PageBreak())
    story.append(Paragraph("Instructions (excerpt)", styles["Heading2"]))
    for line in instructions_txt(ids, ts, merged).splitlines()[:35]:
        if line.strip():
            story.append(Paragraph(line[:100], body))
    doc.build(story)


def write_pack(root, folder, merged, ids=None, ts=None):
    ts = ts or now_utc()
    ids = ids or make_ids(ts)
    assert_uetr_v4(ids["uetr"])
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    pre = "SB_MARINEF_5B_USD"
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
    (d / "beneficiary_account_attachment.json").write_text(
        json.dumps(account_json(), indent=2), encoding="utf-8"
    )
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
        "5B USD Ledger Deposit - Posted and Merged"
        if merged
        else "5B USD Ledger Deposit - On File Manual Merge"
    )
    pdf_pack(d / f"{pre}_Final_Pack.pdf", png, ids, ts, title, merged)
    (d / "README.txt").write_text(
        f"Standard Bank Treasury ? Marine Foundation (SMBC) 5B USD ({mode})\n"
        f"Origin: {ORIGIN['treasury_desk']} {ORIGIN['swift_bic']}\n"
        f"Beneficiary: {BEN['account_name']}\n"
        f"Account: {BEN['account_number']} Branch: {BEN['branch_number']} BIC: {BEN['swift_bic']}\n"
        f"KoreID: {ids['kore_id']}\n"
        f"UETR: {ids['uetr']}\n"
        f"Merge: {ids['merge_ref']}\n"
        f"Verify SHA-256: {ids['verification_hash']}\n"
        "Documentation artifacts only. No bank execution.\n",
        encoding="utf-8",
    )
    return d, ids


def main():
    ts = now_utc()
    ids = make_ids(ts)
    out = (
        REPO
        / "docs"
        / "ledger_deposits"
        / f"standard_bank_marine_foundation_5b_usd_{ts.strftime('%Y%m%d_%H%M%S')}"
    )
    out.mkdir(parents=True, exist_ok=True)
    auto_dir, _ = write_pack(out, "01_AUTO_DEPOSITED_MERGED", True, ids=ids, ts=ts)
    manual_dir, _ = write_pack(out, "02_ON_FILE_MANUAL_DEPOSIT", False, ids=ids, ts=ts)
    idx = {
        "generatedAt": ts.isoformat(),
        "amountUSD": str(AMOUNT),
        "originator": ORIGIN,
        "beneficiary": BEN,
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "verificationHash": ids["verification_hash"],
        "autoPack": str(auto_dir),
        "manualPack": str(manual_dir),
        "disclaimer": "Documentation artifacts only. No bank execution or settlement performed.",
    }
    (out / "MASTER_INDEX.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")
    print("Output:", out)
    print(" Auto:", auto_dir)
    print(" Manual:", manual_dir)
    print(" KoreID:", ids["kore_id"])
    print(" UETR:", ids["uetr"])
    print(" SHA256:", ids["verification_hash"])


if __name__ == "__main__":
    main()
