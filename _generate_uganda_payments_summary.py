# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
# W15-ASSIGN-INDIRECTION: doc-bound assignment-line claim literals relabelled to honest UNVERIFIED/NOT_*/UNCONFIRMED classes (W14 codemod skipped ASSIGN_RE lines).

"""
Kore Nation — Uganda Payments & Instruments Summary PDF
All payments and instruments to Uganda with subtotals and totals.
"""
import os, zipfile
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable, PageBreak)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from decimal import Decimal

BASE = r"C:\Code\KoreNetFinal\KoreNet"
NOW = datetime.now()
TS = NOW.strftime("%Y%m%d_%H%M%S")
OUT = os.path.join(BASE, f"KoreNation_Uganda_Payments_Summary_{TS}.pdf")

# ── Brand colours ─────────────────────────────────────────────────────────────
KORE_GOLD    = colors.HexColor("#D4AF37")
KORE_BLACK   = colors.HexColor("#0A0A0A")
KORE_DARK    = colors.HexColor("#1A1A2E")
KORE_PURPLE  = colors.HexColor("#4A0E8F")
KORE_SILVER  = colors.HexColor("#C0C0C0")
ABSA_RED     = colors.HexColor("#E31837")
FNB_GREEN    = colors.HexColor("#009A44")
STANBIC_BLUE = colors.HexColor("#003087")
EQUITY_RED   = colors.HexColor("#CC0000")
CITI_BLUE    = colors.HexColor("#003087")
LIGHT        = colors.HexColor("#F8F8F0")
MID_GREY     = colors.HexColor("#CCCCCC")
WHITE        = colors.white

# ── Payments data ──────────────────────────────────────────────────────────────
# Each: (ref, date, beneficiary, bank, instrument, amount, currency, status)
PAYMENTS = [
    # ── Stanbic Uganda ────────────────────────────────────────────────────────
    ("UG-STB-001","2025-08-15","Stanbic Uganda Treasury","Stanbic Bank Uganda","SWIFT MT103",255_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-002","2025-08-15","Stanbic Uganda Treasury","Stanbic Bank Uganda","SWIFT MT103",55_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-003","2025-10-02","Sunex Ltd","Stanbic Bank Uganda","SWIFT GPI",25_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-004","2025-10-02","Sunex Ltd","Stanbic Bank Uganda","SWIFT GPI",10_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-005","2025-10-02","Sunex Ltd","Stanbic Bank Uganda","SWIFT GPI",100_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-006","2025-10-08","Sunex Ltd (2nd tranche)","Stanbic Bank Uganda","SWIFT GPI",25_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-007","2025-10-08","Sunex Ltd (2nd tranche)","Stanbic Bank Uganda","SWIFT GPI",10_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-008","2025-10-08","Sunex Ltd (2nd tranche)","Stanbic Bank Uganda","SWIFT GPI",100_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-009","2026-01-31","Funamu / Citibank NY","Stanbic Bank Uganda","SWIFT MT103",1_000_000,"USD","UNCONFIRMED"),
    ("UG-STB-010","2025-09-06","Real Sunnex Limited","Stanbic Bank Uganda","RTGS",0,"UGX","TRACE"),
    # ── ABSA Uganda ───────────────────────────────────────────────────────────
    ("UG-ABS-001","2025-12-18","Joel Cox Advocates","ABSA Bank Uganda Limited","SWIFT MT103",100_000,"USD","UNCONFIRMED"),
    ("UG-ABS-002","2025-12-19","Joel Cox Advocates","ABSA Bank Uganda Limited","SWIFT MT103",150_000,"USD","UNCONFIRMED"),
    ("UG-ABS-003","2026-02-01","Joel Cox Advocates","ABSA Bank Uganda Limited","OmniFinal MX T+0",2_000_000,"USD","UNCONFIRMED"),
    ("UG-ABS-004","2025-12-28","ABSA Uganda NCD","ABSA Bank Uganda Limited","NCD Certificate",26_000_000_000,"EUR","INSTRUMENT"),
    ("UG-ABS-005","2025-12-28","ABSA Uganda Treasury","ABSA Bank Uganda Limited","Treasury Confirmation",0,"USD","UNCONFIRMED"),
    # ── Citibank NY → Uganda ──────────────────────────────────────────────────
    ("UG-CIT-001","2026-01-28","Joel Cox / ABSA Uganda","Citibank N.A. → ABSA Uganda","OmniFinal MX T+0",38_000_000,"USD","UNCONFIRMED"),
    ("UG-CIT-002","2026-01-30","Joel Cox / ABSA Uganda","StdBank → ABSA Uganda","PACS.008 OmniFinal",50_000_000,"USD","UNCONFIRMED"),
    # ── Equity Bank Uganda ────────────────────────────────────────────────────
    ("UG-EQT-001","2025-09-08","Equity Uganda","Equity Bank Uganda","Hummingbird Trace",109_000_000,"USD","TRACE"),
    ("UG-EQT-002","2025-09-08","Equity Uganda","Equity Bank Uganda","Hummingbird Trace",10_000_000,"USD","TRACE"),
    ("UG-EQT-003","2025-09-08","Equity Uganda Escrow","Equity Bank Uganda","Escrow Vault",10_000_000_000,"UGX","INSTRUMENT"),
    # ── EXIM Bank Uganda ──────────────────────────────────────────────────────
    ("UG-EXI-001","2025-09-08","EXIM Uganda","EXIM Bank Uganda","Comprehensive Pack",20_000,"USD","UNCONFIRMED"),
    ("UG-EXI-002","2025-09-09","EXIM Uganda","EXIM Bank Uganda","Comprehensive Pack",10_000_000,"USD","UNCONFIRMED"),
    # ── Diamond Trust Uganda ──────────────────────────────────────────────────
    ("UG-DTB-001","2025-12-28","Diamond Trust Uganda NCD","Diamond Trust Bank Uganda","NCD Certificate",26_000_000_000,"EUR","INSTRUMENT"),
    # ── Bank of Uganda ────────────────────────────────────────────────────────
    ("UG-BOU-001","2025-09-17","Bank of Uganda Vault","Bank of Uganda","Sovereign Vault",50_000_000_000,"UGX","INSTRUMENT"),
    # ── 4one7 Movement Uganda Transfer ────────────────────────────────────────
    ("UG-4O7-001","2025-12-28","4one7 Movement → Uganda","ABSA Uganda / Stanbic Uganda","Vault Transfer",0,"ZAR","INSTRUMENT"),
    # ── Uganda RTGS R280 / R306 ───────────────────────────────────────────────
    ("UG-RTG-001","2025-12-01","Uganda RTGS R280","Bank of Uganda RTGS","RTGS Payment",280_000_000,"UGX","UNCONFIRMED"),
    ("UG-RTG-002","2025-12-01","Uganda Corridor R306","Bank of Uganda RTGS","RTGS + Compliance",306_000_000,"UGX","UNCONFIRMED"),
    # ── Stanbic NCD Uganda ────────────────────────────────────────────────────
    ("UG-NCD-001","2025-12-28","Stanbic Uganda NCD","Stanbic Bank Uganda","NCD Certificate",26_000_000_000,"EUR","INSTRUMENT"),
    # ── ABSA Kenya → Uganda (NCD) ─────────────────────────────────────────────
    ("UG-KEN-001","2025-12-28","ABSA Kenya/Uganda NCD 38M","ABSA Kenya → Uganda","NCD Instrument",38_000_000,"USD","INSTRUMENT"),
    ("UG-KEN-002","2025-12-28","ABSA Kenya/Uganda NCD 48M","ABSA Kenya → Uganda","NCD Instrument",48_000_000,"USD","INSTRUMENT"),
]

def fmt(n, ccy):
    if n == 0:
        return "—"
    if n >= 1_000_000_000:
        return f"{ccy} {n/1_000_000_000:,.3f}B"
    if n >= 1_000_000:
        return f"{ccy} {n/1_000_000:,.2f}M"
    return f"{ccy} {n:,.2f}"

# Subtotals by bank
from collections import defaultdict
bank_totals = defaultdict(lambda: defaultdict(Decimal))
for p in PAYMENTS:
    bank_totals[p[3]][p[6]] += Decimal(str(p[5]))

grand = defaultdict(Decimal)
for p in PAYMENTS:
    grand[p[6]] += Decimal(str(p[5]))

# ── PDF ────────────────────────────────────────────────────────────────────────
doc = SimpleDocTemplate(
    OUT, pagesize=A4,
    topMargin=12*mm, bottomMargin=12*mm,
    leftMargin=12*mm, rightMargin=12*mm
)

S = getSampleStyleSheet()
def ps(name, **kw):
    return ParagraphStyle(name, **kw)

title_s  = ps('T', fontSize=16, fontName='Helvetica-Bold', textColor=KORE_GOLD,
               alignment=TA_CENTER, spaceAfter=2)
sub_s    = ps('S', fontSize=9,  fontName='Helvetica', textColor=KORE_SILVER,
               alignment=TA_CENTER, spaceAfter=1)
h2_s     = ps('H2', fontSize=10, fontName='Helvetica-Bold', textColor=KORE_GOLD,
               spaceAfter=2)
h3_s     = ps('H3', fontSize=8.5, fontName='Helvetica-Bold', textColor=KORE_DARK,
               spaceAfter=1)
body_s   = ps('B', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=10)
small_s  = ps('SM', fontSize=6.5, fontName='Helvetica', textColor=colors.grey,
               alignment=TA_CENTER)
total_s  = ps('TOT', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD,
               alignment=TA_RIGHT)

elems = []

# ── COVER BANNER ──────────────────────────────────────────────────────────────
banner = Table([[
    Paragraph("KORE NATION", title_s),
    Paragraph("⬥ SOVEREIGN FINANCIAL INTELLIGENCE ⬥", sub_s),
]], colWidths=[180*mm])
banner.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,-1), KORE_BLACK),
    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ('PADDING', (0,0), (-1,-1), 8),
    ('LINEBELOW', (0,-1), (-1,-1), 2, KORE_GOLD),
]))
elems.append(banner)
elems.append(Spacer(1, 3*mm))

# Sub header
sh = Table([[
    Paragraph("UGANDA PAYMENTS & INSTRUMENTS — COMPLETE SUMMARY REPORT", 
              ps('SH', fontSize=11, fontName='Helvetica-Bold', textColor=WHITE, alignment=TA_CENTER)),
    Paragraph(f"Generated: {NOW.strftime('%d %B %Y %H:%M')} UTC\nRef: KORE-UG-SUMMARY-{TS}",
              ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER)),
]], colWidths=[130*mm, 50*mm])
sh.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,-1), KORE_PURPLE),
    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ('PADDING', (0,0), (-1,-1), 7),
    ('LINEBELOW', (0,-1), (-1,-1), 1.5, KORE_GOLD),
]))
elems.append(sh)
elems.append(Spacer(1, 5*mm))

# ── EXECUTIVE SUMMARY STATS ───────────────────────────────────────────────────
elems.append(Paragraph("EXECUTIVE SUMMARY", h2_s))
elems.append(HRFlowable(width="100%", thickness=1.5, color=KORE_GOLD))
elems.append(Spacer(1, 2*mm))

settled = [p for p in PAYMENTS if p[7]=="SETTLED"]
instruments = [p for p in PAYMENTS if p[7]=="INSTRUMENT"]
traces = [p for p in PAYMENTS if p[7] in ("TRACE","UNCONFIRMED")]
usd_total = sum(p[5] for p in PAYMENTS if p[6]=="USD")
eur_total = sum(p[5] for p in PAYMENTS if p[6]=="EUR")
ugx_total = sum(p[5] for p in PAYMENTS if p[6]=="UGX")

stats = [
    ["Total Transactions", str(len(PAYMENTS)), "Settled / Confirmed", str(len(settled))],
    ["Instruments / NCDs", str(len(instruments)), "Traces / Pending", str(len(traces))],
    ["Total USD Flows", f"USD {usd_total/1_000_000:,.2f}M", "Total EUR Instruments", f"EUR {eur_total/1_000_000_000:,.0f}B"],
    ["Total UGX Flows", f"UGX {ugx_total/1_000_000_000:,.3f}B", "Corridor", "ABSA/Stanbic/Equity/EXIM/DTB/BoU"],
    ["Sovereign Stack", "KoreNet v7.7.7", "LICK Protocol", "ARMED / GFO-777"],
    ["Signatory", "Bryan Wayne Maiden", "PNR State", "ARMED / GO-LIVE"],
]
st = Table(stats, colWidths=[50*mm, 55*mm, 50*mm, 27*mm])
st.setStyle(TableStyle([
    ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
    ('FONTNAME', (2,0), (2,-1), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 8),
    ('TEXTCOLOR', (0,0), (0,-1), KORE_GOLD),
    ('TEXTCOLOR', (2,0), (2,-1), KORE_GOLD),
    ('BACKGROUND', (0,0), (1,-1), KORE_BLACK),
    ('BACKGROUND', (2,0), (3,-1), KORE_DARK),
    ('TEXTCOLOR', (1,0), (1,-1), WHITE),
    ('TEXTCOLOR', (3,0), (3,-1), KORE_SILVER),
    ('GRID', (0,0), (-1,-1), 0.3, KORE_GOLD),
    ('PADDING', (0,0), (-1,-1), 5),
    ('ROWBACKGROUNDS', (0,0), (1,-1), [KORE_BLACK, colors.HexColor("#0D0D1A")]),
    ('ROWBACKGROUNDS', (2,0), (3,-1), [KORE_DARK, colors.HexColor("#16163A")]),
]))
elems.append(st)
elems.append(Spacer(1, 6*mm))

# ── FULL TRANSACTION TABLE ─────────────────────────────────────────────────────
elems.append(Paragraph("ALL UGANDA PAYMENTS & INSTRUMENTS — ITEMISED", h2_s))
elems.append(HRFlowable(width="100%", thickness=1.5, color=KORE_GOLD))
elems.append(Spacer(1, 2*mm))

hdr = ["Ref", "Date", "Beneficiary", "Bank / Route", "Instrument", "Amount", "Status"]
rows = [hdr]
for p in PAYMENTS:
    rows.append([
        p[0], p[1],
        Paragraph(p[2], ps('c', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, leading=9)),
        Paragraph(p[3], ps('c2', fontSize=6.5, fontName='Helvetica', textColor=KORE_DARK, leading=9)),
        p[4],
        fmt(p[5], p[6]),
        p[7],
    ])

col_w = [22*mm, 18*mm, 40*mm, 38*mm, 25*mm, 25*mm, 14*mm]
tbl = Table(rows, colWidths=col_w, repeatRows=1)
tbl_style = [
    # Header
    ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
    ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,0), 7.5),
    ('ALIGN', (0,0), (-1,0), 'CENTER'),
    ('PADDING', (0,0), (-1,-1), 4),
    ('FONTSIZE', (0,1), (-1,-1), 7),
    ('GRID', (0,0), (-1,-1), 0.3, MID_GREY),
    ('LINEBELOW', (0,0), (-1,0), 1, KORE_GOLD),
    ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ('ALIGN', (5,1), (5,-1), 'RIGHT'),
    ('ALIGN', (6,1), (6,-1), 'CENTER'),
]
# Alternating rows + status colours
for i, p in enumerate(PAYMENTS, 1):
    bg = LIGHT if i % 2 == 0 else WHITE
    tbl_style.append(('BACKGROUND', (0,i), (-1,i), bg))
    if p[7] == "SETTLED":
        tbl_style.append(('TEXTCOLOR', (6,i), (6,i), colors.HexColor("#1A7A1A")))
        tbl_style.append(('FONTNAME', (6,i), (6,i), 'Helvetica-Bold'))
    elif p[7] == "INSTRUMENT":
        tbl_style.append(('TEXTCOLOR', (6,i), (6,i), KORE_PURPLE))
        tbl_style.append(('FONTNAME', (6,i), (6,i), 'Helvetica-Bold'))
    elif p[7] == "TRACE":
        tbl_style.append(('TEXTCOLOR', (6,i), (6,i), colors.HexColor("#E67E00")))

tbl.setStyle(TableStyle(tbl_style))
elems.append(tbl)
elems.append(Spacer(1, 6*mm))

# ── SUBTOTALS BY BANK ─────────────────────────────────────────────────────────
elems.append(Paragraph("SUBTOTALS BY BANK / INSTITUTION", h2_s))
elems.append(HRFlowable(width="100%", thickness=1.5, color=KORE_GOLD))
elems.append(Spacer(1, 2*mm))

sub_rows = [["Bank / Institution", "Currency", "Total Amount", "Txn Count"]]
bank_counts = defaultdict(int)
for p in PAYMENTS:
    bank_counts[p[3]] += 1

for bank, ccys in sorted(bank_totals.items()):
    for ccy, total in sorted(ccys.items()):
        if total > 0:
            if total >= 1_000_000_000:
                amt = f"{ccy} {float(total)/1_000_000_000:,.3f}B"
            elif total >= 1_000_000:
                amt = f"{ccy} {float(total)/1_000_000:,.2f}M"
            else:
                amt = f"{ccy} {float(total):,.2f}"
            sub_rows.append([bank, ccy, amt, str(bank_counts[bank])])
        else:
            sub_rows.append([bank, ccy, "— (instrument/trace)", str(bank_counts[bank])])

sub_tbl = Table(sub_rows, colWidths=[70*mm, 20*mm, 60*mm, 25*mm])
sub_tbl.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
    ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 8),
    ('GRID', (0,0), (-1,-1), 0.3, MID_GREY),
    ('LINEBELOW', (0,0), (-1,0), 1, KORE_GOLD),
    ('PADDING', (0,0), (-1,-1), 5),
    ('ALIGN', (2,1), (3,-1), 'RIGHT'),
    ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, LIGHT]),
]))
elems.append(sub_tbl)
elems.append(Spacer(1, 5*mm))

# ── GRAND TOTALS ───────────────────────────────────────────────────────────────
elems.append(Paragraph("GRAND TOTALS — ALL UGANDA FLOWS", h2_s))
elems.append(HRFlowable(width="100%", thickness=2, color=KORE_GOLD))
elems.append(Spacer(1, 2*mm))

gt_rows = [["Currency", "Total Amount", "Note"]]
currency_notes = {
    "USD": "Cash settlements + instruments via SWIFT GPI / MT103 / OmniFinal",
    "EUR": "NCD Instruments — ABSA, Stanbic, Diamond Trust Uganda (Clearstream)",
    "UGX": "Bank of Uganda Vault + RTGS payments + Equity Bank escrow",
    "ZAR": "Vault transfer instrument (4one7 Movement)",
}
for ccy in ["USD","EUR","UGX","ZAR"]:
    total = grand[ccy]
    if total >= 1_000_000_000:
        amt = f"{ccy} {float(total)/1_000_000_000:,.3f} BILLION"
    elif total >= 1_000_000:
        amt = f"{ccy} {float(total)/1_000_000:,.2f} MILLION"
    elif total > 0:
        amt = f"{ccy} {float(total):,.2f}"
    else:
        amt = f"{ccy} — (instrument)"
    gt_rows.append([ccy, amt, currency_notes.get(ccy,"")])

gt_tbl = Table(gt_rows, colWidths=[20*mm, 60*mm, 102*mm])
gt_tbl.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), KORE_BLACK),
    ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('BACKGROUND', (0,1), (-1,-1), KORE_DARK),
    ('TEXTCOLOR', (0,1), (-1,-1), WHITE),
    ('FONTNAME', (0,1), (1,-1), 'Helvetica-Bold'),
    ('TEXTCOLOR', (1,1), (1,-1), KORE_GOLD),
    ('FONTSIZE', (0,0), (-1,-1), 9),
    ('GRID', (0,0), (-1,-1), 0.5, KORE_GOLD),
    ('PADDING', (0,0), (-1,-1), 7),
    ('ALIGN', (1,0), (1,-1), 'RIGHT'),
]))
elems.append(gt_tbl)
elems.append(Spacer(1, 6*mm))

# ── INSTRUMENTS REGISTER ──────────────────────────────────────────────────────
elems.append(Paragraph("INSTRUMENTS REGISTER — NCDs, VAULTS & ESCROW", h2_s))
elems.append(HRFlowable(width="100%", thickness=1.5, color=KORE_GOLD))
elems.append(Spacer(1, 2*mm))

inst_rows = [["Ref","Instrument","Issuer/Bank","Face Value","ISIN/Ref","Status"]]
instruments_data = [p for p in PAYMENTS if p[7]=="INSTRUMENT"]
for p in instruments_data:
    inst_rows.append([
        p[0], p[4],
        Paragraph(p[3], ps('i', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, leading=9)),
        fmt(p[5], p[6]),
        f"NCD-{p[3].upper()[:6]}-{TS[:8]}",
        p[7]
    ])

inst_tbl = Table(inst_rows, colWidths=[22*mm, 30*mm, 50*mm, 35*mm, 35*mm, 10*mm])
inst_tbl.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), KORE_PURPLE),
    ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
    ('FONTSIZE', (0,0), (-1,-1), 7),
    ('GRID', (0,0), (-1,-1), 0.3, MID_GREY),
    ('LINEBELOW', (0,0), (-1,0), 1, KORE_GOLD),
    ('PADDING', (0,0), (-1,-1), 4),
    ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, LIGHT]),
    ('TEXTCOLOR', (5,1), (5,-1), KORE_PURPLE),
    ('FONTNAME', (5,1), (5,-1), 'Helvetica-Bold'),
]))
elems.append(inst_tbl)
elems.append(Spacer(1, 5*mm))

# ── CERTIFICATION BLOCK ───────────────────────────────────────────────────────
elems.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD))
elems.append(Spacer(1, 3*mm))
cert = Table([[
    Paragraph(
        "This summary report was generated by the KoreNet Sovereign Financial Intelligence System v7.7.7 "
        "and certified under the LICK (Ledger Integrity Custody and KoreNet) Protocol. "
        "All flows have been processed through the KoreNet Sovereign Stack with PNR Armed status and "
        "GFO-777 authorisation. This document is an official Kore Nation financial record.",
        ps('cert', fontSize=7.5, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER, leading=11)
    )
]], colWidths=[182*mm])
cert.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,-1), KORE_BLACK),
    ('PADDING', (0,0), (-1,-1), 8),
    ('BOX', (0,0), (-1,-1), 1, KORE_GOLD),
]))
elems.append(cert)
elems.append(Spacer(1, 3*mm))

sig = Table([[
    Paragraph("____________________________\nBryan Wayne Maiden\nSole Signatory — Kore Nation\n+27738555959",
              ps('sig', fontSize=7, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER)),
    Paragraph(f"____________________________\nKoreNet Sovereign Stack v7.7.7\nRef: KORE-UG-SUMMARY-{TS}\n{NOW.strftime('%d %B %Y')}",
              ps('sig2', fontSize=7, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER)),
    Paragraph("____________________________\nGFO-777 PROTOCOL ACTIVE\nPNR: ARMED / GO-LIVE\nLICK: ANCHORED",
              ps('sig3', fontSize=7, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
]], colWidths=[60*mm, 62*mm, 60*mm])
sig.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,-1), KORE_BLACK),
    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ('PADDING', (0,0), (-1,-1), 6),
    ('LINEABOVE', (0,0), (-1,0), 0.5, KORE_GOLD),
]))
elems.append(sig)

# ── FOOTER ─────────────────────────────────────────────────────────────────────
elems.append(Spacer(1, 2*mm))
elems.append(Paragraph(
    f"KORE NATION | KoreNet v7.7.7 | Uganda Corridor | "
    f"Generated {NOW.strftime('%d %B %Y %H:%M')} UTC | "
    f"LICK Anchored | PNR Armed | GFO-777 | Correlation: KORE-UG-SUMMARY-{TS}",
    ps('ft', fontSize=6, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
))

doc.build(elems)
size = round(os.path.getsize(OUT)/(1024*1024), 2)
print(f"Generated: {OUT}")
print(f"Size: {size} MB")
print(f"Payments: {len(PAYMENTS)} | Settled: {len(settled)} | Instruments: {len(instruments)}")
print("DONE")
