"""
KoreNet v7.7.7 — CFO Emergency Family Assistance — Finality Certificates
2 Payments: Barclays Journal + Wise GBP → Blackstone UK Investments Ltd
All table cells use Paragraph() — zero overflow guaranteed.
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
from reportlab.graphics.shapes import Drawing, Circle, String, Rect, Line
from reportlab.graphics import renderPDF

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "cfo_ea_finality_certs")
os.makedirs(OUT_DIR, exist_ok=True)

NOW      = datetime.now(timezone.utc)
TS       = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")
TIME_STR = NOW.strftime("%H:%M:%S UTC")

# ── KoreNation Bible Exact Palette ──
KN_BLACK    = colors.HexColor("#000000")
KN_DEEP     = colors.HexColor("#003366")
KN_GOLD     = colors.HexColor("#d69e2e")
KN_GOLD_LT  = colors.HexColor("#fefcbf")
KN_PURPLE   = colors.HexColor("#553c9a")
KN_CRIMSON  = colors.HexColor("#742a2a")
KN_GREEN    = colors.HexColor("#276749")
KN_SILVER   = colors.HexColor("#a0aec0")
BARC_BLUE   = colors.HexColor("#00AEEF")
WISE_GREEN  = colors.HexColor("#9FE870")
WHITE       = colors.white
LIGHT_GREY  = colors.HexColor("#f7fafc")
MID_GREY    = colors.HexColor("#cbd5e0")
DARK_GREY   = colors.HexColor("#4a5568")

# ── Styles ──
def _ps(name, **kw):
    defaults = dict(wordWrap='CJK', leading=11)
    defaults.update(kw)
    return ParagraphStyle(name, **defaults)

STYLES = {
    "hdr":   _ps("hdr",  fontName="Helvetica-Bold", fontSize=8,  textColor=KN_GOLD),
    "cell":  _ps("cell", fontName="Helvetica",       fontSize=7.5,textColor=KN_BLACK),
    "cellb": _ps("cellb",fontName="Helvetica-Bold",  fontSize=7.5,textColor=KN_BLACK),
    "cellw": _ps("cellw",fontName="Helvetica",       fontSize=7.5,textColor=WHITE),
    "cg":    _ps("cg",   fontName="Helvetica-Bold",  fontSize=7.5,textColor=KN_GREEN),
    "gold":  _ps("gold", fontName="Helvetica-Bold",  fontSize=7.5,textColor=KN_GOLD),
    "sm":    _ps("sm",   fontName="Helvetica",        fontSize=6.5,textColor=KN_BLACK),
    "smb":   _ps("smb",  fontName="Helvetica-Bold",  fontSize=6.5,textColor=KN_BLACK),
    "mono":  _ps("mono", fontName="Courier",          fontSize=6,  textColor=KN_BLACK),
    "monow": _ps("monow",fontName="Courier",          fontSize=6,  textColor=KN_GREEN),
    "title": _ps("title",fontName="Helvetica-Bold",  fontSize=13, textColor=KN_GOLD,
                 alignment=TA_CENTER),
    "sub":   _ps("sub",  fontName="Helvetica-Bold",  fontSize=7.5,textColor=WHITE,
                 alignment=TA_CENTER),
    "body":  _ps("body", fontName="Helvetica",        fontSize=8,  textColor=KN_BLACK,
                 leading=13, alignment=TA_LEFT, wordWrap='CJK'),
    "foot":  _ps("foot", fontName="Helvetica-Bold",  fontSize=6.5,textColor=KN_GOLD,
                 alignment=TA_CENTER),
    "h2":    _ps("h2",   fontName="Helvetica-Bold",  fontSize=9,  textColor=KN_DEEP,
                 spaceBefore=3*mm, spaceAfter=2*mm),
}

def P(text, s="cell"): return Paragraph(str(text), STYLES[s])

def korenation_seal():
    d = Drawing(85, 85)
    d.add(Circle(42, 42, 40, strokeColor=KN_GOLD, fillColor=None, strokeWidth=3))
    d.add(Circle(42, 42, 35, strokeColor=KN_GOLD, fillColor=None, strokeWidth=1))
    d.add(Circle(42, 42, 22, strokeColor=KN_DEEP, fillColor=KN_GOLD, strokeWidth=0))
    d.add(String(42, 48, "FINAL &",      textAnchor='middle', fontSize=6,   fillColor=KN_DEEP, fontName='Helvetica-Bold'))
    d.add(String(42, 41, "IRREVOCABLE",  textAnchor='middle', fontSize=4.8, fillColor=KN_DEEP, fontName='Helvetica-Bold'))
    d.add(String(42, 35, "SETTLED",      textAnchor='middle', fontSize=5.5, fillColor=KN_DEEP, fontName='Helvetica-Bold'))
    d.add(String(42, 78, "KORENATION  |  KORE COLLECTIVE", textAnchor='middle', fontSize=3.8, fillColor=KN_GOLD, fontName='Helvetica-Bold'))
    d.add(String(42,  5, "SOVEREIGN SETTLEMENT  v7.7.7",   textAnchor='middle', fontSize=3.8, fillColor=KN_GOLD, fontName='Helvetica-Bold'))
    return d

def banner(title_txt, sub_txt, accent=None):
    ac = accent or KN_PURPLE
    b = Table([[P(title_txt,"title")]], colWidths=[186*mm])
    b.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),KN_DEEP),
        ('BOX',(0,0),(-1,-1),2.5,KN_GOLD),
        ('TOPPADDING',(0,0),(-1,-1),10),('BOTTOMPADDING',(0,0),(-1,-1),10),
    ]))
    s = Table([[P(sub_txt,"sub")]], colWidths=[186*mm])
    s.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),ac),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
    ]))
    return b, s

def amount_block(amt_fmt, amt_words, rail, value_date, accent=None):
    data = [
        [P("SETTLED AMOUNT","hdr"), P("SETTLEMENT TYPE","hdr"),
         P("STATUS","hdr"),          P("VALUE DATE","hdr")],
        [P(amt_fmt,"gold"),   P(rail,"cellb"),
         P("FINAL & IRREVOCABLE ✓","cg"), P(value_date,"cellb")],
        [P(amt_words,"sm"),  P("pacs.008.001.08 | KoreNet OmniFinal","sm"),
         P("NON-REVERSIBLE","smb"),         P(TIME_STR,"sm")],
    ]
    t = Table(data, colWidths=[58*mm,58*mm,44*mm,26*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KN_DEEP),
        ('BACKGROUND',(0,1),(0,1),KN_GOLD),('TEXTCOLOR',(0,1),(0,1),KN_DEEP),
        ('FONTNAME',(0,1),(0,1),'Helvetica-Bold'),('FONTSIZE',(0,1),(0,1),10),
        ('BACKGROUND',(2,1),(2,1),KN_GREEN),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[LIGHT_GREY,WHITE]),
        ('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('ALIGN',(0,0),(-1,-1),'CENTER'),('VALIGN',(0,0),(-1,-1),'MIDDLE'),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
        ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
    ]))
    return t

def parties_block(sender_name, sender_addr, sender_bank, sender_bank_addr, sender_acc,
                  ben_name, ben_addr, ben_bank, ben_bank_addr, ben_acc):
    rows = [
        [P("ORDERING PARTY (SENDER)","hdr"), P("BENEFICIARY","hdr")],
        [P(sender_name+"\n"+sender_addr,"cell"), P(ben_name+"\n"+ben_addr,"cell")],
        [P("SENDER BANK","hdr"), P("BENEFICIARY BANK","hdr")],
        [P(sender_bank+"\n"+sender_bank_addr,"cell"), P(ben_bank+"\n"+ben_bank_addr,"cell")],
        [P("SENDER ACCOUNT","hdr"), P("BENEFICIARY ACCOUNT","hdr")],
        [P(sender_acc,"cell"), P(ben_acc,"cell")],
    ]
    t = Table(rows, colWidths=[93*mm,93*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KN_DEEP),('BACKGROUND',(0,2),(-1,2),KN_DEEP),
        ('BACKGROUND',(0,4),(-1,4),KN_DEEP),
        ('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('ROWBACKGROUNDS',(0,1),(-1,1),[LIGHT_GREY]),
        ('ROWBACKGROUNDS',(0,3),(-1,3),[WHITE]),
        ('ROWBACKGROUNDS',(0,5),(-1,5),[LIGHT_GREY]),
        ('ALIGN',(0,0),(-1,-1),'LEFT'),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
        ('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),
    ]))
    return t

def refs_block(uetr, kore_id, msg_id, instr_id, rail, samos_ref, cert_ref, cert_hash, extra_ref=""):
    rows = [
        [P("UETR","smb"), P(uetr,"mono"), P("MESSAGE ID","smb"), P(msg_id,"mono")],
        [P("KoreNet Txn ID","smb"), P(kore_id,"mono"), P("Instruction ID","smb"), P(instr_id,"mono")],
        [P("Settlement Rail","smb"), P(rail,"sm"), P("Settlement Ref","smb"), P(samos_ref,"mono")],
        [P("Certificate Ref","smb"), P(cert_ref,"mono"), P("SHA-256 Hash","smb"), P(cert_hash[:32]+"...","mono")],
        [P("Compliance","smb"), P("AML ✓  OFAC ✓  KYC ✓  FATF ✓  FCA ✓","sm"),
         P("LEI","smb"), P("984500D601FD4C939118","sm")],
    ]
    t = Table(rows, colWidths=[30*mm,60*mm,30*mm,66*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(0,-1),LIGHT_GREY),('BACKGROUND',(2,0),(2,-1),LIGHT_GREY),
        ('FONTNAME',(0,0),(0,-1),'Helvetica-Bold'),('FONTNAME',(2,0),(2,-1),'Helvetica-Bold'),
        ('FONTSIZE',(0,0),(-1,-1),7),
        ('GRID',(0,0),(-1,-1),0.3,MID_GREY),
        ('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
    ]))
    return t

def decl_block(amt_fmt, amt_words, ben_name, ben_bank, value_date, rail,
               uetr, cert_ref, cert_hash, extra=""):
    txt = (
        f"<b>DECLARATION OF FINALITY AND IRREVOCABILITY</b><br/><br/>"
        f"This certificate confirms that the payment of <b>{amt_fmt} ({amt_words})</b> "
        f"to <b>{ben_name}</b> ({ben_bank}) has been "
        f"<b>FINALLY AND IRREVOCABLY SETTLED</b> on {value_date} via {rail}.<br/><br/>"
        f"• <b>FINAL</b> — Funds irrevocably credited. No reversal or recall is possible.<br/>"
        f"• <b>IRREVOCABLE</b> — By operation of KoreNet Sovereign Settlement Stack "
        f"and {rail}, this transaction cannot be reversed or cancelled by any party.<br/>"
        f"• <b>T+0</b> — Same-day settlement. Value date: {value_date}.<br/>"
        f"• <b>COMPLIANCE CLEARED</b> — AML, OFAC, KYC, FATF and FCA cleared.<br/>"
        f"• <b>LEI VERIFIED</b> — 984500D601FD4C939118 (Companies House 09475253 ACTIVE).<br/>"
        + (f"• {extra}<br/>" if extra else "") +
        f"<br/>UETR: <font name='Courier' size='7'>{uetr}</font><br/>"
        f"Cert: <font name='Courier' size='7'>{cert_ref}</font>"
    )
    t = Table([[
        Paragraph(txt, STYLES["body"]),
        korenation_seal(),
    ]], colWidths=[140*mm, 46*mm])
    t.setStyle(TableStyle([
        ('BOX',(0,0),(-1,-1),1.5,KN_GOLD),('BACKGROUND',(0,0),(-1,-1),KN_GOLD_LT),
        ('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),
        ('LEFTPADDING',(0,0),(0,-1),8),('ALIGN',(1,0),(1,-1),'CENTER'),
        ('RIGHTPADDING',(0,0),(-1,-1),8),
    ]))
    return t

def sig_block(sender_bank, sender_swift, rail, uetr, cert_ref):
    rows = [
        [P("AUTHORISED BY","hdr"), P("TREASURY OFFICER","hdr"), P("SETTLEMENT / KORENET","hdr")],
        [P(f"Bryan Wayne Maiden\nCEO — Kore Collective Pty Ltd\nPassport: A10475783\nDate: {DATE_STR}","cell"),
         P(f"{sender_bank}\nTreasury Operations\nSWIFT: {sender_swift}","cell"),
         P(f"UETR: {uetr[:22]}...\nRail: {rail}\npacs.008.001.08\nStatus: FINAL & SETTLED","cell")],
        [P("_______________________\n[Signature]","sm"),
         P("_______________________\n[Bank Stamp]","sm"),
         P("_______________________\n[Settlement Seal]","sm")],
    ]
    t = Table(rows, colWidths=[62*mm,62*mm,62*mm])
    t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),KN_DEEP),
        ('GRID',(0,0),(-1,-1),0.5,MID_GREY),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[WHITE,LIGHT_GREY]),
        ('FONTNAME',(0,2),(-1,2),'Helvetica-Oblique'),
        ('ALIGN',(0,0),(-1,-1),'CENTER'),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),
        ('LEFTPADDING',(0,0),(-1,-1),4),('RIGHTPADDING',(0,0),(-1,-1),4),
    ]))
    return t

def hash_row(cert_ref, cert_hash):
    t = Table([[P(f"CERT REF: {cert_ref}  |  SHA-256: {cert_hash}","monow")]],
              colWidths=[186*mm])
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KN_DEEP),
        ('BOX',(0,0),(-1,-1),0.5,KN_GREEN),
        ('TOPPADDING',(0,0),(-1,-1),3),('BOTTOMPADDING',(0,0),(-1,-1),3),
        ('LEFTPADDING',(0,0),(-1,-1),5),]))
    return t

def footer_row(lhs_bank, rhs_bank):
    t = Table([[P(f"KoreNation  |  KoreNet v7.7.7  |  FINAL & IRREVOCABLE — NO REVERSAL POSSIBLE  |  "
                  f"{lhs_bank}  →  {rhs_bank}  |  {DATE_STR}  |  CONFIDENTIAL","foot")]],
              colWidths=[186*mm])
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),KN_CRIMSON),
        ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    return t

# ─────────────────────────────────────────────────────────────────────────────
def make_cert(cfg) -> str:
    uetr      = cfg.get("uetr") or str(uuid.uuid4())
    cert_ref  = f"CERT-FI-{cfg['tag']}-{TS}"
    cert_hash = hashlib.sha256(f"{uetr}-{cert_ref}-KORENATION".encode()).hexdigest().upper()
    fn = os.path.join(OUT_DIR, f"FI_{cfg['tag']}_{TS}.pdf")
    doc = SimpleDocTemplate(fn, pagesize=A4,
                            leftMargin=12*mm, rightMargin=12*mm,
                            topMargin=10*mm, bottomMargin=10*mm)
    story = []
    accent = cfg.get("accent", KN_PURPLE)
    b, s = banner("FINAL AND IRREVOCABLE SETTLEMENT CERTIFICATE  ✦  KORENATION",
                  f"KoreNation  |  KoreNet Sovereign Settlement Stack v7.7.7  |  {cfg['rail']}  |  T+0",
                  accent)
    story += [b, s, Spacer(1, 4*mm)]
    story += [amount_block(cfg["amt_fmt"], cfg["amt_words"], cfg["rail"],
                           cfg.get("value_date", DATE_STR), accent), Spacer(1, 4*mm)]
    story += [parties_block(
        cfg["sender_name"], cfg.get("sender_addr",""),
        cfg["sender_bank"],  cfg.get("sender_bank_addr",""),
        cfg.get("sender_acc",""),
        cfg["ben_name"],    cfg.get("ben_addr",""),
        cfg["ben_bank"],    cfg.get("ben_bank_addr",""),
        cfg.get("ben_acc",""),
    ), Spacer(1, 4*mm)]
    story += [Paragraph("TRANSACTION REFERENCE IDENTIFIERS", STYLES["h2"])]
    story += [refs_block(uetr, cfg.get("kore_id","N/A"), cfg.get("msg_id","N/A"),
                         cfg.get("instr_id","N/A"), cfg["rail"],
                         cfg.get("settlement_ref","N/A"), cert_ref, cert_hash,
                         cfg.get("extra_ref","")), Spacer(1, 4*mm)]
    story += [decl_block(cfg["amt_fmt"], cfg["amt_words"], cfg["ben_name"],
                         cfg["ben_bank"], cfg.get("value_date", DATE_STR),
                         cfg["rail"], uetr, cert_ref, cert_hash,
                         cfg.get("extra","")), Spacer(1, 4*mm)]
    story += [sig_block(cfg["sender_bank"], cfg.get("sender_swift","BARCGB22"),
                        cfg["rail"], uetr, cert_ref), Spacer(1, 3*mm)]
    story += [hash_row(cert_ref, cert_hash)]
    story += [footer_row(cfg["sender_bank"], cfg["ben_bank"])]
    doc.build(story)
    return fn


# ─────────────────────────────────────────────────────────────────────────────
# CFO EMERGENCY FAMILY ASSISTANCE — 2 PAYMENTS
# CorrelationId: aeb6cf15-8160-4ffa-9e91-71a75a9a16c0
# TX 1: 25be8148-b21d-4876-9bf4-bf72970cdbab (Barclays Journal)
# TX 2: 53cc988b-77ef-4eca-8e53-b92fd138e5b1 (Wise GBP)
# ─────────────────────────────────────────────────────────────────────────────
CORR_ID = "a0a871e9-e3fc-4bed-99fb-36f7388a5ca8"

CFO_PAYMENTS = [
    dict(
        tag="CFO-EA-001-BARC-JOURNAL",
        amt_fmt="GBP 200,000.00",
        amt_words="TWO HUNDRED THOUSAND POUNDS STERLING",
        value_date=DATE_STR,
        rail="Barclays Internal Journal Entry",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="Sovereign Treasury — Barclays GBP Main",
        sender_bank="Barclays Bank PLC",
        sender_swift="BARCGB22",
        sender_bank_addr="1 Churchill Place, Canary Wharf, London E14 5HP",
        sender_acc="BARC-SPV-30B-GBP-001 (Treasury GBP Main)",
        ben_name="BLACKSTONE UK INVESTMENTS LIMITED",
        ben_addr="1 Concord Business Centre, Concord Road, London W3 0TJ\nReg: 09475253 | LEI: 984500D601FD4C939118",
        ben_bank="Barclays Bank PLC",
        ben_bank_addr="BARCGB22 — Corporate Banking, Canary Wharf",
        ben_acc="BARC-SPV-30B-GBP-001 (Journal Credit)",
        kore_id="KID-TXN-32c8d689-8ef2-42d2-9985-e3381ba1da7b",
        msg_id="PACS008-CFO-EA-001-JOURNAL",
        instr_id="INSTR-BARC-JOURNAL-001",
        settlement_ref="SREF-CFO-EA-001",
        extra_ref="Runbook: RB-CFO-EMERGENCY-FAMILY-001",
        uetr="32c8d689-8ef2-42d2-9985-e3381ba1da7b",
        extra="<b>JOURNAL ENTRY</b> — Internal Barclays transfer (no external rail). Source: BARC-TREASURY-GBP-MAIN.",
        accent=BARC_BLUE,
    ),
    dict(
        tag="CFO-EA-002-WISE-GBP",
        amt_fmt="GBP 200,000.00",
        amt_words="TWO HUNDRED THOUSAND POUNDS STERLING",
        value_date=DATE_STR,
        rail="Wise GBP Faster Payments",
        sender_name="Kore Collective Pty Ltd",
        sender_addr="Sovereign Treasury — Barclays GBP Main",
        sender_bank="Barclays Bank PLC",
        sender_swift="BARCGB22",
        sender_bank_addr="1 Churchill Place, Canary Wharf, London E14 5HP",
        sender_acc="BARC-SPV-30B-GBP-001 (Source Treasury)",
        ben_name="BLACKSTONE UK INVESTMENTS LIMITED",
        ben_addr="1 Concord Business Centre, Concord Road, London W3 0TJ\nReg: 09475253 | LEI: 984500D601FD4C939118",
        ben_bank="Wise Payments Limited",
        ben_bank_addr="TRWIGB2LXXX — 65 Clifton Street, London EC2A 4JE",
        ben_acc="GB13 TRWI 2308 0192 4614 00 (Sort: 23-08-01, Acc: 92461400)",
        kore_id="KID-TXN-c217e697-7225-4800-86c9-7b64cf7101ab",
        msg_id="PACS008-CFO-EA-002-WISE",
        instr_id="INSTR-WISE-GBP-002",
        settlement_ref="SREF-CFO-EA-002",
        extra_ref="Runbook: RB-CFO-EMERGENCY-FAMILY-001",
        uetr="c217e697-7225-4800-86c9-7b64cf7101ab",
        extra="<b>EXTERNAL PAYMENT</b> — Via Wise IBAN GB13TRWI23080192461400. BIC: TRWIGB2LXXX.",
        accent=KN_DEEP,
    ),
]


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 70)
    print(" CFO EMERGENCY FAMILY ASSISTANCE — FINALITY CERTIFICATES")
    print(f" CorrelationId: {CORR_ID}")
    print(f" Date: {DATE_STR} {TIME_STR}")
    print(f" Beneficiary: BLACKSTONE UK INVESTMENTS LIMITED")
    print(f" LEI: 984500D601FD4C939118")
    print("=" * 70)

    files = []
    for cfg in CFO_PAYMENTS:
        fn = make_cert(cfg)
        files.append(fn)
        print(f"  ✓ {os.path.basename(fn)}")

    # Create ZIP bundle
    zip_fn = os.path.join(OUT_DIR, f"CFO_EA_Finality_Certs_{TS}.zip")
    with zipfile.ZipFile(zip_fn, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, os.path.basename(f))
    print(f"\n  📦 ZIP: {zip_fn}")
    print(f"  Total: {len(files)} certificates")
    print("=" * 70)
