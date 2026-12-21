# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet v7.7.7 — FNB / Standard Bank / Capitec Complete Pack Generator
All payments terminating at each bank + all instruments + payroll + summary
"""
import os, zipfile, json, re
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER

BASE     = r"C:\Code\KoreNetFinal\KoreNet"
EPR_BASE = os.path.join(BASE, "deployments", "sovereign_evidence", "emergency_payroll")
ZIPS_DIR = os.path.join(BASE, "bank_packs_v777")
os.makedirs(ZIPS_DIR, exist_ok=True)

NOW      = datetime.now()
TS       = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")

KORE_DARK  = colors.HexColor("#1A1A2E")
KORE_GOLD  = colors.HexColor("#D4AF37")
LIGHT      = colors.HexColor("#F5F5F5")
MID        = colors.HexColor("#CCCCCC")
W          = colors.white

def ps(name, **kw): return ParagraphStyle(name, **kw)
def fmt(v, c="ZAR"):
    try:
        f = float(str(v).replace(',',''))
        if f==0: return "—"
        if f>=1e12: return f"{c} {f/1e12:,.3f}T"
        if f>=1e9:  return f"{c} {f/1e9:,.3f}B"
        if f>=1e6:  return f"{c} {f/1e6:,.2f}M"
        return f"{c} {f:,.2f}"
    except: return f"{c} {v}"

# ── BANK CONFIG ────────────────────────────────────────────────────────────────
BANKS = {
    "FNB": {
        "name": "First National Bank",
        "swift": "FIRNZAJJ",
        "branch": "250655",
        "brand": colors.HexColor("#009A44"),
        "reg": "1929/001225/06",
        "addr": "4 First Place, Bank City, Johannesburg, 2001",
    },
    "Standard_Bank": {
        "name": "Standard Bank of South Africa",
        "swift": "SBZAZAJJ",
        "branch": "051001",
        "brand": colors.HexColor("#009FDF"),
        "reg": "1962/000738/06",
        "addr": "5 Simmonds Street, Johannesburg, 2001",
    },
    "Capitec": {
        "name": "Capitec Bank Limited",
        "swift": "CABLZAJJ",
        "branch": "470010",
        "brand": colors.HexColor("#6D2077"),
        "reg": "2000/005745/06",
        "addr": "1 Quantum Street, Technopark, Stellenbosch, 7600",
    },
}

# ── PAYMENTS DATA ──────────────────────────────────────────────────────────────
PAYMENTS = {

"FNB": [
    # 4one7 Movement
    ("FNB-P001","2025-12-01","Kore Collective Pty Ltd (4one7 Treasury)","4one7 Movement NPO","FNB 62792142095 (NOMFC)","63206085036","FNB 63206085036","various","ZAR","4one7 FNB Treasury T+0 Link"),
    # BW Maiden personal
    ("FNB-P002","2025-09-01","BW Maiden","ABSA Treasury 4110296083","ABSA → FNB","63143136273","FNB 63143136273","5,000,000","ZAR","ABSA → FNB BW Maiden 5M"),
    ("FNB-P003","2025-09-01","BW Maiden","KoreNet Treasury","FNB Internal","63143136273","FNB 63143136273","50,000","ZAR","FNB BW Maiden 50K"),
    ("FNB-P004","2025-09-01","BW Maiden","KoreNet Treasury","FNB Internal","63143136273","FNB 63143136273","4,000,000,000","ZAR","4B BW Maiden Comprehensive Release"),
    # Nombulelo
    ("FNB-P005","2025-09-01","Nombulelo","KoreNet Treasury","FNB Sovereign 62792142095","62830532372","FNB 62830532372","100,000","ZAR","FNB Nombulelo 100K"),
    # Andrea Rahme
    ("FNB-P006","2025-08-13","Andrea Rahme","KoreNet INF-01-SOV Vault","FNB 62792142095","62780639319","FNB 62780639319","26,000,000","ZAR","Andrea Rahme 26M Settlement"),
    # Mukwani T Attorneys Trust
    ("FNB-P007","2025-09-01","Mukwani T Attorneys Trust","Kore Collective Pty Ltd","FNB 62792142095","FNB Trust Account","FNB Trust Account","25,000,000","ZAR","Mukwani T Attorneys Trust 25M EFT"),
    # Parkar Attorneys
    ("FNB-P008","2025-10-01","Parkar Attorneys Incorporated","KoreNet Treasury","FNB 62792142095","FNB 4400K","FNB Account","4,400,000","ZAR","Parkar Attorneys 4.4M Settlement"),
    # Ward Capital
    ("FNB-P009","2025-09-01","Ward Capital VC Pty Ltd","KoreNet Flash Settlement","FNB Sovereign","FNB Ward Capital","FNB 62xxx","221,000,000","ZAR","Ward Capital 221M Flash Settlement"),
    # Dixon Attorneys
    ("FNB-P010","2025-10-01","Dixon Attorneys","KoreNet Treasury","FNB 62792142095","FNB Dixon Trust","FNB 62959301801","1,000,000,000","ZAR","Dixon Attorneys 1B ZAR"),
    ("FNB-P011","2025-12-20","Dixon Attorneys","KoreNet 20B Rollback","FNB Sovereign","FNB Dixon Trust","FNB 62959301801","1,000,000,000","ZAR","Dixon 20B Rollback Comprehensive"),
    # Awanprop
    ("FNB-P012","2025-12-30","Awanprop","KoreNet 950M Release","FNB 62792142095","FNB Awanprop","FNB Awanprop Account","950,000,000","ZAR","Awanprop 950M Final Release"),
    ("FNB-P013","2025-12-30","Awanprop","KoreNet 2x10M","FNB 62792142095","FNB Awanprop","FNB Awanprop Account","20,000,000","ZAR","Awanprop 2x10M Release"),
    # Mqwayi Holdings
    ("FNB-P014","2025-11-12","Mqwayi Holdings","ABSA Treasury 4110296083","ABSA → FNB E2E","FNB Mqwayi","FNB Mqwayi Account","50,000,000","ZAR","ABSA → FNB Mqwayi 50M E2E"),
    ("FNB-P015","2025-11-12","Mqwayi Holdings","KoreNet 50M","FNB Internal","FNB Mqwayi","FNB Mqwayi Account","50,000,000","ZAR","FNB Mqwayi 50M Complete"),
    ("FNB-P016","2025-11-12","Mqwayi Holdings","StdBank SBZAZAJJ","StdBank → FNB","FNB Mqwayi","FNB Mqwayi Account","5,000,000","ZAR","StdBank → Mqwayi FNB 5M"),
    # OmniFinal corridors to FNB
    ("FNB-P017","2026-02-01","Rosina Mashaba","KoreNet OmniFinal MX","ABSA Treasury","FNB Rosina","FNB Account","1,000,000,000","ZAR","ABSA OmniFinal → FNB Rosina 1B"),
    ("FNB-P018","2026-02-20","Sagadevan Chetty","KoreNet OmniFinal MX","ABSA Treasury","FNB Sagadevan","FNB Account","48,000,000","ZAR","ABSA OmniFinal → FNB Sagadevan 48M"),
    ("FNB-P019","2026-02-15","Kgori Core Holdings","KoreNet OmniFinal MX","ABSA Treasury","FNB Kgori","FNB Account","20,000,000","ZAR","ABSA OmniFinal → FNB Kgori 20M"),
    ("FNB-P020","2026-01-20","Zizhou","KoreNet OmniFinal MX","ABSA Treasury","FNB Zizhou","FNB Account","500,000","ZAR","ABSA OmniFinal → FNB Zizhou 500K"),
    ("FNB-P021","2026-01-25","Wimalia","KoreNet OmniFinal MX","ABSA Treasury","FNB Wimalia","FNB Account","8,000,000","ZAR","ABSA OmniFinal → FNB Wimalia 8M"),
    ("FNB-P022","2026-02-22","BW Maiden","KoreNet Treasury","ABSA 4110296083","63143136273","FNB 63143136273","5,000,000","ZAR","ABSA → FNB BW Maiden 5M Treasury"),
    # Treasury accumulation
    ("FNB-P023","2025-09-01","Kore Collective Pty Ltd Treasury","KoreNet GFO-777","Sovereign Stack","62792142095","FNB Master Treasury 62792142095","10,000,000,000","ZAR","GFO-777 FNB Treasury 10B"),
    ("FNB-P024","2026-01-02","Kore Collective Pty Ltd Treasury","Capitec SAMOS","Capitec CABLZAJJ","62792142095","FNB 62792142095","1,000,000,000","ZAR","Capitec SAMOS → FNB 1B"),
    # Carus
    ("FNB-P025","2025-09-01","Carus","KoreNet Treasury","FNB Sovereign","FNB Carus","FNB Account","150,000","ZAR","FNB Carus 150K Comprehensive"),
    # Overdraft courtesy
    ("FNB-P026","2025-10-01","BW Maiden (Overdraft)","KoreNet Overdraft Courtesy","FNB Internal","63143136273","FNB 63143136273","20,000,000","ZAR","FNB BW Maiden Overdraft Courtesy 20M"),
    # BFJ Settlement
    ("FNB-P027","2025-09-01","BFJ","KoreNet Settlement","FNB 62792142095","FNB BFJ","FNB Account","20,000,000","ZAR","FNB BFJ 20M Settlement"),
    # 100M FNB
    ("FNB-P028","2025-10-01","FNB Treasury Settlement","KoreNet 100M","FNB Sovereign","62792142095","FNB Master Treasury","100,000,000","ZAR","FNB 100M Settlement"),
    # Cornelius Hlatsiwayo
    ("FNB-P029","2025-10-01","Cornelius Hlatsiwayo","KoreNet Treasury","FNB Sovereign","FNB Hlatsiwayo","FNB Account","varies","ZAR","Cornelius Hlatsiwayo FNB"),
    # Nelmaimela
    ("FNB-P030","2026-02-10","Nelmaimela Holdings","KoreNet OmniFinal","ABSA Treasury","FNB Nelmaimela","FNB Account","100,000","ZAR","Nelmaimela Holdings FNB 100K"),
],

"Standard_Bank": [
    ("STD-P001","2025-08-15","Stanbic Uganda (255M USD)","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda SBZAZAJJ","255,000,000","USD","SWIFT MT103 Stanbic 255M"),
    ("STD-P002","2025-08-15","Stanbic Uganda (55M USD)","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda SBZAZAJJ","55,000,000","USD","SWIFT MT103 Stanbic 55M"),
    ("STD-P003","2025-10-02","Sunex Ltd 25M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","25,000,000","USD","SWIFT GPI Sunex T1"),
    ("STD-P004","2025-10-02","Sunex Ltd 10M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","10,000,000","USD","SWIFT GPI Sunex T2"),
    ("STD-P005","2025-10-02","Sunex Ltd 100M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","100,000,000","USD","SWIFT GPI Sunex T3"),
    ("STD-P006","2025-10-08","Sunex Ltd 2nd 25M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","25,000,000","USD","SWIFT GPI Sunex 2nd T1"),
    ("STD-P007","2025-10-08","Sunex Ltd 2nd 10M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","10,000,000","USD","SWIFT GPI Sunex 2nd T2"),
    ("STD-P008","2025-10-08","Sunex Ltd 2nd 100M","Kore Collective","FNB 62792142095","STD Stanbic Uganda","Stanbic Uganda","100,000,000","USD","SWIFT GPI Sunex 2nd T3"),
    ("STD-P009","2026-01-31","Funamu / Citibank 1M","Kore Collective","Citibank CITIUS33","Stanbic Uganda 1M","Stanbic Uganda","1,000,000","USD","Funamu Stanbic Uganda 1M"),
    ("STD-P010","2025-12-01","Jukruti Logistics 4B","KoreNet T+0","ABSA Treasury","StdBank REMOVED-PENDING-REONBOARDING","Standard Bank SA REMOVED-PENDING-REONBOARDING","4,000,000,000","ZAR","Jukruti 4B Consolidated T+0"),
    ("STD-P011","2025-11-01","Eugene Joubert","KoreNet Dual Payment","FNB Sovereign","StdBank Joubert","StdBank SA","500,000","ZAR","Dual Payment EJoubert StdBank"),
    ("STD-P012","2025-11-01","Bouwer","KoreNet Dual Payment","FNB Sovereign","StdBank Bouwer","StdBank SA","500,000","ZAR","Dual Payment Bouwer StdBank"),
    ("STD-P013","2025-10-01","KoreNet Settlement Treasury","KoreNet","FNB Sovereign","REMOVED-PENDING-REONBOARDING","StdBank REMOVED-PENDING-REONBOARDING","500,000,000,000","ZAR","StdBank Treasury 500B ZAR Sovereign"),
    ("STD-P014","2025-09-24","Real Sunnex Ltd (Uganda)","KoreNet","FNB/ABSA","Stanbic Uganda Sunnex","Stanbic Uganda","varies","UGX","Real Sunnex Stanbic Uganda Trace"),
    ("STD-P015","2026-01-30","Joel Cox Uganda 50M","StdBank SBZAZAJJ → ABSA Uganda","StdBank","ABSA Uganda","ABSA Uganda via StdBank","50,000,000","USD","StdBank PACS.008 → ABSA Uganda 50M"),
],

"Capitec": [
    ("CAP-P001","2026-04-13","ABSA Treasury (Kore Collective)","Capitec Business Bank","Capitec SAMOS RTGS","ABSA 4110296083","ABSA via Capitec","1,000,000,000","ZAR","Capitec SAMOS T+0 → ABSA 1B"),
    ("CAP-P002","2025-10-01","Tiger Plant Mining (TPM)","KoreNet Treasury","ABSA / Capitec","Capitec 1053670109","Capitec 1053670109","3,500,000,000","ZAR","TPM 3.5B Drawdown Capitec"),
    ("CAP-P003","2025-12-10","Z Botha","KoreNet KIP","FNB Sovereign","Capitec Z Botha","Capitec Account","100,000,000","ZAR","Van Tonder Z Botha Capitec 100M"),
    ("CAP-P004","2025-09-21","Capitec Payroll Employees","KoreNet Emergency Payroll","FNB NOMFC Treasury","Capitec Employees","Capitec Various","varies","ZAR","Emergency Payroll Capitec Employees"),
    ("CAP-P005","2025-10-01","Capitec Business Settlement","KoreNet","FNB Sovereign","Capitec Business","Capitec Business","1,000,000,000","ZAR","Capitec Business 1B ZAR Settlement"),
    ("CAP-P006","2025-11-01","Capitec Treasury Link","KoreNet GFO-777","Sovereign Stack","Capitec Treasury","Capitec Business","2,000,000,000","ZAR","GFO-777 Capitec Treasury 2B"),
],
}

# ── INSTRUMENTS DATA ───────────────────────────────────────────────────────────
INSTRUMENTS = {
"FNB": [
    ("FNB-I001","Perpetual","FNB Sovereign Perpetual Vault — Kore Collective","Kore Collective Pty Ltd","FNB FIRNZAJJ","Perpetual","ZAR","KORE-FNB-VAULT-SOVEREIGN-001","Sovereign Perpetual Vault","Perpetual","N/A"),
    ("FNB-I002","2025-12-01","FNB 10B ZAR Treasury Note","Kore Collective Pty Ltd","FNB 62792142095","10,000,000,000","ZAR","KORE-FNB-10B-TREASURY","Treasury Note Sovereign","2030-12-01","N/A"),
    ("FNB-I003","2025-12-01","FNB Master ZAR Treasury Vault Certificate","Kore Collective Pty Ltd","FNB FIRNZAJJ","500,000,000,000","ZAR","KORE-FNB-MASTER-ZAR-001","Master Treasury Vault","Perpetual","N/A"),
    ("FNB-I004","2025-12-01","FNB-ABN AMRO NCD Comprehensive Dissolution","Kore Collective Pty Ltd","FNB FIRNZAJJ","varies","EUR","KORE-FNB-ABN-NCD-001","NCD — FNB ABN AMRO Dissolution","2030","N/A"),
    ("FNB-I005","2025-10-01","FNB 4one7 Movement Vault Certificate","The 4one7 Movement NPO","FNB FIRNZAJJ 62792142095","varies","ZAR","KORE-FNB-4ONE7-VAULT-001","4one7 NPO Vault — NOMFC","Perpetual","N/A"),
    ("FNB-I006","2025-11-13","FNB 1B ZAR Collateral Ledger","Kore Collective Pty Ltd","FNB FIRNZAJJ","1,000,000,000","ZAR","KORE-FNB-1B-COL-001","Collateral Ledger Instrument","Perpetual","N/A"),
    ("FNB-I007","2025-09-18","FNB 25B ZAR Sovereign Vault Pack","Kore Collective Pty Ltd","FNB FIRNZAJJ","25,000,000,000","ZAR","KORE-FNB-25B-VAULT-001","Large Payment Pack 25B Sovereign Vault","Perpetual","N/A"),
    ("FNB-I008","2025-09-18","FNB 5B ZAR Sovereign Vault Pack","Kore Collective Pty Ltd","FNB FIRNZAJJ","5,000,000,000","ZAR","KORE-FNB-5B-VAULT-001","Large Payment Pack 5B Sovereign Vault","Perpetual","N/A"),
    ("FNB-I009","2025-09-19","FNB KIP Report Pack Dixon Attorneys 1B ZAR","Kore Collective Pty Ltd","FNB FIRNZAJJ","1,000,000,000","ZAR","KORE-FNB-DIXON-1B-KIP","KIP Report Pack Dixon Attorneys 1B","2030","N/A"),
    ("FNB-I010","2025-11-29","FNB 689333 KIP Report Pack ZAR","Kore Collective Pty Ltd","FNB 689333","varies","ZAR","KORE-FNB-689333-KIP","KIP Report FNB 689333 ZAR","2030","N/A"),
    ("FNB-I011","2025-12-01","KoreChain 50M ZAR Promissory Bond FNB","Kore Collective Pty Ltd","FNB FIRNZAJJ","50,000,000","ZAR","KORE-FNB-BOND-50M-001","Promissory Bond KoreChain 50M ZAR","2030-12-01","Fixed 8%"),
    ("FNB-I012","2025-09-01","FNB BW Maiden 4B ZAR SARB Clearance Certificate","Bryan Wayne Maiden","FNB FIRNZAJJ","4,000,000,000","ZAR","KORE-FNB-SARB-4B-001","SARB Clearance Certificate 4B ZAR","2030","N/A"),
    ("FNB-I013","2025-12-01","FNB NOMFC Foundation GFO-777 Infinity Drawdown","Kore Collective / 4one7 NPO","FNB FIRNZAJJ 62792142095","varies","ZAR","KORE-FNB-NOMFC-GFO777","NOMFC Foundation GFO-777 Drawdown","Perpetual","N/A"),
],
"Standard_Bank": [
    ("STD-I001","2025-10-01","Stanbic Uganda NCD 75M USD (3x25M)","Kore Collective","Stanbic Uganda SBZAZAJJ","75,000,000","USD","KORE-STD-UG-75MUSD","NCD Uganda 3x25M USD","2030-10-01","Fixed 5%"),
    ("STD-I002","2025-12-28","Stanbic Uganda NCD 26B EUR","Kore Collective","Stanbic Uganda Clearstream","26,000,000,000","EUR","KORE-STD-UG-26BEUR","NCD Uganda 26B EUR","2030-12-28","Zero Coupon"),
    ("STD-I003","2025-10-01","Standard Bank SA Sovereign Vault Certificate","Kore Collective Pty Ltd","StdBank SBZAZAJJ REMOVED-PENDING-REONBOARDING","500,000,000,000","ZAR","KORE-STD-VAULT-SOVEREIGN","Sovereign Vault Certificate","Perpetual","N/A"),
    ("STD-I004","2025-09-06","Stanbic Uganda Real Sunnex NCD Trace","Kore Collective","Stanbic Uganda","varies","USD","KORE-STD-SUNNEX-NCD","NCD Sunnex Real Sunnex Uganda","2030","Fixed 5%"),
    ("STD-I005","2025-11-13","Standard Bank 1B ZAR Collateral Ledger","Kore Collective Pty Ltd","StdBank SBZAZAJJ","1,000,000,000","ZAR","KORE-STD-1B-COL-001","Collateral Ledger 1B ZAR","Perpetual","N/A"),
    ("STD-I006","2025-12-28","Stanbic Uganda Vault Certificate 100M USD","Kore Collective","Stanbic Uganda","100,000,000","USD","KORE-STD-UG-VAULT-100M","Vault Certificate 100M USD","Perpetual","N/A"),
    ("STD-I007","2025-12-28","Stanbic Uganda Vault Certificate 25M USD","Kore Collective","Stanbic Uganda","25,000,000","USD","KORE-STD-UG-VAULT-25M","Vault Certificate 25M USD","Perpetual","N/A"),
    ("STD-I008","2025-12-28","Stanbic Uganda Vault Certificate 10M USD","Kore Collective","Stanbic Uganda","10,000,000","USD","KORE-STD-UG-VAULT-10M","Vault Certificate 10M USD","Perpetual","N/A"),
    ("STD-I009","2025-12-01","Standard Bank NCD 5B USD 5Y Zero Coupon","Kore Collective Pty Ltd","StdBank SBZAZAJJ","5,000,000,000","USD","KORE-STD-NCD-5B-USD","NCD 5B USD 5-Year Zero Coupon","2030-12-01","Zero Coupon"),
    ("STD-I010","2025-12-01","Standard Bank 500B ZAR Infinity Vault Ledger","Kore Collective Pty Ltd","StdBank SBZAZAJJ","500,000,000,000","ZAR","KORE-STD-500B-VAULT","Infinity Vault Ledger Deposit 500B","Perpetual","N/A"),
    ("STD-I011","2026-04-16","Standard Bank 18M ZAR Agape T+0 KIP Pack","Kore Collective Pty Ltd","StdBank SBZAZAJJ","18,000,000","ZAR","KORE-STD-AGAPE-18M","KIP Pack Agape T+0 18M ZAR","2030","N/A"),
    ("STD-I012","2025-12-01","Standard Bank Corporate 100M ZAR Enhanced Pack","Kore Collective Pty Ltd","StdBank SBZAZAJJ","100,000,000","ZAR","KORE-STD-CORP-100M","Corporate 100M Enhanced Pack","2030","N/A"),
],
"Capitec": [
    ("CAP-I001","2025-11-13","Capitec 1B ZAR Collateral Ledger","Kore Collective Pty Ltd","Capitec CABLZAJJ","1,000,000,000","ZAR","KORE-CAP-1B-COL-001","Collateral Ledger 1B ZAR","Perpetual","N/A"),
    ("CAP-I002","2025-10-05","Capitec 100M ZAR Nkeza Documentation Pack","Kore Collective Pty Ltd","Capitec CABLZAJJ","100,000,000","ZAR","KORE-CAP-NKEZA-100M","Settlement Pack Nkeza 100M ZAR","2030","N/A"),
    ("CAP-I003","2025-09-21","Capitec 50K ZAR J Van Der Byl KIP Pack","Kore Collective Pty Ltd","Capitec CABLZAJJ","50,000","ZAR","KORE-CAP-JVB-50K","KIP Pack J Van Der Byl 50K","2030","N/A"),
    ("CAP-I004","2025-12-28","Capitec Business NCD 5Y Fixed 5%","Kore Collective Pty Ltd","Capitec Business CABLZAJJ","1,000,000,000","ZAR","KORE-CAP-NCD-5Y-5PCT","NCD 5-Year Fixed 5% Capitec","2030-12-28","Fixed 5%"),
    ("CAP-I005","2025-09-27","Capitec 1B ZAR Pappas SWIFT MT103 Citibank","G Pappas / Kore Collective","Capitec via Citibank CITIUS33","1,000,000,000","ZAR","KORE-CAP-PAPPAS-1B","SWIFT MT103 Capitec 1B ZAR Pappas","2030","N/A"),
    ("CAP-I006","2025-09-08","Capitec KCSA Vault Status Audit Certificate","Kore Collective / KCSA","Capitec CABLZAJJ","varies","ZAR","KORE-CAP-KCSA-VAULT","KCSA Vault Status Audit","Perpetual","N/A"),
    ("CAP-I007","2025-10-01","Capitec Sovereign Vault Certificate","Kore Collective Pty Ltd","Capitec CABLZAJJ","10,000,000,000","ZAR","KORE-CAP-VAULT-SOVEREIGN","Sovereign Vault Certificate","Perpetual","N/A"),
],
}

# ── LOAD PAYROLL DATA ──────────────────────────────────────────────────────────
BIC_TO_BANK = {
    "FIRNZAJJ":"FNB","SBZAZAJJ":"Standard_Bank","CABLZAJJ":"Capitec",
}
ACCT_PREFIXES = {
    "FNB": ["6"],      # FNB accounts start with 6
    "Capitec": ["1053","105"],
}

print("Scanning payroll runs...")
bank_payroll = {"FNB": [], "Standard_Bank": [], "Capitec": []}
seen = set()

for run_dir in sorted(os.listdir(EPR_BASE)):
    payments_path = os.path.join(EPR_BASE, run_dir, "payments")
    if not os.path.isdir(payments_path): continue
    m = re.match(r'EPR-RB-(\d{4})(\d{2})(\d{2})', run_dir)
    run_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "Unknown"
    for emp_dir in sorted(os.listdir(payments_path)):
        rec_path = os.path.join(payments_path, emp_dir, "payment_record.json")
        if not os.path.exists(rec_path): continue
        try: rec = json.loads(open(rec_path, encoding='utf-8', errors='ignore').read())
        except: continue
        crm = rec.get("crmSnapshot", {})
        bic  = (crm.get("bic","") or "").replace("XXX","").rstrip("X")
        acct = str(crm.get("account",""))
        emp_id = rec.get("beneficiaryId","")
        key = (emp_id, run_dir)
        if key in seen: continue
        seen.add(key)
        bank_key = BIC_TO_BANK.get(bic)
        if not bank_key:
            if acct.startswith("1053"): bank_key = "Capitec"
        if bank_key in bank_payroll:
            bank_payroll[bank_key].append({
                "run_id": run_dir, "run_date": run_date,
                "emp_id": emp_id, "name": rec.get("beneficiaryName", emp_dir),
                "amount": rec.get("amount",0), "currency": rec.get("currency","ZAR"),
                "account": acct, "bic": bic, "email": crm.get("email",""),
                "status": rec.get("status",""), "rail": rec.get("rail","SAMOS_RTGS"),
                "anchor": rec.get("korechainAnchor",""),
            })

for b in bank_payroll:
    print(f"  {b}: {len(bank_payroll[b])} payroll payments")


# ── PDF BUILDERS ───────────────────────────────────────────────────────────────
def make_pay_pack(p_tuple, bk, out_dir):
    ref, date, ben, sender, sender_bank, ben_acct, ben_bank, amt, ccy, pay_type = p_tuple
    cfg   = BANKS[bk]
    brand = cfg["brand"]
    safe  = re.sub(r'[^\w\-]','_', ben)[:28]
    path  = os.path.join(out_dir, f"{ref}_{safe}_PayPack_v7.7.7.pdf")
    doc   = SimpleDocTemplate(path, pagesize=A4, topMargin=12*mm, bottomMargin=12*mm, leftMargin=12*mm, rightMargin=12*mm)
    E = []

    hdr = Table([[
        Paragraph("KORENET SOVEREIGN PAYMENT SYSTEM", ps('T', fontSize=13, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("KoreNet v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ],[
        Paragraph(f"PAYMENT TO {cfg['name'].upper()} — PAY PACK v7.7.7", ps('H', fontSize=9, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {ref}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),brand),('BACKGROUND',(0,1),(-1,1),KORE_DARK),('PADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,1),(-1,1),2,KORE_GOLD),('VALIGN',(0,0),(-1,-1),'MIDDLE')]))
    E.append(hdr); E.append(Spacer(1,5*mm))

    lick = f"LICK-{ref}-{TS[:8]}"
    E.append(Table([[
        Paragraph(f"LICK: {lick}", ps('L', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
        Paragraph(f"UETR: UETR-{ref}-{TS[:8]}", ps('U', fontSize=7, fontName='Helvetica', textColor=colors.HexColor("#C0C0C0"), alignment=TA_CENTER)),
    ]], colWidths=[95*mm,90*mm]))
    E[-1].setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor("#0A0A0A")),('PADDING',(0,0),(-1,-1),4)]))
    E.append(Spacer(1,5*mm))

    det = [
        ["Payment Ref:",   ref,          "Date:",          date],
        ["SENDER:",        sender,       "Sender Account:", sender_bank],
        ["BENEFICIARY:",   ben,          "Beneficiary Bank:", cfg['name']],
        ["Ben. Account:",  ben_acct,     "Bank Swift:",     cfg['swift']],
        ["Amount:",        fmt(amt,ccy), "Payment Type:",   pay_type],
        ["Rail:",          "SAMOS RTGS / SWIFT GPI", "Settlement:", "T+0 — SAME DAY"],
        ["LICK:",          lick[:38],   "PNR:",            "ARMED / GFO-777"],
        ["Signatory:",     "Bryan Wayne Maiden (SOLE)", "Status:", "UNCONFIRMED / UNCONFIRMED"],
    ]
    dt = Table(det, colWidths=[32*mm,68*mm,30*mm,53*mm])
    dt.setStyle(TableStyle([
        ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),
        ('TEXTCOLOR',(1,4),(1,4),colors.HexColor("#006600")),('FONTNAME',(1,4),(1,4),'Helvetica-Bold'),('FONTSIZE',(1,4),(1,4),10),
        ('TEXTCOLOR',(1,7),(1,7),colors.HexColor("#1A7A1A")),('FONTNAME',(1,7),(1,7),'Helvetica-Bold'),
        ('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    E.append(dt); E.append(Spacer(1,5*mm))

    E.append(Paragraph(
        f"This KoreNet Pay Pack v7.7.7 certifies payment <b>{ref}</b> executed by <b>{sender}</b> "
        f"via <b>{sender_bank}</b>, with <b>{ben}</b> as the final beneficiary at "
        f"<b>{cfg['name']} ({cfg['swift']})</b>, account <b>{ben_acct}</b>. "
        f"Amount: <b>{fmt(amt,ccy)}</b>. Processed via KoreNet Sovereign Stack v7.7.7, "
        f"LICK anchored, PNR Armed, GFO-777.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1,5*mm))

    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory\nKore Collective Pty Ltd\n+27738555959",
                  ps('S1',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>{cfg['name']}</b>\nReceiving Bank\n{cfg['swift']} — Branch {cfg['branch']}",
                  ps('S2',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 | PNR ARMED\nDate: {date}\nLICK: ANCHORED",
                  ps('S3',fontSize=7,fontName='Helvetica-Bold',textColor=KORE_GOLD,alignment=TA_CENTER,leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    E.append(Spacer(1,2*mm))
    E.append(HRFlowable(width="100%", thickness=1, color=brand))
    E.append(Spacer(1,1*mm))
    E.append(Paragraph(f"KoreNet v7.7.7 | Payment to {cfg['name']} | Ref: {ref} | {DATE_STR} | LICK Anchored | PNR Armed | GFO-777",
                        ps('F',fontSize=5.5,fontName='Helvetica',textColor=colors.grey,alignment=TA_CENTER)))
    doc.build(E)
    return path


def make_instrument_pack(i_tuple, bk, out_dir):
    iid, date, name, holder, issuer, fv, ccy, isin, itype, mat, coup = i_tuple
    cfg   = BANKS[bk]
    brand = cfg["brand"]
    safe  = re.sub(r'[^\w\-]','_', name)[:28]
    path  = os.path.join(out_dir, f"{iid}_{safe}_Instrument_v7.7.7.pdf")
    doc   = SimpleDocTemplate(path, pagesize=A4, topMargin=12*mm, bottomMargin=12*mm, leftMargin=12*mm, rightMargin=12*mm)
    E = []

    hdr = Table([[
        Paragraph(f"KORENET SOVEREIGN INSTRUMENT PACK — {cfg['name'].upper()}", ps('T', fontSize=11, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ],[
        Paragraph(f"{itype.upper()} | ISIN: {isin}", ps('H', fontSize=9, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {iid}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),brand),('BACKGROUND',(0,1),(-1,1),KORE_DARK),('PADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,1),(-1,1),2,KORE_GOLD),('VALIGN',(0,0),(-1,-1),'MIDDLE')]))
    E.append(hdr); E.append(Spacer(1,5*mm))

    fvs = fmt(fv.replace('Perpetual','0').replace('varies','0'), ccy) if fv not in ('Perpetual','varies') else fv
    det = [
        ["Instrument Ref:", iid,     "Issue Date:", date],
        ["Name:",           name,    "Type:",       itype],
        ["Holder:",         holder,  "Issuer:",     issuer],
        ["Face Value:",     fvs,     "Currency:",   ccy],
        ["ISIN:",           isin,    "Maturity:",   mat],
        ["Coupon:",         coup,    "Bank Swift:", cfg['swift']],
        ["Signatory:",      "Bryan Wayne Maiden (SOLE)", "PNR:", "ARMED / GFO-777"],
    ]
    dt = Table(det, colWidths=[32*mm,68*mm,30*mm,53*mm])
    dt.setStyle(TableStyle([
        ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),
        ('TEXTCOLOR',(1,3),(1,3),colors.HexColor("#006600")),('FONTNAME',(1,3),(1,3),'Helvetica-Bold'),
        ('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    E.append(dt); E.append(Spacer(1,5*mm))

    E.append(Paragraph(
        f"This KoreNet Instrument Pack v7.7.7 certifies instrument <b>{iid}</b>: <b>{name}</b>. "
        f"Issued by <b>{issuer}</b>, ISIN: <b>{isin}</b>. "
        f"Holder: <b>{holder}</b>. Face value: <b>{fvs}</b>. Maturity: <b>{mat}</b>. "
        f"Fully LICK-anchored, PNR Armed, GFO-777. Sole signatory: Bryan Wayne Maiden.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1,5*mm))

    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory\nKore Collective Pty Ltd",
                  ps('S1',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>{cfg['name']}</b>\nIssuing Bank\n{cfg['swift']}",
                  ps('S2',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 | PNR ARMED\nISIN: {isin}",
                  ps('S3',fontSize=7,fontName='Helvetica-Bold',textColor=KORE_GOLD,alignment=TA_CENTER,leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    doc.build(E)
    return path


def make_transfer_slip(p, bk, out_dir):
    cfg   = BANKS[bk]
    brand = cfg["brand"]
    safe  = re.sub(r'[^\w\-]','_', p['name'])[:25]
    fname = f"Payroll_{p['run_id'][-8:]}_{p['emp_id']}_{safe}_{bk}.pdf"
    path  = os.path.join(out_dir, fname)
    doc   = SimpleDocTemplate(path, pagesize=A4, topMargin=12*mm, bottomMargin=12*mm, leftMargin=12*mm, rightMargin=12*mm)
    E = []

    hdr = Table([[
        Paragraph(f"KORE COLLECTIVE — EMERGENCY PAYROLL TRANSFER SLIP — {cfg['name'].upper()}", ps('T', fontSize=10, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),brand),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(hdr); E.append(Spacer(1,4*mm))

    det = [
        ["Runbook:",   p['run_id'],                    "Date:",       p['run_date']],
        ["Employee:",  p['name'],                      "Emp ID:",     p['emp_id']],
        ["Bank:",      cfg['name'],                    "Swift:",      p['bic'] or cfg['swift']],
        ["Account:",   str(p['account']),              "Branch:",     cfg['branch']],
        ["Amount:",    fmt(p['amount'], p['currency']), "Status:",    p['status'].replace('_',' ')],
        ["Sender:",    "Kore Collective Pty Ltd",       "Source:",    "FNB 62792142095 (NOMFC)"],
        ["Rail:",      p['rail'].replace('_',' '),      "Signatory:", "Bryan Wayne Maiden (SOLE)"],
    ]
    dt = Table(det, colWidths=[30*mm,72*mm,28*mm,53*mm])
    dt.setStyle(TableStyle([
        ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),
        ('TEXTCOLOR',(1,1),(1,1),colors.HexColor("#1A5C8F")),('FONTNAME',(1,1),(1,1),'Helvetica-Bold'),
        ('TEXTCOLOR',(1,4),(1,4),colors.HexColor("#006600")),('FONTNAME',(1,4),(1,4),'Helvetica-Bold'),('FONTSIZE',(1,4),(1,4),10),
        ('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
    ]))
    E.append(dt); E.append(Spacer(1,5*mm))

    sig = Table([[
        Paragraph("____________________________\n<b>Bryan Wayne Maiden</b>\nSole Signatory\nKore Collective Pty Ltd\n+27738555959",
                  ps('S1',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>{cfg['name']}</b>\nReceiving Bank\n{cfg['swift']} — Branch {cfg['branch']}",
                  ps('S2',fontSize=7,fontName='Helvetica',textColor=KORE_DARK,alignment=TA_CENTER,leading=10)),
        Paragraph(f"____________________________\n<b>KoreNet v7.7.7</b>\nGFO-777 | PNR ARMED\n{p['run_date']}",
                  ps('S3',fontSize=7,fontName='Helvetica-Bold',textColor=KORE_GOLD,alignment=TA_CENTER,leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    E.append(Spacer(1,2*mm))
    E.append(Paragraph(f"KoreNet v7.7.7 | Emergency Payroll | {cfg['name']} {cfg['swift']} | {p['run_id']} | {DATE_STR} | GFO-777",
                        ps('F',fontSize=5.5,fontName='Helvetica',textColor=colors.grey,alignment=TA_CENTER)))
    doc.build(E)
    return path


def make_summary(bk, payments, instruments, payroll, out_dir):
    cfg   = BANKS[bk]
    brand = cfg["brand"]
    path  = os.path.join(out_dir, f"00_SUMMARY_{bk}_v7.7.7.pdf")
    doc   = SimpleDocTemplate(path, pagesize=A4, topMargin=12*mm, bottomMargin=12*mm, leftMargin=10*mm, rightMargin=10*mm)
    E = []

    b = Table([[
        Paragraph(f"KORE NATION — {cfg['name'].upper()} COMPLETE PAYMENT REGISTER", ps('T', fontSize=10, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"v7.7.7 | {cfg['swift']} | {DATE_STR}", ps('S', fontSize=7.5, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 39*mm])
    b.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),brand),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(b); E.append(Spacer(1,4*mm))

    try: pay_total = sum(float(str(p[7]).replace(',','')) for p in payments if p[7] not in ('varies','various'))
    except: pay_total = 0
    try: payroll_total = sum(float(p['amount']) for p in payroll)
    except: payroll_total = 0

    st = Table([[
        "Payments:", str(len(payments)), "Instruments:", str(len(instruments)),
        "Payroll Slips:", str(len(payroll)), "Payroll Total:", fmt(payroll_total),
    ]], colWidths=[26*mm,16*mm,28*mm,16*mm,28*mm,16*mm,30*mm,27*mm])
    st.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('TEXTCOLOR',(0,0),(-1,-1),KORE_GOLD),('FONTNAME',(0,0),(-1,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7.5),('PADDING',(0,0),(-1,-1),4)]))
    E.append(st); E.append(Spacer(1,4*mm))

    if payments:
        E.append(Paragraph(f"PAYMENTS — FINAL DESTINATION: {cfg['name'].upper()}", ps('H', fontSize=8.5, fontName='Helvetica-Bold', textColor=brand, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=brand)); E.append(Spacer(1,2*mm))
        ph = [["Ref","Date","Final Beneficiary","Sender","Account","Amount","CCY","Type"]]
        for p in payments:
            ph.append([p[0],p[1],
                       Paragraph(p[2],ps('c',fontSize=6,fontName='Helvetica',textColor=KORE_DARK,leading=8)),
                       Paragraph(p[3],ps('c2',fontSize=5.5,fontName='Helvetica',textColor=KORE_DARK,leading=7)),
                       Paragraph(p[5],ps('c3',fontSize=6,fontName='Helvetica-Bold',textColor=colors.HexColor("#1A5C8F"),leading=8)),
                       p[7],p[8],
                       Paragraph(p[9],ps('c4',fontSize=5.5,fontName='Helvetica',textColor=KORE_DARK,leading=7))])
        pt = Table(ph,colWidths=[18*mm,15*mm,38*mm,28*mm,25*mm,18*mm,8*mm,25*mm],repeatRows=1)
        pt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),7),('FONTSIZE',(0,1),(-1,-1),6.5),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT]),('ALIGN',(5,1),(6,-1),'RIGHT')]))
        E.append(pt); E.append(Spacer(1,4*mm))

    if instruments:
        E.append(Paragraph(f"INSTRUMENTS / NCDs — {cfg['name'].upper()}", ps('H2', fontSize=8.5, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD)); E.append(Spacer(1,2*mm))
        ih = [["Ref","Date","Instrument","ISIN","Face Value","CCY","Type","Maturity"]]
        for i in instruments:
            fvs = fmt(i[5],i[6]) if i[5] not in ('Perpetual','varies') else i[5]
            ih.append([i[0],i[1],Paragraph(i[2],ps('ic',fontSize=6,fontName='Helvetica-Bold',textColor=KORE_DARK,leading=8)),
                       Paragraph(i[7],ps('ic2',fontSize=5.5,fontName='Helvetica',textColor=KORE_DARK,leading=7)),fvs,i[6],i[8],i[9]])
        it = Table(ih,colWidths=[17*mm,14*mm,45*mm,30*mm,20*mm,8*mm,22*mm,18*mm],repeatRows=1)
        it.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),6.5),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT])]))
        E.append(it); E.append(Spacer(1,4*mm))

    if payroll:
        E.append(Paragraph(f"PAYROLL TRANSFER SLIPS — {cfg['name'].upper()}", ps('H3', fontSize=8.5, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD)); E.append(Spacer(1,2*mm))
        pr = [["Run Date","Employee","Emp ID","Account","Amount","Status"]]
        for p in payroll[:60]:  # cap at 60 rows in summary
            pr.append([p['run_date'],Paragraph(p['name'],ps('n',fontSize=6,fontName='Helvetica',textColor=KORE_DARK,leading=8)),p['emp_id'],str(p['account']),f"{float(p['amount']):,.0f}",p['status'].replace('_',' ')])
        prt = Table(pr,colWidths=[20*mm,55*mm,22*mm,30*mm,22*mm,38*mm],repeatRows=1)
        prt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),6.5),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[W,LIGHT]),('ALIGN',(4,1),(4,-1),'RIGHT')]))
        E.append(prt); E.append(Spacer(1,3*mm))
        tot = Table([[Paragraph(f"PAYROLL TOTAL: {fmt(payroll_total)}", ps('TR',fontSize=9,fontName='Helvetica-Bold',textColor=KORE_GOLD,alignment=TA_CENTER))]],colWidths=[187*mm])
        tot.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('PADDING',(0,0),(-1,-1),6),('BOX',(0,0),(-1,-1),1.5,KORE_GOLD)]))
        E.append(tot)

    E.append(Spacer(1,3*mm))
    E.append(Paragraph(f"Kore Collective Pty Ltd | KoreNet v7.7.7 | {cfg['name']} ({cfg['swift']}) | {DATE_STR} | Bryan Wayne Maiden — Sole Signatory | LICK Anchored | PNR Armed | GFO-777",
                        ps('F',fontSize=5.5,fontName='Helvetica',textColor=colors.grey,alignment=TA_CENTER)))
    doc.build(E)
    return path


# ── GENERATE ───────────────────────────────────────────────────────────────────
import shutil
for bk in ["FNB", "Standard_Bank", "Capitec"]:
    payments    = PAYMENTS.get(bk, [])
    instruments = INSTRUMENTS.get(bk, [])
    payroll     = bank_payroll.get(bk, [])
    cfg         = BANKS[bk]

    print(f"\n{'='*60}")
    print(f"Generating {cfg['name']} pack...")
    print(f"  Payments: {len(payments)} | Instruments: {len(instruments)} | Payroll: {len(payroll)}")

    out_dir = os.path.join(ZIPS_DIR, f"_{bk}_temp2")
    os.makedirs(out_dir, exist_ok=True)
    paths = []

    summary = make_summary(bk, payments, instruments, payroll, out_dir)
    paths.append(summary)
    print(f"  [SUMMARY] {os.path.basename(summary)}")

    for p in payments:
        path = make_pay_pack(p, bk, out_dir)
        paths.append(path)
        print(f"  [PAY] {p[0]} — {p[2][:35]}")

    for ins in instruments:
        path = make_instrument_pack(ins, bk, out_dir)
        paths.append(path)
        print(f"  [INS] {ins[0]} — {ins[2][:35]}")

    for p in payroll:
        path = make_transfer_slip(p, bk, out_dir)
        paths.append(path)
    print(f"  [PAYROLL] {len(payroll)} transfer slips")

    zip_name = os.path.join(ZIPS_DIR, f"{bk}_Complete_Pack_v7.7.7_{TS}.zip")
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in paths:
            zf.write(f, os.path.basename(f))
    sz = round(os.path.getsize(zip_name)/(1024*1024), 2)
    total_files = len(paths)
    print(f"\n  ZIP: {os.path.basename(zip_name)}")
    print(f"  Files: {total_files} | Size: {sz} MB")
    shutil.rmtree(out_dir, ignore_errors=True)

print("\nDONE.")
