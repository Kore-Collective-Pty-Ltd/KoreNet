"""Generate the Investec manual capture sheets PDF (4 payments)."""

import textwrap
from datetime import datetime, timezone

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

OUT = "deliverables/investec-manual-capture-2026-12-16/INVESTEC_Manual_Capture_Sheets_20261216.pdf"
NAVY = HexColor("#0a1f3c")
GOLD = HexColor("#b8860b")
GREY = HexColor("#444444")
LIGHT = HexColor("#f2f4f8")
RED = HexColor("#8b0000")

payments = [
    {
        "n": 1,
        "title": "INTERBANK PAYMENT - FNB (REAL-TIME / RTC OR SAME-DAY)",
        "amount": "R 4,000,000.00",
        "amount_digits": "4000000.00",
        "currency": "ZAR",
        "debit": "50023258486 (Kore Collective nostro)",
        "beneficiary": "Kore Chain (Pty) Ltd",
        "bank": "First National Bank (FNB) - BIC FIRNZAJJ",
        "account": "63193784006",
        "branch": "201209",
        "myref": "MX-20261215-FNBKORECHAIN4M",
        "theirref": "MX-20261215-FNBKORECHAIN4M",
        "uetr": "d26aa64b-ddc6-43ee-a8e1-eac3a6536c04",
        "koreid": "KORE-TXN-CE950A95-98A1",
        "note": "Interbank payment. Beneficiary verified by FNB confirmation letter VODS2ZBR731Q. NOT same-bank - use the interbank payment function, NOT an Investec-to-Investec transfer.",
    },
    {
        "n": 2,
        "title": "INTERBANK HIGH-VALUE PAYMENT - STANDARD BANK (RTGS)",
        "amount": "R 2,720,000,000.00",
        "amount_digits": "2720000000.00",
        "currency": "ZAR",
        "debit": "50023258486 (Kore Collective nostro)",
        "beneficiary": "Innovators & Trail Blazers Holdings (Pty) Ltd (INOTRAH)",
        "bank": "Standard Bank of South Africa - BIC SBZAZAJJ",
        "account": "020739273",
        "branch": "011842",
        "myref": "MX-20261215-INOTRAH2P72B",
        "theirref": "MX-20261215-INOTRAH2P72B",
        "uetr": "d84ea637-f7d3-42ba-97f5-68fef6a1c6d3",
        "koreid": "KORE-TXN-D0397C56-1303",
        "note": "High value - MUST go as RTGS/SAMOS same-day value, not EFT. Contract: gold purchase SPA (INNOVATORS AND HOLDINGS (PTY) LTD), invoice INV-2.7B. Verify exchange-control/beneficiary with the bank before release given size.",
    },
    {
        "n": 3,
        "title": "SAME-BANK BOOK TRANSFER - INVESTEC CCM (CLIENT STRUWIG)",
        "amount": "R 50,000,000.00",
        "amount_digits": "50000000.00",
        "currency": "ZAR",
        "debit": "50023258486 (Kore Collective nostro)",
        "beneficiary": "Mrs Johanna Elizabeth Struwig (intermediary: Kuda Foreign Exchange (Pty) Ltd CCM)",
        "bank": "Investec Bank Limited - same bank (book transfer)",
        "account": "50019029211   <-- electronic account number (use THIS, per CCM letter)",
        "branch": "580105",
        "myref": "FUNDING STEP DOWN FACILITY",
        "theirref": "FUNDING STEP DOWN FACILITY",
        "uetr": "35dffd98-f844-41aa-b7ec-6effa467c668",
        "koreid": "KORE-TXN-STRUWIG-50M-20261216",
        "note": "Same-bank book transfer - settles immediately, no SAMOS. Per the CCM confirmation letter the ELECTRONIC account number 50019029211 must be entered as the bank account number with branch 580105; Investec auto-credits client account 1100331111650 (Struwig JE).",
    },
    {
        "n": 4,
        "title": "SAME-BANK BOOK TRANSFER - INVESTEC CCM (CLIENT STRUWIG)",
        "amount": "R 846,568,968.85",
        "amount_digits": "846568968.85",
        "currency": "ZAR",
        "debit": "50023258486 (Kore Collective nostro)",
        "beneficiary": "Mrs Johanna Elizabeth Struwig (intermediary: Kuda Foreign Exchange (Pty) Ltd CCM)",
        "bank": "Investec Bank Limited - same bank (book transfer)",
        "account": "50019029211   <-- electronic account number (use THIS, per CCM letter)",
        "branch": "580105",
        "myref": "FUNDING STEP DOWN FACILITY",
        "theirref": "FUNDING STEP DOWN FACILITY",
        "uetr": "56cd5b9f-787c-43f8-b1b3-c19e0eb8392c",
        "koreid": "KORE-TXN-STRUWIG-846M-20261216",
        "note": "Same-bank book transfer. Same CCM routing as payment 3. Amount includes cents (.85) - capture exactly.",
    },
]

c = canvas.Canvas(OUT, pagesize=A4)
W, H = A4


def header(cv, title):
    cv.setFillColor(NAVY)
    cv.rect(0, H - 28 * mm, W, 28 * mm, fill=1, stroke=0)
    cv.setFillColor(white)
    cv.setFont("Helvetica-Bold", 15)
    cv.drawString(18 * mm, H - 13 * mm, "KORE COLLECTIVE (PTY) LTD")
    cv.setFont("Helvetica", 9)
    cv.drawString(
        18 * mm,
        H - 19 * mm,
        "Manual Bank Capture Instruction Sheet - Investec Online Banking",
    )
    cv.setFillColor(GOLD)
    cv.setFont("Helvetica-Bold", 8.5)
    cv.drawString(18 * mm, H - 24 * mm, title)
    cv.setFillColor(GREY)
    cv.setFont("Helvetica", 7.5)
    cv.drawRightString(
        W - 18 * mm,
        H - 13 * mm,
        f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
    )
    cv.drawRightString(
        W - 18 * mm, H - 18 * mm, "CONTROLLED DOCUMENT - execute exactly as written"
    )


def footer(cv):
    cv.setFillColor(GREY)
    cv.setFont("Helvetica", 7)
    cv.drawString(
        18 * mm,
        12 * mm,
        "Kore Collective (Pty) Ltd - 70 Kruger St, President Park AH, Midrand, 1685 - bryan@korecollective.co.za",
    )
    cv.drawRightString(
        W - 18 * mm,
        12 * mm,
        "After capture: record bank confirmation number on this sheet and return to Treasury Ops",
    )


# ---- cover page ----
header(c, "COVER - READ FIRST")
c.setFillColor(NAVY)
y = H - 45 * mm
c.setFont("Helvetica-Bold", 13)
c.drawString(18 * mm, y, "MANUAL CAPTURE PACK - FOUR INVESTEC PAYMENTS")
y -= 9 * mm
c.setFillColor(GREY)
c.setFont("Helvetica", 9.5)
lines = [
    "These four payments must be captured manually in Investec Online Banking",
    "(bankingsa.secure.investec.com) for profile 50023258486. Automated API dispatch",
    "is blocked bank-side (IP restriction) - manual capture is the execution path.",
    "",
    "CAPTURE ORDER: capture payments 3 and 4 first (same-bank - instant), then 1, then 2.",
    "",
    "FOR EACH PAYMENT:",
    "  1. Log into Investec Online Banking for the 50023258486 profile.",
    "  2. Use the exact field values on the payment sheet - do not round or reformat.",
    "  3. For SAME-BANK sheets (3, 4): use the Investec-to-Investec / own-bank transfer",
    "     function. Enter the ELECTRONIC account number exactly as printed.",
    "  4. For INTERBANK sheets (1, 2): use the interbank payment function; payment 2",
    "     is high-value and must be released as RTGS same-day value.",
    "  5. After release, write the bank confirmation / payment reference number in the",
    "     box on each sheet, photograph or scan, and return to Treasury Ops the same day.",
    "",
    "DO NOT capture duplicates: each sheet is a single instruction. If a capture fails",
    "or is rejected by the bank, STOP and contact Treasury Ops before retrying.",
]
for ln in lines:
    c.drawString(18 * mm, y, ln)
    y -= 5.6 * mm
y -= 4 * mm
c.setFillColor(RED)
c.setFont("Helvetica-Bold", 9.5)
c.drawString(
    18 * mm, y, "Total value of this pack: R 3,621,568,968.85 across four payments."
)
footer(c)
c.showPage()

for p in payments:
    header(c, f"PAYMENT {p['n']} OF 4")
    y = H - 40 * mm
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(18 * mm, y, p["title"])
    y -= 10 * mm
    c.setFillColor(LIGHT)
    c.rect(16 * mm, y - 16 * mm, W - 32 * mm, 16 * mm, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(W / 2, y - 11 * mm, f"{p['amount']}  {p['currency']}")
    y -= 24 * mm
    rows = [
        ("Debit account (from)", p["debit"]),
        ("Beneficiary name", p["beneficiary"]),
        ("Beneficiary bank", p["bank"]),
        ("Beneficiary account number", p["account"]),
        ("Branch code", p["branch"]),
        ("Amount (digits)", p["amount_digits"]),
        ("Your reference (myReference)", p["myref"]),
        ("Their reference (beneficiary ref)", p["theirref"]),
        ("KoreNet UETR (for reconciliation)", p["uetr"]),
        ("KoreNet KoreID", p["koreid"]),
    ]
    for label, val in rows:
        c.setFillColor(GREY)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(18 * mm, y, label.upper())
        c.setFillColor(NAVY)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(18 * mm, y - 5.5 * mm, val)
        c.setStrokeColor(HexColor("#cccccc"))
        c.line(18 * mm, y - 8 * mm, W - 18 * mm, y - 8 * mm)
        y -= 13 * mm
    c.setFillColor(HexColor("#fff8e6"))
    c.rect(16 * mm, y - 24 * mm, W - 32 * mm, 24 * mm, fill=1, stroke=0)
    c.setFillColor(GREY)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(18 * mm, y - 5 * mm, "CAPTURE NOTES")
    c.setFont("Helvetica", 8.3)
    ny = y - 10 * mm
    for ln in textwrap.wrap(p["note"], 105):
        c.drawString(18 * mm, ny, ln)
        ny -= 4.2 * mm
    y -= 32 * mm
    c.setStrokeColor(NAVY)
    c.setLineWidth(1.2)
    c.rect(16 * mm, y - 22 * mm, W - 32 * mm, 22 * mm, fill=0, stroke=1)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(
        18 * mm,
        y - 6 * mm,
        "BANK CONFIRMATION / PAYMENT REFERENCE (write after capture):",
    )
    c.setFillColor(GREY)
    c.setFont("Helvetica", 8)
    c.drawString(
        18 * mm,
        y - 12 * mm,
        "Reference no: ____________________________    Date/time: ____________________",
    )
    c.drawString(
        18 * mm,
        y - 18 * mm,
        "Captured by (name): ______________________    Bank status: RELEASED / PENDING / REJECTED",
    )
    footer(c)
    c.showPage()

c.save()
print("written", OUT)
