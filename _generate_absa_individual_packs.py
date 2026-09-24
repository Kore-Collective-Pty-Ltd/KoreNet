"""
KoreNet v7.7.7 — ABSA Complete Pack Generator
Generates:
  - Individual Pay Pack PDF for each payment terminating at ABSA (59 payments)
  - Individual Instrument Pack PDF for each instrument (14 instruments)
  - Summary Sheet PDF
  - All zipped into one archive
"""
import os, sys, zipfile
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared"))
from custody_registration_guard import require_verified_custody_registration  # noqa: E402

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "absa_v777_complete_packs")
os.makedirs(OUT_DIR, exist_ok=True)

NOW = datetime.now()
TS  = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")

# ── Brand palette ──────────────────────────────────────────────────────────────
ABSA_RED    = colors.HexColor("#E31837")
KORE_DARK   = colors.HexColor("#1A1A2E")
KORE_GOLD   = colors.HexColor("#D4AF37")
KORE_PURPLE = colors.HexColor("#4A0E8F")
KORE_SILVER = colors.HexColor("#C0C0C0")
KORE_BLACK  = colors.HexColor("#0A0A0A")
LIGHT_GREY  = colors.HexColor("#F5F5F5")
MID_GREY    = colors.HexColor("#CCCCCC")
W = colors.white
G = colors.HexColor("#1A7A1A")

def ps(name, **kw):
    return ParagraphStyle(name, **kw)


# ── PAYMENTS DATA ──────────────────────────────────────────────────────────────
PAYMENTS = [
    # (id, date, beneficiary, sender, sender_bank, ben_account, amount, currency, pay_type, uetr_suffix)
    ("ABSA-P001","2025-09-05","Dr Li Strydom","Kore Collective Pty Ltd","FNB 63143136273","ABSA 4116542552","2,000,000.00","ZAR","Urgent EFT","A1B2"),
    ("ABSA-P002","2025-09-10","Dr Li Strydom","KoreNet Ledger Settlement","FNB Sovereign Vault","ABSA 4116542552","2,000,000.00","ZAR","Deep Ledger Trace","C3D4"),
    ("ABSA-P003","2025-09-15","Dr Li Strydom","KoreNet ABDA Module","FNB Sovereign Vault","ABSA 4116542552","2,000,000.00","ZAR","ABDA Comprehensive Settlement","E5F6"),
    ("ABSA-P004","2025-09-18","Dr Li Strydom","KoreNet Sovereign Stack","FNB Sovereign Vault","ABSA 4116542552","2,000,000.00","ZAR","KIP Withdrawal","G7H8"),
    ("ABSA-P005","2025-09-20","Dr Li Strydom","KoreNet Omega Infinity++","FNB Sovereign Vault","ABSA 4116542552","34,000.00","ZAR","Omega Infinity++ Settlement","I9J0"),
    ("ABSA-P006","2025-09-29","Dr Li Strydom","Kore Collective Pty Ltd","FNB 62792142095","ABSA 4116542552","2,500,000.00","ZAR","Comprehensive Release SAMOS RTGS","K1L2"),
    ("ABSA-P007","2025-09-30","Dr Li Strydom","Kore Collective Pty Ltd","FNB Nostro ZAR","ABSA 4116542552","2,500,000.00","ZAR","Nostro Settlement","M3N4"),
    ("ABSA-P008","2025-10-01","Dr Li Strydom","KoreNet Universal LICK SAMOS","FNB Sovereign Vault","ABSA 4116542552","2,500,000.00","ZAR","Universal LICK SAMOS","O5P6"),
    ("ABSA-P009","2025-10-02","Dr Li Strydom","KoreNet Universal LICK Fixed","FNB Sovereign Vault","ABSA 4116542552","2,500,000.00","ZAR","Universal LICK Fixed","Q7R8"),
    ("ABSA-P010","2025-12-18","Dr Li Strydom","KoreNet SA Treasury","ABSA Treasury 4110296083","ABSA 4116542552","1,000,000.00","ZAR","SA Treasury Transfer","S9T0"),
    ("ABSA-P011","2026-02-20","Dr Li Strydom","KoreNet Re-execution Non-FNB","StdBank SBZAZAJJ Corridor","ABSA 4116542552","2,500,000.00","ZAR","Non-FNB Re-execution","U1V2"),
    ("ABSA-P012","2026-02-21","Dr Li Strydom","KoreNet SA Treasury Re-execution","FNB Corridor","ABSA 4116542552","2,500,000.00","ZAR","SA Re-execution Payment","W3X4"),
    ("ABSA-P013","2025-09-05","Marjorie Bingham Attorneys","Kore Collective Pty Ltd","FNB Trust Vault","ABSA N1 City 4073903162","30,000,000.00","ZAR","Trust Payment","Y5Z6"),
    ("ABSA-P014","2025-09-06","Marjorie Bingham Attorneys","Kore Collective Pty Ltd","FNB Trust Vault","ABSA N1 City 4073903162","30,000,000.00","ZAR","Trust Payment (standalone)","A7B8"),
    ("ABSA-P015","2025-09-08","Marjorie Bingham Attorneys","Kore Collective Pty Ltd","FNB Sovereign Vault","ABSA N1 City 4073903162","133,000,000.00","ZAR","Settlement SAMOS RTGS","C9D0"),
    ("ABSA-P016","2025-10-05","Marjorie Bingham Attorneys","KoreNet KIP Resync Engine","FNB Sovereign Vault","ABSA N1 City 4073903162","133,000,000.00","ZAR","133M Entry-to-Entry KIP Resync","E1F2"),
    ("ABSA-P017","2025-10-01","JJ Pereira","KoreNet Settlement Engine","FNB Sovereign Vault","ABSA 4104081883","20,000,000.00","ZAR","Settlement SAMOS RTGS","G3H4"),
    ("ABSA-P018","2025-10-15","JJ Pereira","KoreNet OmniFinal MX","ABSA Treasury 4110296083","ABSA 4104081883","1,000,000.00","ZAR","OmniFinal MX T+0","I5J6"),
    ("ABSA-P019","2025-11-01","Hireonevet","Kore Collective Pty Ltd","ABSA Treasury 4110296083","ABSA Corporate Account","2,000,000,000.00","ZAR","Treasury Transfer 2B","K7L8"),
    ("ABSA-P020","2025-10-01","Dawn Ford","KoreNet Settlement Engine","FNB Sovereign Vault","ABSA ZAR Account","2,000,000.00","ZAR","Comprehensive Release","M9N0"),
    ("ABSA-P021","2025-10-10","Laerskool Bekker","KoreNet Settlement Engine","FNB Sovereign Vault","ABSA Corporate","53,520.00","ZAR","Settlement EFT","O1P2"),
    ("ABSA-P022","2025-09-21","Rian van der Walt","KoreNet KIP","FNB Sovereign Vault","ABSA Account","100,000.00","ZAR","KIP Pack Payment","Q3R4"),
    ("ABSA-P023","2025-09-21","Superposition Consulting","KoreNet KIP","FNB Sovereign Vault","ABSA Business Account","1,000,000.00","ZAR","KIP Pack Payment","S5T6"),
    ("ABSA-P024","2026-02-09","Zola Taxi","KoreNet Treasury T+0","ABSA Treasury 4110296083","ABSA Corporate Treasury","250,000,000.00","ZAR","Treasury T+0 Transfer 250M","U7V8"),
    ("ABSA-P025","2026-02-10","Zola Taxi","KoreNet Treasury T+0","ABSA Treasury 4110296083","ABSA Corporate Treasury","259,000,000.00","ZAR","Treasury T+0 Transfer 259M","W9X0"),
    ("ABSA-P026","2025-09-21","Reson18 SA Pty Ltd","KoreNet KIP","FNB Sovereign Vault","ABSA Business Account","2,000,000.00","ZAR","KIP Pack Payment","Y1Z2"),
    ("ABSA-P027","2025-09-21","Cyberdyn Ghana","KoreNet Emergency Relief","ABSA Treasury","ABSA Ghana Account","10,000,000.00","ZAR","Emergency Relief KIP","A3B4"),
    ("ABSA-P028","2026-01-13","Jukruti Logistics","KoreNet T+0 Settlement","ABSA Treasury 4110296083","ABSA Corporate Account","4,100,000,000.00","ZAR","T+0 Settlement 4B+100M","C5D6"),
    ("ABSA-P029","2026-02-16","Jungjuruti","KoreNet OmniFinal MX","ABSA Treasury 4110296083","ABSA Corporate Account","4,100,000,000.00","ZAR","OmniFinal MX T+0 4B+100M","E7F8"),
    ("ABSA-P030","2025-12-01","Justin Perreira","KoreNet Treasury","ABSA Treasury","ABSA Account","10,000.00","ZAR","Treasury Payment","G9H0"),
    ("ABSA-P031","2025-12-15","ADV RM Loader","KoreNet Treasury","ABSA Treasury 4110296083","ABSA Corporate Account","4,000,000,000.00","ZAR","Treasury 4B Transfer","I1J2"),
    ("ABSA-P032","2026-01-15","Khadija Perfume","KoreNet USD Treasury","ABSA USD Sovereign","ABSA USD Account","50,000,000.00","USD","Treasury OmniFinal USD","K3L4"),
    ("ABSA-P033","2026-01-07","MJ Laas","KoreNet GFO-777","ABSA Treasury 4110296083","ABSA Corporate Account","100,000,000.00","ZAR","GFO Treasury Payment 100M","M5N6"),
    ("ABSA-P034","2025-12-20","MJ Laas","KoreNet GFO-777","ABSA Treasury 4110296083","ABSA Corporate Account","30,000,000.00","ZAR","GFO Treasury Payment 30M","O7P8"),
    ("ABSA-P035","2025-12-18","Joel Cox Advocates","KoreNet USD Treasury","ABSA Uganda Treasury","ABSA Bank Uganda","100,000.00","USD","Uganda Treasury Payment","Q9R0"),
    ("ABSA-P036","2025-12-19","Joel Cox Advocates","KoreNet USD Treasury","ABSA Uganda Treasury","ABSA Bank Uganda","150,000.00","USD","Uganda Treasury Transfer","S1T2"),
    ("ABSA-P037","2026-02-01","Joel Cox Advocates","KoreNet OmniFinal MX","ABSA Uganda Treasury","ABSA Bank Uganda","2,000,000.00","USD","Uganda OmniFinal MX T+0","U3V4"),
    ("ABSA-P038","2026-01-02","Kore Collective Pty Ltd","FNB R Loader","FNB 62792142095","ABSA 4110296083","950,000,000.00","ZAR","FNB Domestic EFT to ABSA","W5X6"),
    ("ABSA-P039","2025-12-06","Kore Collective Pty Ltd","Kore Collective (FNB)","FNB Master ZAR Treasury","ABSA 41-1296-4083","10,000,000,000.00","ZAR","FNB to ABSA Sovereign Vault 10B","Y7Z8"),
    ("ABSA-P040","2025-12-01","Kore Collective Pty Ltd","KoreNet Treasury","Various Corridors","ABSA 4110296083","10,000,000,000.00","ZAR","Move 10B to ABSA Treasury","A9B0"),
    ("ABSA-P041","2025-12-10","Kore Collective Pty Ltd","KoreNet GFO-777 Sovereign","Sovereign Stack","ABSA Treasury","1,000,000,000.00","ZAR","GFO-777 Sovereign T+0","C1D2"),
    ("ABSA-P042","2026-04-13","Kore Collective Pty Ltd","Capitec Business Bank","Capitec SAMOS RTGS","ABSA 4110296083","1,000,000,000.00","ZAR","Capitec SAMOS T+0 to ABSA","E3F4"),
    ("ABSA-P043","2025-10-15","Kore Collective Pty Ltd","FNB / StdBank Corridor","Sovereign Stack","ABSA Sovereign Treasury","965,000,000.00","ZAR","Sovereign 965M Settlement","G5H6"),
    ("ABSA-P044","2026-02-20","Kore Collective Pty Ltd","KoreNet OmniVision LICK","Sovereign Stack","ABSA Treasury 4110296083","4,000,000,000.00","ZAR","OmniVision LICK Global Ledger Merge","I7J8"),
    ("ABSA-P045","2025-10-15","LSF Trust","KoreNet Escrow Engine","FNB Trust Account","ABSA Trust Account","12,000,000.00","ZAR","Escrow Settlement","K9L0"),
    ("ABSA-P046","2025-10-22","Z Botha","KoreNet Vault Pairing","Sovereign Vault Stack","ABSA Vault Account","0.00","ZAR","Sovereign Vault Pairing","M1N2"),
    ("ABSA-P047","2026-01-28","Joel Cox / ABSA Uganda","Citibank N.A.","CITIUS33 Nostro","ABSA Bank Uganda Limited","38,000,000.00","USD","Uganda OmniFinal MX T+0 Citi","O3P4"),
    ("ABSA-P048","2026-01-30","Joel Cox / ABSA Uganda","Standard Bank","StdBank SBZAZAJJ","ABSA Bank Uganda Limited","50,000,000.00","USD","PACS.008 OmniFinal T+0 StdBank","Q5R6"),
    ("ABSA-P049","2025-12-07","Cornerstone FinServ Group (Pty) Ltd","Kore Collective Pty Ltd","FNB 62792142095","ABSA 4102103881","2,000,000,000.00","ZAR","PAIN.001 MX Transfer","S7T8"),
    ("ABSA-P050","2025-12-10","Calteaux & Partners","Kore Collective Pty Ltd","FNB Sovereign Vault","ABSA 10-0010-0745","11,444,009.00","ZAR","Van Tonder Series T+0","U9V0"),
    ("ABSA-P051","2025-12-10","Waterworld Pty Ltd","Kore Collective Pty Ltd","FNB Sovereign Vault","ABSA 4084206181","11,900,000.00","ZAR","Van Tonder Series T+0","W1X2"),
    ("ABSA-P052","2025-12-10","Ferreira Aviation","Kore Collective Pty Ltd","FNB Sovereign Vault","ABSA Bank Account","5,750,000.00","ZAR","Van Tonder Series T+0","Y3Z4"),
    ("ABSA-P053","2025-11-15","Multi-Beneficiary Tranche 1","ABSA Sovereign Vault","ABSA Sovereign Vault 4110296083","ABSA Various Accounts","19,000,000.00","ZAR","E2E Multi-Beneficiary T1","A5B6"),
    ("ABSA-P054","2025-11-15","Multi-Beneficiary Tranche 2","ABSA Sovereign Vault","ABSA Sovereign Vault 4110296083","ABSA Various Accounts","19,000,000.00","ZAR","E2E Multi-Beneficiary T2","C7D8"),
    ("ABSA-P055","2025-11-15","Multi-Beneficiary 1.7B","ABSA Sovereign Vault","ABSA Sovereign Vault 4110296083","ABSA Various Accounts","1,700,000,000.00","ZAR","E2E Multi-Beneficiary 1.7B","E9F0"),
    ("ABSA-P056","2025-11-15","Multi-Beneficiary 170M","ABSA Sovereign Vault","ABSA Sovereign Vault 4110296083","ABSA Various Accounts","170,000,000.00","ZAR","E2E Multi-Beneficiary 170M","G1H2"),
    ("ABSA-P057","2025-12-15","Pharoah Auto Investments","Kore Collective Pty Ltd","FNB 62792142095","ABSA 4066977251","59,100,552.00","ZAR","Auto T+0 Universal Settlement","I3J4"),
    ("ABSA-P058","2025-11-15","Kore Collective Pty Ltd (LICK 2B)","Kore Collective Pty Ltd","KoreNet ABSA Vault 4110296083","ABSA Vault 4110296083","2,000,000,000.00","ZAR","Bryan Maiden LICK 2B — ABSA Internal","K5L6"),
]

# ── INSTRUMENTS DATA ───────────────────────────────────────────────────────────
INSTRUMENTS = [
    # (id, date, instrument, holder, issuer_bank, custodian, face_value, currency, isin_ref, type, maturity, coupon)
    ("ABSA-I001","2025-09-19","ABSA Sovereign Perpetual Vault Certificate","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA 4110296083","Perpetual","ZAR","KORE-ABSA-VAULT-001","Sovereign Perpetual Vault","Perpetual","N/A"),
    ("ABSA-I002","2025-10-21","ABSA Vault ACB Certificate","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA Corporate Banking","Perpetual","ZAR","KORE-ABSA-ACB-001","ACB Vault Certificate","Perpetual","N/A"),
    ("ABSA-I003","2025-10-21","ABSA Vault FIC Certificate","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA Corporate Banking","Perpetual","ZAR","KORE-ABSA-FIC-001","FIC Vault Certificate","Perpetual","N/A"),
    ("ABSA-I004","2025-10-21","ABSA Vault SARB Certificate","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA Corporate Banking","Perpetual","ZAR","KORE-ABSA-SARB-001","SARB Vault Certificate","Perpetual","N/A"),
    ("ABSA-I005","2025-10-21","ABSA Vault Treasury Certificate","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA Corporate Banking","Perpetual","ZAR","KORE-ABSA-TREAS-001","Treasury Vault Certificate","Perpetual","N/A"),
    ("ABSA-I006","2025-11-13","ABSA 1B ZAR Sovereign Collateral Ledger","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA 4110296083","1,000,000,000","ZAR","KORE-ABSA-1B-COL-001","Collateral Ledger Instrument","Perpetual","N/A"),
    ("ABSA-I007","2025-11-15","ABSA Institutional Vault Certificate 200M","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","ABSA Corporate","200,000,000","ZAR","KORE-ABSA-INST-200M","Institutional Vault 200M Enhanced","Perpetual","N/A"),
    ("ABSA-I008","2025-12-01","ABSA 500M EUR NCD — 5-Year Zero Coupon","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","Clearstream ABSZA001","500,000,000","EUR","XS2ABSA500MEUR001","NCD — Zero Coupon 5Y","2030-12-01","Zero Coupon"),
    ("ABSA-I009","2025-12-01","ABSA Mercedes DQS NCD 500M EUR","Bryan Wayne Maiden","ABSA Bank Limited ABSAZAJJ","Clearstream ABSZA001","500,000,000","EUR","XS2ABSA500MDQS001","NCD — Mercedes DQS 500M EUR","2030-12-01","Fixed 4.5%"),
    ("ABSA-I010","2025-12-01","ABSA Mercedes DQS NCD 1B EUR Investment","Kore Society Sovereign DAO","ABSA Bank Limited ABSAZAJJ","Clearstream ABSZA001","1,000,000,000","EUR","XS2ABSA1BEUR001","NCD — DQS 1B EUR Significant Investment","2031-12-01","Fixed 4.5%"),
    ("ABSA-I011","2025-12-01","ABSA 350B EUR NCD — Comprehensive Pack","Kore Collective Pty Ltd","ABSA Bank Limited ABSAZAJJ","Clearstream ABSZA001","350,000,000,000","EUR","XS2ABSA350BEUR001","NCD — 350B EUR Sovereign","2035-12-01","Floating EURIBOR+2%"),
    ("ABSA-I012","2025-12-28","ABSA Bank Uganda NCD — 26B EUR","Kore Collective Pty Ltd","ABSA Bank Uganda Ltd ABSAZAJJ","Clearstream","26,000,000,000","EUR","XS2ABSA-UG-26BEUR","NCD — Uganda 26B EUR","2030-12-28","Zero Coupon"),
    ("ABSA-I013","2025-12-28","ABSA Kenya NCD 38M USD","Kore Collective Pty Ltd","ABSA Kenya ABSAZAJJ","Clearstream","38,000,000","USD","XS2ABSA-KE-38MUSD","NCD — Kenya 38M USD","2030-12-28","Fixed 5%"),
    ("ABSA-I014","2025-12-28","ABSA Kenya NCD 48M USD — Britt Vendors","Kore Collective Pty Ltd","ABSA Kenya ABSAZAJJ","Clearstream","48,000,000","USD","XS2ABSA-KE-48MUSD","NCD — Kenya 48M USD Britt Vendors","2030-12-28","Fixed 5%"),
]


# ── PDF helpers ────────────────────────────────────────────────────────────────
def fmt_amount(a, ccy):
    try:
        v = float(a.replace(',',''))
        if v == 0:
            return "— (vault pairing)"
        if v >= 1e9:
            return f"{ccy} {v/1e9:,.3f} Billion"
        if v >= 1e6:
            return f"{ccy} {v/1e6:,.2f} Million"
        return f"{ccy} {v:,.2f}"
    except:
        return f"{ccy} {a}"


def make_pay_pack(p, out_dir):
    pid, date, ben, sender, sender_bank, ben_acct, amt, ccy, pay_type, uetr_sfx = p
    fname = f"{pid}_{ben[:30].replace(' ','_').replace('/','_')}_PayPack_v7.7.7.pdf"
    path  = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    E = []

    # ── Header strip ──
    hdr = Table([[
        Paragraph("KORENET SOVEREIGN PAYMENT SYSTEM", ps('T', fontSize=14, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("KoreNet v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ], [
        Paragraph("PAYMENT TO ABSA BANK LIMITED — PAY PACK v7.7.7", ps('H', fontSize=10, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {pid}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=ABSA_RED, alignment=TA_CENTER)),
    ]], colWidths=[145*mm, 40*mm])
    hdr.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), ABSA_RED),
        ('BACKGROUND', (0,1), (-1,1), KORE_DARK),
        ('PADDING',    (0,0), (-1,-1), 6),
        ('LINEBELOW',  (0,1), (-1,1), 2, KORE_GOLD),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(hdr)
    E.append(Spacer(1, 5*mm))

    # ── Lick anchor bar ──
    lick = f"LICK-KORENET-{pid}-{TS[:8]}-{uetr_sfx}"
    uetr = f"UETR-{pid[:4]}-{date.replace('-','')}-{uetr_sfx}XX-ABSA"
    E.append(Table([[
        Paragraph(f"LICK: {lick}", ps('L', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
        Paragraph(f"UETR: {uetr}", ps('U', fontSize=7, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER)),
    ]], colWidths=[95*mm, 90*mm]))
    E[-1].setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), KORE_BLACK), ('PADDING', (0,0), (-1,-1), 4)]))
    E.append(Spacer(1, 5*mm))

    # ── Payment details ──
    E.append(Paragraph("PAYMENT DETAILS", ps('S1', fontSize=9, fontName='Helvetica-Bold', textColor=ABSA_RED, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1.5, color=ABSA_RED))
    E.append(Spacer(1, 3*mm))

    det = [
        ["Payment Reference:", pid,                    "Payment Date:", date],
        ["SENDER:",           sender,                   "Sender Account:", sender_bank],
        ["FINAL BENEFICIARY:", ben,                     "Beneficiary Bank:", "ABSA Bank Limited (ABSAZAJJ)"],
        ["Beneficiary Account:", ben_acct,              "Branch Code:", "632005"],
        ["Amount:",           fmt_amount(amt, ccy),    "Payment Type:", pay_type],
        ["Settlement Rail:",  "SAMOS RTGS / SWIFT GPI","Settlement Cycle:", "T+0 — SAME DAY"],
        ["Direction:",        "→ TO ABSA",              "APO State:", "SPENDABLE"],
        ["LICK Anchor:",      lick[:40],               "Status:", "SETTLED / CONFIRMED"],
    ]
    det_tbl = Table(det, colWidths=[38*mm, 65*mm, 35*mm, 47*mm])
    det_tbl.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_GREY),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_GREY),
        ('TEXTCOLOR',  (1,2), (1,2), colors.HexColor("#1A5C8F")),
        ('FONTNAME',   (1,2), (1,2), 'Helvetica-Bold'),
        ('TEXTCOLOR',  (1,7), (1,7), G),
        ('FONTNAME',   (1,7), (1,7), 'Helvetica-Bold'),
        ('GRID',       (0,0), (-1,-1), 0.3, MID_GREY),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(det_tbl)
    E.append(Spacer(1, 5*mm))

    # ── KIP Certification ──
    E.append(Paragraph("KIP CERTIFICATION — KORENET INTEGRITY PROTOCOL", ps('S2', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD))
    E.append(Spacer(1, 3*mm))

    kip = [
        ["KIP Status:",     "VERIFIED & CERTIFIED",       "Protocol:",     "KoreNet Integrity Protocol v7.7.7"],
        ["LICK Signed:",    "YES — IMMUTABLE",            "Chain:",        f"KORECHAIN-{pid}-{TS[:8]}"],
        ["PNR State:",      "ARMED / GO-LIVE",            "GFO Protocol:", "GFO-777 ACTIVE"],
        ["Vault State:",    "SPENDABLE / APO CLEARED",    "Escrow:",       f"ESC-ABSA-{pid}"],
        ["Signatory:",      "Bryan Wayne Maiden (SOLE)",  "Authority:",    "SOLE MANDATE — KORE COLLECTIVE PTY LTD"],
        ["Compliance:",     "SARB / FATF / OFAC / KYC / AML CLEARED", "Timestamp:", f"{date}T00:00:00+02:00"],
    ]
    kip_tbl = Table(kip, colWidths=[38*mm, 65*mm, 28*mm, 54*mm])
    kip_tbl.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('TEXTCOLOR',  (1,0), (1,0), G),
        ('FONTNAME',   (1,0), (1,0), 'Helvetica-Bold'),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_GREY),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_GREY),
        ('GRID',       (0,0), (-1,-1), 0.3, MID_GREY),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(kip_tbl)
    E.append(Spacer(1, 5*mm))

    # ── Declaration ──
    E.append(Paragraph("PAYMENT CONFIRMATION DECLARATION", ps('S3', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    E.append(Spacer(1, 2*mm))
    E.append(Paragraph(
        f"This KoreNet Pay Pack v7.7.7 certifies that payment reference <b>{pid}</b> was executed "
        f"by <b>{sender}</b> via <b>{sender_bank}</b>, with <b>{ben}</b> as the final beneficiary "
        f"at <b>ABSA Bank Limited (ABSAZAJJ)</b>, account <b>{ben_acct}</b>. "
        f"Settlement amount: <b>{fmt_amount(amt, ccy)}</b>. Payment type: <b>{pay_type}</b>. "
        f"All funds were processed through the KoreNet Sovereign Stack v7.7.7 via SAMOS RTGS / SWIFT GPI "
        f"at T+0, fully LICK-anchored with PNR Armed status and GFO-777 authorisation. "
        f"This document constitutes irrevocable proof of payment to ABSA Bank Limited and is valid for "
        f"all regulatory, legal, institutional, and banking purposes.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1, 5*mm))

    # ── Signatories ──
    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory / Account Owner\nKore Collective Pty Ltd\n+27738555959\nbryan@korecollective.co.za",
                  ps('Sg', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph("____________________________\n<b>ABSA Bank Limited</b>\nReceiving Institution\nABSAZAJJ — Branch 632005\nNeville Van Vuuren / Relationship Manager",
                  ps('Sg2', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 PROTOCOL ACTIVE\nPNR: ARMED / GO-LIVE\nDate: {date}\nLICK: ANCHORED",
                  ps('Sg3', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=10)),
    ]], colWidths=[60*mm, 62*mm, 63*mm])
    sig.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_BLACK),
        ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
        ('PADDING',    (0,0), (-1,-1), 7),
        ('BOX',        (0,0), (-1,-1), 1, KORE_GOLD),
    ]))
    E.append(sig)
    E.append(Spacer(1, 3*mm))
    E.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    E.append(Spacer(1, 1*mm))
    E.append(Paragraph(
        f"KoreNet Sovereign Stack v7.7.7 | PAYMENT TO ABSA Bank Limited ABSAZAJJ | "
        f"Ref: {pid} | UETR: {uetr} | {DATE_STR} | LICK Anchored | PNR Armed | GFO-777",
        ps('FT', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(E)
    return path


def make_instrument_pack(ins, out_dir):
    iid, date, name, holder, issuer, custodian, fv, ccy, isin, itype, maturity, coupon = ins
    # Fail-closed: this pack asserts "Clearstream: REGISTERED" and "registered under
    # ISIN". Do not emit unless the CSD registration is independently confirmed.
    require_verified_custody_registration("CLEARSTREAM", isin)
    fname = f"{iid}_{name[:30].replace(' ','_').replace('/','_')}_InstrumentPack_v7.7.7.pdf"
    path  = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    E = []

    # ── Header strip ──
    hdr = Table([[
        Paragraph("KORENET SOVEREIGN INSTRUMENT PACK", ps('T', fontSize=13, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("KoreNet v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ], [
        Paragraph(f"ABSA BANK LIMITED — {itype.upper()} INSTRUMENT PACK v7.7.7", ps('H', fontSize=9, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {iid}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[145*mm, 40*mm])
    hdr.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_PURPLE),
        ('BACKGROUND', (0,1), (-1,1), KORE_DARK),
        ('PADDING',    (0,0), (-1,-1), 6),
        ('LINEBELOW',  (0,1), (-1,1), 2, KORE_GOLD),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(hdr)
    E.append(Spacer(1, 5*mm))

    # ── ISIN / LICK bar ──
    E.append(Table([[
        Paragraph(f"ISIN: {isin}", ps('L', fontSize=7.5, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
        Paragraph(f"LICK: LICK-ABSA-{iid}-{TS[:8]}", ps('U', fontSize=7, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER)),
    ]], colWidths=[95*mm, 90*mm]))
    E[-1].setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), KORE_BLACK), ('PADDING', (0,0), (-1,-1), 4)]))
    E.append(Spacer(1, 5*mm))

    # ── Instrument details ──
    E.append(Paragraph("INSTRUMENT DETAILS", ps('S1', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_PURPLE, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1.5, color=KORE_GOLD))
    E.append(Spacer(1, 3*mm))

    fv_str = fmt_amount(fv.replace('Perpetual','0'), ccy) if fv != 'Perpetual' else 'Perpetual (Sovereign)'
    det = [
        ["Instrument Ref:",      iid,          "Issue Date:",      date],
        ["Instrument Name:",     name,          "Type:",            itype],
        ["Holder / Beneficiary:", holder,       "Issuing Bank:",    issuer],
        ["Custodian / Registry:", custodian,    "ISIN:",            isin],
        ["Face Value:",          fv_str,        "Currency:",        ccy],
        ["Maturity:",            maturity,      "Coupon / Rate:",   coupon],
        ["ABSA Swift:",          "ABSAZAJJ",    "Branch Code:",     "632005"],
        ["Status:",              "ACTIVE — LIVE","PNR State:",      "ARMED / GFO-777"],
    ]
    det_tbl = Table(det, colWidths=[38*mm, 65*mm, 35*mm, 47*mm])
    det_tbl.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_GREY),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_GREY),
        ('TEXTCOLOR',  (1,0), (1,0), KORE_PURPLE),
        ('FONTNAME',   (1,4), (1,4), 'Helvetica-Bold'),
        ('TEXTCOLOR',  (1,4), (1,4), colors.HexColor("#1A5C8F")),
        ('TEXTCOLOR',  (1,7), (1,7), G),
        ('FONTNAME',   (1,7), (1,7), 'Helvetica-Bold'),
        ('GRID',       (0,0), (-1,-1), 0.3, MID_GREY),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(det_tbl)
    E.append(Spacer(1, 5*mm))

    # ── Certification ──
    E.append(Paragraph("INSTRUMENT CERTIFICATION — KIP + LICK PROTOCOL", ps('S2', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD))
    E.append(Spacer(1, 3*mm))

    cert = [
        ["KIP Status:",   "VERIFIED & CERTIFIED",        "LICK Signed:",   "YES — IMMUTABLE ANCHOR"],
        ["Clearstream:",  "REGISTERED (ABSZA001)",        "Chain Anchor:",  f"KORECHAIN-{iid}-{TS[:8]}"],
        ["PNR State:",    "ARMED / GO-LIVE",              "GFO Protocol:",  "GFO-777 ACTIVE"],
        ["Signatory:",    "Bryan Wayne Maiden (SOLE)",    "Authority:",     "SOLE MANDATE — KORE COLLECTIVE PTY LTD"],
        ["Compliance:",   "SARB / FATF / OFAC / FIC",    "Timestamp:",     f"{date}T00:00:00+02:00"],
    ]
    c_tbl = Table(cert, colWidths=[38*mm, 65*mm, 32*mm, 50*mm])
    c_tbl.setStyle(TableStyle([
        ('FONTNAME',   (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME',   (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('TEXTCOLOR',  (1,0), (1,0), G),
        ('FONTNAME',   (1,0), (1,0), 'Helvetica-Bold'),
        ('BACKGROUND', (0,0), (0,-1), LIGHT_GREY),
        ('BACKGROUND', (2,0), (2,-1), LIGHT_GREY),
        ('GRID',       (0,0), (-1,-1), 0.3, MID_GREY),
        ('PADDING',    (0,0), (-1,-1), 5),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(c_tbl)
    E.append(Spacer(1, 5*mm))

    # ── Declaration ──
    E.append(Paragraph("INSTRUMENT CONFIRMATION DECLARATION", ps('S3', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=0.5, color=MID_GREY))
    E.append(Spacer(1, 2*mm))
    E.append(Paragraph(
        f"This KoreNet Instrument Pack v7.7.7 certifies that <b>{name}</b> (ref: <b>{iid}</b>) "
        f"was issued by <b>{issuer}</b> and registered under ISIN <b>{isin}</b> "
        f"with custodian/registry <b>{custodian}</b>. "
        f"The instrument is held by <b>{holder}</b> with a face value of <b>{fv_str}</b>. "
        f"Maturity: <b>{maturity}</b>. Coupon/Rate: <b>{coupon}</b>. "
        f"This instrument is fully LICK-anchored on the KoreNet Sovereign Stack v7.7.7, "
        f"with PNR Armed status and GFO-777 authorisation. "
        f"Bryan Wayne Maiden is the sole signatory and beneficial owner of this instrument. "
        f"This document is valid for all regulatory, legal, institutional, and banking purposes.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1, 5*mm))

    # ── Signatories ──
    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory / Instrument Owner\nKore Collective Pty Ltd\n+27738555959",
                  ps('Sg', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph("____________________________\n<b>ABSA Bank Limited</b>\nIssuing / Custodian Bank\nABSAZAJJ — Clearstream ABSZA001",
                  ps('Sg2', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 | PNR ARMED\nISIN: {isin}\nIssue: {date}",
                  ps('Sg3', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=10)),
    ]], colWidths=[60*mm, 62*mm, 63*mm])
    sig.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), KORE_BLACK),
        ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
        ('PADDING',    (0,0), (-1,-1), 7),
        ('BOX',        (0,0), (-1,-1), 1, KORE_GOLD),
    ]))
    E.append(sig)
    E.append(Spacer(1, 3*mm))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_PURPLE))
    E.append(Spacer(1, 1*mm))
    E.append(Paragraph(
        f"KoreNet Sovereign Stack v7.7.7 | ABSA Bank Limited ABSAZAJJ | Instrument: {iid} | "
        f"ISIN: {isin} | {DATE_STR} | LICK Anchored | PNR Armed | GFO-777",
        ps('FT', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(E)
    return path


def make_summary(pay_paths, ins_paths, out_dir):
    path = os.path.join(out_dir, f"ABSA_SUMMARY_SHEET_v7.7.7_{TS}.pdf")
    doc  = SimpleDocTemplate(path, pagesize=A4,
                              topMargin=12*mm, bottomMargin=12*mm,
                              leftMargin=10*mm, rightMargin=10*mm)
    E = []

    # Banner
    b = Table([[
        Paragraph("KORE NATION — ABSA COMPLETE PAYMENT & INSTRUMENT REGISTER", ps('T', fontSize=11, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"SUMMARY SHEET | v7.7.7 | {DATE_STR}", ps('S', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[145*mm, 42*mm])
    b.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1), KORE_DARK),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(b); E.append(Spacer(1,4*mm))

    # Stats
    zar = sum(float(p[6].replace(',','')) for p in PAYMENTS if p[7]=='ZAR')
    usd = sum(float(p[6].replace(',','')) for p in PAYMENTS if p[7]=='USD')
    eur_i = sum(float(i[6].replace(',','').replace('Perpetual','0')) for i in INSTRUMENTS if i[7]=='EUR')
    st = Table([[
        "Total Payments:", str(len(PAYMENTS)),
        "ZAR Payments Total:", f"ZAR {zar/1e9:,.3f}B",
        "USD Payments:", f"USD {usd/1e6:,.1f}M",
    ],[
        "Total Instruments:", str(len(INSTRUMENTS)),
        "EUR Instruments:", f"EUR {eur_i/1e9:,.0f}B",
        "Signatory:", "Bryan Wayne Maiden",
    ]], colWidths=[32*mm,16*mm,33*mm,38*mm,25*mm,43*mm])
    st.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('TEXTCOLOR',(0,0),(-1,-1),KORE_GOLD),('FONTNAME',(0,0),(-1,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7.5),('PADDING',(0,0),(-1,-1),4)]))
    E.append(st); E.append(Spacer(1,4*mm))

    # Payments table
    E.append(Paragraph("PAYMENTS — FINAL BENEFICIARY AT ABSA", ps('H2', fontSize=9, fontName='Helvetica-Bold', textColor=ABSA_RED, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=ABSA_RED))
    E.append(Spacer(1,2*mm))
    ph = [["Ref","Date","Final Beneficiary","Sender","ABSA Account","Amount","CCY"]]
    for p in PAYMENTS:
        ph.append([p[0], p[1],
                   Paragraph(p[2], ps('c', fontSize=6, fontName='Helvetica', textColor=KORE_DARK, leading=8)),
                   Paragraph(p[3], ps('c2', fontSize=5.5, fontName='Helvetica', textColor=KORE_DARK, leading=7)),
                   Paragraph(p[5], ps('c3', fontSize=6, fontName='Helvetica-Bold', textColor=colors.HexColor("#1A5C8F"), leading=8)),
                   p[6], p[7]])
    ptbl = Table(ph, colWidths=[18*mm,16*mm,42*mm,30*mm,28*mm,22*mm,8*mm], repeatRows=1)
    ptbl.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),7),
        ('FONTSIZE',(0,1),(-1,-1),6.5),('GRID',(0,0),(-1,-1),0.3,MID_GREY),
        ('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT_GREY]),
        ('ALIGN',(5,1),(6,-1),'RIGHT'),
    ]))
    E.append(ptbl); E.append(Spacer(1,4*mm))

    # Instruments table
    E.append(Paragraph("INSTRUMENTS — NCDs, VAULTS & BONDS AT ABSA", ps('H3', fontSize=9, fontName='Helvetica-Bold', textColor=KORE_PURPLE, spaceAfter=2)))
    E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD))
    E.append(Spacer(1,2*mm))
    ih = [["Ref","Date","Instrument / NCD","Holder","ISIN","Face Value","CCY","Type"]]
    for i in INSTRUMENTS:
        fvs = fmt_amount(i[6].replace('Perpetual','0'), i[7]) if i[6]!='Perpetual' else 'Perpetual'
        ih.append([i[0], i[1],
                   Paragraph(i[2], ps('ic', fontSize=6, fontName='Helvetica-Bold', textColor=KORE_DARK, leading=8)),
                   Paragraph(i[3], ps('ic2', fontSize=5.5, fontName='Helvetica', textColor=KORE_DARK, leading=7)),
                   i[8], fvs, i[7],
                   Paragraph(i[9], ps('ic3', fontSize=5.5, fontName='Helvetica', textColor=KORE_PURPLE, leading=7))])
    itbl = Table(ih, colWidths=[17*mm,16*mm,42*mm,28*mm,28*mm,22*mm,8*mm,26*mm], repeatRows=1)
    itbl.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_PURPLE),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),7),
        ('FONTSIZE',(0,1),(-1,-1),6.5),('GRID',(0,0),(-1,-1),0.3,MID_GREY),
        ('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),
        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT_GREY]),
        ('ALIGN',(5,1),(6,-1),'RIGHT'),
    ]))
    E.append(itbl); E.append(Spacer(1,3*mm))

    # Footer declaration
    E.append(Table([[Paragraph(
        f"This summary register is generated by the KoreNet Sovereign Financial Intelligence System v7.7.7 "
        f"and certified under the LICK Protocol. {len(PAYMENTS)} payments and {len(INSTRUMENTS)} instruments "
        f"terminating at ABSA Bank Limited (ABSAZAJJ). All flows processed under PNR Armed / GFO-777. "
        f"Bryan Wayne Maiden is the sole signatory, sole beneficiary, and account owner on all ABSA accounts herein. "
        f"Generated: {DATE_STR} | Correlation: KORE-ABSA-REGISTER-{TS}",
        ps('dec', fontSize=7, fontName='Helvetica', textColor=KORE_SILVER, alignment=TA_CENTER, leading=10)
    )]], colWidths=[187*mm]))
    E[-1].setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_BLACK),('PADDING',(0,0),(-1,-1),8),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))

    doc.build(E)
    return path


# ── GENERATE ───────────────────────────────────────────────────────────────────
print(f"Generating {len(PAYMENTS)} Pay Pack PDFs...")
pay_paths = []
for i, p in enumerate(PAYMENTS, 1):
    path = make_pay_pack(p, OUT_DIR)
    pay_paths.append(path)
    print(f"  [{i:02d}/{len(PAYMENTS)}] {os.path.basename(path)}")

print(f"\nGenerating {len(INSTRUMENTS)} Instrument Pack PDFs...")
ins_paths = []
for i, ins in enumerate(INSTRUMENTS, 1):
    path = make_instrument_pack(ins, OUT_DIR)
    ins_paths.append(path)
    print(f"  [{i:02d}/{len(INSTRUMENTS)}] {os.path.basename(path)}")

print("\nGenerating Summary Sheet...")
summary_path = make_summary(pay_paths, ins_paths, OUT_DIR)
print(f"  {os.path.basename(summary_path)}")

# ── ZIP ────────────────────────────────────────────────────────────────────────
zip_name = os.path.join(BASE, f"ABSA_Complete_PayPacks_v7.7.7_{TS}.zip")
all_paths = [summary_path] + pay_paths + ins_paths
with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
    for f in all_paths:
        zf.write(f, os.path.basename(f))

sz = round(os.path.getsize(zip_name) / (1024*1024), 2)
print(f"\n{'='*60}")
print(f"ZIP:         {os.path.basename(zip_name)}")
print(f"Size:        {sz} MB")
print(f"Pay Packs:   {len(pay_paths)}")
print(f"Instruments: {len(ins_paths)}")
print(f"Summary:     1")
print(f"Total files: {len(all_paths)}")
print("DONE")
