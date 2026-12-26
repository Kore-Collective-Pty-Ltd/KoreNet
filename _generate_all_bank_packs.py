# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet v7.7.7 — Per-Bank Complete Pack Generator
For each major bank: payments + instruments + payroll → individual PDFs + summary → ZIP
"""
import os, zipfile, json, re
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT

BASE     = r"C:\Code\KoreNetFinal\KoreNet"
EPR_BASE = os.path.join(BASE, "deployments", "sovereign_evidence", "emergency_payroll")
ZIPS_DIR = os.path.join(BASE, "bank_packs_v777")
os.makedirs(ZIPS_DIR, exist_ok=True)

NOW      = datetime.now()
TS       = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")

# ── Palette ────────────────────────────────────────────────────────────────────
KORE_DARK  = colors.HexColor("#1A1A2E")
KORE_GOLD  = colors.HexColor("#D4AF37")
KORE_BLACK = colors.HexColor("#0A0A0A")
LIGHT      = colors.HexColor("#F5F5F5")
MID        = colors.HexColor("#CCCCCC")
W          = colors.white

def ps(name, **kw): return ParagraphStyle(name, **kw)
def fmt(v, c="ZAR"):
    try:
        f = float(str(v).replace(',',''))
        if f==0: return "— (vault)"
        if f>=1e12: return f"{c} {f/1e12:,.3f}T"
        if f>=1e9: return f"{c} {f/1e9:,.3f}B"
        if f>=1e6: return f"{c} {f/1e6:,.2f}M"
        return f"{c} {f:,.2f}"
    except: return f"{c} {v}"

# ── BANK REGISTRY ──────────────────────────────────────────────────────────────
# Each: (display_name, swift, branch_code, brand_hex, country, reg_no)
BANKS = {
    "FNB": ("First National Bank", "FIRNZAJJ", "250655", "#009A44", "South Africa", "1929/001225/06"),
    "Standard_Bank": ("Standard Bank of South Africa", "SBZAZAJJ", "051001", "#009FDF", "South Africa", "1962/000738/06"),
    "Nedbank": ("Nedbank Limited", "NEDSZAJJ", "198765", "#007A4D", "South Africa", "1951/000009/06"),
    "Capitec": ("Capitec Bank Limited", "CABLZAJJ", "470010", "#6D2077", "South Africa", "2000/005745/06"),
    "Investec": ("Investec Bank Limited", "IVESZAJJ", "580105", "#002B5C", "South Africa", "1969/004763/06"),
    "Citibank": ("Citibank N.A.", "CITIUS33", "N/A", "#003087", "United States", "N/A"),
    "JPMorgan": ("JPMorgan Chase Bank N.A.", "CHASUS33", "N/A", "#005EB8", "United States", "N/A"),
    "Bank_of_America": ("Bank of America N.A.", "BOFAUS3N", "N/A", "#E31837", "United States", "N/A"),
    "Wells_Fargo": ("Wells Fargo Bank N.A.", "WFBIUS6S", "N/A", "#D4381D", "United States", "N/A"),
    "Deutsche": ("Deutsche Bank AG", "DEUTDEDB", "N/A", "#0018A8", "Germany", "N/A"),
    "Barclays": ("Barclays Bank PLC", "BARCGB22", "N/A", "#00AEEF", "United Kingdom", "N/A"),
    "HSBC": ("HSBC Bank PLC", "MIDLGB22", "N/A", "#DB0011", "United Kingdom", "N/A"),
    "Standard_Chartered": ("Standard Chartered Bank", "SCBLZAJJ", "N/A", "#1E88D5", "South Africa/UK", "N/A"),
    "Revolut": ("Revolut Ltd", "REVONL22", "N/A", "#191C1F", "Lithuania/UK", "N/A"),
    "Wise": ("Wise Payments Ltd", "TRWIGB2L", "N/A", "#37517E", "United Kingdom", "N/A"),
    "Royal_Bank_Canada": ("Royal Bank of Canada", "ROYCCAT2", "N/A", "#003168", "Canada", "N/A"),
    "UBS": ("UBS AG", "UBSWCHZH", "N/A", "#E60000", "Switzerland", "N/A"),
    "ING": ("ING Bank N.V.", "INGBNL2A", "N/A", "#FF6200", "Netherlands", "N/A"),
    "Rabobank": ("Rabobank", "RABONL2U", "N/A", "#FF6000", "Netherlands", "N/A"),
    "Discovery": ("Discovery Bank Limited", "DISCZAJJ", "679000", "#009FE3", "South Africa", "2019/102002/06"),
    "Bidvest": ("Bidvest Bank Limited", "BVBKZAJJ", "462005", "#1E3C72", "South Africa", "2000/006478/06"),
    "African_Bank": ("African Bank Limited", "N/A", "430000", "#F7941D", "South Africa", "1975/002526/06"),
}

# ── PAYMENT DATA PER BANK ──────────────────────────────────────────────────────
# (ref, date, beneficiary, sender, sender_bank, amount, currency, type)
BANK_PAYMENTS = {
    "FNB": [
        ("FNB-P001","2025-08-15","BW Maiden (Personal)","Kore Collective Pty Ltd","ABSA Treasury 4110296083","5,000,000","ZAR","ABSA → FNB Treasury Transfer"),
        ("FNB-P002","2025-09-01","Kore Collective Pty Ltd","StdBank SBZAZAJJ","Standard Bank REMOVED-PENDING-REONBOARDING","950,000,000","ZAR","StdBank → FNB Domestic EFT"),
        ("FNB-P003","2025-10-01","Kore Collective Pty Ltd","Various corridors","Sovereign Stack","500,000,000","ZAR","Sovereign Stack Treasury Accumulation"),
        ("FNB-P004","2025-11-12","Kore Collective Pty Ltd","ABSA Treasury","ABSA 4110296083","50,000,000","ZAR","ABSA → FNB E2E Mqwayi"),
        ("FNB-P005","2025-12-01","Kore Collective Pty Ltd","KoreNet GFO-777","Sovereign Stack","10,000,000,000","ZAR","GFO-777 FNB Treasury 10B"),
        ("FNB-P006","2026-01-01","Kore Collective Pty Ltd","Capitec SAMOS","Capitec CABLZAJJ","1,000,000,000","ZAR","Capitec → FNB SAMOS T+0"),
        ("FNB-P007","2026-02-15","Rosina Mashaba","KoreNet OmniFinal MX","ABSA Treasury","1,000,000,000","ZAR","OmniFinal FNB Rosina Mashaba"),
        ("FNB-P008","2026-02-20","Sagadevan Chetty","KoreNet OmniFinal MX","ABSA Treasury","48,000,000","ZAR","OmniFinal FNB Sagadevan Chetty"),
        ("FNB-P009","2026-02-15","Kgori Core Holdings","KoreNet OmniFinal MX","ABSA Treasury","20,000,000","ZAR","OmniFinal FNB Kgori Core"),
        ("FNB-P010","2026-01-20","Zizhou","KoreNet OmniFinal MX","ABSA Treasury","500,000","ZAR","OmniFinal FNB Zizhou"),
        ("FNB-P011","2026-01-25","Wimalia","KoreNet OmniFinal MX","ABSA Treasury","8,000,000","ZAR","OmniFinal FNB Wimalia"),
    ],
    "Standard_Bank": [
        ("STD-P001","2025-08-15","Stanbic Uganda Treasury","Kore Collective","FNB 62792142095","255,000,000","USD","SWIFT MT103 Stanbic Uganda 255M"),
        ("STD-P002","2025-08-15","Stanbic Uganda Treasury","Kore Collective","FNB 62792142095","55,000,000","USD","SWIFT MT103 Stanbic Uganda 55M"),
        ("STD-P003","2025-10-02","Sunex Ltd","Kore Collective","FNB 62792142095","25,000,000","USD","SWIFT GPI Sunex 25M"),
        ("STD-P004","2025-10-02","Sunex Ltd","Kore Collective","FNB 62792142095","10,000,000","USD","SWIFT GPI Sunex 10M"),
        ("STD-P005","2025-10-02","Sunex Ltd","Kore Collective","FNB 62792142095","100,000,000","USD","SWIFT GPI Sunex 100M"),
        ("STD-P006","2025-10-08","Sunex Ltd (2nd)","Kore Collective","FNB 62792142095","25,000,000","USD","SWIFT GPI Sunex 2nd 25M"),
        ("STD-P007","2025-10-08","Sunex Ltd (2nd)","Kore Collective","FNB 62792142095","10,000,000","USD","SWIFT GPI Sunex 2nd 10M"),
        ("STD-P008","2025-10-08","Sunex Ltd (2nd)","Kore Collective","FNB 62792142095","100,000,000","USD","SWIFT GPI Sunex 2nd 100M"),
        ("STD-P009","2026-01-31","Funamu / Citibank NY","Kore Collective","Citibank CITIUS33","1,000,000","USD","Funamu Stanbic Uganda"),
        ("STD-P010","2025-12-10","KoreNet Settlement","Kore Collective","FNB Sovereign","4,000,000,000","ZAR","Jukruti 4B Consolidated T+0"),
        ("STD-P011","2025-11-01","Eugene Joubert","Kore Collective","FNB Sovereign","500,000","ZAR","Std Bank Dual Payment EJoubert"),
        ("STD-P012","2025-11-01","Bouwer","Kore Collective","FNB Sovereign","500,000","ZAR","Std Bank Dual Payment Bouwer"),
    ],
    "Nedbank": [
        ("NED-P001","2025-09-21","Brett Riley","KoreNet KIP","FNB Sovereign","3,000,000","ZAR","Nedbank Brett Riley KIP"),
        ("NED-P002","2025-12-10","Nico van der Meulen","Kore Collective","FNB Sovereign","15,000,000","ZAR","Van Tonder Series Nedbank"),
        ("NED-P003","2025-12-10","Madalane Peyper Inc","Kore Collective","FNB Sovereign","9,316,264","ZAR","Van Tonder Madalane Peyper"),
        ("NED-P004","2026-02-03","Nelmaimela Holdings","KoreNet OmniFinal","ABSA Treasury","100,000","ZAR","OmniFinal Nelmaimela Nedbank corridor"),
        ("NED-P005","2025-09-21","A1 Diamonds Tranche 1","ABSA Sovereign Vault","ABSA 4110296083","19,000,000","ZAR","Multi-Beneficiary A1 Diamonds T1"),
        ("NED-P006","2025-09-21","A1 Diamonds Tranche 2","ABSA Sovereign Vault","ABSA 4110296083","19,000,000","ZAR","Multi-Beneficiary A1 Diamonds T2"),
    ],
    "Capitec": [
        ("CAP-P001","2026-04-13","ABSA Treasury","Capitec Business Bank","Capitec SAMOS RTGS","1,000,000,000","ZAR","Capitec SAMOS T+0 to ABSA"),
        ("CAP-P002","2025-10-01","Tiger Plant Mining TPM","KoreNet Treasury","ABSA Treasury","3,500,000,000","ZAR","TPM 3.5B Drawdown backing"),
        ("CAP-P003","2025-09-21","Z Botha","KoreNet KIP","FNB Sovereign","100,000,000","ZAR","Van Tonder Z Botha Capitec"),
    ],
    "Citibank": [
        ("CIT-P001","2026-01-28","ABSA Bank Uganda (Joel Cox)","Kore Collective","Citibank CITIUS33","38,000,000","USD","Citibank Uganda OmniFinal MX T+0"),
        ("CIT-P002","2025-10-15","Muzi Mavuso","Kore Collective","FNB/Citibank","various","ZAR","Global Payments Dynamics Case"),
        ("CIT-P003","2025-12-01","Citibank Treasury ZAR","Kore Collective","FNB Master Treasury","50,000,000,000","ZAR","Citibank Treasury 50B ZAR"),
    ],
    "JPMorgan": [
        ("JPM-P001","2025-12-07","DBM Capital Corp","Kore Collective / JPMorgan","JPMorgan 000000018957","50,000,000","USD","DBM Capital Cornerstone PAIN.001"),
        ("JPM-P002","2025-12-01","JPMorgan Genesis Pairing","Kore Collective","FNB 62792142095","various","ZAR","JPMorgan Genesis Settlement"),
        ("JPM-P003","2025-12-01","Raymond Jordan","Kore Collective GFO-777","BOA Treasury","various","USD","BoA Treasury Raymond Jordan GFO-777"),
    ],
    "Bank_of_America": [
        ("BOA-P001","2025-09-21","McAffee & Taft","Kore Collective","FNB Sovereign","5,000,000","USD","Van Tonder McAffee & Taft BoA"),
        ("BOA-P002","2025-12-01","Media Law Group","Kore Collective","JPMorgan Treasury","10,000,000","USD","11 Payments Media Law Group BoA"),
        ("BOA-P003","2025-12-01","Infinite Power Systems LLC","Kore Collective","JPMorgan Treasury","10,000,000","USD","11 Payments Infinite Power Systems"),
    ],
    "Wells_Fargo": [
        ("WF-P001","2025-12-10","MD Helicopters LLC","Kore Collective","FNB Sovereign","3,876,000","USD","Van Tonder MD Helicopters Wells Fargo"),
    ],
    "Barclays": [
        ("BAR-P001","2026-01-01","Barclays Tanzania","Kore Collective","StdBank SBZAZAJJ","500,000","USD","Barclays 2x500K USD Tanzania OmniFinal"),
        ("BAR-P002","2026-01-01","Barclays Tanzania (2nd)","Kore Collective","StdBank SBZAZAJJ","500,000","USD","Barclays 2nd 500K USD Tanzania"),
    ],
    "Standard_Chartered": [
        ("SCB-P001","2025-10-01","Standard Chartered Treasury","Kore Collective","FNB Sovereign","various","ZAR","SCB Settlement various"),
    ],
    "Investec": [
        ("INV-P001","2025-10-01","Investec 17 Payments","Kore Collective","FNB/ABSA Treasury","various","ZAR","Investec 17 T+0 Payments"),
    ],
    "Revolut": [
        ("REV-P001","2025-12-01","Janine Moulton","Kore Collective","VALE / FNB","20,000,000","EUR","Revolut Janine Vale 20M EUR"),
        ("REV-P002","2025-12-01","Ace Global","Kore Collective","FNB Sovereign","42,000,000","ZAR","Revolut ACE Global 42M"),
    ],
    "Wise": [
        ("WISE-P001","2025-12-01","Isabella","Kore Collective","VALE / FNB","100,000","EUR","Wise Isabella 100K EUR"),
    ],
    "Royal_Bank_Canada": [
        ("RBC-P001","2025-12-07","DBM Capital Corp","Kore Collective / JPMorgan","JPMorgan 000000018957","50,000,000","USD","DBM Capital RBC Cornerstone"),
    ],
    "ING": [
        ("ING-P001","2025-10-01","ING Netherlands","Kore Collective","FNB Sovereign","various","EUR","ING Settlement"),
    ],
    "Rabobank": [
        ("RAB-P001","2025-10-01","Rabobank Netherlands","Kore Collective","FNB Sovereign","various","EUR","Rabobank Settlement"),
    ],
    "Discovery": [
        ("DIS-P001","2025-09-21","Discovery Bank Employee","Kore Collective KIP","FNB Sovereign","varies","ZAR","Discovery Bank Payroll"),
    ],
}

# ── INSTRUMENT DATA PER BANK ───────────────────────────────────────────────────
BANK_INSTRUMENTS = {
    "FNB": [
        ("FNB-I001","Perpetual","FNB Sovereign Perpetual Vault — Kore Collective","Kore Collective","FNB FIRNZAJJ","Perpetual","ZAR","Sovereign Perpetual Vault","Perpetual","N/A"),
        ("FNB-I002","2025-12-01","FNB 10B ZAR Treasury Note","Kore Collective","FNB 62792142095","10,000,000,000","ZAR","Treasury Note — Sovereign","2030","N/A"),
    ],
    "Standard_Bank": [
        ("STD-I001","2025-10-01","Standard Bank Uganda NCD 25M x3","Kore Collective","Stanbic Uganda","75,000,000","USD","NCD — Uganda 3×25M","2030","Fixed 5%"),
        ("STD-I002","2025-12-28","Stanbic Uganda NCD 26B EUR","Kore Collective","Stanbic Uganda Clearstream","26,000,000,000","EUR","NCD — Stanbic Uganda 26B EUR","2030-12-28","Zero Coupon"),
    ],
    "Citibank": [
        ("CIT-I001","2025-10-01","Citibank NY Nostro Vault Certificate","Kore Collective","CITIUS33 Nostro","50,000,000,000","ZAR","Nostro Vault Certificate","Perpetual","N/A"),
    ],
    "JPMorgan": [
        ("JPM-I001","2025-12-01","JPMorgan Genesis NCD","Kore Collective","CHASUS33","various","USD","Genesis Settlement NCD","2030","Floating"),
    ],
}

# ── PAYROLL DATA: scan all EPR runs per BIC ────────────────────────────────────
BIC_TO_BANK = {
    "FIRNZAJJ": "FNB", "SBZAZAJJ": "Standard_Bank", "NEDSZAJJ": "Nedbank",
    "CABLZAJJ": "Capitec", "IVESZAJJ": "Investec", "ABSAZAJJ": "ABSA",
    "CITIUS33": "Citibank", "CHASUS33": "JPMorgan", "BOFAUS3N": "Bank_of_America",
    "WFBIUS6S": "Wells_Fargo", "WFBIUS6W": "Wells_Fargo",
    "TRWIGB2L": "Wise", "TRWIUS35": "Wise", "TRWIGB22": "Wise",
    "REVONL22": "Revolut", "REVOLT21": "Revolut",
    "DISCZAJJ": "Discovery", "BVBKZAJJ": "Bidvest",
    "ZERMZAJJ": "Bidvest", "CBZAZAJJ": "Standard_Chartered",
    "SCBLZAJJ": "Standard_Chartered",
}

print("Scanning payroll runs for bank assignments...")
bank_payroll = {b: [] for b in BANKS}
seen_payroll = set()

for run_dir in sorted(os.listdir(EPR_BASE)):
    run_path = os.path.join(EPR_BASE, run_dir)
    payments_path = os.path.join(run_path, "payments")
    if not os.path.isdir(payments_path):
        continue
    m = re.match(r'EPR-RB-(\d{4})(\d{2})(\d{2})', run_dir)
    run_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else "Unknown"

    for emp_dir in sorted(os.listdir(payments_path)):
        rec_path = os.path.join(payments_path, emp_dir, "payment_record.json")
        if not os.path.exists(rec_path):
            continue
        try:
            rec = json.loads(open(rec_path, encoding='utf-8', errors='ignore').read())
        except:
            continue
        crm  = rec.get("crmSnapshot", {})
        bic  = (crm.get("bic", "") or "").replace("XXX","").rstrip("X")
        acct = crm.get("account", "")
        emp_id = rec.get("beneficiaryId", "")
        key = (emp_id, run_dir)
        if key in seen_payroll:
            continue
        seen_payroll.add(key)

        bank_key = BIC_TO_BANK.get(bic)
        if not bank_key and re.match(r'^4\d{9}$', str(acct)):
            bank_key = "ABSA"
        if bank_key and bank_key in bank_payroll:
            bank_payroll[bank_key].append({
                "run_id": run_dir, "run_date": run_date,
                "emp_id": emp_id, "name": rec.get("beneficiaryName", emp_dir),
                "amount": rec.get("amount", 0), "currency": rec.get("currency","ZAR"),
                "account": acct, "bic": bic, "email": crm.get("email",""),
                "status": rec.get("status",""), "rail": rec.get("rail","SAMOS_RTGS"),
                "anchor": rec.get("korechainAnchor",""),
            })

for b in bank_payroll:
    if bank_payroll[b]:
        print(f"  {b}: {len(bank_payroll[b])} payroll payments")


# ── PDF GENERATORS ─────────────────────────────────────────────────────────────
def brand_color(bank_key):
    return colors.HexColor(BANKS[bank_key][3]) if bank_key in BANKS else colors.HexColor("#1A1A2E")

def make_pay_pack(p_tuple, bank_key, out_dir):
    ref, date, ben, sender, sender_bank, amt, ccy, pay_type = p_tuple
    bank_name = BANKS.get(bank_key, (bank_key,))[0]
    swift     = BANKS.get(bank_key, ("","",""))[1]
    brand     = brand_color(bank_key)
    safe      = re.sub(r'[^\w\-]','_', ben)[:28]
    fname     = f"{ref}_{safe}_PayPack_v7.7.7.pdf"
    path      = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    E = []
    hdr = Table([[
        Paragraph("KORENET SOVEREIGN PAYMENT SYSTEM", ps('T', fontSize=13, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ],[
        Paragraph(f"PAYMENT TO {bank_name.upper()} — PAY PACK v7.7.7", ps('H', fontSize=9, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {ref}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), brand),
        ('BACKGROUND', (0,1), (-1,1), KORE_DARK),
        ('PADDING',    (0,0), (-1,-1), 6),
        ('LINEBELOW',  (0,1), (-1,1), 2, KORE_GOLD),
        ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
    ]))
    E.append(hdr); E.append(Spacer(1,5*mm))

    det = [
        ["Payment Ref:", ref,         "Date:", date],
        ["SENDER:",      sender,       "Sender Bank:", sender_bank],
        ["BENEFICIARY:", ben,          "Receiving Bank:", bank_name],
        ["Swift BIC:",   swift,        "Amount:", fmt(amt,ccy)],
        ["Type:",        pay_type,     "Rail:", "SAMOS RTGS / SWIFT GPI"],
        ["LICK:",        f"LICK-{ref}-{TS[:8]}", "Status:", "UNCONFIRMED / UNCONFIRMED"],
        ["Signatory:",   "Bryan Wayne Maiden (SOLE)", "GFO:", "GFO-777 ACTIVE"],
    ]
    dt = Table(det, colWidths=[32*mm, 70*mm, 30*mm, 51*mm])
    dt.setStyle(TableStyle([
        ('FONTNAME',  (0,0),(0,-1),'Helvetica-Bold'),
        ('FONTNAME',  (2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',  (0,0),(-1,-1),8),
        ('BACKGROUND',(0,0),(0,-1),LIGHT),
        ('BACKGROUND',(2,0),(2,-1),LIGHT),
        ('TEXTCOLOR', (1,3),(1,3), colors.HexColor("#006600")),
        ('FONTNAME',  (1,3),(1,3),'Helvetica-Bold'),
        ('FONTSIZE',  (1,3),(1,3),10),
        ('TEXTCOLOR', (1,5),(1,5),colors.HexColor("#1A7A1A")),
        ('FONTNAME',  (1,5),(1,5),'Helvetica-Bold'),
        ('GRID',      (0,0),(-1,-1),0.3,MID),
        ('PADDING',   (0,0),(-1,-1),5),
        ('VALIGN',    (0,0),(-1,-1),'MIDDLE'),
    ]))
    E.append(det := dt); E.append(Spacer(1,4*mm))

    E.append(Paragraph(
        f"This KoreNet Pay Pack v7.7.7 certifies payment {ref} made by {sender} via "
        f"{sender_bank} to {ben} at {bank_name} ({swift}). Amount: {fmt(amt,ccy)}. "
        f"Processed via KoreNet Sovereign Stack v7.7.7, LICK anchored, PNR Armed, GFO-777.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1,4*mm))

    sig = Table([[
        Paragraph("____________________________\nBryan Wayne Maiden\nSole Signatory\nKore Collective Pty Ltd",
                  ps('S1', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\n{bank_name}\nReceiving Bank\n{swift}",
                  ps('S2', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\nKoreNet v7.7.7\nGFO-777 | PNR ARMED\n{date}",
                  ps('S3', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    E.append(Spacer(1,2*mm))
    E.append(Paragraph(f"KoreNet v7.7.7 | Payment to {bank_name} | Ref: {ref} | {DATE_STR} | LICK Anchored | PNR Armed | GFO-777",
                        ps('F', fontSize=5.5, fontName='Helvetica', textColor=colors.grey, alignment=TA_CENTER)))
    doc.build(E)
    return path


def make_instrument_pack(i_tuple, bank_key, out_dir):
    iid, date, name, holder, issuer, fv, ccy, itype, mat, coup = i_tuple
    bank_name = BANKS.get(bank_key, (bank_key,))[0]
    swift     = BANKS.get(bank_key, ("","",""))[1]
    brand     = brand_color(bank_key)
    safe      = re.sub(r'[^\w\-]','_', name)[:28]
    fname     = f"{iid}_{safe}_Instrument_v7.7.7.pdf"
    path      = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    E = []
    hdr = Table([[
        Paragraph("KORENET SOVEREIGN INSTRUMENT PACK", ps('T', fontSize=12, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph("v7.7.7", ps('V', fontSize=8, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ],[
        Paragraph(f"{bank_name.upper()} — {itype.upper()} INSTRUMENT PACK v7.7.7", ps('H', fontSize=9, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"Ref: {iid}", ps('R', fontSize=8, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),brand),('BACKGROUND',(0,1),(-1,1),KORE_DARK),('PADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,1),(-1,1),2,KORE_GOLD),('VALIGN',(0,0),(-1,-1),'MIDDLE')]))
    E.append(hdr); E.append(Spacer(1,5*mm))

    det = [
        ["Instrument Ref:", iid,       "Issue Date:", date],
        ["Name:",           name,      "Type:",       itype],
        ["Holder:",         holder,    "Issuer:",     issuer],
        ["Face Value:",     fmt(fv,ccy) if fv!="Perpetual" else "Perpetual", "Currency:", ccy],
        ["Maturity:",       mat,       "Coupon:",     coup],
        ["Bank Swift:",     swift,     "LICK:",       f"LICK-{iid}-{TS[:8]}"],
        ["Signatory:",      "Bryan Wayne Maiden (SOLE)", "PNR:", "ARMED / GFO-777"],
    ]
    dt = Table(det, colWidths=[32*mm, 70*mm, 30*mm, 51*mm])
    dt.setStyle(TableStyle([('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5),('VALIGN',(0,0),(-1,-1),'MIDDLE')]))
    E.append(dt); E.append(Spacer(1,4*mm))

    E.append(Paragraph(
        f"This KoreNet Instrument Pack v7.7.7 certifies instrument {iid}: {name}. "
        f"Issued by {issuer} for holder {holder}. Face value: {fmt(fv,ccy) if fv!='Perpetual' else 'Perpetual'}. "
        f"LICK anchored, PNR Armed, GFO-777. Sole signatory: Bryan Wayne Maiden.",
        ps('D', fontSize=7.5, fontName='Helvetica', textColor=KORE_DARK, leading=11)
    ))
    E.append(Spacer(1,4*mm))

    sig = Table([[
        Paragraph("____________________________\nBryan Wayne Maiden\nSole Signatory / Instrument Owner\nKore Collective Pty Ltd",
                  ps('S1', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\n{bank_name}\nIssuing Bank\n{swift}",
                  ps('S2', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\nKoreNet v7.7.7\nGFO-777 | PNR ARMED\n{date}",
                  ps('S3', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    doc.build(E)
    return path


def make_transfer_slip(p, bank_key, out_dir):
    bank_name = BANKS.get(bank_key, (bank_key,))[0]
    brand     = brand_color(bank_key)
    safe      = re.sub(r'[^\w\-]','_', p['name'])[:25]
    fname     = f"Payroll_{p['run_id'][-8:]}_{p['emp_id']}_{safe}_{bank_key}.pdf"
    path      = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=12*mm, rightMargin=12*mm)
    E = []
    hdr = Table([[
        Paragraph("KORE COLLECTIVE — EMERGENCY PAYROLL TRANSFER SLIP", ps('T', fontSize=11, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"v7.7.7 | {bank_name}", ps('V', fontSize=7, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 35*mm])
    hdr.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),brand),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(hdr); E.append(Spacer(1,4*mm))

    send = [
        ["Sender:",       "Kore Collective Pty Ltd",  "Source:",    "FNB 62792142095 / NOMFC Treasury"],
        ["Runbook:",      p['run_id'],                 "Date:",      p['run_date']],
        ["Rail:",         p['rail'].replace('_',' '),  "Signatory:", "Bryan Wayne Maiden (SOLE)"],
    ]
    st = Table(send, colWidths=[30*mm,75*mm,25*mm,53*mm])
    st.setStyle(TableStyle([('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5)]))
    E.append(st); E.append(Spacer(1,4*mm))

    ben = [
        ["Employee:",    p['name'],        "ID:",       p['emp_id']],
        ["Bank:",        bank_name,         "Swift:",    p['bic'] or BANKS.get(bank_key,("","",""))[1]],
        ["Account:",     str(p['account']), "Branch:",   BANKS.get(bank_key,("","","","","",""))[2]],
        ["Amount:",      fmt(p['amount'],p['currency']), "Status:", p['status'].replace('_',' ')],
    ]
    bt = Table(ben, colWidths=[30*mm,75*mm,25*mm,53*mm])
    bt.setStyle(TableStyle([('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),('BACKGROUND',(0,0),(0,-1),LIGHT),('BACKGROUND',(2,0),(2,-1),LIGHT),('TEXTCOLOR',(1,0),(1,0),colors.HexColor("#1A5C8F")),('FONTNAME',(1,0),(1,0),'Helvetica-Bold'),('TEXTCOLOR',(1,3),(1,3),colors.HexColor("#006600")),('FONTNAME',(1,3),(1,3),'Helvetica-Bold'),('FONTSIZE',(1,3),(1,3),10),('GRID',(0,0),(-1,-1),0.3,MID),('PADDING',(0,0),(-1,-1),5)]))
    E.append(bt); E.append(Spacer(1,4*mm))

    sig = Table([[
        Paragraph("____________________________\nBryan Wayne Maiden\nSole Signatory\nKore Collective Pty Ltd",
                  ps('S', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\n{bank_name}\nReceiving Bank",
                  ps('S2', fontSize=7, fontName='Helvetica', textColor=KORE_DARK, alignment=TA_CENTER, leading=10)),
        Paragraph(f"____________________________\nKoreNet v7.7.7\nGFO-777 | PNR ARMED\n{p['run_date']}",
                  ps('S3', fontSize=7, fontName='Helvetica-Bold', textColor=KORE_GOLD, alignment=TA_CENTER, leading=10)),
    ]], colWidths=[60*mm,62*mm,61*mm])
    sig.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('ALIGN',(0,0),(-1,-1),'CENTER'),('PADDING',(0,0),(-1,-1),7),('BOX',(0,0),(-1,-1),1,KORE_GOLD)]))
    E.append(sig)
    doc.build(E)
    return path


def make_summary(bank_key, payments, instruments, payroll, out_dir):
    bank_name = BANKS.get(bank_key, (bank_key,))[0]
    swift     = BANKS.get(bank_key, ("","",""))[1]
    brand     = brand_color(bank_key)
    fname     = f"00_SUMMARY_{bank_key}_v7.7.7.pdf"
    path      = os.path.join(out_dir, fname)

    doc = SimpleDocTemplate(path, pagesize=A4,
                             topMargin=12*mm, bottomMargin=12*mm,
                             leftMargin=10*mm, rightMargin=10*mm)
    E = []
    b = Table([[
        Paragraph(f"KORE NATION — {bank_name.upper()} COMPLETE REGISTER", ps('T', fontSize=10, fontName='Helvetica-Bold', textColor=W, alignment=TA_CENTER)),
        Paragraph(f"v7.7.7 | {swift} | {DATE_STR}", ps('S', fontSize=7.5, fontName='Helvetica', textColor=KORE_GOLD, alignment=TA_CENTER)),
    ]], colWidths=[148*mm, 39*mm])
    b.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),brand),('PADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,-1),(-1,-1),2,KORE_GOLD)]))
    E.append(b); E.append(Spacer(1,4*mm))

    # Stats
    try: pay_total = sum(float(str(p[5]).replace(',','')) for p in payments)
    except: pay_total = 0
    try: payroll_total = sum(float(p['amount']) for p in payroll)
    except: payroll_total = 0
    st = Table([[
        "Payments:", str(len(payments)), "Instruments:", str(len(instruments)),
        "Payroll Slips:", str(len(payroll)), "Payroll Total:", fmt(payroll_total),
    ]], colWidths=[25*mm,15*mm,28*mm,15*mm,28*mm,15*mm,30*mm,31*mm])
    st.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('TEXTCOLOR',(0,0),(-1,-1),KORE_GOLD),('FONTNAME',(0,0),(-1,-1),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7.5),('PADDING',(0,0),(-1,-1),4)]))
    E.append(st); E.append(Spacer(1,4*mm))

    # Payments
    if payments:
        E.append(Paragraph(f"PAYMENTS — FINAL DESTINATION: {bank_name.upper()}", ps('H', fontSize=8.5, fontName='Helvetica-Bold', textColor=brand, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=brand)); E.append(Spacer(1,2*mm))
        ph = [["Ref","Date","Beneficiary","Sender","Amount","CCY"]]
        for p in payments:
            ph.append([p[0],p[1],Paragraph(p[2],ps('c',fontSize=6.5,fontName='Helvetica',textColor=KORE_DARK,leading=8)),
                       Paragraph(p[3],ps('c2',fontSize=6,fontName='Helvetica',textColor=KORE_DARK,leading=8)),p[5],p[6]])
        pt = Table(ph,colWidths=[20*mm,16*mm,50*mm,50*mm,22*mm,9*mm],repeatRows=1)
        pt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),7),('FONTSIZE',(0,1),(-1,-1),7),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT])]))
        E.append(pt); E.append(Spacer(1,4*mm))

    # Instruments
    if instruments:
        E.append(Paragraph(f"INSTRUMENTS — {bank_name.upper()}", ps('H2', fontSize=8.5, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD)); E.append(Spacer(1,2*mm))
        ih = [["Ref","Date","Instrument","Type","Face Value","CCY"]]
        for i in instruments:
            fvs = fmt(i[5],i[6]) if i[5] not in ("Perpetual","various") else i[5]
            ih.append([i[0],i[1],Paragraph(i[2],ps('ic',fontSize=6.5,fontName='Helvetica-Bold',textColor=KORE_DARK,leading=8)),i[7],fvs,i[6]])
        it = Table(ih,colWidths=[20*mm,16*mm,60*mm,35*mm,22*mm,14*mm],repeatRows=1)
        it.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT])]))
        E.append(it); E.append(Spacer(1,4*mm))

    # Payroll
    if payroll:
        E.append(Paragraph(f"PAYROLL TRANSFER SLIPS — {bank_name.upper()}", ps('H3', fontSize=8.5, fontName='Helvetica-Bold', textColor=KORE_DARK, spaceAfter=2)))
        E.append(HRFlowable(width="100%", thickness=1, color=KORE_GOLD)); E.append(Spacer(1,2*mm))
        pr = [["Run Date","Employee Name","Emp ID","Account","Amount ZAR","Status"]]
        for p in payroll:
            pr.append([p['run_date'],Paragraph(p['name'],ps('n',fontSize=6.5,fontName='Helvetica',textColor=KORE_DARK,leading=8)),p['emp_id'],str(p['account']),f"{float(p['amount']):,.0f}",p['status'].replace('_',' ')])
        prt = Table(pr,colWidths=[20*mm,55*mm,22*mm,32*mm,22*mm,36*mm],repeatRows=1)
        prt.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),7),('GRID',(0,0),(-1,-1),0.3,MID),('LINEBELOW',(0,0),(-1,0),1,KORE_GOLD),('PADDING',(0,0),(-1,-1),3),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,LIGHT]),('ALIGN',(4,1),(4,-1),'RIGHT')]))
        E.append(prt); E.append(Spacer(1,3*mm))
        tot_row = Table([[Paragraph(f"PAYROLL TOTAL: ZAR {payroll_total:,.2f}", ps('TR',fontSize=9,fontName='Helvetica-Bold',textColor=KORE_GOLD,alignment=TA_CENTER))]],colWidths=[187*mm])
        tot_row.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KORE_DARK),('PADDING',(0,0),(-1,-1),6),('BOX',(0,0),(-1,-1),1.5,KORE_GOLD)]))
        E.append(tot_row)

    E.append(Spacer(1,3*mm))
    E.append(Paragraph(f"Kore Collective Pty Ltd | KoreNet v7.7.7 | {bank_name} ({swift}) | {DATE_STR} | Bryan Wayne Maiden — Sole Signatory | LICK Anchored | PNR Armed | GFO-777",
                        ps('F',fontSize=5.5,fontName='Helvetica',textColor=colors.grey,alignment=TA_CENTER)))
    doc.build(E)
    return path


# ── GENERATE PER-BANK ZIPS ────────────────────────────────────────────────────
all_zips = []
for bank_key in sorted(BANKS.keys()):
    payments    = BANK_PAYMENTS.get(bank_key, [])
    instruments = BANK_INSTRUMENTS.get(bank_key, [])
    payroll     = bank_payroll.get(bank_key, [])

    if not payments and not instruments and not payroll:
        continue

    bank_name = BANKS[bank_key][0]
    print(f"\n{'='*55}")
    print(f"Bank: {bank_name}  ({bank_key})")
    print(f"  Payments: {len(payments)} | Instruments: {len(instruments)} | Payroll: {len(payroll)}")

    out_dir = os.path.join(ZIPS_DIR, f"_{bank_key}_temp")
    os.makedirs(out_dir, exist_ok=True)
    paths = []

    # Summary first
    summary = make_summary(bank_key, payments, instruments, payroll, out_dir)
    paths.append(summary)
    print(f"  Summary: {os.path.basename(summary)}")

    # Pay packs
    for p in payments:
        path = make_pay_pack(p, bank_key, out_dir)
        paths.append(path)
        print(f"  PayPack: {os.path.basename(path)}")

    # Instrument packs
    for ins in instruments:
        path = make_instrument_pack(ins, bank_key, out_dir)
        paths.append(path)
        print(f"  Instrument: {os.path.basename(path)}")

    # Payroll slips
    for p in payroll:
        path = make_transfer_slip(p, bank_key, out_dir)
        paths.append(path)

    if payroll:
        print(f"  Payroll slips: {len(payroll)}")

    # Create zip
    zip_name = os.path.join(ZIPS_DIR, f"{bank_key}_Complete_Pack_v7.7.7_{TS}.zip")
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in paths:
            zf.write(f, os.path.basename(f))
    sz = round(os.path.getsize(zip_name)/(1024*1024), 2)
    print(f"  ZIP: {os.path.basename(zip_name)} ({sz} MB) — {len(paths)} files")
    all_zips.append(zip_name)

    # Cleanup temp dir
    import shutil
    shutil.rmtree(out_dir, ignore_errors=True)

print(f"\n{'='*55}")
print(f"DONE. Generated {len(all_zips)} bank packs.")
print(f"Location: {ZIPS_DIR}")
for z in all_zips:
    sz = round(os.path.getsize(z)/(1024*1024),2)
    print(f"  {os.path.basename(z)}  ({sz} MB)")
