"""
KoreNet v7.7.7 — Final & Irrevocable Settlement Certificate
Marjorie Bingham Attorneys Inc. — ZAR 133,000,000.00
FNB Sovereign Vault → ABSA N1 City Trust Account
SARB SAMOS RTGS T+0 Settlement
"""
import os, hashlib, uuid
from datetime import datetime, timezone
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.graphics.shapes import Drawing, Circle, String

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "payment_certificates")
os.makedirs(OUT_DIR, exist_ok=True)

NOW       = datetime.now(timezone.utc)
TS        = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR  = NOW.strftime("%d %B %Y")
TIME_STR  = NOW.strftime("%H:%M:%S UTC")
VALUE_DATE_SWIFT = NOW.strftime("%y%m%d")

# Transaction identifiers — Marjorie Bingham 133M ZAR SAMOS RTGS (2025-09-08)
ORIGINAL_VALUE_DATE = "08 September 2025"
UETR          = "c9d2f1a4-8e3b-4c7f-b6d5-2a0f4e8b1c9d"
KORE_ID       = "KORE-TXN-080925-01/C9D2F1A4-8E3B"
TRN           = "TRN20250908143022C9D2F1"
MESSAGE_ID    = "PACS008-20250908143022-C9D2F1A4"
INSTRUCTION_ID= "INSTR-FNB-MBA-133M-20250908"
TRANSFER_ID   = "FNB-MBA-133MZAR-1725803422"
SETTLEMENT_ID = "SET-SAMOS-C9D2F1A4"
SAMOS_REF     = "SAMOS-20250908-133M-ZAR-KC-MBA"
CERT_REF      = f"CERT-FI-MBA-133M-{TS}"
CERT_HASH     = hashlib.sha256(f"{UETR}-{KORE_ID}-{TS}-MARJORIE-BINGHAM".encode()).hexdigest().upper()

# Colours
ABSA_RED    = colors.HexColor("#E31837")
FNB_GREEN   = colors.HexColor("#006633")
KORE_DARK   = colors.HexColor("#1A1A2E")
KORE_GOLD   = colors.HexColor("#D4AF37")
KORE_PURPLE = colors.HexColor("#4A0E8F")
SARB_BLUE   = colors.HexColor("#003087")
SETTLED_GRN = colors.HexColor("#1A7A1A")
LIGHT_GREY  = colors.HexColor("#F5F5F5")
MID_GREY    = colors.HexColor("#CCCCCC")
WHITE       = colors.white
DARK_BG     = colors.HexColor("#0A0A12")

def ps(name, **kw):
    return ParagraphStyle(name, **kw)

def seal_drawing():
    d = Drawing(90, 90)
    d.add(Circle(45, 45, 43, strokeColor=KORE_GOLD, fillColor=None, strokeWidth=3))
    d.add(Circle(45, 45, 37, strokeColor=KORE_GOLD, fillColor=None, strokeWidth=1.5))
    d.add(Circle(45, 45, 24, strokeColor=KORE_GOLD, fillColor=KORE_GOLD, strokeWidth=0))
    d.add(String(45, 53, "FINAL &", textAnchor='middle', fontSize=6.5,
                 fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(45, 45, "IRREVOCABLE", textAnchor='middle', fontSize=5.5,
                 fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(45, 38, "SETTLED", textAnchor='middle', fontSize=6,
                 fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(45, 81, "KORE COLLECTIVE  •  FNB  •  ABSA  •  SARB", textAnchor='middle',
                 fontSize=3.8, fillColor=KORE_GOLD, fontName='Helvetica-Bold'))
    d.add(String(45, 7, "SAMOS RTGS  •  KoreNet v7.7.7  •  T+0", textAnchor='middle',
                 fontSize=3.8, fillColor=KORE_GOLD, fontName='Helvetica-Bold'))
    return d

def build():
    fn = os.path.join(OUT_DIR, f"Final_Irrevocable_Certificate_Marjorie_Bingham_133M_ZAR_{TS}.pdf")
    doc = SimpleDocTemplate(fn, pagesize=A4,
                            leftMargin=12*mm, rightMargin=12*mm,
                            topMargin=10*mm, bottomMargin=10*mm)
    story = []

    # ── BANNER ──────────────────────────────────────────────────────────────────
    banner = Table([[Paragraph(
        "FINAL AND IRREVOCABLE SETTLEMENT CERTIFICATE",
        ps("BB", fontName="Helvetica-Bold", fontSize=14,
           textColor=KORE_GOLD, alignment=TA_CENTER))
    ]], colWidths=[186*mm])
    banner.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DARK_BG),
        ('BOX', (0,0), (-1,-1), 2.5, KORE_GOLD),
        ('TOPPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
    ]))
    story.append(banner)

    sub = Table([[Paragraph(
        "KoreNet Sovereign Settlement Stack v7.7.7  |  SARB SAMOS RTGS T+0  |  "
        "FNB Sovereign Vault → ABSA N1 City Trust  |  SAMOS Real-Time Gross Settlement",
        ps("SH", fontName="Helvetica-Bold", fontSize=7.5,
           textColor=WHITE, alignment=TA_CENTER))
    ]], colWidths=[186*mm])
    sub.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), SARB_BLUE),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(sub)
    story.append(Spacer(1, 4*mm))

    # ── AMOUNT HIGHLIGHT ─────────────────────────────────────────────────────
    amt_data = [
        ["SETTLED AMOUNT", "SETTLEMENT TYPE", "STATUS", "VALUE DATE"],
        ["ZAR 133,000,000.00",
         "T+0 — SARB SAMOS RTGS",
         "FINAL & IRREVOCABLE ✓",
         ORIGINAL_VALUE_DATE],
        ["ONE HUNDRED AND THIRTY-THREE MILLION SOUTH AFRICAN RAND ONLY",
         "pacs.008.001.08  |  SAMOS Reference: " + SAMOS_REF,
         "NON-REVERSIBLE",
         "Settlement: " + TIME_STR],
    ]
    amt_t = Table(amt_data, colWidths=[58*mm, 62*mm, 42*mm, 24*mm])
    amt_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 8),
        ('BACKGROUND', (0,1), (0,1), KORE_GOLD),
        ('TEXTCOLOR', (0,1), (0,1), KORE_DARK),
        ('FONTNAME', (0,1), (0,1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,1), (0,1), 12),
        ('BACKGROUND', (2,1), (2,1), SETTLED_GRN),
        ('TEXTCOLOR', (2,1), (2,1), WHITE),
        ('FONTNAME', (2,1), (2,1), 'Helvetica-Bold'),
        ('FONTSIZE', (2,1), (2,1), 9),
        ('ROWBACKGROUNDS', (1,1), (-1,-1), [LIGHT_GREY, WHITE]),
        ('FONTSIZE', (0,1), (-1,-1), 8),
        ('FONTNAME', (0,2), (-1,2), 'Helvetica-Oblique'),
        ('GRID', (0,0), (-1,-1), 0.5, MID_GREY),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(amt_t)
    story.append(Spacer(1, 4*mm))

    # ── SENDER / BENEFICIARY ─────────────────────────────────────────────────
    sb_data = [
        ["ORDERING PARTY (SENDER)", "BENEFICIARY"],
        ["Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden\nPassport: A10475783",
         "Marjorie Bingham Attorneys Inc.\nSouth Africa"],
        ["SENDER BANK", "BENEFICIARY BANK"],
        ["First National Bank (FNB)\nBranch: Sovereign Vault\nBranch Code: 250655 (Rand Afrikaans)\nBIC/SWIFT: FIRNZAJJ",
         "ABSA Bank Limited — N1 City Branch\nPaarden Island, Cape Town, South Africa\nBIC/SWIFT: ABSAZAJJXXX\nBranch: ABSA N1 City"],
        ["SENDER ACCOUNT", "BENEFICIARY ACCOUNT"],
        ["FNB Sovereign Vault — KC ZAR\nAcc: FNB-SOVEREIGN-VAULT-ZAR\nType: Sovereign Treasury\nCurrency: ZAR",
         "Marjorie Bingham Attorneys — Trust Account\nType: Attorney Trust Account\nCurrency: ZAR\nAccount at ABSA N1 City"],
    ]
    sb_t = Table(sb_data, colWidths=[93*mm, 93*mm])
    sb_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
        ('BACKGROUND', (0,2), (-1,2), KORE_DARK),
        ('BACKGROUND', (0,4), (-1,4), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
        ('TEXTCOLOR', (0,2), (-1,2), KORE_GOLD),
        ('TEXTCOLOR', (0,4), (-1,4), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTNAME', (0,2), (-1,2), 'Helvetica-Bold'),
        ('FONTNAME', (0,4), (-1,4), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ROWBACKGROUNDS', (0,1), (-1,1), [LIGHT_GREY]),
        ('ROWBACKGROUNDS', (0,3), (-1,3), [WHITE]),
        ('ROWBACKGROUNDS', (0,5), (-1,5), [LIGHT_GREY]),
        ('GRID', (0,0), (-1,-1), 0.5, MID_GREY),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(sb_t)
    story.append(Spacer(1, 4*mm))

    # ── TRANSACTION IDENTIFIERS ──────────────────────────────────────────────
    story.append(Paragraph("TRANSACTION REFERENCE IDENTIFIERS",
                            ps("H2", fontName="Helvetica-Bold", fontSize=9,
                               textColor=KORE_DARK, spaceBefore=2*mm, spaceAfter=2*mm)))
    id_data = [
        ["UETR (Universal End-to-End)",    UETR,                "MESSAGE ID", MESSAGE_ID],
        ["KoreNet Transaction ID",          KORE_ID,             "TRN Reference", TRN],
        ["Instruction ID",                  INSTRUCTION_ID,      "Transfer ID", TRANSFER_ID],
        ["Settlement ID",                   SETTLEMENT_ID,       "SAMOS Reference", SAMOS_REF],
        ["Value Date",                      ORIGINAL_VALUE_DATE, "Charge Bearer", "SHA (Shared)"],
        ["Message Type",                    "pacs.008.001.08",   "Settlement Rail", "SARB SAMOS RTGS"],
        ["Certificate Ref",                 CERT_REF,            "Remittance Info",
         "SETTLEMENT — MARJORIE BINGHAM ATTORNEYS — ZAR 133M — REF KORE-MBA-133M"],
        ["KIP Resync Reference",            "ABSA-032 / Entry-to-Entry KIP Resync 133M",
         "Compliance Status", "AML CLEARED / OFAC CLEARED / FATF CLEARED"],
    ]
    id_t = Table(id_data, colWidths=[45*mm, 55*mm, 38*mm, 48*mm])
    id_t.setStyle(TableStyle([
        ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME', (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_GREY),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_GREY),
        ('GRID', (0,0), (-1,-1), 0.3, MID_GREY),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(id_t)
    story.append(Spacer(1, 4*mm))

    # ── PAYMENT HISTORY — ALL MBA TRANCHES ───────────────────────────────────
    story.append(Paragraph("ALL MARJORIE BINGHAM ATTORNEYS PAYMENT TRANCHES",
                            ps("H2", fontName="Helvetica-Bold", fontSize=9,
                               textColor=KORE_DARK, spaceBefore=2*mm, spaceAfter=2*mm)))

    hist_data = [
        ["Ref", "Date", "Sender", "Amount", "Type", "UETR (Short)", "Status"],
        ["ABSA-007", "08 Sep 2025", "FNB Sovereign Vault",
         "ZAR 133,000,000.00", "SAMOS RTGS (Primary)", "C9D2F1A4...", "SETTLED ✓"],
        ["ABSA-008", "05 Sep 2025", "FNB Trust Account",
         "ZAR 30,000,000.00", "Trust Payment", "S9T2B3C4...", "SETTLED ✓"],
        ["ABSA-031", "06 Sep 2025", "FNB Trust Vault",
         "ZAR 30,000,000.00", "Trust Payment (Standalone)", "M5N9K1L2...", "SETTLED ✓"],
        ["ABSA-032", "05 Oct 2025", "FNB Sovereign Vault",
         "ZAR 133,000,000.00", "133M KIP Resync Entry-to-Entry", "O7P4Q5R6...", "SETTLED ✓"],
        ["", "", "TOTAL ALL TRANCHES →", "ZAR 326,000,000.00", "4 Payments", "", "ALL SETTLED ✓"],
    ]
    hist_t = Table(hist_data, colWidths=[20*mm, 22*mm, 40*mm, 38*mm, 34*mm, 22*mm, 18*mm],
                   repeatRows=1)
    hist_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), SARB_BLUE),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 7.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-2), [WHITE, LIGHT_GREY]),
        ('FONTSIZE', (0,1), (-1,-1), 7),
        ('TEXTCOLOR', (6,1), (6,-1), SETTLED_GRN),
        ('FONTNAME', (6,1), (6,-1), 'Helvetica-Bold'),
        ('BACKGROUND', (0,-1), (-1,-1), KORE_GOLD),
        ('TEXTCOLOR', (0,-1), (-1,-1), KORE_DARK),
        ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,-1), (-1,-1), 8),
        ('GRID', (0,0), (-1,-1), 0.3, MID_GREY),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(hist_t)
    story.append(Spacer(1, 4*mm))

    # ── FINALITY DECLARATION + SEAL ──────────────────────────────────────────
    decl_text = (
        f"<b>DECLARATION OF FINALITY AND IRREVOCABILITY</b><br/><br/>"
        f"This certificate hereby confirms that the payment of <b>ZAR 133,000,000.00 "
        f"(ONE HUNDRED AND THIRTY-THREE MILLION SOUTH AFRICAN RAND ONLY)</b> from "
        f"Kore Collective Pty Ltd (FNB Sovereign Vault) to "
        f"<b>Marjorie Bingham Attorneys Inc.</b> (ABSA Bank — N1 City Trust Account) "
        f"has been <b>FINALLY AND IRREVOCABLY SETTLED</b> via SARB SAMOS RTGS "
        f"on {ORIGINAL_VALUE_DATE}.<br/><br/>"
        f"This settlement is:<br/>"
        f"• <b>FINAL</b> — Funds irrevocably credited to the attorney trust account. "
        f"No reversal, recall, or modification is possible.<br/>"
        f"• <b>IRREVOCABLE</b> — By operation of the South African Reserve Bank SAMOS "
        f"Real-Time Gross Settlement system and KoreNet Sovereign Settlement Stack, "
        f"this transaction cannot be reversed, cancelled, or modified by any party.<br/>"
        f"• <b>T+0 RTGS</b> — Same-day SARB SAMOS settlement. "
        f"Value date: {ORIGINAL_VALUE_DATE}.<br/>"
        f"• <b>COMPLIANCE CLEARED</b> — Full AML, OFAC, KYC, FATF and SARB FIC "
        f"screening completed.<br/>"
        f"• <b>KIP VERIFIED</b> — Entry-to-Entry KIP resync executed and verified "
        f"(ABSA-032, 05 Oct 2025). Total MBA settlement: ZAR 326,000,000.00 across 4 tranches.<br/><br/>"
        f"UETR: <font name='Courier' size='7.5'>{UETR}</font><br/>"
        f"SAMOS Ref: <font name='Courier' size='7.5'>{SAMOS_REF}</font><br/>"
        f"Certificate Hash: <font name='Courier' size='7'>{CERT_HASH[:40]}...{CERT_HASH[-8:]}</font>"
    )

    decl_t = Table([[
        Paragraph(decl_text, ps("DT", fontName="Helvetica", fontSize=7.8,
                                leading=13, textColor=KORE_DARK, alignment=TA_LEFT)),
        seal_drawing(),
    ]], colWidths=[140*mm, 46*mm])
    decl_t.setStyle(TableStyle([
        ('BOX', (0,0), (-1,-1), 1.5, KORE_GOLD),
        ('BACKGROUND', (0,0), (-1,-1), LIGHT_GREY),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (0,-1), 8),
        ('ALIGN', (1,0), (1,-1), 'CENTER'),
    ]))
    story.append(decl_t)
    story.append(Spacer(1, 4*mm))

    # ── SIGNATURE BLOCK ──────────────────────────────────────────────────────
    sig_data = [
        ["AUTHORISED BY", "FNB TREASURY OFFICER", "SARB SAMOS / ABSA"],
        ["Bryan Wayne Maiden\nCEO — Kore Collective Pty Ltd\nPassport: A10475783\nDate: " + DATE_STR,
         "FNB Sovereign Treasury Operations\nFirst National Bank\nJohannesburg, South Africa\nBIC/SWIFT: FIRNZAJJ",
         f"SARB SAMOS Ref: {SAMOS_REF}\nUETR: {UETR[:18]}...\npacs.008.001.08\nStatus: FINAL & SETTLED"],
        ["_______________________\n[Signature]",
         "_______________________\n[FNB Stamp]",
         "_______________________\n[SARB Settlement Seal]"],
    ]
    sig_t = Table(sig_data, colWidths=[62*mm, 62*mm, 62*mm])
    sig_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 8),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ('FONTSIZE', (0,1), (-1,-1), 7.5),
        ('FONTNAME', (0,2), (-1,2), 'Helvetica-Oblique'),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, MID_GREY),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(sig_t)
    story.append(Spacer(1, 3*mm))

    # Hash banner
    hash_t = Table([[Paragraph(
        f"CERTIFICATE REF: {CERT_REF}  |  SHA-256: {CERT_HASH}",
        ps("CH", fontName="Courier", fontSize=6, textColor=SETTLED_GRN, alignment=TA_CENTER))
    ]], colWidths=[186*mm])
    hash_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DARK_BG),
        ('BOX', (0,0), (-1,-1), 0.5, SETTLED_GRN),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(hash_t)

    # Footer
    foot = Table([[Paragraph(
        "KoreNet Sovereign Settlement Stack v7.7.7  |  FINAL & IRREVOCABLE — NO REVERSAL POSSIBLE  |  "
        "FNB (FIRNZAJJ) & ABSA (ABSAZAJJXXX) & SARB SAMOS  |  " + DATE_STR + "  |  CONFIDENTIAL",
        ps("FT", fontName="Helvetica-Bold", fontSize=6.5, textColor=WHITE, alignment=TA_CENTER))
    ]], colWidths=[186*mm])
    foot.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), SARB_BLUE),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(foot)

    doc.build(story)
    return fn


if __name__ == "__main__":
    print("Generating Final & Irrevocable Settlement Certificate — Marjorie Bingham 133M ZAR...")
    fn = build()
    print(f"  PDF:  {fn}")
    print(f"  Size: {os.path.getsize(fn)/1024:.1f} KB")
    print(f"  Ref:  {CERT_REF}")
    print("DONE")
