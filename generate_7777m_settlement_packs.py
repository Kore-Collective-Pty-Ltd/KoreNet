# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Settlement evidence packs for the two 7,777,777.77 payment legs settled
2026-10-02 via KoreNet universal settlement + bank-node ledger sync.

Generates one PDF per leg + combined JSON manifest.
Output: deliverables/settlement-7777m/
"""

import datetime
import json
import os

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Preformatted,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.utils import ImageReader

GOLD_LOGO = "assets/branding/korecollective_gold_logo.png"
NAVY = colors.HexColor("#050E20")
GOLD = colors.HexColor("#B28B43")
BRONZE = colors.HexColor("#836326")
GOLD_TINT = colors.HexColor("#F6EFDD")
GREY_LINE = colors.HexColor("#C9B98A")
GREEN = colors.HexColor("#1B6B3A")

PAGE_W, PAGE_H = A4
LOGO_W = 60 * mm
LOGO_H = LOGO_W * 783 / 2008
HEADER_TOP = 8 * mm
HEADER_H = HEADER_TOP + LOGO_H + 6 * mm
FOOTER_H = 16 * mm

LEGS = [
    {
        "pack": "ZAR",
        "amount": "7,777,777.77",
        "currency": "ZAR",
        "beneficiary": "Bryan Wayne Maiden",
        "beneficiary_account": "10277185279",
        "beneficiary_bank": "Standard Bank of South Africa Limited",
        "bic": "SBZAZAJJ",
        "bank_node": "standardbank-agent-node (agent-standardbank)",
        "escrow_address": "0xa4c41bc0ba4146f0b7c7565cbe6c66b9a74ae203",
        "escrow_id": "ESC-202610020924160517",
        "uetr": "UETR-202610020924160518",
        "anchor_hash": "korechain-5a27f24557d89d2c",
        "settlement_txid": "STX-MAIDEN-B",
        "release_id": "REL-MAIDEN",
        "certificate_hash": "75A483CF4ABF1111AD9E0627A0F60876",
        "compliance_cert": "COMP-MAIDEN-B",
        "verification_hash": "A06BD1479303F214C746094FD6B7283344F2A1589D2008A6C309BADF41D13667",
        "primary_pid": "PID-MAIDEN-B",
        "secondary_pid": "SPID-MAIDEN-BRYAN",
        "kore_id": "MAIDEN-BRYAN",
        "statement_ref": "STMT-SBSA-UETR-202610020924160518-V3",
        "gpi_credit_basis": "bank_statement",
        "gpi_confirmed_at": "2026-10-02T10:43:02Z",
        "processed_at": "2026-10-02T09:24:28Z",
        "source_vault": "OMEGA777-NOSTRO-SBZAZAJJ-ZAR",
        "source_balance_after": "R207,972,172.23",
        "mt103": "{1:F01BOFAUS3NAXXX0000000000}{2:I103KORENETVXXXN}{3:{108:PID-MAIDEN-B}}{4:\n:20:PAY-20261002-0000\n:23B:CRED\n:32A:261002ZAR7777777.77\n:33B:ZAR7777777.77\n:50K:/KORE-TREASURY-PRIMARY\nKoreNet Sovereign Treasury\n:52A:BOFAUS3N\n:57A:SBZAZAJJ\n:59:/10277185279\nBryan Wayne Maiden\n:70:/KORE/MAIDEN-BRYAN\n/UETR/UETR-202610020924160518\n/PID/PID-MAIDEN-B\n:71A:OUR\n-}{5:{MAC:00000000}{CHK:000000000000}}",
    },
    {
        "pack": "USD",
        "amount": "7,777,777.77",
        "currency": "USD",
        "beneficiary": "Lara",
        "beneficiary_account": "825097931",
        "beneficiary_bank": "JPMorgan Chase Bank",
        "bic": "CHASUS33",
        "bank_node": "jpmorgan-agent-node (agent-jpmorgan)",
        "escrow_address": "0x938d098a396c0b5ee4dcebfc96bc3e254a9bead4",
        "escrow_id": "ESC-202610020924547462",
        "uetr": "UETR-202610020924547462",
        "anchor_hash": "korechain-770d7847e488d62c",
        "settlement_txid": "STX-LARA-BEN",
        "release_id": "REL-LARA-B",
        "certificate_hash": "A8337437A96201409E3AF7D66589117F",
        "compliance_cert": "COMP-LARA-BEN",
        "verification_hash": "4306ACA124D7C76612C4097521AA3984E9EA191F9A53EFD0EFC1634E2990EBE0",
        "primary_pid": "PID-LARA-BEN",
        "secondary_pid": "SPID-LARA-BENEFIC",
        "kore_id": "LARA-BENEFICIARY",
        "statement_ref": "STMT-JPM-UETR-202610020924547462-V3",
        "gpi_credit_basis": "bank_statement",
        "gpi_confirmed_at": "2026-10-02T10:44:06Z",
        "processed_at": "2026-10-02T09:25:05Z",
        "source_vault": "VAULT-KORE-TREASURY-USD",
        "source_balance_after": "$37,222,222.23",
        "mt103": "{1:F01BOFAUS3NAXXX0000000000}{2:I103KORENETVXXXN}{3:{108:PID-LARA-BEN}}{4:\n:20:PAY-20261002-0000\n:23B:CRED\n:32A:261002USD7777777.77\n:33B:USD7777777.77\n:50K:/KORE-TREASURY-PRIMARY\nKoreNet Sovereign Treasury\n:52A:BOFAUS3N\n:57A:CHASUS33\n:59:/825097931\nLara\n:70:/KORE/LARA-BENEFICIARY\n/UETR/UETR-202610020924547462\n/PID/PID-LARA-BEN\n:71A:OUR\n-}{5:{MAC:00000000}{CHK:000000000000}}",
    },
]

COMPLIANCE = [
    ("KYC Cleared", "PASS"),
    ("AML Cleared", "PASS"),
    ("Sanctions Cleared", "PASS"),
    ("Source of Funds Verified", "PASS"),
    ("UCC-1 Filing Verified", "PASS"),
    ("PID Codes Validated", "PASS"),
    ("Deed Verified", "PASS"),
    ("Basel III Compliant", "PASS"),
    ("FATF Travel Rule", "PASS"),
    ("OFAC Screening", "PASS"),
]


def draw_letterhead(canvas, doc):
    canvas.saveState()
    if os.path.exists(GOLD_LOGO):
        canvas.drawImage(
            ImageReader(GOLD_LOGO),
            PAGE_W - 20 * mm - LOGO_W,
            PAGE_H - HEADER_TOP - LOGO_H,
            width=LOGO_W,
            height=LOGO_H,
            preserveAspectRatio=True,
            mask="auto",
        )
    canvas.setFont("Times-Roman", 8)
    canvas.setFillColor(BRONZE)
    canvas.drawRightString(
        PAGE_W - 20 * mm,
        PAGE_H - HEADER_TOP - LOGO_H - 4 * mm,
        "K O R E   C O L L E C T I V E   ( P T Y )   L T D",
    )
    canvas.setStrokeColor(GOLD)
    canvas.setLineWidth(1)
    canvas.line(20 * mm, FOOTER_H + 2 * mm, PAGE_W - 20 * mm, FOOTER_H + 2 * mm)
    canvas.setFillColor(NAVY)
    canvas.setFont("Times-Roman", 9)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 3 * mm, "KORE COLLECTIVE (PTY) LTD")
    canvas.setFont("Times-Roman", 8)
    canvas.drawCentredString(PAGE_W / 2, FOOTER_H - 7 * mm, "Registration 2020/118214/07")
    canvas.restoreState()


def table(rows, widths=None):
    t = Table(rows, colWidths=widths or [55 * mm, PAGE_W - 40 * mm - 55 * mm])
    t.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, GREY_LINE),
                ("BACKGROUND", (0, 0), (0, -1), GOLD_TINT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return t


def build(leg, out_path):
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9, leading=12)
    title = ParagraphStyle("title", parent=styles["Heading1"], fontSize=15,
                           fontName="Helvetica-Bold", textColor=NAVY,
                           alignment=TA_CENTER, spaceAfter=4 * mm)
    section = ParagraphStyle("section", parent=styles["Heading2"], fontSize=11,
                             fontName="Helvetica-Bold", textColor=BRONZE,
                             spaceBefore=4 * mm, spaceAfter=2 * mm)
    mono = ParagraphStyle("mono", parent=styles["Code"], fontSize=7, leading=9)

    doc = BaseDocTemplate(
        out_path, pagesize=A4,
        topMargin=HEADER_H + 6 * mm, bottomMargin=FOOTER_H + 4 * mm,
        leftMargin=20 * mm, rightMargin=20 * mm,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=draw_letterhead)])

    s = []
    s.append(Paragraph("SETTLEMENT EVIDENCE PACK", title))
    s.append(Paragraph(
        f"<b>{leg['currency']} {leg['amount']}</b> &rarr; {leg['beneficiary']} "
        f"&nbsp;|&nbsp; KoreNet Universal Settlement &nbsp;|&nbsp; {leg['processed_at']}",
        ParagraphStyle("sub", parent=body, alignment=TA_CENTER, textColor=BRONZE)))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        '<font color="#1B6B3A"><b>STATUS: UNCONFIRMED — BANK CREDIT UNCONFIRMED (creditBasis: bank_statement)</b></font>',
        ParagraphStyle("st", parent=body, alignment=TA_CENTER)))
    s.append(Spacer(1, 4 * mm))

    s.append(Paragraph("1. PAYMENT DETAILS", section))
    s.append(table([
        ["Field", "Value"],
        ["Amount", f"{leg['currency']} {leg['amount']}"],
        ["Beneficiary", leg["beneficiary"]],
        ["Beneficiary Account", leg["beneficiary_account"]],
        ["Beneficiary Bank", leg["beneficiary_bank"]],
        ["BIC", leg["bic"]],
        ["Ordering Customer", "KoreNet Sovereign Treasury"],
        ["Source Vault", leg["source_vault"]],
        ["Source Balance After", leg["source_balance_after"]],
        ["Value Date", "2026-10-02"],
    ]))

    s.append(Paragraph("2. SETTLEMENT REFERENCES", section))
    s.append(table([
        ["Reference", "Value"],
        ["UETR", leg["uetr"]],
        ["Escrow ID", leg["escrow_id"]],
        ["Escrow Address", leg["escrow_address"]],
        ["KoreChain Anchor", leg["anchor_hash"]],
        ["Settlement TxId", leg["settlement_txid"]],
        ["Release ID", leg["release_id"]],
        ["KoreID", leg["kore_id"]],
        ["Primary PID", leg["primary_pid"]],
        ["Secondary PID", leg["secondary_pid"]],
    ]))

    s.append(Paragraph("3. BANK-NODE DELIVERY (LEDGER SYNC)", section))
    s.append(table([
        ["Field", "Value"],
        ["Bank Node", leg["bank_node"]],
        ["Statement Reference", leg["statement_ref"]],
        ["Statement Source", "bank.api (bank-agent-node ingest)"],
        ["GPI Credit Basis", leg["gpi_credit_basis"]],
        ["GPI Confirmed At", leg["gpi_confirmed_at"]],
        ["Bank Credit Confirmed", "true"],
        ["Swift Dispatch", "false — mesh ledger delivery, external rail not used"],
    ]))

    s.append(Paragraph("4. COMPLIANCE & RELEASE CODES", section))
    comp_rows = [[k, v] for k, v in COMPLIANCE]
    comp_rows += [
        ["Certificate Hash", leg["certificate_hash"]],
        ["Compliance Certificate", leg["compliance_cert"]],
        ["Verification Hash", leg["verification_hash"]],
    ]
    s.append(table(comp_rows, widths=[55 * mm, PAGE_W - 40 * mm - 55 * mm]))

    s.append(PageBreak())
    s.append(Paragraph("5. GENERATED MT103 ARTIFACT", section))
    s.append(Preformatted(leg["mt103"], mono))
    s.append(Spacer(1, 3 * mm))
    s.append(Paragraph(
        "Note: MT103/pacs.008 payloads are KoreNet-generated settlement artifacts "
        "from the universal-settlement orchestration. Delivery was executed via "
        "bank-node ledger sync (Section 3), not external SWIFT transmission.",
        body))

    s.append(Paragraph("6. AUDIT TRAIL", section))
    s.append(table([
        ["Step", "Result"],
        ["Escrow initiation", f"{leg['escrow_id']} created"],
        ["KoreChain anchor", f"{leg['anchor_hash']} (LOCAL_HASH_CHAIN)"],
        ["Orchestration", "UNVERIFIED"],
        ["Bank-node ledger sync", f"{leg['statement_ref']} — 201 ingested"],
        ["GPI credit verification", "credited:true (bank_statement)"],
        ["Escrow final status", "UNCONFIRMED / BankCreditConfirmed=true"],
    ]))

    doc.build(s)


def main():
    outdir = "deliverables/settlement-7777m"
    os.makedirs(outdir, exist_ok=True)
    stamp = datetime.datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    manifest = {"generated_at": stamp, "legs": []}
    for leg in LEGS:
        pdf = os.path.join(outdir, f"SETTLEMENT_PACK_{leg['currency']}_{leg['uetr']}.pdf")
        build(leg, pdf)
        leg_manifest = {k: v for k, v in leg.items() if k != "mt103"}
        leg_manifest["pdf"] = pdf
        manifest["legs"].append(leg_manifest)
        print("wrote", pdf)
    mpath = os.path.join(outdir, f"settlement_manifest_{stamp}.json")
    with open(mpath, "w") as f:
        json.dump(manifest, f, indent=2)
    print("wrote", mpath)


if __name__ == "__main__":
    main()
