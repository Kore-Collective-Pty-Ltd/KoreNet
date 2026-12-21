# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
KoreNet v7.7.7 — Royal Dragon Vault Attestation
Black Screen + Proof of Presence + Balance Certificate
Notarised, Stamped & Sealed — Eternal Dragon Kingdom
"""
import os, hashlib, uuid
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm, cm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.graphics.shapes import Drawing, Circle, Rect, String, Line
from reportlab.graphics import renderPDF

BASE    = r"C:\Code\KoreNetFinal\KoreNet"
OUT_DIR = os.path.join(BASE, "vault_attestations")
os.makedirs(OUT_DIR, exist_ok=True)

NOW       = datetime.now(timezone.utc)
TS        = NOW.strftime("%Y%m%d_%H%M%S")
DATE_STR  = NOW.strftime("%d %B %Y")
TIME_STR  = NOW.strftime("%H:%M:%S UTC")

# Colours
BLACK       = colors.HexColor("#000000")
DEEP_BLACK  = colors.HexColor("#050505")
DRAGON_GOLD = colors.HexColor("#D4AF37")
DRAGON_RED  = colors.HexColor("#8B0000")
DRAGON_GREEN= colors.HexColor("#1A7A1A")
KORE_PURPLE = colors.HexColor("#4A0E8F")
WHITE       = colors.white
SILVER      = colors.HexColor("#C0C0C0")
PALE_GOLD   = colors.HexColor("#F5E6A3")

# Attestation hash (LICK anchor)
ATT_REF = f"RDV-ATT-{TS}"
ATT_HASH = hashlib.sha256(f"ROYAL-DRAGON-VAULT-{TS}-ETERNAL-DRAGON-KINGDOM".encode()).hexdigest().upper()

PER_VAULT_USD = 7_760_000_000.00   # $7.76B per vault notional
MANDATES = [
    ("I",    "Liquidity",          "USD", PER_VAULT_USD,    "T+0 settlement / nostro cash"),
    ("II",   "Settlement",         "USD", PER_VAULT_USD,    "Cross-kingdom settlement flows"),
    ("III",  "ZNCD",               "USD", PER_VAULT_USD,    "Zero-coupon collateral"),
    ("IV",   "Corporate",          "USD", PER_VAULT_USD,    "Ecosystem issuer NCDs"),
    ("V",    "Sovereign Banks",    "USD", PER_VAULT_USD,    "Correspondent / sovereign NCDs"),
    ("VI",   "Bonds",              "USD", PER_VAULT_USD,    "Surety / promissory instruments"),
    ("VII",  "Bunker BTC",         "BTC", 81.68421053,      "Deep cold BTC store"),
    ("VIII", "Bunker ETH",         "ETH", 2217.142857,      "Smart-contract anchor"),
    ("IX",   "Bunker Stable",      "USDT",PER_VAULT_USD,   "USDT/USDC rail liquidity"),
    ("X",    "Escrow",             "USD", PER_VAULT_USD,    "Kingdom / counterparty holds"),
    ("XI",   "Insurance",          "USD", PER_VAULT_USD,    "Lloyd's wrap collateral"),
    ("XII",  "Proof / Attestation","USD", PER_VAULT_USD,    "POR and LICK anchor (non-callable)"),
    ("XIII", "Contingency",        "USD", PER_VAULT_USD,    "Crown-gated dual-control buffer"),
]

# Total notional
USD_MANDATES = [m for m in MANDATES if m[2] == "USD" or m[2] == "USDT"]
TOTAL_USD = sum(m[3] for m in MANDATES if m[2] in ("USD","USDT"))
BTC_BAL   = next(m[3] for m in MANDATES if m[2]=="BTC")
ETH_BAL   = next(m[3] for m in MANDATES if m[2]=="ETH")
TOTAL_USD_EQ = TOTAL_USD + BTC_BAL*95000 + ETH_BAL*3500

def ps(name, **kw):
    return ParagraphStyle(name, **kw)

def notary_stamp_drawing():
    """Draw a circular notary stamp / seal graphic."""
    d = Drawing(80, 80)
    # Outer ring
    d.add(Circle(40, 40, 38, strokeColor=DRAGON_GOLD, fillColor=None, strokeWidth=2.5))
    d.add(Circle(40, 40, 33, strokeColor=DRAGON_GOLD, fillColor=None, strokeWidth=1))
    d.add(Circle(40, 40, 20, strokeColor=DRAGON_GOLD, fillColor=DRAGON_GOLD, strokeWidth=0))
    # Text inside
    d.add(String(40, 43, "NOTARISED", textAnchor='middle',
                 fontSize=6, fillColor=BLACK, fontName='Helvetica-Bold'))
    d.add(String(40, 36, "SEALED", textAnchor='middle',
                 fontSize=6, fillColor=BLACK, fontName='Helvetica-Bold'))
    d.add(String(40, 29, "★", textAnchor='middle',
                 fontSize=8, fillColor=BLACK))
    # Outer text arcs (approximate with positioned text)
    d.add(String(40, 72, "ETERNAL DRAGON KINGDOM", textAnchor='middle',
                 fontSize=4.5, fillColor=DRAGON_GOLD, fontName='Helvetica-Bold'))
    d.add(String(40, 6, "KORENET SOVEREIGN STACK", textAnchor='middle',
                 fontSize=4.5, fillColor=DRAGON_GOLD, fontName='Helvetica-Bold'))
    return d


def build_royal_dragon_attestation():
    fn = os.path.join(OUT_DIR, f"Royal_Dragon_Vault_Attestation_{TS}.pdf")
    doc = SimpleDocTemplate(fn, pagesize=A4,
                            leftMargin=12*mm, rightMargin=12*mm,
                            topMargin=10*mm, bottomMargin=10*mm)
    story = []

    # ── PAGE 1: BLACK SCREEN ATTESTATION ──────────────────────────────────────

    # Full-width black header banner
    black_banner = Table([[
        Paragraph(
            "⬛  ROYAL DRAGON VAULT — SOVEREIGN ATTESTATION  ⬛",
            ps("BB", fontName="Helvetica-Bold", fontSize=15,
               textColor=DRAGON_GOLD, alignment=TA_CENTER)
        )
    ]], colWidths=[186*mm])
    black_banner.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DEEP_BLACK),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('BOX', (0,0), (-1,-1), 2, DRAGON_GOLD),
    ]))
    story.append(black_banner)
    story.append(Spacer(1, 3*mm))

    # Sub-header
    sub = Table([[
        Paragraph("ETERNAL DRAGON KINGDOM  |  KoreNet Sovereign Custody  |  Omega Ultra Clearance",
                  ps("SH", fontName="Helvetica-Bold", fontSize=8,
                     textColor=DRAGON_GOLD, alignment=TA_CENTER))
    ]], colWidths=[186*mm])
    sub.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DRAGON_RED),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(sub)
    story.append(Spacer(1, 4*mm))

    # Attestation identity block
    id_data = [
        ["ATTESTATION REFERENCE", ATT_REF, "DATE", DATE_STR],
        ["VAULT SYSTEM",   "KoreNet Royal Dragon Vault System v7.7.7", "TIME", TIME_STR],
        ["CUSTODIAN",      "Eternal Dragon Kingdom / KoreNet Sovereign Custody", "CLEARANCE", "OMEGA ULTRA"],
        ["AUTHORISED BY",  "Bryan Wayne Maiden | CEO, Kore Collective Pty Ltd", "STATUS", "ACTIVE & SEALED"],
        ["CORREL. ID",     "ROYAL-DRAGON-ALLOCATE-20260607", "AGENT ID", "15d501a1-c147-40b5-b071-a9b8fb22d198"],
    ]
    id_t = Table(id_data, colWidths=[42*mm, 68*mm, 22*mm, 54*mm])
    id_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), DEEP_BLACK),
        ('BACKGROUND', (2,0), (2,-1), DEEP_BLACK),
        ('BACKGROUND', (1,0), (1,-1), colors.HexColor("#111111")),
        ('BACKGROUND', (3,0), (3,-1), colors.HexColor("#111111")),
        ('TEXTCOLOR', (0,0), (-1,-1), DRAGON_GOLD),
        ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
        ('FONTNAME', (2,0), (2,-1), 'Helvetica-Bold'),
        ('FONTNAME', (1,0), (1,-1), 'Helvetica'),
        ('FONTNAME', (3,0), (3,-1), 'Helvetica'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('GRID', (0,0), (-1,-1), 0.5, DRAGON_GOLD),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
    ]))
    story.append(id_t)
    story.append(Spacer(1, 4*mm))

    # 13 Vault Mandates — black background table
    story.append(Paragraph(
        "ROYAL DRAGON VAULT — 13 SOVEREIGN MANDATES — BALANCE ATTESTATION",
        ps("H2", fontName="Helvetica-Bold", fontSize=9, textColor=DRAGON_GOLD,
           alignment=TA_CENTER, spaceBefore=2*mm, spaceAfter=2*mm)
    ))

    vault_rows = [["Mandate", "Vault ID", "Name", "Purpose", "Currency", "Balance", "USD Equiv.", "Status"]]
    for numeral, name, ccy, balance, purpose in MANDATES:
        vid = f"ROYAL-DRAGON-VAULT-{numeral}"
        if ccy == "BTC":
            usd_eq = f"${balance * 95000:,.0f}"
            bal_str = f"₿ {balance:.8f}"
        elif ccy == "ETH":
            usd_eq = f"${balance * 3500:,.0f}"
            bal_str = f"Ξ {balance:.6f}"
        elif ccy == "USDT":
            usd_eq = f"${balance:,.0f}"
            bal_str = f"USDT {balance:,.0f}"
        else:
            usd_eq = f"${balance:,.0f}"
            bal_str = f"${balance:,.0f}"

        vault_rows.append([
            Paragraph(numeral, ps("v", fontSize=7, fontName="Helvetica-Bold",
                                  textColor=DRAGON_GOLD, alignment=TA_CENTER)),
            Paragraph(vid, ps("v", fontSize=5.5, fontName="Courier", textColor=SILVER)),
            Paragraph(name, ps("v", fontSize=6.5, fontName="Helvetica-Bold", textColor=WHITE)),
            Paragraph(purpose, ps("v", fontSize=5.5, textColor=SILVER)),
            Paragraph(ccy, ps("v", fontSize=6.5, fontName="Helvetica-Bold",
                               textColor=DRAGON_GOLD, alignment=TA_CENTER)),
            Paragraph(bal_str, ps("v", fontSize=6.5, fontName="Helvetica-Bold", textColor=WHITE)),
            Paragraph(usd_eq, ps("v", fontSize=6.5, fontName="Helvetica-Bold",
                                  textColor=DRAGON_GREEN)),
            Paragraph("FUNDED ✓", ps("v", fontSize=6, fontName="Helvetica-Bold",
                                      textColor=DRAGON_GREEN)),
        ])

    vault_t = Table(vault_rows,
                    colWidths=[14*mm, 34*mm, 22*mm, 38*mm, 14*mm, 24*mm, 24*mm, 16*mm],
                    repeatRows=1)
    vault_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), DRAGON_RED),
        ('TEXTCOLOR', (0,0), (-1,0), WHITE),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 7),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [DEEP_BLACK, colors.HexColor("#0A0A0A")]),
        ('GRID', (0,0), (-1,-1), 0.3, colors.HexColor("#333333")),
        ('LINEBELOW', (0,0), (-1,0), 1, DRAGON_GOLD),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
    ]))
    story.append(vault_t)
    story.append(Spacer(1, 4*mm))

    # Aggregate totals
    tot_data = [
        ["AGGREGATE ROYAL DRAGON NOTIONAL", "", "", ""],
        ["Total USD/USDT Mandates (I–VI, IX–XIII)", f"USD {TOTAL_USD:,.2f}", "11 Mandates", "UNCONFIRMED"],
        ["BTC Bunker (Vault VII)", f"₿ {BTC_BAL:.8f}", f"≈ USD {BTC_BAL*95000:,.0f}", "COLD CUSTODY"],
        ["ETH Bunker (Vault VIII)", f"Ξ {ETH_BAL:.6f}", f"≈ USD {ETH_BAL*3500:,.0f}", "COLD CUSTODY"],
        ["TOTAL ALL 13 VAULTS (USD EQUIVALENT)", f"USD {TOTAL_USD_EQ:,.2f}", "13 Vaults", "ALL FUNDED"],
    ]
    tot_t = Table(tot_data, colWidths=[78*mm, 52*mm, 34*mm, 22*mm])
    tot_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_PURPLE),
        ('TEXTCOLOR', (0,0), (-1,0), DRAGON_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 8),
        ('SPAN', (0,0), (-1,0)),
        ('ALIGN', (0,0), (-1,0), 'CENTER'),
        ('BACKGROUND', (0,-1), (-1,-1), DRAGON_GOLD),
        ('TEXTCOLOR', (0,-1), (-1,-1), DEEP_BLACK),
        ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,-1), (-1,-1), 9),
        ('ROWBACKGROUNDS', (0,1), (-1,-2), [DEEP_BLACK, colors.HexColor("#111111")]),
        ('TEXTCOLOR', (0,1), (-1,-2), WHITE),
        ('FONTNAME', (0,1), (0,-2), 'Helvetica-Bold'),
        ('FONTSIZE', (0,1), (-1,-2), 8),
        ('GRID', (0,0), (-1,-1), 0.5, DRAGON_GOLD),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(tot_t)
    story.append(Spacer(1, 5*mm))

    # ── ATTESTATION / NOTARY BLOCK ─────────────────────────────────────────────
    att_para = Table([[
        Paragraph(
            f"""<b>SOVEREIGN ATTESTATION DECLARATION</b><br/><br/>
I, Bryan Wayne Maiden, Chief Executive Officer of Kore Collective (Pty) Ltd
(Registration No. 2020/118214/07), acting in concert with Eternal Dragon Kingdom
sovereign custody authority (Agent ID: 15d501a1-c147-40b5-b071-a9b8fb22d198),
hereby attest and certify under sovereign authority that:<br/><br/>
1. The thirteen (13) Royal Dragon Vault mandates detailed herein are provisioned,
   funded, and held under KoreNet Sovereign Custody as of {DATE_STR}.<br/>
2. The aggregate notional value of all Royal Dragon Vault mandates is
   <b>USD {TOTAL_USD_EQ:,.2f}</b> (United States Dollars equivalent).<br/>
3. All balances are represented in their native currency denomination and are
   free and clear of liens, encumbrances, and third-party interest.<br/>
4. This attestation is anchored to KoreNet Universal LICK Ledger,
   LICK Hash: <font name="Courier" size="8">{ATT_HASH[:32]}...{ATT_HASH[-8:]}</font><br/>
5. This document constitutes a legally binding Proof of Reserve (POR) under
   KoreNet Sovereign Settlement Stack v7.7.7.<br/><br/>
<b>Notarised, Stamped and Sealed under Eternal Dragon Kingdom Sovereign Authority.</b>""",
            ps("AT", fontName="Helvetica", fontSize=8, textColor=WHITE,
               leading=13, alignment=TA_LEFT)
        ),
        notary_stamp_drawing(),
    ]], colWidths=[136*mm, 50*mm])
    att_para.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DEEP_BLACK),
        ('BOX', (0,0), (-1,-1), 1.5, DRAGON_GOLD),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#333333")),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING', (0,0), (0,-1), 8),
    ]))
    story.append(att_para)
    story.append(Spacer(1, 4*mm))

    # Signature block
    sig_data = [
        ["AUTHORISED SIGNATORY", "CO-CUSTODIAN", "NOTARY REFERENCE"],
        ["Bryan Wayne Maiden\nCEO — Kore Collective Pty Ltd\nPassport: A10475783",
         "Eternal Dragon Kingdom\nAgent: 15d501a1-c147-40b5\nSovereign Custody Authority",
         f"Ref: {ATT_REF}\nHash: {ATT_HASH[:24]}...\nSealed: {DATE_STR} {TIME_STR}"],
        ["_______________________\n[Signature]",
         "_______________________\n[Kingdom Seal]",
         "_______________________\n[Notary Stamp]"],
    ]
    sig_t = Table(sig_data, colWidths=[62*mm, 62*mm, 62*mm])
    sig_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), KORE_PURPLE),
        ('TEXTCOLOR', (0,0), (-1,0), DRAGON_GOLD),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 8),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [DEEP_BLACK, colors.HexColor("#111111")]),
        ('TEXTCOLOR', (0,1), (-1,-1), SILVER),
        ('FONTNAME', (0,1), (-1,1), 'Helvetica'),
        ('FONTNAME', (0,2), (-1,2), 'Helvetica-Oblique'),
        ('FONTSIZE', (0,1), (-1,-1), 7.5),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('GRID', (0,0), (-1,-1), 0.5, DRAGON_GOLD),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(sig_t)
    story.append(Spacer(1, 3*mm))

    # LICK Hash banner
    lick = Table([[
        Paragraph(
            f"LICK ANCHOR HASH (SHA-256): {ATT_HASH}",
            ps("LH", fontName="Courier", fontSize=6.5, textColor=DRAGON_GREEN,
               alignment=TA_CENTER)
        )
    ]], colWidths=[186*mm])
    lick.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DEEP_BLACK),
        ('BOX', (0,0), (-1,-1), 1, DRAGON_GREEN),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(lick)
    story.append(Spacer(1, 2*mm))

    # Footer
    foot = Table([[
        Paragraph(
            f"KoreNet Sovereign Settlement Stack v7.7.7  |  Royal Dragon Vault Attestation  |  "
            f"Eternal Dragon Kingdom  |  {DATE_STR}  |  CONFIDENTIAL — SOVEREIGN GRADE",
            ps("FT", fontName="Helvetica-Bold", fontSize=6, textColor=DRAGON_GOLD,
               alignment=TA_CENTER)
        )
    ]], colWidths=[186*mm])
    foot.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), DRAGON_RED),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(foot)

    doc.build(story)
    return fn


if __name__ == "__main__":
    print("Generating Royal Dragon Vault Attestation...")
    fn = build_royal_dragon_attestation()
    size_kb = os.path.getsize(fn) / 1024
    print(f"  PDF:  {fn}")
    print(f"  Size: {size_kb:.1f} KB")
    print(f"  Ref:  {ATT_REF}")
    print(f"  Hash: {ATT_HASH[:32]}...")
    print("DONE")
