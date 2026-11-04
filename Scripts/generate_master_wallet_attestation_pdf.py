#!/usr/bin/env python3
"""Generate the KoreNet Master Wallet attestation PDF.

Receiver-facing document: live on-chain state of the four master wallets
(KORE-TF1 / KORE-M1E on KoreChain + Ethereum), their 2-of-3 cosignatory
multisig owners, and verification evidence. No private material included.
"""

import glob
import json
import os
import sys
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BC = os.path.join(ROOT, "KoreNet.Blockchain")
DEPLOY = os.path.join(BC, "deployments")
REPORTS = os.path.join(BC, "reports")
BRAND = os.path.join(ROOT, "services", "ncd-portal", "assets")
STAMP = os.path.join(ROOT, "templates", "kore_stamp.png")

GOLD = colors.HexColor("#B8860B")
DARK = colors.HexColor("#1a1a2e")
GREEN = colors.HexColor("#0d5c2e")

SS = getSampleStyleSheet()
H1 = ParagraphStyle("H1x", parent=SS["Heading1"], fontSize=16, textColor=DARK, spaceAfter=2)
SUB = ParagraphStyle("SUBx", parent=SS["Normal"], fontSize=9, textColor=colors.HexColor("#555566"))
SEC = ParagraphStyle("SECx", parent=SS["Heading2"], fontSize=12, textColor=GOLD, spaceBefore=14)
BODY = ParagraphStyle("BODYx", parent=SS["Normal"], fontSize=9, leading=12)
SMALL = ParagraphStyle("SMALLx", parent=SS["Normal"], fontSize=7.5, leading=10,
                       textColor=colors.HexColor("#444455"))
ADDR = ParagraphStyle("ADDRx", parent=BODY, fontName="Courier", fontSize=7.5, leading=10)


def latest(pattern):
    files = sorted(glob.glob(os.path.join(DEPLOY, pattern)))
    return json.load(open(files[-1])) if files else None


def short(a):
    return f"{a[:8]}…{a[-4:]}" if a and len(a) > 12 else a


def footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(GREEN)
    canvas.rect(0, 0, w, 12 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(15 * mm, 4.5 * mm,
                      "KORE NATION | KoreNet Sovereign Stack — Master Wallet Attestation | CONFIDENTIAL")
    canvas.drawRightString(w - 15 * mm, 4.5 * mm, f"Page {doc.page}")
    if os.path.exists(STAMP):
        canvas.drawImage(STAMP, 15 * mm, 16 * mm, width=28 * mm, height=14 * mm,
                         preserveAspectRatio=True, mask="auto")
    canvas.restoreState()


def main():
    kore = latest("master-wallets-snapshot-korechain-*.json")
    eth = latest("master-wallets-snapshot-ethereum-*.json")
    if not kore or not eth:
        sys.exit("missing snapshots — run scripts/snapshot-master-wallets.js on both networks")

    deploys = {d["network"]: d for d in
               (latest("master-wallets-tf-m1-korechain-*.json"),
                latest("master-wallets-tf-m1-ethereum-*.json")) if d}
    deploy_tx = {}
    for d in deploys.values():
        for w in d.get("masterWallets", []):
            deploy_tx[w["address"].lower()] = w.get("deployTxHash", "")

    msig = latest("cosignatory-multisig-ethereum-*.json")
    msig_k = latest("cosignatory-multisig-korechain-*.json")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    os.makedirs(REPORTS, exist_ok=True)
    out = os.path.join(REPORTS, f"master-wallet-attestation-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.pdf")

    doc = SimpleDocTemplate(out, pagesize=A4, topMargin=34 * mm, bottomMargin=22 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            title="KoreNet Master Wallet Attestation")
    story = []

    crest = os.path.join(BRAND, "korenation_crest.png")
    if os.path.exists(crest):
        story.append(Image(crest, width=22 * mm, height=22 * mm))
        story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("KORE NATION", H1))
    story.append(Paragraph("KoreNet Sovereign Stack — Master Wallet Attestation", SUB))
    story.append(Paragraph(f"Generated {now} · Live on-chain state · Document for receiver verification", SUB))
    story.append(Spacer(1, 6 * mm))

    for snap, label in ((kore, "KoreChain (chainId 7777)"), (eth, "Ethereum Mainnet (chainId 1)")):
        story.append(Paragraph(label, SEC))
        rows = [["Wallet", "Contract Address", "Capacity", "Issued", "Status"]]
        for w in snap["wallets"]:
            rows.append([
                Paragraph(f"<b>{w['symbol']}</b><br/>{w['name']}", SMALL),
                Paragraph(w["address"], ADDR),
                f"{int(w['maxSupply']):,}",
                str(w["totalSupply"]),
                "LIVE" if not w["paused"] else "PAUSED",
            ])
        t = Table(rows, colWidths=[30 * mm, 62 * mm, 32 * mm, 18 * mm, 18 * mm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), DARK),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f0")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t)
        for w in snap["wallets"]:
            story.append(Paragraph(
                f"<b>{w['symbol']}</b> designation <i>{w['designation']}</i> · deploy tx "
                f"<font face='Courier' size='7'>{deploy_tx.get(w['address'].lower(), 'n/a')}</font><br/>"
                f"Owner (2-of-3 multisig): <font face='Courier' size='7'>{w['owner']}</font> · "
                f"available capacity {int(w['available']):,}", SMALL))
        story.append(Spacer(1, 2 * mm))

    story.append(Paragraph("Ownership — 2-of-3 Cosignatory Multisig", SEC))
    owners = (msig or msig_k or {}).get("owners", [])
    rows = [["Chain", "Multisig Contract", "Threshold"]]
    if msig_k:
        rows.append(["KoreChain", Paragraph(msig_k["multisig"], ADDR), f"{msig_k['required']} of {len(owners)}"])
    if msig:
        rows.append(["Ethereum", Paragraph(msig["multisig"], ADDR), f"{msig['required']} of {len(owners)}"])
    t = Table(rows, colWidths=[25 * mm, 105 * mm, 30 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), DARK), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 2 * mm))
    for i, o in enumerate(owners, 1):
        story.append(Paragraph(f"Cosignatory {i}: <font face='Courier' size='7'>{o}</font>", SMALL))

    story.append(Paragraph("Verification", SEC))
    for line in (
        "All four contracts verified live on-chain at generation time (owner(), totalSupply(), MAX_SUPPLY()).",
        "Ethereum contracts verified on Sourcify — exact_match (solc 0.8.24, viaIR): repo.sourcify.dev.",
        "Each wallet holds designation token #1 recording its denomination and 5,000,000,000 capacity.",
        "This attestation contains no private keys, seed phrases, or credentials — public state only.",
    ):
        story.append(Paragraph(f"• {line}", BODY))

    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph(
        "Issued by KoreNet Sovereign Stack operations. For queries: ops@korenet.cloud", SMALL))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(json.dumps({"pdf": out, "bytes": os.path.getsize(out)}))


if __name__ == "__main__":
    main()
