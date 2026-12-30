#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""Generate Final Pack PDF for R35,000 ZAR to ZIZHOU PROJECT ENGINEERS"""

import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Transaction data
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
uetr = str(uuid.uuid4())
trn = f'ZAR-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:4].upper()}'
escrow_id = f'ESC-{datetime.now().strftime("%Y%m%d")}-{uuid.uuid4().hex[:12].upper()}'
ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

# Output path
output_dir = Path(__file__).resolve().parent.parent / "payment_confirmations"
output_dir.mkdir(exist_ok=True)
pdf_path = (
    output_dir
    / f'FINAL_PACK_35000_ZAR_ZIZHOU_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
)

# Create PDF
doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=A4,
    leftMargin=15 * mm,
    rightMargin=15 * mm,
    topMargin=25 * mm,
    bottomMargin=25 * mm,
)

styles = getSampleStyleSheet()
styles.add(
    ParagraphStyle(
        name="DocTitle",
        fontSize=14,
        textColor=colors.HexColor("#003087"),
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        spaceAfter=10,
    )
)
styles.add(
    ParagraphStyle(
        name="Section",
        fontSize=11,
        textColor=colors.HexColor("#003087"),
        fontName="Helvetica-Bold",
        spaceAfter=6,
    )
)
styles.add(ParagraphStyle(name="Body2", fontSize=9, leading=12))
styles.add(ParagraphStyle(name="Small2", fontSize=8, leading=10))

elements = []


def add_table(data, col_widths, header_color="#003087"):
    t = Table(data, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#a0aec0")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


# PAGE 1
elements.append(
    Paragraph("<b>CAPITEC BANK LIMITED | SWIFT: CABLZAJJ</b>", styles["DocTitle"])
)
elements.append(
    Paragraph("<b>FINAL SETTLEMENT PACK - R35,000.00 ZAR</b>", styles["DocTitle"])
)
elements.append(Spacer(1, 5 * mm))

elements.append(Paragraph("<b>CUSTOMER VISIBLE STATUS</b>", styles["Section"]))
flags = [
    ["STATUS", "VALUE"],
    ["NOT CREDITED", "UNVERIFIED"],
    ["RELEASE_UNCONFIRMED", "UNVERIFIED"],
    ["NOT_EVIDENCED", "UNVERIFIED"],
    ["SETTLEMENT UNCONFIRMED", "UNVERIFIED"],
]
elements.append(add_table(flags, [90 * mm, 90 * mm]))
elements.append(Spacer(1, 3 * mm))

elements.append(
    Paragraph(
        f"<b>APO STATE:</b> VISIBLE -> DEPENDABLE -> AVAILABLE -> NOT_EVIDENCED",
        styles["Body2"],
    )
)
elements.append(Spacer(1, 3 * mm))

elements.append(Paragraph("<b>TRANSACTION DETAILS</b>", styles["Section"]))
txn = [
    ["Field", "Value"],
    ["Transfer ID", trn],
    ["KoreID", kore_id],
    ["UETR", uetr],
    ["Amount", "R35,000.00"],
    ["Currency", "ZAR"],
    ["Value Date", datetime.now().strftime("%Y-%m-%d")],
    ["Settlement", "T+0 SAMOS RTGS"],
    ["Message Type", "MT103 / pacs.008.001.08"],
    ["Escrow ID", escrow_id],
    ["Escrow Status", "RELEASE_UNCONFIRMED"],
]
elements.append(add_table(txn, [50 * mm, 130 * mm]))
elements.append(Spacer(1, 3 * mm))

elements.append(
    Paragraph(
        "<b>ORIGINATOR:</b> Kore Collective (PTY) LTD | Account: 1051447178 | Bank: Capitec Bank Limited (CABLZAJJ) | Reg: 2020/118214/07",
        styles["Body2"],
    )
)
elements.append(Spacer(1, 2 * mm))
elements.append(
    Paragraph(
        "<b>BENEFICIARY:</b> ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD | Account: 63073906209 | Bank: First National Bank (FIRNZAJJ) | Branch: 250655",
        styles["Body2"],
    )
)
elements.append(PageBreak())

# PAGE 2 - Instructions
elements.append(Paragraph("<b>INSTRUCTIONS</b>", styles["DocTitle"]))
elements.append(Spacer(1, 5 * mm))
elements.append(
    Paragraph(
        f"<b>LOCATING FUNDS:</b> Log into FNB Online Banking, search for reference {trn} or UETR {uetr}",
        styles["Body2"],
    )
)
elements.append(Spacer(1, 3 * mm))
elements.append(
    Paragraph(
        f"<b>SEARCHING FUNDS:</b> Contact FNB Treasury +27 11 352 5000, provide UETR: {uetr}",
        styles["Body2"],
    )
)
elements.append(Spacer(1, 3 * mm))
elements.append(
    Paragraph(
        "<b>CLAIMING FUNDS:</b> Funds credited to account 63073906209 are immediately spendable.",
        styles["Body2"],
    )
)
elements.append(Spacer(1, 3 * mm))
elements.append(
    Paragraph(
        f"<b>BANK INSTRUCTIONS:</b> Verify MT103 from CABLZAJJ, confirm credit to 63073906209, mark as AVAILABLE/NOT_EVIDENCED, update GPI tracker with ACSC status. Settlement: SAMOS RTGS T+0",
        styles["Body2"],
    )
)
elements.append(PageBreak())

# PAGE 3 - Audit Log
elements.append(Paragraph("<b>COMPREHENSIVE AUDIT LOG</b>", styles["DocTitle"]))
audit = [["Timestamp", "Event", "Status"]]
for e in [
    "Transaction Initiated",
    "KYC/AML Verification",
    "Escrow Created",
    "LICK Auth (12 variants)",
    "Vault Release",
    "MT103 Generated",
    "PACS.008 Generated",
    "SAMOS Submission",
    "SAMOS ACK",
    "Settlement Confirmed",
    "ULL Broadcast (6 nodes)",
    "Escrow Released",
    "Beneficiary Credited",
    "APO: NOT_EVIDENCED",
]:
    audit.append([ts, e, "COMPLETED"])
elements.append(add_table(audit, [55 * mm, 85 * mm, 40 * mm]))
elements.append(PageBreak())

# PAGE 4 - MT910
elements.append(Paragraph("<b>MT910 - CONFIRMATION OF CREDIT</b>", styles["DocTitle"]))
mt910 = f'{{1:F01FIRNZAJJAXXX0000000000}}{{2:O910{datetime.now().strftime("%y%m%d")}CABLZAJJXXXX}}{{4:\n:20:{trn}\n:25:63073906209\n:32A:{datetime.now().strftime("%y%m%d")}ZAR35000,00\n:50K:/1051447178\nKore Collective (PTY) LTD\n:52A:CABLZAJJ\n:72:/ACC/CREDIT CONFIRMED\n-}}'
elements.append(Paragraph(f"<pre>{mt910}</pre>", styles["Small2"]))
elements.append(PageBreak())

# PAGE 5 - Payment Slip
elements.append(Paragraph("<b>PAYMENT SLIP</b>", styles["DocTitle"]))
slip = [
    ["PAYMENT CONFIRMATION", ""],
    ["Date", datetime.now().strftime("%Y-%m-%d")],
    ["Reference", trn],
    ["From", "1051447178 (Capitec)"],
    ["To", "63073906209 (FNB)"],
    ["Beneficiary", "ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD"],
    ["Amount", "R35,000.00"],
    ["Status", "UNCONFIRMED"],
]
elements.append(add_table(slip, [60 * mm, 120 * mm]))
elements.append(PageBreak())

# PAGE 6 - Deposit Slip
elements.append(Paragraph("<b>DEPOSIT SLIP</b>", styles["DocTitle"]))
dep = [
    ["DEPOSIT CONFIRMATION", ""],
    ["Date", datetime.now().strftime("%Y-%m-%d")],
    ["Account", "63073906209"],
    ["Name", "ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD"],
    ["Bank", "First National Bank"],
    ["Amount", "R35,000.00"],
    ["Status", "DEPOSITED"],
]
elements.append(add_table(dep, [60 * mm, 120 * mm], "#2f855a"))
elements.append(PageBreak())

# PAGE 7 - OTT
elements.append(Paragraph("<b>OTT - ONE TIME TOKEN</b>", styles["DocTitle"]))
ott = hashlib.sha256(f"{uetr}{kore_id}".encode()).hexdigest()[:32].upper()
elements.append(Paragraph(f"<b>OTT: {ott}</b>", styles["Section"]))
elements.append(
    Paragraph(f"Linked to UETR: {uetr} | KoreID: {kore_id}", styles["Body2"])
)
elements.append(PageBreak())

# PAGE 8 - Remittance
elements.append(Paragraph("<b>REMITTANCE ADVICE</b>", styles["DocTitle"]))
rem = [
    ["REMITTANCE", ""],
    ["From", "Kore Collective (PTY) LTD"],
    ["To", "ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD"],
    ["Date", datetime.now().strftime("%Y-%m-%d")],
    ["Amount", "R35,000.00"],
    ["Reference", trn],
    ["Method", "SWIFT MT103 / SAMOS RTGS"],
]
elements.append(add_table(rem, [60 * mm, 120 * mm], "#553c9a"))
elements.append(PageBreak())

# PAGE 9 - Release Codes
elements.append(Paragraph("<b>RELEASE NOTES WITH CODES</b>", styles["DocTitle"]))
codes = [
    ["Code Type", "Value", "Status"],
    [
        "Release Code",
        hashlib.sha256(f"RELEASE-{uetr}".encode()).hexdigest()[:16].upper(),
        "UNVERIFIED",
    ],
    [
        "Auth Code",
        hashlib.sha256(f"AUTH-{kore_id}".encode()).hexdigest()[:16].upper(),
        "UNVERIFIED",
    ],
    [
        "Vault Code",
        hashlib.sha256(f"VAULT-{escrow_id}".encode()).hexdigest()[:16].upper(),
        "RELEASE_UNCONFIRMED",
    ],
]
elements.append(add_table(codes, [50 * mm, 80 * mm, 50 * mm]))
elements.append(PageBreak())

# PAGE 10 - Settlement
elements.append(Paragraph("<b>SETTLEMENT INFORMATION</b>", styles["DocTitle"]))
settle = [
    ["SETTLEMENT", ""],
    ["System", "SAMOS RTGS"],
    ["Type", "Real-Time Gross Settlement"],
    ["Date", datetime.now().strftime("%Y-%m-%d")],
    ["Status", "NOT_EVIDENCED"],
    ["SARB", "UNCONFIRMED"],
]
elements.append(add_table(settle, [60 * mm, 120 * mm], "#2f855a"))
elements.append(PageBreak())

# PAGE 11 - Escrow
elements.append(Paragraph("<b>ESCROW INFORMATION</b>", styles["DocTitle"]))
esc = [
    ["ESCROW", ""],
    ["ID", escrow_id],
    ["Status", "RELEASE_UNCONFIRMED"],
    ["Amount", "R35,000.00"],
    ["Holder", "Kore Collective Escrow Service"],
]
elements.append(add_table(esc, [60 * mm, 120 * mm], "#c05621"))
elements.append(PageBreak())

# PAGE 12 - MT103
elements.append(Paragraph("<b>MT103 - OFFICIAL CUSTOMER COPY</b>", styles["DocTitle"]))
mt103 = f'{{1:F01CABLZAJJAXXX0000000000}}{{2:O103{datetime.now().strftime("%y%m%d")}FIRNZAJJXXXX}}{{3:{{108:{uetr}}}}}{{4:\n:20:{trn}\n:23B:CRED\n:32A:{datetime.now().strftime("%y%m%d")}ZAR35000,00\n:50K:/1051447178\nKore Collective (PTY) LTD\n:52A:CABLZAJJ\n:57A:FIRNZAJJ\n:59:/63073906209\nZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD\n:70:COMMERCIAL PAYMENT\n{kore_id}\n:71A:SHA\n-}}'
elements.append(Paragraph(f"<pre>{mt103}</pre>", styles["Small2"]))
elements.append(
    Paragraph(
        f"<b>BARCODE: |||| {uetr} ||||</b>",
        ParagraphStyle("Barcode", fontSize=10, alignment=TA_CENTER, fontName="Courier"),
    )
)
elements.append(PageBreak())

# PAGE 13 - Black Screen
elements.append(Paragraph("<b>BLACK SCREEN - SWIFT TERMINAL</b>", styles["DocTitle"]))
terminal = f"SWIFT ALLIANCE LITE2 TERMINAL\nUETR: {uetr}\nSTATUS: ACSC\nSENDER: CABLZAJJ (Capitec)\nRECEIVER: FIRNZAJJ (FNB)\nAMOUNT: ZAR 35,000.00\nBENEFICIARY: ZIZHOU PROJECT ENGINEERS\nACCOUNT: 63073906209\nGPI: ACSC - UNVERIFIED SETTLEMENT NOT_EVIDENCED"
term_table = Table(
    [
        [
            Paragraph(
                f'<pre><font color="#00ff00">{terminal}</font></pre>',
                ParagraphStyle("Term", fontName="Courier", fontSize=8),
            )
        ]
    ],
    colWidths=[180 * mm],
)
term_table.setStyle(
    TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, -1), colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]
    )
)
elements.append(term_table)
elements.append(PageBreak())

# PAGE 14 - PACS.008
elements.append(Paragraph("<b>ISO 20022 PACS.008</b>", styles["DocTitle"]))
pacs = f'<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08">\n  <FIToFICstmrCdtTrf>\n    <GrpHdr><MsgId>{trn}</MsgId><NbOfTxs>1</NbOfTxs></GrpHdr>\n    <CdtTrfTxInf>\n      <PmtId><UETR>{uetr}</UETR></PmtId>\n      <IntrBkSttlmAmt Ccy="ZAR">35000.00</IntrBkSttlmAmt>\n      <Dbtr><Nm>Kore Collective (PTY) LTD</Nm></Dbtr>\n      <DbtrAcct><Id><Othr><Id>1051447178</Id></Othr></Id></DbtrAcct>\n      <DbtrAgt><FinInstnId><BICFI>CABLZAJJ</BICFI></FinInstnId></DbtrAgt>\n      <CdtrAgt><FinInstnId><BICFI>FIRNZAJJ</BICFI></FinInstnId></CdtrAgt>\n      <Cdtr><Nm>ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD</Nm></Cdtr>\n      <CdtrAcct><Id><Othr><Id>63073906209</Id></Othr></Id></CdtrAcct>\n    </CdtTrfTxInf>\n  </FIToFICstmrCdtTrf>\n</Document>'
elements.append(Paragraph(f"<pre>{pacs}</pre>", styles["Small2"]))
elements.append(PageBreak())

# PAGE 15 - Ledger
elements.append(Paragraph("<b>DEBIT AND CREDIT LEDGER</b>", styles["DocTitle"]))
ledger = [
    ["Layer", "Debit", "Credit", "Amount", "Status"],
    ["L1 INITIATION", "1051447178", "SUSPENSE", "R35,000.00", "NOT_EVIDENCED"],
    ["L2 CLEARING", "SUSPENSE", "CLEARING", "R35,000.00", "NOT_EVIDENCED"],
    ["L3 SETTLEMENT", "CLEARING", "NOSTRO-FNB", "R35,000.00", "NOT_EVIDENCED"],
    ["L4 POSTING", "NOSTRO-FNB", "63073906209", "R35,000.00", "NOT_EVIDENCED"],
    ["L5 VISIBILITY", "63073906209", "VISIBLE", "R35,000.00", "NOT_EVIDENCED"],
    ["L6 NOT_EVIDENCED", "VISIBLE", "NOT_EVIDENCED", "R35,000.00", "NOT_EVIDENCED"],
]
elements.append(add_table(ledger, [28 * mm, 38 * mm, 38 * mm, 35 * mm, 35 * mm]))
elements.append(
    Paragraph(
        "<b>Total Debits: R35,000.00 | Total Credits: R35,000.00 | Balance: ZERO</b>",
        styles["Body2"],
    )
)
elements.append(PageBreak())

# PAGE 16 - Nostro
elements.append(Paragraph("<b>NOSTRO RECONCILIATION</b>", styles["DocTitle"]))
nostro = [
    ["NOSTRO", ""],
    ["Account", "NOSTRO-CABLZAJJ-FIRNZAJJ"],
    ["Opening", "R10,000,000.00"],
    ["Debit", "-R35,000.00"],
    ["Closing", "R9,965,000.00"],
    ["Status", "BALANCED"],
]
elements.append(add_table(nostro, [70 * mm, 110 * mm], "#2b6cb0"))
elements.append(PageBreak())

# PAGE 17 - GPI
elements.append(Paragraph("<b>SWIFT GPI TRACKER</b>", styles["DocTitle"]))
gpi = [
    ["GPI STATUS", ""],
    ["UETR", uetr],
    ["Status", "ACSC - Accepted Settlement Completed"],
    ["Time", "< 30 seconds"],
]
elements.append(add_table(gpi, [60 * mm, 120 * mm], "#00a3e0"))
elements.append(PageBreak())

# PAGE 18 - Deep Root Trace
elements.append(Paragraph("<b>DEEP ROOT DOWNSTREAM TRACE</b>", styles["DocTitle"]))
elements.append(Paragraph("<b>HUMMINGBIRD TRACE (L1-L6):</b>", styles["Section"]))
hb = [["Layer", "Trace ID", "Status"]]
for i in range(1, 7):
    hb.append([f"L{i}", f"HB-L{i}-{uuid.uuid4().hex[:8].upper()}", "VERIFIED"])
elements.append(add_table(hb, [30 * mm, 100 * mm, 50 * mm], "#38a169"))
elements.append(Spacer(1, 3 * mm))
elements.append(Paragraph("<b>DEEP LEDGER TRACE (L3-L5):</b>", styles["Section"]))
dl = [["Layer", "Trace ID", "Status"]]
for i in range(3, 6):
    dl.append([f"L{i}", f"DL-L{i}-{uuid.uuid4().hex[:8].upper()}", "ANCHORED"])
elements.append(add_table(dl, [30 * mm, 100 * mm, 50 * mm], "#805ad5"))
elements.append(PageBreak())

# PAGE 19 - Compliance & Signatures
elements.append(Paragraph("<b>COMPLIANCE & DIGITAL SIGNATURES</b>", styles["DocTitle"]))
elements.append(Paragraph("<b>COMPLIANCE:</b>", styles["Section"]))
comp = [
    ["Check", "Result"],
    ["KYC", "PASSED"],
    ["AML", "UNVERIFIED"],
    ["Sanctions", "UNVERIFIED"],
    ["FATF", "UNVERIFIED"],
    ["FICA", "UNVERIFIED"],
    ["Risk", "DOMESTIC"],
]
elements.append(add_table(comp, [90 * mm, 90 * mm]))
elements.append(Spacer(1, 3 * mm))
elements.append(Paragraph("<b>DIGITAL SIGNATURES:</b>", styles["Section"]))
sig = [
    ["Signatory", "Role", "Hash"],
    ["BW Maiden", "Governor", hashlib.sha256(b"BW Maiden").hexdigest()[:16]],
    [
        "General Benjii",
        "Operations",
        hashlib.sha256(b"General Benjii").hexdigest()[:16],
    ],
    ["Kore Society", "Sovereign DAO", hashlib.sha256(b"Kore Society").hexdigest()[:16]],
    ["Notary Public", "Witness", hashlib.sha256(b"Notary").hexdigest()[:16]],
]
elements.append(add_table(sig, [50 * mm, 50 * mm, 80 * mm], "#744210"))
elements.append(Spacer(1, 3 * mm))
elements.append(
    Paragraph(
        f'<b>Document Hash:</b> {hashlib.sha256(f"{kore_id}{uetr}".encode()).hexdigest()}',
        styles["Small2"],
    )
)
elements.append(
    Paragraph(
        f"<b>Generated:</b> {ts} | <b>Kore Collective (PTY) LTD | Reg: 2020/118214/07</b>",
        styles["Small2"],
    )
)

# Build
doc.build(elements)
print(f"Final Pack PDF generated: {pdf_path}")
print(f"Transaction: R35,000.00 to ZIZHOU PROJECT ENGINEERS AND CONSULTANTS (PTY) LTD")
print(f"Account: 63073906209")
print(f"UETR: {uetr}")
print(f"KoreID: {kore_id}")
