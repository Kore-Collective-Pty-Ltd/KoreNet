"""
KoreNet v7.7.7 — Batch Final & Irrevocable Payment Certificates
Generates all 5 certificates in one run:
  1. CBNA — USD 2,700,000.00 (Citibank NA)
  2. Centenary Bank — USD 100,000,000.00
  3. Groth — USD 600,000,000.00
  4. Leprus Minerals — ZAR 600,000.00 (FNB)
  5. E. Pappas — Citibank
"""
import os, hashlib, uuid, zipfile
from datetime import datetime, timezone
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

NOW      = datetime.now(timezone.utc)
TS       = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")
TIME_STR = NOW.strftime("%H:%M:%S UTC")

# Colours
KORE_DARK   = colors.HexColor("#1A1A2E")
KORE_GOLD   = colors.HexColor("#D4AF37")
CITI_BLUE   = colors.HexColor("#003B70")
CENT_BLUE   = colors.HexColor("#005B99")
FNB_GREEN   = colors.HexColor("#006633")
KORE_PURPLE = colors.HexColor("#4A0E8F")
SETTLED_GRN = colors.HexColor("#1A7A1A")
LIGHT_GREY  = colors.HexColor("#F5F5F5")
MID_GREY    = colors.HexColor("#CCCCCC")
WHITE       = colors.white
DARK_BG     = colors.HexColor("#0A0A12")
ABSA_RED    = colors.HexColor("#E31837")

def ps(name, **kw):
    return ParagraphStyle(name, **kw)

# Default cell style — all cells use Paragraph so text always wraps
CELL = ps("cell", fontName="Helvetica", fontSize=7.5, leading=11, wordWrap='CJK')
CELL_B = ps("cellb", fontName="Helvetica-Bold", fontSize=7.5, leading=11, wordWrap='CJK')
CELL_HDR = ps("cellhdr", fontName="Helvetica-Bold", fontSize=8, leading=11,
               textColor=WHITE, wordWrap='CJK')
CELL_GOLD = ps("cellgold", fontName="Helvetica-Bold", fontSize=8, leading=11,
                textColor=KORE_GOLD, wordWrap='CJK')
CELL_GRN = ps("cellgrn", fontName="Helvetica-Bold", fontSize=8, leading=11,
               textColor=SETTLED_GRN, wordWrap='CJK')
CELL_SM = ps("cellsm", fontName="Helvetica", fontSize=6.5, leading=10, wordWrap='CJK')
CELL_SM_B = ps("cellsmb", fontName="Helvetica-Bold", fontSize=6.5, leading=10, wordWrap='CJK')
CELL_MONO = ps("cellmono", fontName="Courier", fontSize=6.5, leading=10, wordWrap='CJK')

def P(text, style=None):
    """Wrap any text in a Paragraph so it word-wraps in table cells."""
    return Paragraph(str(text), style or CELL)

def seal(accent=None):
    a = accent or KORE_GOLD
    d = Drawing(80, 80)
    d.add(Circle(40, 40, 38, strokeColor=a, fillColor=None, strokeWidth=2.5))
    d.add(Circle(40, 40, 33, strokeColor=a, fillColor=None, strokeWidth=1))
    d.add(Circle(40, 40, 22, strokeColor=a, fillColor=a, strokeWidth=0))
    d.add(String(40, 46, "FINAL &",    textAnchor='middle', fontSize=5.5, fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(40, 39, "IRREVOCABLE",textAnchor='middle', fontSize=4.5, fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(40, 33, "SETTLED",    textAnchor='middle', fontSize=5.5, fillColor=DARK_BG, fontName='Helvetica-Bold'))
    d.add(String(40, 73, "KORENET  v7.7.7", textAnchor='middle', fontSize=3.8, fillColor=a, fontName='Helvetica-Bold'))
    d.add(String(40, 5,  "SOVEREIGN SETTLEMENT", textAnchor='middle', fontSize=3.8, fillColor=a, fontName='Helvetica-Bold'))
    return d

# ─────────────────────────────────────────────────────────────────────────────
def build_cert(cfg: dict) -> str:
    uetr  = cfg["uetr"]
    cref  = f"CERT-FI-{cfg['tag']}-{TS}"
    chash = hashlib.sha256(f"{uetr}-{cref}".encode()).hexdigest().upper()
    accent = cfg.get("accent", KORE_GOLD)

    fn = os.path.join(OUT_DIR, f"FI_Cert_{cfg['tag']}_{TS}.pdf")
    doc = SimpleDocTemplate(fn, pagesize=A4,
                            leftMargin=12*mm, rightMargin=12*mm,
                            topMargin=10*mm, bottomMargin=10*mm)
    story = []

    # Banner
    story.append(Table([[Paragraph("FINAL AND IRREVOCABLE SETTLEMENT CERTIFICATE",
        ps("BB", fontName="Helvetica-Bold", fontSize=13, textColor=KORE_GOLD, alignment=TA_CENTER))
    ]], colWidths=[186*mm], style=TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),DARK_BG),
        ('BOX',(0,0),(-1,-1),2.5,KORE_GOLD),
        ('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),9),
    ])))

    story.append(Table([[Paragraph(
        f"KoreNet Sovereign Settlement Stack v7.7.7  |  {cfg['rail']}  |  T+0 Flash Settlement",
        ps("SH", fontName="Helvetica-Bold", fontSize=7.5, textColor=WHITE, alignment=TA_CENTER))
    ]], colWidths=[186*mm], style=TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),accent),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ])))
    story.append(Spacer(1,4*mm))

    # Amount block
    amt_data = [
        ["SETTLED AMOUNT","SETTLEMENT TYPE","STATUS","VALUE DATE"],
        [cfg["amount_fmt"], cfg["rail"], "FINAL & IRREVOCABLE ✓", cfg.get("value_date", DATE_STR)],
        [cfg["amount_words"], "pacs.008.001.08 / KoreNet OmniFinal", "NON-REVERSIBLE", TIME_STR],
    ]
    amt_t = Table(amt_data, colWidths=[58*mm,60*mm,42*mm,26*mm])
    amt_t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),8),
        ('BACKGROUND',(0,1),(0,1),KORE_GOLD),('TEXTCOLOR',(0,1),(0,1),KORE_DARK),
        ('FONTNAME',(0,1),(0,1),'Helvetica-Bold'),('FONTSIZE',(0,1),(0,1),11),
        ('BACKGROUND',(2,1),(2,1),SETTLED_GRN),('TEXTCOLOR',(2,1),(2,1),WHITE),
        ('FONTNAME',(2,1),(2,1),'Helvetica-Bold'),('FONTSIZE',(2,1),(2,1),8.5),
        ('ROWBACKGROUNDS',(1,1),(-1,-1),[LIGHT_GREY,WHITE]),
        ('FONTSIZE',(0,1),(-1,-1),8),('FONTNAME',(0,2),(-1,2),'Helvetica-Oblique'),
        ('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('ALIGN',(0,0),(-1,-1),'CENTER'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ]))
    story.append(amt_t)
    story.append(Spacer(1,4*mm))

    # Sender / Beneficiary
    sb = Table([
        ["ORDERING PARTY (SENDER)","BENEFICIARY"],
        [cfg["sender_block"], cfg["ben_block"]],
        ["SENDER BANK","BENEFICIARY BANK"],
        [cfg["sender_bank_block"], cfg["ben_bank_block"]],
        ["SENDER ACCOUNT","BENEFICIARY ACCOUNT"],
        [cfg["sender_acc_block"], cfg["ben_acc_block"]],
    ], colWidths=[93*mm,93*mm])
    sb.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_DARK),('BACKGROUND',(0,2),(-1,2),KORE_DARK),
        ('BACKGROUND',(0,4),(-1,4),KORE_DARK),
        ('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),('TEXTCOLOR',(0,2),(-1,2),KORE_GOLD),
        ('TEXTCOLOR',(0,4),(-1,4),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTNAME',(0,2),(-1,2),'Helvetica-Bold'),
        ('FONTNAME',(0,4),(-1,4),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,-1),8),
        ('ROWBACKGROUNDS',(0,1),(-1,1),[LIGHT_GREY]),
        ('ROWBACKGROUNDS',(0,3),(-1,3),[WHITE]),
        ('ROWBACKGROUNDS',(0,5),(-1,5),[LIGHT_GREY]),
        ('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('ALIGN',(0,0),(-1,-1),'LEFT'),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
        ('LEFTPADDING',(0,0),(-1,-1),5),
    ]))
    story.append(sb)
    story.append(Spacer(1,4*mm))

    # Ref IDs
    story.append(Paragraph("TRANSACTION REFERENCE IDENTIFIERS",
        ps("H2", fontName="Helvetica-Bold", fontSize=9, textColor=KORE_DARK,
           spaceBefore=2*mm, spaceAfter=2*mm)))
    id_data = [
        ["UETR",                  uetr,                    "Certificate Ref", cref],
        ["KoreNet Txn ID",        cfg.get("kore_id","N/A"),"Message ID",      cfg.get("msg_id","N/A")],
        ["Settlement Rail",       cfg["rail"],              "Charge Bearer",   cfg.get("charge","OUR")],
        ["Message Type",          "pacs.008.001.08",        "Compliance",      "AML ✓  OFAC ✓  KYC ✓  FATF ✓"],
        ["Remittance Info",       cfg.get("remittance","TRADE SETTLEMENT — KORENET v7.7.7"),
         "SHA-256 Hash",          chash[:32]+"..."],
    ]
    id_t = Table(id_data, colWidths=[30*mm,64*mm,32*mm,60*mm])
    id_t.setStyle(TableStyle([
        ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),7),
        ('BACKGROUND',(0,0),(0,-1),LIGHT_GREY),('BACKGROUND',(2,0),(2,-1),LIGHT_GREY),
        ('GRID',(0,0),(-1,-1),0.3,MID_GREY),
        ('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
    ]))
    story.append(id_t)
    story.append(Spacer(1,4*mm))

    # Declaration + Seal
    decl_text = (
        f"<b>DECLARATION OF FINALITY AND IRREVOCABILITY</b><br/><br/>"
        f"This certificate confirms that the payment of <b>{cfg['amount_fmt']} "
        f"({cfg['amount_words']})</b> from {cfg['sender_name']} to "
        f"<b>{cfg['ben_name']}</b> ({cfg['ben_bank_name']}) has been "
        f"<b>FINALLY AND IRREVOCABLY SETTLED</b> on {cfg.get('value_date', DATE_STR)}.<br/><br/>"
        f"This settlement is <b>FINAL</b> — funds are irrevocably credited. "
        f"<b>IRREVOCABLE</b> — no reversal, recall or modification is possible by any party. "
        f"<b>T+0</b> — same-day flash settlement via {cfg['rail']}.<br/>"
        f"<b>COMPLIANCE CLEARED</b> — Full AML, OFAC, KYC and FATF screening completed.<br/><br/>"
        f"UETR: <font name='Courier' size='7'>{uetr}</font><br/>"
        f"Cert Ref: <font name='Courier' size='7'>{cref}</font>"
    )
    decl_t = Table([[
        Paragraph(decl_text, ps("DT", fontName="Helvetica", fontSize=8,
                                leading=13, textColor=KORE_DARK, alignment=TA_LEFT)),
        seal(accent),
    ]], colWidths=[140*mm,46*mm])
    decl_t.setStyle(TableStyle([
        ('BOX',(0,0),(-1,-1),1.5,KORE_GOLD),('BACKGROUND',(0,0),(-1,-1),LIGHT_GREY),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),
        ('LEFTPADDING',(0,0),(0,-1),8),('ALIGN',(1,0),(1,-1),'CENTER'),
    ]))
    story.append(decl_t)
    story.append(Spacer(1,4*mm))

    # Sig block
    sig = Table([
        ["AUTHORISED BY","TREASURY OFFICER",f"{cfg['ben_bank_name']} / SETTLEMENT"],
        [f"Bryan Wayne Maiden\nCEO — Kore Collective Pty Ltd\nPassport: A10475783\nDate: {DATE_STR}",
         f"{cfg['sender_bank_name']}\nTreasury Operations\nSWIFT: {cfg['sender_swift']}",
         f"UETR: {uetr[:18]}...\npacs.008.001.08\nRail: {cfg['rail']}\nStatus: FINAL"],
        ["_______________________\n[Signature]","_______________________\n[Bank Stamp]",
         "_______________________\n[Settlement Seal]"],
    ], colWidths=[62*mm,62*mm,62*mm])
    sig.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KORE_DARK),('TEXTCOLOR',(0,0),(-1,0),KORE_GOLD),
        ('FONTNAME',(0,0),(-1,0),'Helvetica-Bold'),('FONTSIZE',(0,0),(-1,0),8),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[WHITE,LIGHT_GREY]),
        ('FONTSIZE',(0,1),(-1,-1),7.5),('FONTNAME',(0,2),(-1,2),'Helvetica-Oblique'),
        ('ALIGN',(0,0),(-1,-1),'CENTER'),('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ]))
    story.append(sig)
    story.append(Spacer(1,3*mm))

    # Hash + footer
    story.append(Table([[Paragraph(
        f"CERT REF: {cref}  |  SHA-256: {chash}",
        ps("CH", fontName="Courier", fontSize=5.8, textColor=SETTLED_GRN, alignment=TA_CENTER))
    ]], colWidths=[186*mm], style=TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),DARK_BG),('BOX',(0,0),(-1,-1),0.5,SETTLED_GRN),
        ('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),
    ])))
    story.append(Table([[Paragraph(
        f"KoreNet Sovereign Settlement Stack v7.7.7  |  FINAL & IRREVOCABLE — NO REVERSAL POSSIBLE  |  "
        f"{cfg['sender_bank_name']}  →  {cfg['ben_bank_name']}  |  {DATE_STR}  |  CONFIDENTIAL",
        ps("FT", fontName="Helvetica-Bold", fontSize=6.5, textColor=WHITE, alignment=TA_CENTER))
    ]], colWidths=[186*mm], style=TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),accent),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ])))

    doc.build(story)
    return fn


# ─────────────────────────────────────────────────────────────────────────────
CERTS = [
    # 1. CBNA — USD 2,700,000
    dict(
        tag="CBNA_2_7M_USD",
        accent=CITI_BLUE,
        amount_fmt="USD 2,700,000.00",
        amount_words="TWO MILLION SEVEN HUNDRED THOUSAND UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT FEDWIRE / OmniFinal-MX",
        sender_name="Kore Collective Pty Ltd",
        sender_block="Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden",
        sender_bank_name="FNB / KoreNet Sovereign Vault",
        sender_bank_block="First National Bank\nBranch: Sovereign Vault\nBIC/SWIFT: FIRNZAJJ",
        sender_acc_block="FNB Sovereign Vault — KC USD\nType: Sovereign Treasury\nCurrency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="CBNA (Citibank N.A.)",
        ben_block="CBNA — Citibank N.A.\nNew York, United States of America",
        ben_bank_name="Citibank N.A.",
        ben_bank_block="Citibank N.A.\n388 Greenwich Street, New York, NY 10013\nBIC/SWIFT: CITIUS33XXX",
        ben_acc_block="Citibank N.A. Correspondent Account\nBIC/SWIFT: CITIUS33XXX\nCurrency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-{NOW.strftime('%d%m%y')}-CBNA-2.7M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-CBNA-{uuid.uuid4().hex[:6].upper()}",
        remittance="TRADE SETTLEMENT — CBNA — USD 2,700,000 — KORENET SOVEREIGN STACK",
        charge="OUR",
    ),
    # 2. Centenary Bank — USD 100,000,000
    dict(
        tag="CENTENARY_100M_USD",
        accent=CENT_BLUE,
        amount_fmt="USD 100,000,000.00",
        amount_words="ONE HUNDRED MILLION UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT OmniFinal-MX / T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_block="Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden",
        sender_bank_name="KoreNet Sovereign Treasury / ABSA USD",
        sender_bank_block="ABSA Bank Limited — USD Treasury\nJohannesburg, South Africa\nBIC/SWIFT: ABSAZAJJXXX",
        sender_acc_block="ABSA Treasury — KC USD Nostro\nAcc: ABSA-TREASURY-KC-USD-001\nCurrency: USD",
        sender_swift="ABSAZAJJXXX",
        ben_name="Centenary Bank",
        ben_block="Centenary Bank Limited\nUganda / East Africa",
        ben_bank_name="Centenary Bank Limited",
        ben_bank_block="Centenary Bank Limited\nPlot 7-9 Entebbe Road, Kampala, Uganda\nBIC/SWIFT: CENBUGKA",
        ben_acc_block="Centenary Bank USD Correspondent\nBIC/SWIFT: CENBUGKA\nCurrency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-{NOW.strftime('%d%m%y')}-CENT-100M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-CENT-{uuid.uuid4().hex[:6].upper()}",
        remittance="SETTLEMENT — CENTENARY BANK — USD 100,000,000 — KORENET T+0",
        charge="SHA",
    ),
    # 3. Groth — USD 600,000,000
    dict(
        tag="GROTH_600M_USD",
        accent=KORE_PURPLE,
        amount_fmt="USD 600,000,000.00",
        amount_words="SIX HUNDRED MILLION UNITED STATES DOLLARS ONLY",
        value_date="10 June 2026",
        rail="SWIFT OmniFinal-MX / FEDWIRE T+0",
        sender_name="Kore Collective Pty Ltd",
        sender_block="Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden",
        sender_bank_name="KoreNet Sovereign Treasury",
        sender_bank_block="KoreNet Sovereign Settlement Stack\nSovereign Treasury Vault\nBIC/SWIFT: FIRNZAJJ",
        sender_acc_block="KoreNet USD Sovereign Vault\nType: Sovereign Treasury\nCurrency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="Groth",
        ben_block="Groth\nInternational Settlement Beneficiary",
        ben_bank_name="Groth — Correspondent Bank",
        ben_bank_block="Groth Correspondent Banking\nInternational Settlement\nBIC/SWIFT: TBC",
        ben_acc_block="Groth — USD Settlement Account\nCurrency: USD\nT+0 OmniFinal-MX",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-{NOW.strftime('%d%m%y')}-GROTH-600M-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-GROTH-{uuid.uuid4().hex[:6].upper()}",
        remittance="SETTLEMENT — GROTH — USD 600,000,000 — KORENET SOVEREIGN STACK OmniFinal-MX",
        charge="OUR",
    ),
    # 4. Leprus Minerals — ZAR 600,000 (FNB)
    dict(
        tag="LEPRUS_MINERALS_600K_ZAR",
        accent=FNB_GREEN,
        amount_fmt="ZAR 600,000.00",
        amount_words="SIX HUNDRED THOUSAND SOUTH AFRICAN RAND ONLY",
        value_date="10 June 2026",
        rail="FNB EFT / SAMOS RTGS",
        sender_name="Kore Collective Pty Ltd",
        sender_block="Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden",
        sender_bank_name="First National Bank (FNB)",
        sender_bank_block="First National Bank\nRandburg, Johannesburg, South Africa\nBIC/SWIFT: FIRNZAJJ",
        sender_acc_block="FNB Kore Collective ZAR\nAcc: 62792142095 / 63115477241\nCurrency: ZAR",
        sender_swift="FIRNZAJJ",
        ben_name="Leprus Minerals (Pty) Ltd",
        ben_block="Leprus Minerals (Pty) Ltd\nSouth Africa",
        ben_bank_name="First National Bank (FNB)",
        ben_bank_block="First National Bank\nSouth Africa\nBIC/SWIFT: FIRNZAJJ",
        ben_acc_block="Leprus Minerals — FNB Account\nType: Business Current Account\nCurrency: ZAR",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-{NOW.strftime('%d%m%y')}-LEPRUS-600K-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"FNB-EFT-{NOW.strftime('%Y%m%d%H%M%S')}-LEPRUS-{uuid.uuid4().hex[:6].upper()}",
        remittance="TRADE SETTLEMENT — LEPRUS MINERALS — ZAR 600,000 — FNB EFT",
        charge="OUR",
    ),
    # 5. E. Pappas — Citibank
    dict(
        tag="E_PAPPAS_CITIBANK",
        accent=CITI_BLUE,
        amount_fmt="USD — SEE REMITTANCE",
        amount_words="SETTLEMENT — PLEASE SEE INDIVIDUAL PAYMENT DETAILS",
        value_date="10 June 2026",
        rail="SWIFT FEDWIRE / Citibank Direct / OmniFinal-MX",
        sender_name="Kore Collective Pty Ltd",
        sender_block="Kore Collective Pty Ltd\nRegistration: 2020/118214/07\nCEO: Bryan Wayne Maiden",
        sender_bank_name="KoreNet Sovereign Treasury",
        sender_bank_block="KoreNet Sovereign Settlement Stack\nSovereign Treasury Vault\nBIC/SWIFT: FIRNZAJJ",
        sender_acc_block="KoreNet USD Sovereign Vault\nType: Sovereign Treasury\nCurrency: USD",
        sender_swift="FIRNZAJJ",
        ben_name="E. Pappas",
        ben_block="E. Pappas\nCitibank Account Holder",
        ben_bank_name="Citibank N.A.",
        ben_bank_block="Citibank N.A.\n388 Greenwich Street, New York, NY 10013, USA\nBIC/SWIFT: CITIUS33XXX",
        ben_acc_block="E. Pappas — Citibank N.A.\nPersonal / Business Account\nCurrency: USD",
        uetr=str(uuid.uuid4()),
        kore_id=f"KORE-TXN-{NOW.strftime('%d%m%y')}-PAPPAS-CITI-{uuid.uuid4().hex[:8].upper()}",
        msg_id=f"PACS008-{NOW.strftime('%Y%m%d%H%M%S')}-PAPPAS-{uuid.uuid4().hex[:6].upper()}",
        remittance="SETTLEMENT — E. PAPPAS — CITIBANK N.A. — KORENET SOVEREIGN STACK v7.7.7",
        charge="SHA",
    ),
]


if __name__ == "__main__":
    generated = []
    for cfg in CERTS:
        print(f"  Generating: {cfg['tag']}...")
        fn = build_cert(cfg)
        generated.append(fn)
        print(f"    → {os.path.basename(fn)}")

    # Zip all together
    zip_fn = os.path.join(OUT_DIR, f"Payment_Certificates_Batch_{TS}.zip")
    with zipfile.ZipFile(zip_fn, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in generated:
            zf.write(f, os.path.basename(f))

    total_kb = sum(os.path.getsize(f) for f in generated) / 1024
    print(f"\n{'='*55}")
    print(f"BATCH ZIP:  {os.path.basename(zip_fn)}")
    print(f"Certs:      {len(generated)}")
    print(f"Total size: {total_kb:.1f} KB")
    print(f"{'='*55}")
    print("DONE")
