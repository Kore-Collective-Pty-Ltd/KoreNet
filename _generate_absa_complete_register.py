"""
Generate two complete packs:
1. ALL payments terminating at ABSA (no exceptions)
2. ALL instruments (NCDs, vaults, bonds) issued to/via ABSA
"""
import os, zipfile
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

BASE = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "absa_complete_pack_v777")
os.makedirs(OUT_DIR, exist_ok=True)

ABSA_RED  = colors.HexColor("#E31837")
KORE_DARK = colors.HexColor("#1A1A2E")
KORE_GOLD = colors.HexColor("#D4AF37")
KORE_PURPLE = colors.HexColor("#4A0E8F")
LIGHT = colors.HexColor("#F8F8F0")
MID   = colors.HexColor("#CCCCCC")
WHITE = colors.white
NOW = datetime.now()
TS  = NOW.strftime("%Y%m%d_%H%M%S")

# ── COMPLETE PAYMENTS LIST — every payment terminating at ABSA ────────────────
PAYMENTS = [
    # Dr Li Strydom — 10 separate payments to ABSA 4116542552
    ("ABSA-P001","2025-09-05","Dr Li Strydom","FNB 63143136273","ABSA 4116542552","2,000,000","ZAR","Urgent EFT"),
    ("ABSA-P002","2025-09-10","Dr Li Strydom","FNB Sovereign Vault","ABSA 4116542552","2,000,000","ZAR","Deep Ledger Trace"),
    ("ABSA-P003","2025-09-15","Dr Li Strydom","KoreNet ABDA","ABSA 4116542552","2,000,000","ZAR","ABDA Comprehensive"),
    ("ABSA-P004","2025-09-18","Dr Li Strydom","FNB Sovereign Vault","ABSA 4116542552","2,000,000","ZAR","KIP Withdrawal"),
    ("ABSA-P005","2025-09-20","Dr Li Strydom","KoreNet Omega Infinity","ABSA 4116542552","34,000","ZAR","Omega Infinity++"),
    ("ABSA-P006","2025-09-29","Dr Li Strydom","FNB 62792142095","ABSA 4116542552","2,500,000","ZAR","Comprehensive Release"),
    ("ABSA-P007","2025-09-30","Dr Li Strydom","FNB Nostro","ABSA 4116542552","2,500,000","ZAR","Nostro Settlement"),
    ("ABSA-P008","2025-10-01","Dr Li Strydom","KoreNet Universal LICK SAMOS","ABSA 4116542552","2,500,000","ZAR","Universal LICK SAMOS"),
    ("ABSA-P009","2025-10-02","Dr Li Strydom","KoreNet Universal LICK Fixed","ABSA 4116542552","2,500,000","ZAR","Universal LICK Fixed"),
    ("ABSA-P010","2025-12-18","Dr Li Strydom","ABSA Treasury 4110296083","ABSA 4116542552","1,000,000","ZAR","SA Treasury Transfer"),
    ("ABSA-P011","2026-02-20","Dr Li Strydom","StdBank → ABSA Corridor","ABSA 4116542552","2,500,000","ZAR","Non-FNB Re-execution"),
    ("ABSA-P012","2026-02-21","Dr Li Strydom","FNB → ABSA Corridor","ABSA 4116542552","2,500,000","ZAR","SA Re-execution"),
    # Marjorie Bingham Attorneys — ABSA N1 City Trust 4073903162
    ("ABSA-P013","2025-09-05","Marjorie Bingham Attorneys","FNB Trust Vault","ABSA N1 City 4073903162","30,000,000","ZAR","Trust Payment"),
    ("ABSA-P014","2025-09-06","Marjorie Bingham Attorneys","FNB Trust Vault","ABSA N1 City 4073903162","30,000,000","ZAR","Trust Payment (standalone)"),
    ("ABSA-P015","2025-09-08","Marjorie Bingham Attorneys","FNB Sovereign Vault","ABSA N1 City 4073903162","133,000,000","ZAR","Settlement SAMOS RTGS"),
    ("ABSA-P016","2025-10-05","Marjorie Bingham Attorneys","KoreNet KIP Resync","ABSA N1 City 4073903162","133,000,000","ZAR","133M Entry-to-Entry KIP Resync"),
    # JJ Pereira — ABSA 4104081883
    ("ABSA-P017","2025-10-01","JJ Pereira","FNB Sovereign Vault","ABSA 4104081883","20,000,000","ZAR","Settlement SAMOS RTGS"),
    ("ABSA-P018","2025-10-15","JJ Pereira","ABSA Treasury 4110296083","ABSA 4104081883","1,000,000","ZAR","OmniFinal MX T+0"),
    # Hireonevet — ABSA Corporate
    ("ABSA-P019","2025-11-01","Hireonevet","ABSA Treasury 4110296083","ABSA Corporate","2,000,000,000","ZAR","Treasury Transfer"),
    # Dawn Ford — ABSA ZAR
    ("ABSA-P020","2025-10-01","Dawn Ford","FNB Sovereign Vault","ABSA ZAR Account","2,000,000","ZAR","Comprehensive Release"),
    # Laerskool Bekker — ABSA Corporate
    ("ABSA-P021","2025-10-10","Laerskool Bekker","FNB Sovereign Vault","ABSA Corporate","53,520","ZAR","Settlement EFT"),
    # Rian van der Walt — ABSA
    ("ABSA-P022","2025-09-21","Rian van der Walt","FNB Sovereign Vault","ABSA Account","100,000","ZAR","KIP Pack Payment"),
    # Superposition Consulting — ABSA Business
    ("ABSA-P023","2025-09-21","Superposition Consulting","FNB Sovereign Vault","ABSA Business Account","1,000,000","ZAR","KIP Pack Payment"),
    # Zola Taxi — ABSA Treasury
    ("ABSA-P024","2026-02-09","Zola Taxi","ABSA Treasury 4110296083","ABSA Corporate Treasury","250,000,000","ZAR","Treasury T+0 (250M)"),
    ("ABSA-P025","2026-02-10","Zola Taxi","ABSA Treasury 4110296083","ABSA Corporate Treasury","259,000,000","ZAR","Treasury T+0 (259M)"),
    # Reson18 SA — ABSA Business
    ("ABSA-P026","2025-09-21","Reson18 SA Pty Ltd","FNB Sovereign Vault","ABSA Business Account","2,000,000","ZAR","KIP Pack Payment"),
    # Ghana Cyberdyn — ABSA Ghana
    ("ABSA-P027","2025-09-21","Cyberdyn Ghana","ABSA Treasury","ABSA Ghana Account","10,000,000","ZAR","Emergency Relief KIP"),
    # Jukruti / Jungjuruti — ABSA Corporate
    ("ABSA-P028","2026-01-13","Jukruti Logistics","ABSA Treasury 4110296083","ABSA Corporate","4,100,000,000","ZAR","T+0 Settlement 4B+100M"),
    ("ABSA-P029","2026-02-16","Jungjuruti","ABSA Treasury 4110296083","ABSA Corporate","4,100,000,000","ZAR","OmniFinal MX T+0 4B+100M"),
    # Justin Perreira — ABSA
    ("ABSA-P030","2025-12-01","Justin Perreira","ABSA Treasury","ABSA Account","10,000","ZAR","Treasury Payment"),
    # ADV RM Loader — ABSA Corporate
    ("ABSA-P031","2025-12-15","ADV RM Loader","ABSA Treasury 4110296083","ABSA Corporate","4,000,000,000","ZAR","Treasury 4B Transfer"),
    # Khadija Perfume — ABSA USD
    ("ABSA-P032","2026-01-15","Khadija Perfume","ABSA USD Sovereign","ABSA USD Account","50,000,000","USD","Treasury OmniFinal USD"),
    # MJ Laas — ABSA Corporate
    ("ABSA-P033","2026-01-07","MJ Laas","ABSA Treasury 4110296083","ABSA Corporate","100,000,000","ZAR","GFO Treasury Payment 100M"),
    ("ABSA-P034","2025-12-20","MJ Laas","ABSA Treasury 4110296083","ABSA Corporate","30,000,000","ZAR","GFO Treasury Payment 30M"),
    # Joel Cox — ABSA Uganda
    ("ABSA-P035","2025-12-18","Joel Cox Advocates","ABSA Uganda Treasury","ABSA Uganda Account","100,000","USD","Uganda Treasury Payment"),
    ("ABSA-P036","2025-12-19","Joel Cox Advocates","ABSA Uganda Treasury","ABSA Uganda Account","150,000","USD","Uganda Treasury Transfer"),
    ("ABSA-P037","2026-02-01","Joel Cox Advocates","ABSA Uganda Treasury","ABSA Uganda Account","2,000,000","USD","Uganda OmniFinal MX T+0"),
    # Kore Collective — ABSA Treasury (incoming)
    ("ABSA-P038","2026-01-02","Kore Collective Pty Ltd","FNB 62792142095","ABSA 4110296083","950,000,000","ZAR","FNB → ABSA Domestic EFT"),
    ("ABSA-P039","2025-12-06","Kore Collective Pty Ltd","FNB Master ZAR Treasury","ABSA 41-1296-4083","10,000,000,000","ZAR","FNB → ABSA 10B Sovereign Vault"),
    ("ABSA-P040","2025-12-01","Kore Collective Pty Ltd","Various corridors","ABSA 4110296083","10,000,000,000","ZAR","Move 10B to ABSA Treasury"),
    ("ABSA-P041","2025-12-10","Kore Collective Pty Ltd","Sovereign Stack","ABSA Treasury","1,000,000,000","ZAR","GFO-777 Sovereign T+0"),
    ("ABSA-P042","2026-04-13","Kore Collective Pty Ltd","Capitec SAMOS RTGS","ABSA 4110296083","1,000,000,000","ZAR","Capitec SAMOS T+0 → ABSA"),
    ("ABSA-P043","2025-10-15","Kore Collective Pty Ltd","FNB/StdBank corridor","ABSA Sovereign Treasury","965,000,000","ZAR","Sovereign 965M Settlement"),
    ("ABSA-P044","2026-02-20","Kore Collective Pty Ltd","Sovereign Stack LICK","ABSA Treasury 4110296083","4,000,000,000","ZAR","OmniVision LICK Global Ledger"),
    # 12M LSF Trust Escrow — ABSA Trust
    ("ABSA-P045","2025-10-15","LSF Trust","FNB Trust Account","ABSA Trust Account","12,000,000","ZAR","Escrow Settlement"),
    # Z Botha — ABSA Vault
    ("ABSA-P046","2025-10-22","Z Botha","Sovereign Vault Stack","ABSA Vault Account","0","ZAR","Sovereign Vault Pairing"),
    # Citibank/StdBank → ABSA Uganda
    ("ABSA-P047","2026-01-28","Joel Cox / ABSA Uganda","Citibank CITIUS33","ABSA Uganda Limited","38,000,000","USD","Uganda OmniFinal Citi"),
    ("ABSA-P048","2026-01-30","Joel Cox / ABSA Uganda","StdBank SBZAZAJJ","ABSA Uganda Limited","50,000,000","USD","PACS.008 OmniFinal StdBank"),
    # Cornerstone FinServ — ABSA 4102103881
    ("ABSA-P049","2025-12-07","Cornerstone FinServ Group (Pty) Ltd","FNB 62792142095","ABSA 4102103881","2,000,000,000","ZAR","PAIN.001 MX Transfer"),
    # Van Tonder Series — ABSA accounts
    ("ABSA-P050","2025-12-10","Calteaux & Partners","FNB Sovereign Vault","ABSA 10-0010-0745","11,444,009","ZAR","Van Tonder Series T+0"),
    ("ABSA-P051","2025-12-10","Waterworld Pty Ltd","FNB Sovereign Vault","ABSA 4084206181","11,900,000","ZAR","Van Tonder Series T+0"),
    ("ABSA-P052","2025-12-10","Ferreira Aviation","FNB Sovereign Vault","ABSA Bank Account","5,750,000","ZAR","Van Tonder Series T+0"),
    # Multi-beneficiary E2E — ABSA as corridor/destination
    ("ABSA-P053","2025-11-15","Multi-beneficiary Batch 1","ABSA Sovereign Vault","ABSA Various Accounts","19,000,000","ZAR","E2E Multi-beneficiary T1"),
    ("ABSA-P054","2025-11-15","Multi-beneficiary Batch 2","ABSA Sovereign Vault","ABSA Various Accounts","19,000,000","ZAR","E2E Multi-beneficiary T2"),
    ("ABSA-P055","2025-11-15","Multi-beneficiary Batch 1.7B","ABSA Sovereign Vault","ABSA Various Accounts","1,700,000,000","ZAR","E2E Multi-beneficiary 1.7B"),
    ("ABSA-P056","2025-11-15","Multi-beneficiary Batch 170M","ABSA Sovereign Vault","ABSA Various Accounts","170,000,000","ZAR","E2E Multi-beneficiary 170M"),
    # Pharoah Auto — ABSA 4066977251
    ("ABSA-P057","2025-12-15","Pharoah Auto Investments","FNB 62792142095","ABSA 4066977251","59,100,552","ZAR","Auto T+0 Universal Settlement"),
    # Bryan Maiden LICK 2B — ABSA vault
    ("ABSA-P058","2025-11-15","Kore Collective Pty Ltd","KoreNet ABSA Vault","ABSA Vault Transfer","2,000,000,000","ZAR","Bryan Maiden LICK 2B"),
    # FNB Mqwayi — ABSA as origin
    ("ABSA-P059","2025-11-12","Mqwayi / FNB Corridor","ABSA Treasury 4110296083","FNB via ABSA E2E","50,000,000","ZAR","ABSA→FNB E2E Mqwayi"),
]

# ── INSTRUMENTS LIST — NCDs, bonds, vault instruments issued to/via ABSA ──────
INSTRUMENTS = [
    ("ABSA-I001","2025-09-19","ABSA Sovereign Perpetual Vault","Kore Collective Pty Ltd","ABSA 4110296083","perpetual","ZAR","Vault Certificate — Sovereign Perpetual"),
    ("ABSA-I002","2025-10-21","ABSA Vault Certificates (3 series)","Kore Collective Pty Ltd","ABSA Various","perpetual","ZAR","ACB + FIC + SARB + SSSI + Treasury Certs"),
    ("ABSA-I003","2025-12-28","ABSA Bank Uganda NCD","Kore Collective / ABSAZAJJ","Clearstream","26,000,000,000","EUR","NCD Certificate — 26B EUR"),
    ("ABSA-I004","2025-12-28","Stanbic Uganda NCD","ABSA Corridor / Kore Collective","Clearstream","26,000,000,000","EUR","NCD Certificate — 26B EUR"),
    ("ABSA-I005","2025-12-28","Diamond Trust Uganda NCD","ABSA Corridor / Kore Collective","Clearstream","26,000,000,000","EUR","NCD Certificate — 26B EUR"),
    ("ABSA-I006","2025-12-01","ABSA 500M EUR NCD (5-year zero coupon)","Kore Collective Pty Ltd","ABSA ABSZA001 Clearstream","500,000,000","EUR","NCD — 500M EUR Zero Coupon"),
    ("ABSA-I007","2025-12-01","ABSA Mercedes DQS NCD (500M)","Bryan Wayne Maiden","ABSA Clearstream","500,000,000","EUR","NCD — Mercedes DQS 500M"),
    ("ABSA-I008","2025-12-01","ABSA Mercedes DQS NCD (1B)","Kore Society DAO","ABSA Clearstream","1,000,000,000","EUR","NCD — DQS 1B EUR Investment"),
    ("ABSA-I009","2025-12-01","ABSA 350B EUR NCD","Kore Collective Pty Ltd","ABSA Clearstream","350,000,000,000","EUR","NCD — 350B EUR Comprehensive Pack"),
    ("ABSA-I010","2025-10-15","ABSA 1B ZAR Collateral Ledger","Kore Collective Pty Ltd","ABSA 4110296083","1,000,000,000","ZAR","Collateral Ledger Instrument"),
    ("ABSA-I011","2025-12-28","ABSA Kenya/Uganda NCD 38M","ABSA Kenya","Clearstream","38,000,000","USD","NCD — Kenya 38M USD"),
    ("ABSA-I012","2025-12-28","ABSA Kenya/Uganda NCD 48M Britt Vendors","ABSA Kenya","Clearstream","48,000,000","USD","NCD — Kenya 48M USD Britt Vendors"),
    ("ABSA-I013","2025-11-13","ABSA 1B ZAR Vault — Kore Collective","Kore Collective Pty Ltd","ABSA 4110296083","1,000,000,000","ZAR","Sovereign Vault Instrument 1B"),
    ("ABSA-I014","2025-12-01","ABSA Institutional Vault Certificate (200M)","Kore Collective Pty Ltd","ABSA Corporate","200,000,000","ZAR","Institutional Vault 200M Enhanced"),
]


def ps(name, **kw):
    return ParagraphStyle(name, **kw)


def build_payments_pdf():
    out = os.path.join(OUT_DIR, f"ABSA_ALL_PAYMENTS_COMPLETE_v7.7.7_{TS}.pdf")
    doc = SimpleDocTemplate(out, pagesize=A4,
                            topMargin=12*mm, bottomMargin=12*mm,
                            leftMargin=10*mm, rightMargin=10*mm)
    elems = []

    # Header
    banner = Table([[Paragraph("KORE NATION — ALL PAYMENTS TERMINATING AT ABSA",
                                ps('t', fontSize=12, fontName='Helvetica-Bold',
                                   textColor=WHITE, alignment=TA_CENTER)),
                     Paragraph(f"v7.7.7  |  {len(PAYMENTS)} payments  |  {NOW.strftime('%d %b %Y')}",
                                ps('s', fontSize=8, fontName='Helvetica',
                                   textColor=KORE_GOLD, alignment=TA_CENTER))
                     ]], colWidths=[140*mm, 47*mm])
    banner.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), ABSA_RED),
        ('PADDING', (0,0), (-1,-1), 7),
        ('LINEBELOW', (0,-1), (-1,-1), 2, KORE_GOLD),
    ]))
    elems.append(banner)
    elems.append(Spacer(1, 4*mm))

    # Summary stats
    zar_total = sum(float(p[5].replace(',','')) for p in PAYMENTS if p[6]=='ZAR')
    usd_total = sum(float(p[5].replace(',','')) for p in PAYMENTS if p[6]=='USD')
    stats = Table([["Total Payments:", str(len(PAYMENTS)),
                    "ZAR Total:", f"ZAR {zar_total/1e9:,.3f}B",
                    "USD Total:", f"USD {usd_total/1e6:,.1f}M"
                   ]], colWidths=[30*mm,20*mm,25*mm,40*mm,25*mm,47*mm])
    stats.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,-1), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    elems.append(stats)
    elems.append(Spacer(1, 4*mm))

    # Table
    hdr = ["Ref","Date","FINAL BENEFICIARY (at ABSA)","Sender / Source","ABSA Account","Amount","CCY","Type"]
    rows = [hdr]
    for p in PAYMENTS:
        rows.append([p[0], p[1],
                     Paragraph(p[2], ps('c', fontSize=6.5, fontName='Helvetica', textColor=KORE_DARK, leading=8)),
                     Paragraph(p[3], ps('c2', fontSize=6, fontName='Helvetica', textColor=KORE_DARK, leading=8)),
                     Paragraph(p[4], ps('c3', fontSize=6.5, fontName='Helvetica-Bold', textColor=colors.HexColor("#1A5C8F"), leading=8)),
                     p[5], p[6],
                     Paragraph(p[7], ps('c4', fontSize=6, fontName='Helvetica', textColor=KORE_DARK, leading=8))])

    cw = [18*mm, 16*mm, 38*mm, 32*mm, 26*mm, 20*mm, 8*mm, 29*mm]
    tbl = Table(rows, colWidths=cw, repeatRows=1)
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 7),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('FONTSIZE', (0,1), (-1,-1), 6.5),
        ('GRID', (0,0), (-1,-1), 0.3, MID),
        ('LINEBELOW', (0,0), (-1,0), 1, KORE_GOLD),
        ('PADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, LIGHT]),
        ('ALIGN', (5,1), (6,-1), 'RIGHT'),
    ]))
    elems.append(tbl)
    elems.append(Spacer(1, 4*mm))
    elems.append(Paragraph(
        f"KORE NATION | KoreNet v7.7.7 | COMPLETE ABSA PAYMENTS REGISTER | "
        f"Generated: {NOW.strftime('%d %B %Y %H:%M')} | "
        f"Signatory: Bryan Wayne Maiden +27738555959 | LICK Anchored | PNR Armed | GFO-777",
        ps('ft', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elems)
    return out


def build_instruments_pdf():
    out = os.path.join(OUT_DIR, f"ABSA_ALL_INSTRUMENTS_NCDs_v7.7.7_{TS}.pdf")
    doc = SimpleDocTemplate(out, pagesize=A4,
                            topMargin=12*mm, bottomMargin=12*mm,
                            leftMargin=10*mm, rightMargin=10*mm)
    elems = []

    banner = Table([[Paragraph("KORE NATION — ABSA INSTRUMENTS REGISTER (NCDs, VAULTS, BONDS)",
                                ps('t', fontSize=11, fontName='Helvetica-Bold',
                                   textColor=WHITE, alignment=TA_CENTER)),
                     Paragraph(f"v7.7.7  |  {len(INSTRUMENTS)} instruments  |  {NOW.strftime('%d %b %Y')}",
                                ps('s', fontSize=8, fontName='Helvetica',
                                   textColor=KORE_GOLD, alignment=TA_CENTER))
                     ]], colWidths=[140*mm, 47*mm])
    banner.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_PURPLE),
        ('PADDING', (0,0), (-1,-1), 7),
        ('LINEBELOW', (0,-1), (-1,-1), 2, KORE_GOLD),
    ]))
    elems.append(banner)
    elems.append(Spacer(1, 4*mm))

    eur = sum(float(i[5].replace(',','')) for i in INSTRUMENTS if i[6]=='EUR')
    zar = sum(float(i[5].replace(',','').replace('perpetual','0')) for i in INSTRUMENTS if i[6]=='ZAR')
    usd = sum(float(i[5].replace(',','')) for i in INSTRUMENTS if i[6]=='USD')
    stats = Table([["Total Instruments:", str(len(INSTRUMENTS)),
                    "EUR Total:", f"EUR {eur/1e9:,.0f}B",
                    "ZAR Total:", f"ZAR {zar/1e9:,.2f}B",
                    "USD Total:", f"USD {usd/1e6:,.0f}M"
                   ]], colWidths=[32*mm,16*mm,22*mm,30*mm,22*mm,25*mm,22*mm,18*mm])
    stats.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_DARK),
        ('TEXTCOLOR', (0,0), (-1,-1), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('PADDING', (0,0), (-1,-1), 5),
    ]))
    elems.append(stats)
    elems.append(Spacer(1, 4*mm))

    hdr = ["Ref","Date","Instrument / NCD","Holder / Issuer","Custodian","Face Value","CCY","Description"]
    rows = [hdr]
    for i in INSTRUMENTS:
        rows.append([i[0], i[1],
                     Paragraph(i[2], ps('c', fontSize=6.5, fontName='Helvetica-Bold', textColor=KORE_DARK, leading=8)),
                     Paragraph(i[3], ps('c2', fontSize=6, fontName='Helvetica', textColor=KORE_DARK, leading=8)),
                     Paragraph(i[4], ps('c3', fontSize=6, fontName='Helvetica', textColor=KORE_DARK, leading=8)),
                     i[5], i[6],
                     Paragraph(i[7], ps('c4', fontSize=6, fontName='Helvetica', textColor=KORE_PURPLE, leading=8))])

    cw = [18*mm, 16*mm, 38*mm, 30*mm, 22*mm, 22*mm, 8*mm, 33*mm]
    tbl = Table(rows, colWidths=cw, repeatRows=1)
    tbl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_PURPLE),
        ('TEXTCOLOR', (0,0), (-1,0), KORE_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 7),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('FONTSIZE', (0,1), (-1,-1), 6.5),
        ('GRID', (0,0), (-1,-1), 0.3, MID),
        ('LINEBELOW', (0,0), (-1,0), 1, KORE_GOLD),
        ('PADDING', (0,0), (-1,-1), 3),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [WHITE, LIGHT]),
        ('ALIGN', (5,1), (6,-1), 'RIGHT'),
    ]))
    elems.append(tbl)
    elems.append(Spacer(1, 4*mm))
    elems.append(Paragraph(
        f"KORE NATION | KoreNet v7.7.7 | COMPLETE ABSA INSTRUMENTS REGISTER | "
        f"Generated: {NOW.strftime('%d %B %Y %H:%M')} | "
        f"Signatory: Bryan Wayne Maiden +27738555959 | LICK Anchored | PNR Armed | GFO-777",
        ps('ft', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elems)
    return out


p1 = build_payments_pdf()
p2 = build_instruments_pdf()

zname = os.path.join(BASE, f"ABSA_Complete_Register_v7.7.7_{TS}.zip")
with zipfile.ZipFile(zname, 'w', zipfile.ZIP_DEFLATED) as zf:
    zf.write(p1, os.path.basename(p1))
    zf.write(p2, os.path.basename(p2))

sz = round(os.path.getsize(zname)/(1024*1024), 2)
print(f"Payments PDF:    {os.path.basename(p1)}")
print(f"Instruments PDF: {os.path.basename(p2)}")
print(f"ZIP:             {os.path.basename(zname)}  ({sz} MB)")
print(f"Payments: {len(PAYMENTS)} | Instruments: {len(INSTRUMENTS)}")
print("DONE")
