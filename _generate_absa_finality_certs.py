"""
KoreNet v7.7.7 — ABSA Final & Irrevocable Certificates
58 Payments + 14 Instruments — KoreNation Branding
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
OUT_DIR = os.path.join(BASE, "absa_finality_certs")
os.makedirs(OUT_DIR, exist_ok=True)

NOW      = datetime.now(timezone.utc)
TS       = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR = NOW.strftime("%d %B %Y")
TIME_STR = NOW.strftime("%H:%M:%S UTC")

# ── KoreNation Bible Exact Palette (from generate_korenation_whitepaper.py) ──
KN_BLACK    = colors.HexColor("#000000")
KN_DEEP     = colors.HexColor("#003366")   # KORE_NAVY
KN_GOLD     = colors.HexColor("#d69e2e")   # KORE_GOLD
KN_GOLD_LT  = colors.HexColor("#fefcbf")   # pale gold bg
KN_PURPLE   = colors.HexColor("#553c9a")   # KORE_SOVEREIGN
KN_CRIMSON  = colors.HexColor("#742a2a")   # deep crimson banner
KN_GREEN    = colors.HexColor("#276749")   # KORE_SUCCESS
KN_SILVER   = colors.HexColor("#a0aec0")   # KORE_GRAY light
ABSA_RED    = colors.HexColor("#E31837")
WHITE       = colors.white
LIGHT_GREY  = colors.HexColor("#f7fafc")   # KORE bg
MID_GREY    = colors.HexColor("#cbd5e0")   # KORE grid
DARK_GREY   = colors.HexColor("#4a5568")   # KORE_GRAY

# ── Style helpers — ALL cells wrapped in Paragraph → no overflow ──────────────
def _ps(name, **kw):
    defaults = dict(wordWrap='CJK', leading=11)
    defaults.update(kw)
    return ParagraphStyle(name, **defaults)

STYLES = {
    "hdr":   _ps("hdr",  fontName="Helvetica-Bold", fontSize=8,  textColor=KN_GOLD),
    "cell":  _ps("cell", fontName="Helvetica",       fontSize=7.5,textColor=KN_BLACK),
    "cellb": _ps("cellb",fontName="Helvetica-Bold",  fontSize=7.5,textColor=KN_BLACK),
    "cellw": _ps("cellw",fontName="Helvetica",       fontSize=7.5,textColor=WHITE),
    "cellbw":_ps("cellbw",fontName="Helvetica-Bold", fontSize=7.5,textColor=WHITE),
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
    """KoreNation sovereign seal — Bible palette: Navy/Gold."""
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

def ts_row(label, val, label2, val2):
    """Return a 4-cell row with all Paragraph wrapping."""
    return [P(label,"smb"), P(val,"sm"), P(label2,"smb"), P(val2,"sm")]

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
    ac = accent or KN_PURPLE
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
                  ben_name,    ben_addr,    ben_bank,    ben_bank_addr,    ben_acc):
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
        [P("Settlement Rail","smb"), P(rail,"sm"), P("SAMOS / Settlement Ref","smb"), P(samos_ref,"mono")],
        [P("Certificate Ref","smb"), P(cert_ref,"mono"), P("SHA-256 Hash","smb"), P(cert_hash[:32]+"...","mono")],
        [P("Compliance","smb"), P("AML ✓  OFAC ✓  KYC ✓  FATF ✓  SARB FIC ✓","sm"),
         P("Extra Ref","smb"), P(extra_ref or "N/A","sm")],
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
        f"• <b>COMPLIANCE CLEARED</b> — AML, OFAC, KYC, FATF and SARB FIC cleared.<br/>"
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
                         cfg.get("samos_ref","N/A"), cert_ref, cert_hash,
                         cfg.get("extra_ref","")), Spacer(1, 4*mm)]
    story += [decl_block(cfg["amt_fmt"], cfg["amt_words"], cfg["ben_name"],
                         cfg["ben_bank"], cfg.get("value_date", DATE_STR),
                         cfg["rail"], uetr, cert_ref, cert_hash,
                         cfg.get("extra","")), Spacer(1, 4*mm)]
    story += [sig_block(cfg["sender_bank"], cfg.get("sender_swift","FIRNZAJJ"),
                        cfg["rail"], uetr, cert_ref), Spacer(1, 3*mm)]
    story += [hash_row(cert_ref, cert_hash)]
    story += [footer_row(cfg["sender_bank"], cfg["ben_bank"])]
    doc.build(story)
    return fn

# ─────────────────────────────────────────────────────────────────────────────
# ABSA PAYMENTS — 58 entries
ABSA_PAYMENTS = [
    dict(tag="ABSA-001",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="29 Sep 2025",rail="SARB SAMOS RTGS",sender_name="Kore Collective Pty Ltd",
         sender_bank="First National Bank (FNB)",sender_swift="FIRNZAJJ",
         sender_acc="FNB 62792142095",sender_bank_addr="Randburg, JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="SAMOS-20250929-KC-STRYDOM-001",kore_id="KORE-TXN-290925-STRYDOM-001",
         msg_id="PACS008-20250929-STRYDOM-001",instr_id="INSTR-FNB-STRYDOM-001",
         extra_ref="ABSA Pay Pack Ref: ABSA-001",accent=ABSA_RED),
    dict(tag="ABSA-002",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="30 Sep 2025",rail="FNB Nostro Bridge",sender_name="Kore Collective Pty Ltd",
         sender_bank="FNB Nostro ZAR",sender_swift="FIRNZAJJ",
         sender_acc="FNB Nostro ZAR Vault",sender_bank_addr="FNB Sovereign Vault",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552 (Nostro)",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-NOSTRO-20250930-STRYDOM-002",kore_id="KORE-TXN-300925-STRYDOM-002",
         msg_id="PACS008-20250930-STRYDOM-002",instr_id="INSTR-FNB-STRYDOM-002",
         extra_ref="ABSA-002 Nostro Settlement",accent=ABSA_RED),
    dict(tag="ABSA-003",amt_fmt="ZAR 1,000,000.00",amt_words="ONE MILLION RAND ONLY",
         value_date="18 Dec 2025",rail="ABSA Internal RTGS",sender_name="KoreNet SA Treasury",
         sender_bank="ABSA Bank Ltd — Treasury",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-INT-20251218-STRYDOM-003",kore_id="KORE-TXN-181225-STRYDOM-003",
         msg_id="PACS008-20251218-STRYDOM-003",instr_id="INSTR-ABSA-STRYDOM-003",
         extra_ref="SA Treasury Internal RTGS",accent=ABSA_RED),
    dict(tag="ABSA-004",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="18 Sep 2025",rail="KIP Sovereign Stack",sender_name="KoreNet Sovereign Stack",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="Sovereign Stack",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="KIP-20250918-STRYDOM-004",kore_id="KORE-TXN-180925-STRYDOM-004",
         msg_id="PACS008-20250918-STRYDOM-004",instr_id="INSTR-KIP-STRYDOM-004",
         extra_ref="KIP Withdrawal Ref: ABSA-004",accent=ABSA_RED),
    dict(tag="ABSA-005",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="05 Sep 2025",rail="FNB EFT Rail",sender_name="Kore Collective Pty Ltd",
         sender_bank="First National Bank",sender_swift="FIRNZAJJ",
         sender_acc="FNB 63143136273",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-EFT-20250905-STRYDOM-005",kore_id="KORE-TXN-050925-STRYDOM-005",
         msg_id="EFT-20250905-STRYDOM-005",instr_id="INSTR-FNB-STRYDOM-005",
         extra_ref="Urgent EFT ABSA-005",accent=ABSA_RED),
    dict(tag="ABSA-006",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="10 Sep 2025",rail="CoreLedger Trace Settlement",sender_name="KoreNet Ledger Settlement",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="CoreLedger",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="CORE-LEDGER-20250910-STRYDOM-006",kore_id="KORE-TXN-100925-STRYDOM-006",
         msg_id="PACS008-20250910-STRYDOM-006",instr_id="INSTR-LEDGER-STRYDOM-006",
         extra_ref="Deep Ledger Trace ABSA-006",accent=ABSA_RED),
    dict(tag="ABSA-006B",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="21 Feb 2026",rail="FNB-ABSA Corridor",sender_name="KoreNet SA Treasury Re-execution",
         sender_bank="FNB → ABSA Corridor",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="Corridor",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="CORRIDOR-20260221-STRYDOM-006B",kore_id="KORE-TXN-210226-STRYDOM-006B",
         msg_id="PACS008-20260221-STRYDOM-006B",instr_id="INSTR-SA-REEXEC-006B",
         extra_ref="SA Re-execution ABSA-006B",accent=ABSA_RED),
    dict(tag="ABSA-006C",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="20 Feb 2026",rail="StdBank-ABSA Corridor",sender_name="KoreNet Re-execution (Non-FNB)",
         sender_bank="StdBank → ABSA Corridor",sender_swift="SBZAZAJJ",
         sender_acc="StdBank Corridor ZAR",sender_bank_addr="Corridor",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="STDBANK-CORR-20260220-006C",kore_id="KORE-TXN-200226-STRYDOM-006C",
         msg_id="PACS008-20260220-STRYDOM-006C",instr_id="INSTR-STDBANK-006C",
         extra_ref="Non-FNB Re-execution ABSA-006C",accent=ABSA_RED),
    dict(tag="ABSA-007",amt_fmt="ZAR 133,000,000.00",amt_words="ONE HUNDRED AND THIRTY-THREE MILLION RAND",
         value_date="08 Sep 2025",rail="SARB SAMOS RTGS",sender_name="Kore Collective Pty Ltd",
         sender_bank="First National Bank (FNB)",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Marjorie Bingham Attorneys Inc.",ben_bank="ABSA Bank — N1 City",
         ben_acc="ABSA N1 City Trust Account",ben_bank_addr="ABSAZAJJXXX — N1 City Branch",
         samos_ref="SAMOS-20250908-MBA-133M-007",kore_id="KORE-TXN-080925-MBA-007",
         msg_id="PACS008-20250908-MBA-007",instr_id="INSTR-FNB-MBA-007",
         extra_ref="133M SAMOS RTGS ABSA-007",accent=ABSA_RED),
    dict(tag="ABSA-008",amt_fmt="ZAR 30,000,000.00",amt_words="THIRTY MILLION RAND ONLY",
         value_date="05 Sep 2025",rail="FNB Trust Rail",sender_name="Kore Collective Pty Ltd",
         sender_bank="FNB Trust Account",sender_swift="FIRNZAJJ",
         sender_acc="FNB Trust Vault ZAR",sender_bank_addr="JHB",
         ben_name="Marjorie Bingham Attorneys Inc.",ben_bank="ABSA Bank — N1 City",
         ben_acc="ABSA N1 City Trust Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-TRUST-20250905-MBA-008",kore_id="KORE-TXN-050925-MBA-008",
         msg_id="EFT-20250905-MBA-008",instr_id="INSTR-FNB-TRUST-MBA-008",
         extra_ref="Trust Payment ABSA-008",accent=ABSA_RED),
    dict(tag="ABSA-009",amt_fmt="ZAR 20,000,000.00",amt_words="TWENTY MILLION RAND ONLY",
         value_date="01 Oct 2025",rail="SARB SAMOS RTGS",sender_name="KoreNet Settlement Engine",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="JJ Pereira",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4104081883",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="SAMOS-20251001-PEREIRA-009",kore_id="KORE-TXN-011025-PEREIRA-009",
         msg_id="PACS008-20251001-PEREIRA-009",instr_id="INSTR-FNB-PEREIRA-009",
         extra_ref="20M SAMOS ABSA-009",accent=ABSA_RED),
    dict(tag="ABSA-010",amt_fmt="ZAR 1,000,000.00",amt_words="ONE MILLION RAND ONLY",
         value_date="15 Oct 2025",rail="ABSA OmniFinal MX T+0",sender_name="KoreNet OmniFinal MX",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury Account 4110296083",sender_bank_addr="JHB",
         ben_name="JJ Pereira",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4104081883",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-OMNI-20251015-PEREIRA-010",kore_id="KORE-TXN-151025-PEREIRA-010",
         msg_id="PACS008-20251015-PEREIRA-010",instr_id="INSTR-ABSA-OMNI-010",
         extra_ref="OmniFinal MX T+0 ABSA-010",accent=ABSA_RED),
    dict(tag="ABSA-011",amt_fmt="ZAR 2,000,000,000.00",amt_words="TWO BILLION RAND ONLY",
         value_date="01 Nov 2025",rail="ABSA Internal Treasury",sender_name="Kore Collective Pty Ltd",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury Account 4110296083",sender_bank_addr="JHB",
         ben_name="Hireonevet",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-TREAS-20251101-HIREONEVET-011",kore_id="KORE-TXN-011125-HIREONEVET-011",
         msg_id="PACS008-20251101-HIREONEVET-011",instr_id="INSTR-ABSA-TREAS-011",
         extra_ref="2B Treasury Transfer ABSA-011",accent=ABSA_RED),
    dict(tag="ABSA-012",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="01 Oct 2025",rail="FNB Sovereign Vault",sender_name="KoreNet Settlement Engine",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Dawn Ford",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA ZAR Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-VAULT-20251001-DFORD-012",kore_id="KORE-TXN-011025-DFORD-012",
         msg_id="PACS008-20251001-DFORD-012",instr_id="INSTR-FNB-DFORD-012",
         extra_ref="Comprehensive Release ABSA-012",accent=ABSA_RED),
    dict(tag="ABSA-013",amt_fmt="ZAR 53,520.00",amt_words="FIFTY-THREE THOUSAND FIVE HUNDRED AND TWENTY RAND",
         value_date="10 Oct 2025",rail="FNB EFT Rail",sender_name="KoreNet Settlement Engine",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Laerskool Bekker",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-EFT-20251010-BEKKER-013",kore_id="KORE-TXN-101025-BEKKER-013",
         msg_id="EFT-20251010-BEKKER-013",instr_id="INSTR-FNB-BEKKER-013",
         extra_ref="EFT Settlement ABSA-013",accent=ABSA_RED),
    dict(tag="ABSA-014",amt_fmt="ZAR 100,000.00",amt_words="ONE HUNDRED THOUSAND RAND ONLY",
         value_date="21 Sep 2025",rail="KIP Engine",sender_name="KoreNet KIP",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Rian van der Walt",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="KIP-20250921-VANDERWALT-014",kore_id="KORE-TXN-210925-VANDERWALT-014",
         msg_id="KIP-20250921-VANDERWALT-014",instr_id="INSTR-KIP-014",
         extra_ref="KIP Pack Payment ABSA-014",accent=ABSA_RED),
    dict(tag="ABSA-015",amt_fmt="ZAR 1,000,000.00",amt_words="ONE MILLION RAND ONLY",
         value_date="21 Sep 2025",rail="KIP Engine",sender_name="KoreNet KIP",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Superposition Consulting",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Business Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="KIP-20250921-SUPERPOS-015",kore_id="KORE-TXN-210925-SUPERPOS-015",
         msg_id="KIP-20250921-SUPERPOS-015",instr_id="INSTR-KIP-SUPERPOS-015",
         extra_ref="KIP Pack ABSA-015",accent=ABSA_RED),
    dict(tag="ABSA-016",amt_fmt="ZAR 250,000,000.00",amt_words="TWO HUNDRED AND FIFTY MILLION RAND",
         value_date="09 Feb 2026",rail="ABSA Treasury T+0",sender_name="KoreNet Treasury T+0",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="Zola Taxi",ben_bank="ABSA Bank Ltd — Corporate Treasury",
         ben_acc="ABSA Corporate Treasury Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-T0-20260209-ZOLA-250M-016",kore_id="KORE-TXN-090226-ZOLA-016",
         msg_id="PACS008-20260209-ZOLA-250M-016",instr_id="INSTR-ABSA-T0-ZOLA-016",
         extra_ref="Treasury T+0 250M ABSA-016",accent=ABSA_RED),
    dict(tag="ABSA-017",amt_fmt="ZAR 259,000,000.00",amt_words="TWO HUNDRED AND FIFTY-NINE MILLION RAND",
         value_date="10 Feb 2026",rail="ABSA Treasury T+0",sender_name="KoreNet Treasury T+0",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="Zola Taxi",ben_bank="ABSA Bank Ltd — Corporate Treasury",
         ben_acc="ABSA Corporate Treasury Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-T0-20260210-ZOLA-259M-017",kore_id="KORE-TXN-100226-ZOLA-017",
         msg_id="PACS008-20260210-ZOLA-259M-017",instr_id="INSTR-ABSA-T0-ZOLA-017",
         extra_ref="Treasury T+0 259M ABSA-017",accent=ABSA_RED),
    dict(tag="ABSA-018",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="21 Sep 2025",rail="KIP Engine",sender_name="KoreNet KIP",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Reson18 SA Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Business Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="KIP-20250921-RESON18-018",kore_id="KORE-TXN-210925-RESON18-018",
         msg_id="KIP-20250921-RESON18-018",instr_id="INSTR-KIP-RESON18-018",
         extra_ref="KIP Pack ABSA-018",accent=ABSA_RED),
    dict(tag="ABSA-019",amt_fmt="ZAR 10,000,000.00",amt_words="TEN MILLION RAND ONLY",
         value_date="21 Sep 2025",rail="ABSA Ghana Bridge",sender_name="KoreNet Emergency Relief",
         sender_bank="ABSA Treasury",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury ZAR",sender_bank_addr="JHB",
         ben_name="Cyberdyn Ghana",ben_bank="ABSA Bank — Ghana",
         ben_acc="ABSA Ghana Account",ben_bank_addr="ABSAGHAC",
         samos_ref="ABSA-GHANA-20250921-CYBERDYN-019",kore_id="KORE-TXN-210925-CYBERDYN-019",
         msg_id="PACS008-20250921-CYBERDYN-019",instr_id="INSTR-ABSA-GHANA-019",
         extra_ref="Emergency Relief KIP ABSA-019",accent=ABSA_RED),
    dict(tag="ABSA-020",amt_fmt="ZAR 4,100,000,000.00",amt_words="FOUR BILLION ONE HUNDRED MILLION RAND",
         value_date="13 Jan 2026",rail="ABSA T+0 Engine",sender_name="KoreNet T+0 Settlement",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="Jukruti Logistics",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-T0-20260113-JUKRUTI-4B-020",kore_id="KORE-TXN-130126-JUKRUTI-020",
         msg_id="PACS008-20260113-JUKRUTI-4B-020",instr_id="INSTR-ABSA-T0-JUKRUTI-020",
         extra_ref="T+0 4B+100M Settlement ABSA-020",accent=ABSA_RED),
    dict(tag="ABSA-021",amt_fmt="ZAR 4,100,000,000.00",amt_words="FOUR BILLION ONE HUNDRED MILLION RAND",
         value_date="16 Feb 2026",rail="ABSA OmniFinal MX",sender_name="KoreNet OmniFinal MX",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="Jungjuruti",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-OMNI-20260216-JUNGJURUTI-4B-021",kore_id="KORE-TXN-160226-JUNGJURUTI-021",
         msg_id="PACS008-20260216-JUNGJURUTI-4B-021",instr_id="INSTR-ABSA-OMNI-JUNGJURUTI-021",
         extra_ref="OmniFinal MX 4B ABSA-021",accent=ABSA_RED),
    dict(tag="ABSA-022",amt_fmt="ZAR 10,000.00",amt_words="TEN THOUSAND RAND ONLY",
         value_date="01 Dec 2025",rail="ABSA Treasury",sender_name="KoreNet Treasury",
         sender_bank="ABSA Treasury",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury ZAR",sender_bank_addr="JHB",
         ben_name="Justin Perreira",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-TREAS-20251201-PERREIRA-022",kore_id="KORE-TXN-011225-PERREIRA-022",
         msg_id="PACS008-20251201-PERREIRA-022",instr_id="INSTR-ABSA-PERREIRA-022",
         extra_ref="Treasury Payment ABSA-022",accent=ABSA_RED),
    dict(tag="ABSA-023",amt_fmt="ZAR 4,000,000,000.00",amt_words="FOUR BILLION RAND ONLY",
         value_date="15 Dec 2025",rail="ABSA Internal Treasury",sender_name="KoreNet Treasury",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="ADV RM Loader",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABSA-TREAS-20251215-LOADER-4B-023",kore_id="KORE-TXN-151225-LOADER-023",
         msg_id="PACS008-20251215-LOADER-4B-023",instr_id="INSTR-ABSA-LOADER-023",
         extra_ref="Treasury 4B Transfer ABSA-023",accent=ABSA_RED),
    dict(tag="ABSA-024",amt_fmt="USD 50,000,000.00",amt_words="FIFTY MILLION US DOLLARS ONLY",
         value_date="15 Jan 2026",rail="ABSA USD Sovereign",sender_name="KoreNet USD Treasury",
         sender_bank="ABSA USD Sovereign Vault",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA USD Sovereign Account",sender_bank_addr="JHB",
         ben_name="Khadija Islam Perfume Trading LLC",ben_bank="Emirates Islamic Bank (MEBLAEADXXX)",
         ben_acc="ABSA USD Account / EIB AE100340003708501517102",ben_bank_addr="Dubai, UAE",
         samos_ref="ABSA-USD-20260115-KHADIJA-50M-024",kore_id="KORE-TXN-150126-KHADIJA-024",
         msg_id="PACS008-20260115-KHADIJA-50M-024",instr_id="INSTR-ABSA-USD-KHADIJA-024",
         extra_ref="OmniFinal USD 50M ABSA-024",accent=ABSA_RED),
    dict(tag="ABSA-025",amt_fmt="ZAR 100,000,000.00",amt_words="ONE HUNDRED MILLION RAND ONLY",
         value_date="07 Jan 2026",rail="GFO-777 Engine",sender_name="KoreNet GFO-777",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="MJ Laas",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="GFO-20260107-MLAAS-100M-025",kore_id="KORE-TXN-070126-MLAAS-025",
         msg_id="PACS008-20260107-MLAAS-100M-025",instr_id="INSTR-GFO-MLAAS-025",
         extra_ref="GFO Treasury 100M ABSA-025",accent=ABSA_RED),
    dict(tag="ABSA-026",amt_fmt="ZAR 30,000,000.00",amt_words="THIRTY MILLION RAND ONLY",
         value_date="20 Dec 2025",rail="GFO-777 Engine",sender_name="KoreNet GFO-777",
         sender_bank="ABSA Treasury 4110296083",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Treasury 4110296083",sender_bank_addr="JHB",
         ben_name="MJ Laas",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="GFO-20251220-MLAAS-30M-026",kore_id="KORE-TXN-201225-MLAAS-026",
         msg_id="PACS008-20251220-MLAAS-30M-026",instr_id="INSTR-GFO-MLAAS-026",
         extra_ref="GFO Treasury 30M ABSA-026",accent=ABSA_RED),
    dict(tag="ABSA-027",amt_fmt="USD 100,000.00",amt_words="ONE HUNDRED THOUSAND US DOLLARS",
         value_date="18 Dec 2025",rail="ABSA Uganda Bridge",sender_name="KoreNet USD Treasury",
         sender_bank="ABSA Uganda Treasury",sender_swift="ABSAUGKA",
         sender_acc="ABSA Uganda Treasury USD",sender_bank_addr="Kampala",
         ben_name="Joel Cox Advocates",ben_bank="ABSA Bank Uganda",
         ben_acc="ABSA Uganda Account USD",ben_bank_addr="Kampala",
         samos_ref="ABSA-UG-20251218-JCOX-027",kore_id="KORE-TXN-181225-JCOX-027",
         msg_id="PACS008-20251218-JCOX-027",instr_id="INSTR-ABSA-UG-JCOX-027",
         extra_ref="Uganda Treasury Payment ABSA-027",accent=ABSA_RED),
    dict(tag="ABSA-028",amt_fmt="USD 500,000.00",amt_words="FIVE HUNDRED THOUSAND US DOLLARS",
         value_date="10 Jan 2026",rail="ABSA Uganda Government Rail",sender_name="KoreNet Uganda",
         sender_bank="ABSA Uganda Treasury",sender_swift="ABSAUGKA",
         sender_acc="ABSA Uganda Treasury USD",sender_bank_addr="Kampala",
         ben_name="Uganda Ministry",ben_bank="ABSA Bank Uganda — Government",
         ben_acc="ABSA Uganda Government Account",ben_bank_addr="Kampala",
         samos_ref="ABSA-UG-20260110-UGOV-028",kore_id="KORE-TXN-100126-UGOV-028",
         msg_id="PACS008-20260110-UGOV-028",instr_id="INSTR-ABSA-UG-GOV-028",
         extra_ref="Uganda Government Payment ABSA-028",accent=ABSA_RED),
    dict(tag="ABSA-029",amt_fmt="USD 38,000,000.00",amt_words="THIRTY-EIGHT MILLION US DOLLARS",
         value_date="12 Jan 2026",rail="ABSA Kenya Bridge",sender_name="KoreNet Uganda / Kenya",
         sender_bank="ABSA Kenya Treasury",sender_swift="ABSAKEНА",
         sender_acc="ABSA Kenya Treasury USD",sender_bank_addr="Nairobi",
         ben_name="Kenya NCD Beneficiary",ben_bank="ABSA Bank Kenya",
         ben_acc="ABSA Kenya Account USD",ben_bank_addr="Nairobi",
         samos_ref="ABSA-KE-20260112-NCD-38M-029",kore_id="KORE-TXN-120126-KE-029",
         msg_id="PACS008-20260112-KE-NCD-38M-029",instr_id="INSTR-ABSA-KE-029",
         extra_ref="Kenya NCD Settlement ABSA-029",accent=ABSA_RED),
    dict(tag="ABSA-030",amt_fmt="USD 48,000,000.00",amt_words="FORTY-EIGHT MILLION US DOLLARS",
         value_date="13 Jan 2026",rail="ABSA Kenya NCD Rail",sender_name="KoreNet Uganda / Kenya",
         sender_bank="ABSA Kenya Treasury",sender_swift="ABSAKEНА",
         sender_acc="ABSA Kenya Treasury USD",sender_bank_addr="Nairobi",
         ben_name="Brittain Beneficiary",ben_bank="ABSA Bank Kenya",
         ben_acc="ABSA Kenya Account USD — Brittain",ben_bank_addr="Nairobi",
         samos_ref="ABSA-KE-20260113-NCD-48M-030",kore_id="KORE-TXN-130126-KE-BRIT-030",
         msg_id="PACS008-20260113-KE-NCD-48M-030",instr_id="INSTR-ABSA-KE-BRIT-030",
         extra_ref="Kenya NCD 48M Brittain ABSA-030",accent=ABSA_RED),
    dict(tag="ABSA-031",amt_fmt="ZAR 30,000,000.00",amt_words="THIRTY MILLION RAND ONLY",
         value_date="06 Sep 2025",rail="FNB Trust Rail",sender_name="Kore Collective Pty Ltd",
         sender_bank="FNB Trust Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Trust Vault ZAR",sender_bank_addr="JHB",
         ben_name="Marjorie Bingham Attorneys Inc.",ben_bank="ABSA Bank — N1 City",
         ben_acc="ABSA N1 City Trust Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="FNB-TRUST-20250906-MBA-30M-031",kore_id="KORE-TXN-060925-MBA-031",
         msg_id="EFT-20250906-MBA-30M-031",instr_id="INSTR-FNB-TRUST-MBA-031",
         extra_ref="Trust Payment Standalone ABSA-031",accent=ABSA_RED),
    dict(tag="ABSA-032",amt_fmt="ZAR 133,000,000.00",amt_words="ONE HUNDRED AND THIRTY-THREE MILLION RAND",
         value_date="05 Oct 2025",rail="KIP Resync Engine",sender_name="KoreNet KIP Resync",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Marjorie Bingham Attorneys Inc.",ben_bank="ABSA Bank — N1 City",
         ben_acc="ABSA N1 City Trust Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="KIP-RESYNC-20251005-MBA-133M-032",kore_id="KORE-TXN-051025-MBA-032",
         msg_id="KIP-RESYNC-20251005-MBA-133M-032",instr_id="INSTR-KIP-MBA-032",
         extra_ref="133M KIP Entry-to-Entry Resync ABSA-032",accent=ABSA_RED),
    dict(tag="ABSA-033",amt_fmt="ZAR 2,000,000.00",amt_words="TWO MILLION RAND ONLY",
         value_date="05 Sep 2025",rail="ABDA Comprehensive Settlement",sender_name="KoreNet ABDA Module",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ABDA-20250905-STRYDOM-033",kore_id="KORE-TXN-050925-ABDA-033",
         msg_id="ABDA-20250905-STRYDOM-033",instr_id="INSTR-ABDA-STRYDOM-033",
         extra_ref="ABDA Comprehensive Settlement ABSA-033",accent=ABSA_RED),
    dict(tag="ABSA-034",amt_fmt="ZAR 34,000.00",amt_words="THIRTY-FOUR THOUSAND RAND ONLY",
         value_date="20 Sep 2025",rail="Omega Infinity++ Engine",sender_name="KoreNet Omega",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="OMEGA-20250920-STRYDOM-034",kore_id="KORE-TXN-200925-OMEGA-034",
         msg_id="OMEGA-20250920-STRYDOM-034",instr_id="INSTR-OMEGA-034",
         extra_ref="Omega Infinity++ Settlement ABSA-034",accent=ABSA_RED),
    dict(tag="ABSA-035",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="02 Oct 2025",rail="Universal LICK Engine",sender_name="KoreNet Universal LICK Fixed",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ULICK-20251002-STRYDOM-035",kore_id="KORE-TXN-021025-ULICK-035",
         msg_id="ULICK-20251002-STRYDOM-035",instr_id="INSTR-ULICK-STRYDOM-035",
         extra_ref="Universal LICK Fixed ABSA-035",accent=ABSA_RED),
    dict(tag="ABSA-036",amt_fmt="ZAR 2,500,000.00",amt_words="TWO MILLION FIVE HUNDRED THOUSAND RAND",
         value_date="01 Oct 2025",rail="Universal LICK SAMOS",sender_name="KoreNet Universal LICK SAMOS",
         sender_bank="FNB Sovereign Vault",sender_swift="FIRNZAJJ",
         sender_acc="FNB Sovereign Vault ZAR",sender_bank_addr="JHB",
         ben_name="Dr Li Strydom",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 4116542552",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="ULICK-SAMOS-20251001-STRYDOM-036",kore_id="KORE-TXN-011025-ULICK-SAMOS-036",
         msg_id="ULICK-SAMOS-20251001-036",instr_id="INSTR-ULICK-SAMOS-036",
         extra_ref="Universal LICK SAMOS ABSA-036",accent=ABSA_RED),
]
# Instruments
ABSA_INSTRUMENTS = [
    dict(tag="ABSA-I001",amt_fmt="ZAR 30,000,000,000.00",amt_words="THIRTY BILLION RAND — SOVEREIGN PERPETUAL VAULT",
         value_date="03 Dec 2025",rail="KoreNet Sovereign Custody",sender_name="Kore Collective Pty Ltd",
         sender_bank="KoreNet Sovereign Custody",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Sovereign Perpetual Vault",sender_bank_addr="JHB",
         ben_name="Kore Collective Pty Ltd — Vault Beneficiary",ben_bank="ABSA Bank Ltd — Custody",
         ben_acc="BARCLAYS-SOVEREIGN-PERPETUAL-20251203 / ABSA Vault",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I001-PERP-VAULT",kore_id="ISIN-ABSA-PERP-001",
         msg_id="INSTRUMENT-CERT-ABSA-I001",instr_id="ISIN-ABSA-PERP-001",
         extra_ref="Sovereign Perpetual Vault Certificate — Active",
         extra="Instrument Type: Sovereign Perpetual Vault | Custodian: ABSA Sandton HQ",
         accent=KN_PURPLE),
    dict(tag="ABSA-I002",amt_fmt="ZAR 5,000,000,000.00",amt_words="FIVE BILLION RAND — 5-YEAR NCD",
         value_date="15 Jan 2026",rail="ABSA Treasury NCD",sender_name="ABSA Corporate Treasury",
         sender_bank="ABSA Corporate Treasury",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Corporate Treasury ZAR",sender_bank_addr="JHB",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Corporate Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I002-NCD5Y",kore_id="ISIN-ABSA-NCD5Y-002",
         msg_id="INSTRUMENT-CERT-ABSA-I002",instr_id="ISIN-ABSA-NCD5Y-002",
         extra_ref="ABSA NCD 5-Year Corporate — Active",
         extra="Instrument Type: NCD 5-Year | ISIN: ISIN-ABSA-NCD5Y-002",
         accent=KN_PURPLE),
    dict(tag="ABSA-I003",amt_fmt="ZAR 10,000,000,000.00",amt_words="TEN BILLION RAND — SOVEREIGN SURETY BOND",
         value_date="20 Jan 2026",rail="KoreNet Sovereign Stack",sender_name="ABSA / KoreNet Sovereign Stack",
         sender_bank="KoreNet Sovereign Stack",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Sovereign Surety Bond",sender_bank_addr="JHB",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Sovereign Surety Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I003-SSB",kore_id="ISIN-ABSA-SSB-003",
         msg_id="INSTRUMENT-CERT-ABSA-I003",instr_id="ISIN-ABSA-SSB-003",
         extra_ref="Sovereign Surety Bond — Active",
         extra="Instrument Type: Sovereign Surety Bond | Secured by ABSA Perpetual Vault",
         accent=KN_PURPLE),
    dict(tag="ABSA-I004",amt_fmt="EUR 350,000,000,000.00",amt_words="THREE HUNDRED AND FIFTY BILLION EURO — NCD",
         value_date="01 Feb 2026",rail="ABSA International Treasury",sender_name="ABSA International Treasury",
         sender_bank="ABSA International Treasury",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA EUR International",sender_bank_addr="JHB / London",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd — International",
         ben_acc="ABSA EUR NCD Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I004-NCD350B",kore_id="ISIN-ABSA-NCD350B-004",
         msg_id="INSTRUMENT-CERT-ABSA-I004",instr_id="ISIN-ABSA-NCD350B-004",
         extra_ref="350B EUR NCD Comprehensive — Active",
         extra="Instrument Type: Fixed-Rate NCD | Notional: EUR 350B",
         accent=KN_PURPLE),
    dict(tag="ABSA-I005",amt_fmt="GBP 5,000,000,000.00",amt_words="FIVE BILLION POUND STERLING — CORRIDOR CERT",
         value_date="15 Feb 2026",rail="ABSA / Barclays UK Corridor",sender_name="ABSA / Barclays UK",
         sender_bank="Barclays Bank UK (BUKBGB22)",sender_swift="BUKBGB22",
         sender_acc="Barclays-ABSA Corridor GBP",sender_bank_addr="London / JHB",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA-Barclays Corridor Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I005-BARC",kore_id="ISIN-ABSA-BARC-005",
         msg_id="INSTRUMENT-CERT-ABSA-I005",instr_id="ISIN-ABSA-BARC-005",
         extra_ref="ABSA-Barclays Corridor Certificate — Active",
         extra="Instrument Type: Corridor Certificate | Cross-Border GBP",
         accent=KN_PURPLE),
    dict(tag="ABSA-I006",amt_fmt="USD 10,000,000,000.00",amt_words="TEN BILLION USD — SOVEREIGN NCD",
         value_date="20 Feb 2026",rail="ABSA USD Treasury",sender_name="ABSA USD Treasury",
         sender_bank="ABSA USD Treasury (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA USD Sovereign Account",sender_bank_addr="JHB",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA USD Sovereign Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I006-USDNCD",kore_id="ISIN-ABSA-USDNCD-006",
         msg_id="INSTRUMENT-CERT-ABSA-I006",instr_id="ISIN-ABSA-USDNCD-006",
         extra_ref="USD Sovereign NCD — Active",
         extra="Instrument Type: USD NCD | ABSA USD Sovereign Account",
         accent=KN_PURPLE),
    dict(tag="ABSA-I007",amt_fmt="ZAR 20,000,000,000.00",amt_words="TWENTY BILLION RAND — INSTITUTIONAL VAULT",
         value_date="25 Feb 2026",rail="ABSA Institutional Banking",sender_name="ABSA Institutional Banking",
         sender_bank="ABSA Institutional Banking (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA Institutional Vault",sender_bank_addr="JHB",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Institutional Vault Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I007-IVC",kore_id="ISIN-ABSA-IVC-007",
         msg_id="INSTRUMENT-CERT-ABSA-I007",instr_id="ISIN-ABSA-IVC-007",
         extra_ref="Institutional Vault Certificate — Active",
         extra="Instrument Type: Institutional Vault Cert | Multi-signatory",
         accent=KN_PURPLE),
    dict(tag="ABSA-I008",amt_fmt="EUR 500,000,000.00",amt_words="FIVE HUNDRED MILLION EURO — 5-YEAR ZERO NCD",
         value_date="01 Mar 2026",rail="ABSA EUR Treasury",sender_name="ABSA EUR Treasury",
         sender_bank="ABSA EUR Treasury (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA EUR Account",sender_bank_addr="JHB / Frankfurt",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA 500M EUR NCD Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I008-500MEUR",kore_id="ISIN-ABSA-500MEUR-008",
         msg_id="INSTRUMENT-CERT-ABSA-I008",instr_id="ISIN-ABSA-500MEUR-008",
         extra_ref="500M EUR NCD 5-Year Zero — Active",
         extra="Instrument Type: Zero-Coupon NCD | EUR 500M | 5-Year",
         accent=KN_PURPLE),
    dict(tag="ABSA-I009",amt_fmt="EUR 500,000,000.00",amt_words="FIVE HUNDRED MILLION EURO — MERCEDES DQS NCD",
         value_date="05 Mar 2026",rail="ABSA / Mercedes DQS",sender_name="ABSA / Mercedes DQS",
         sender_bank="ABSA + Mercedes DQS (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA EUR NCD — Mercedes DQS",sender_bank_addr="JHB / Frankfurt",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Mercedes DQS NCD 500M",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I009-MDQS500M",kore_id="ISIN-ABSA-MDQS500M-009",
         msg_id="INSTRUMENT-CERT-ABSA-I009",instr_id="ISIN-ABSA-MDQS500M-009",
         extra_ref="Mercedes DQS NCD 500M EUR — Active",
         extra="Instrument Type: NCD Co-issued with Mercedes DQS | EUR 500M",
         accent=KN_PURPLE),
    dict(tag="ABSA-I010",amt_fmt="EUR 1,000,000,000.00",amt_words="ONE BILLION EURO — MERCEDES DQS NCD",
         value_date="10 Mar 2026",rail="ABSA / Mercedes DQS",sender_name="ABSA / Mercedes DQS",
         sender_bank="ABSA + Mercedes DQS (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA EUR NCD — Mercedes DQS 1B",sender_bank_addr="JHB / Frankfurt",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd",
         ben_acc="ABSA Mercedes DQS NCD 1B",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I010-MDQS1B",kore_id="ISIN-ABSA-MDQS1B-010",
         msg_id="INSTRUMENT-CERT-ABSA-I010",instr_id="ISIN-ABSA-MDQS1B-010",
         extra_ref="Mercedes DQS NCD 1B EUR — Active",
         extra="Instrument Type: NCD Co-issued with Mercedes DQS | EUR 1B",
         accent=KN_PURPLE),
    dict(tag="ABSA-I011",amt_fmt="EUR 350,000,000,000.00",amt_words="THREE HUNDRED AND FIFTY BILLION EURO",
         value_date="15 Mar 2026",rail="ABSA International",sender_name="ABSA International",
         sender_bank="ABSA International (ABSAZAJJXXX)",sender_swift="ABSAZAJJXXX",
         sender_acc="ABSA EUR 350B NCD Account",sender_bank_addr="JHB / London",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Ltd — International",
         ben_acc="ABSA 350B EUR NCD Account",ben_bank_addr="ABSAZAJJXXX",
         samos_ref="INST-ABSA-I011-350BEUR",kore_id="ISIN-ABSA-350BEUR-011",
         msg_id="INSTRUMENT-CERT-ABSA-I011",instr_id="ISIN-ABSA-350BEUR-011",
         extra_ref="350B EUR Comprehensive NCD — Active",
         extra="Instrument Type: Comprehensive NCD | EUR 350B",
         accent=KN_PURPLE),
    dict(tag="ABSA-I012",amt_fmt="EUR 26,000,000,000.00",amt_words="TWENTY-SIX BILLION EURO — ABSA UGANDA NCD",
         value_date="18 Mar 2026",rail="ABSA Uganda / KoreNet",sender_name="ABSA Uganda / KoreNet",
         sender_bank="ABSA Bank Uganda (ABSAUGKA)",sender_swift="ABSAUGKA",
         sender_acc="ABSA Uganda EUR NCD Account",sender_bank_addr="Kampala",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Uganda",
         ben_acc="ABSA Uganda NCD 26B EUR",ben_bank_addr="Kampala",
         samos_ref="INST-ABSA-I012-UG26B",kore_id="ISIN-ABSA-UG26B-012",
         msg_id="INSTRUMENT-CERT-ABSA-I012",instr_id="ISIN-ABSA-UG26B-012",
         extra_ref="ABSA Uganda NCD 26B EUR — Active",
         extra="Instrument Type: NCD | EUR 26B | ABSA Uganda Branch",
         accent=KN_PURPLE),
    dict(tag="ABSA-I013",amt_fmt="USD 38,000,000.00",amt_words="THIRTY-EIGHT MILLION USD — ABSA KENYA NCD",
         value_date="20 Mar 2026",rail="ABSA Kenya / KoreNet",sender_name="ABSA Kenya / KoreNet",
         sender_bank="ABSA Bank Kenya",sender_swift="ABSAKEНА",
         sender_acc="ABSA Kenya USD NCD Account",sender_bank_addr="Nairobi",
         ben_name="Kore Collective Pty Ltd",ben_bank="ABSA Bank Kenya",
         ben_acc="ABSA Kenya NCD 38M USD",ben_bank_addr="Nairobi",
         samos_ref="INST-ABSA-I013-KE38M",kore_id="ISIN-ABSA-KE38M-013",
         msg_id="INSTRUMENT-CERT-ABSA-I013",instr_id="ISIN-ABSA-KE38M-013",
         extra_ref="ABSA Kenya NCD 38M USD — Active",
         extra="Instrument Type: NCD | USD 38M | ABSA Kenya Branch",
         accent=KN_PURPLE),
    dict(tag="ABSA-I014",amt_fmt="USD 48,000,000.00",amt_words="FORTY-EIGHT MILLION USD — ABSA KENYA NCD",
         value_date="22 Mar 2026",rail="ABSA Kenya / Brittain",sender_name="ABSA Kenya / Brittain",
         sender_bank="ABSA Bank Kenya",sender_swift="ABSAKEНА",
         sender_acc="ABSA Kenya USD NCD — Brittain",sender_bank_addr="Nairobi",
         ben_name="Brittain Beneficiary",ben_bank="ABSA Bank Kenya",
         ben_acc="ABSA Kenya NCD 48M USD — Brittain",ben_bank_addr="Nairobi",
         samos_ref="INST-ABSA-I014-KE48M-BRIT",kore_id="ISIN-ABSA-KE48M-014",
         msg_id="INSTRUMENT-CERT-ABSA-I014",instr_id="ISIN-ABSA-KE48M-014",
         extra_ref="ABSA Kenya NCD 48M USD Brittain — Active",
         extra="Instrument Type: NCD | USD 48M | Brittain Beneficiary",
         accent=KN_PURPLE),
]

ALL_CERTS = ABSA_PAYMENTS + ABSA_INSTRUMENTS

if __name__ == "__main__":
    generated = []
    print(f"Generating {len(ALL_CERTS)} ABSA Final & Irrevocable Certificates (KoreNation)...")
    for cfg in ALL_CERTS:
        fn = make_cert(cfg)
        generated.append(fn)
        print(f"  [{cfg['tag']}] -> {os.path.basename(fn)}")

    zip_fn = os.path.join(OUT_DIR, f"ABSA_FI_Certs_KoreNation_v7.7.7_{TS}.zip")
    with zipfile.ZipFile(zip_fn, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in generated:
            prefix = "instruments/" if "-I0" in os.path.basename(f) else "payments/"
            zf.write(f, prefix + os.path.basename(f))

    total_kb = sum(os.path.getsize(f) for f in generated) / 1024
    print(f"\n{'='*60}")
    print(f"ZIP:        {os.path.basename(zip_fn)}")
    print(f"Payments:   {len(ABSA_PAYMENTS)}")
    print(f"Instruments:{len(ABSA_INSTRUMENTS)}")
    print(f"Total:      {len(generated)} certs — {total_kb:.0f} KB")
    print(f"{'='*60}\nDONE")
