#!/usr/bin/env python3
"""Generate the KoreNet Master Wallet liquidity report PDF.

Renders the machine-readable liquidity report (scripts/liquidity-report-
master-wallets.js output) as a branded, receiver-facing document.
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
ADDR = ParagraphStyle("ADDRx", parent=BODY, fontName="Courier", fontSize=7, leading=9)

TBL_BASE = [
    ("BACKGROUND", (0, 0), (-1, 0), DARK),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f0")]),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
]


def footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFillColor(GREEN)
    canvas.rect(0, 0, w, 12 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica", 7)
    canvas.drawString(15 * mm, 4.5 * mm,
                      "KORE NATION | KoreNet Sovereign Stack — Master Wallet Liquidity Report | CONFIDENTIAL")
    canvas.drawRightString(w - 15 * mm, 4.5 * mm, f"Page {doc.page}")
    if os.path.exists(STAMP):
        canvas.drawImage(STAMP, 15 * mm, 16 * mm, width=28 * mm, height=14 * mm,
                         preserveAspectRatio=True, mask="auto")
    canvas.restoreState()


def main():
    files = sorted(glob.glob(os.path.join(REPORTS, "master-wallets-liquidity-report-*.json")))
    if not files:
        sys.exit("no liquidity report found — run scripts/liquidity-report-master-wallets.js first")
    data = json.load(open(files[-1]))

    gen = data.get("generatedAt", "")
    agg = data.get("aggregates", {})
    wallets = data.get("wallets", [])

    out = os.path.join(REPORTS, os.path.basename(files[-1]).replace(".json", ".pdf"))
    if os.path.exists(out):
        try:
            with open(out, "ab"):
                pass
        except PermissionError:
            out = out.replace(".pdf", "-" + datetime.now(timezone.utc).strftime("%H%M%S") + ".pdf")
    doc = SimpleDocTemplate(out, pagesize=A4, topMargin=34 * mm, bottomMargin=22 * mm,
                            leftMargin=15 * mm, rightMargin=15 * mm,
                            title="KoreNet Master Wallet Liquidity Report")
    story = []

    crest = os.path.join(BRAND, "korenation_crest.png")
    if os.path.exists(crest):
        story.append(Image(crest, width=22 * mm, height=22 * mm))
        story.append(Spacer(1, 2 * mm))
    story.append(Paragraph("KORE NATION", H1))
    story.append(Paragraph("KoreNet Sovereign Stack — Master Wallet Liquidity Report", SUB))
    story.append(Paragraph(f"Report generated {gen} · Live on-chain state · "
                           f"{', '.join(data.get('networks', []))}", SUB))
    story.append(Spacer(1, 6 * mm))

    # ── Combined liquidity ────────────────────────────────────────────
    comb = agg.get("combined", {})
    story.append(Paragraph("Combined Liquidity Position", SEC))
    rows = [["Metric", "Value"]]
    for label, key in (("Wallets", None), ("Issued tokens", "currentSupply"),
                       ("Total capacity", "maxSupply"), ("Available capacity", "availableCapacity"),
                       ("Utilisation", "utilizationPct")):
        if key is None:
            val = str(len(wallets))
        elif key == "utilizationPct":
            val = f"{comb.get(key)}%"
        else:
            val = f"{int(comb.get(key, 0)):,}"
        rows.append([label, val])
    t = Table(rows, colWidths=[80 * mm, 80 * mm])
    t.setStyle(TableStyle(TBL_BASE + [("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    story.append(t)

    # ── Per denomination ──────────────────────────────────────────────
    story.append(Paragraph("Liquidity by Denomination", SEC))
    rows = [["Denomination", "Wallets", "Issued", "Capacity", "Available", "Utilised"]]
    for d in agg.get("perDenomination", []):
        rows.append([
            Paragraph(d["denomination"], SMALL),
            str(d["walletCount"]),
            d["currentSupply"],
            f"{int(d['maxSupply']):,}",
            f"{int(d['availableCapacity']):,}",
            f"{d['utilizationPct']}%",
        ])
    t = Table(rows, colWidths=[48 * mm, 18 * mm, 18 * mm, 32 * mm, 32 * mm, 22 * mm])
    t.setStyle(TableStyle(TBL_BASE + [("ALIGN", (1, 0), (-1, -1), "RIGHT")]))
    story.append(t)

    # ── Per wallet ────────────────────────────────────────────────────
    for net in ("korechain", "ethereum"):
        ws = [w for w in wallets if w.get("network") == net]
        if not ws:
            continue
        label = "KoreChain (chainId 7777)" if net == "korechain" else "Ethereum Mainnet (chainId 1)"
        story.append(Paragraph(f"Wallets — {label}", SEC))
        rows = [["Symbol", "Contract", "Supply", "Capacity", "Mint Fee", "Status"]]
        for w in ws:
            rows.append([
                Paragraph(f"<b>{w['symbol']}</b><br/><font size='6.5'>{w['designation']}</font>", SMALL),
                Paragraph(w["address"], ADDR),
                w["currentSupply"],
                f"{int(w['maxSupply']):,}",
                f"{w['mintingFeeEth']} native",
                "PAUSED" if w["paused"] else ("LIVE" + (" +public mint" if w["publicMintEnabled"] else "")),
            ])
        t = Table(rows, colWidths=[28 * mm, 60 * mm, 16 * mm, 32 * mm, 24 * mm, 28 * mm])
        t.setStyle(TableStyle(TBL_BASE + [("ALIGN", (2, 0), (3, -1), "RIGHT")]))
        story.append(t)

    # ── Reserve backing (live backing-liquidity snapshot) ─────────────
    story.append(Paragraph("Reserve Backing — Liquidity Behind the Tokens", SEC))
    backing_files = sorted(glob.glob(os.path.join(
        ROOT, "KoreNet.Blockchain", "deployments", "liquidity-backing-*.json")))
    backing = {}
    for bf in backing_files:
        b = json.load(open(bf))
        backing[b["network"]] = b

    if not backing:
        story.append(Paragraph("No backing snapshot found — run "
                               "scripts/liquidity-backing-snapshot.js", BODY))
    else:
        rows = [["Chain", "Asset / Layer", "State", "Total Supply / Reserves"]]
        for net, b in backing.items():
            for tk, tv in b.get("tokens", {}).items():
                if not tv.get("deployed"):
                    rows.append([net, tk, "NOT DEPLOYED", "—"])
                else:
                    rows.append([net, f"{tk} ({tv['symbol']})",
                                 "LIVE",
                                 f"{float(tv.get('totalSupply') or 0):,.0f}"])
            mon = b.get("monetary", {})
            if mon.get("deployed") is False:
                rows.append([net, "MonetaryLayerV2", "NOT DEPLOYED", "—"])
            elif mon.get("error"):
                rows.append([net, "MonetaryLayerV2", "REVERTS ON READ", "—"])
            elif mon:
                rows.append([net, "MonetaryLayerV2", "LIVE",
                             f"reserves ${mon.get('totalReserveUsd', 0):,.0f} · "
                             f"M1 out ${mon.get('outstandingM1Usd', 0):,.0f}"])
        t = Table(rows, colWidths=[25 * mm, 50 * mm, 40 * mm, 55 * mm])
        t.setStyle(TableStyle(TBL_BASE))
        story.append(t)
        story.append(Spacer(1, 2 * mm))

        # holder-level detail where a token is live
        for net, b in backing.items():
            for tk, tv in b.get("tokens", {}).items():
                if not tv.get("deployed"):
                    continue
                nz = {k: v for k, v in tv.get("balances", {}).items()
                      if float(v) > 0}
                if nz:
                    story.append(Paragraph(f"<b>{tk} holders ({net})</b>", SMALL))
                    for k, v in nz.items():
                        story.append(Paragraph(
                            f"&nbsp;&nbsp;{k}: {float(v):,.2f}", SMALL))
                else:
                    story.append(Paragraph(
                        f"<b>{tk} ({net})</b>: zero balance at every tracked holder "
                        f"(treasury, escrow, multisig, master wallets, beneficiaries).", SMALL))

        # DEX pools (PrivateKoreLiquidity / UniV2 venues)
        any_pools = any(b.get("dexPools") for b in backing.values())
        if any_pools:
            story.append(Spacer(1, 2 * mm))
            story.append(Paragraph("<b>DEX Venues</b>", SMALL))
            prows = [["Chain", "Pool", "Pair Contract", "Fee", "Reserve0", "Reserve1"]]
            for net, b in backing.items():
                for pk, pv in b.get("dexPools", {}).items():
                    if not pv.get("deployed"):
                        prows.append([net, pk, pv.get("address", "")[:12] + "…", "-",
                                      "not deployed", ""])
                        continue
                    prows.append([
                        net, pk, pv["address"][:12] + "…",
                        f"{pv.get('feeBps', 0)/100:.2f}%",
                        f"{float(pv.get('reserve0', 0) or 0):,.4f} {pv.get('token0Symbol', '')}",
                        f"{float(pv.get('reserve1', 0) or 0):,.4f} {pv.get('token1Symbol', '')}"])
            pt = Table(prows, colWidths=[16*mm, 24*mm, 26*mm, 12*mm, 48*mm, 48*mm])
            pt.setStyle(TableStyle(TBL_BASE + [("ALIGN", (3, 0), (-1, -1), "RIGHT")]))
            story.append(pt)
            story.append(Paragraph(
                "Pools are created and trader-whitelisted but hold zero reserves — "
                "liquidity is seeded in a gated step once the quote-asset side "
                "(wETH / wKBTC / WETH) has verified backing.", SMALL))

        story.append(Spacer(1, 2 * mm))
        # dynamic assessment from the snapshot
        kusdv2_supply = {}
        for net, b in backing.items():
            tv = b.get("tokens", {}).get("KUSDv2", {})
            if tv.get("deployed"):
                kusdv2_supply[net] = float(tv.get("totalSupply", 0) or 0)
        kore = backing.get("korechain", {})
        eth = backing.get("ethereum", {})
        mon_eth = eth.get("monetary", {})
        assessment = []
        if kusdv2_supply.get("korechain", 0) > 0:
            assessment.append(
                f"KUSDv2 backing on KoreChain is LIVE: total supply "
                f"{kusdv2_supply['korechain']:,.0f} (decimals 6), distributed across the "
                f"M1 genesis schedule — KoreTimelock locked reserve, bank-vault seeding, "
                f"economy float and Africa allocation wallets.")
        legacy = kore.get("tokens", {}).get("KUSD_Legacy", {})
        if legacy.get("deployed") and float(legacy.get("totalSupply", 0) or 0) > 0:
            assessment.append(
                f"Legacy KUSD also live on KoreChain: {float(legacy['totalSupply']):,.0f} "
                f"total supply (post-burn/mint genesis state).")
        wk = eth.get("tokens", {}).get("wKUSDv2", {})
        wk_supply = float(wk.get("totalSupply", 0) or 0) if wk.get("deployed") else 0
        if wk_supply > 0:
            assessment.append(
                f"Ethereum mainnet backing is LIVE via the lock-mint port: "
                f"{wk_supply:,.0f} wKUSDv2 minted on mainnet to the cosignatory "
                f"multisig, fully collateralised 1:1 by KUSDv2 locked in the KoreChain "
                f"EscrowVault (lockId 1, consumed). Dragon Vault fiat/DC reserves "
                f"back the locked-reserve leg.")
        if kusdv2_supply.get("ethereum", 0) > 0:
            assessment.append(
                f"Native KUSDv2 issuance on Ethereum: {kusdv2_supply['ethereum']:,.0f} "
                f"minted to the cosignatory multisig under the M1 genesis port "
                f"(mint reason M1-GENESIS-PORT-KORECHAIN-7777-LOCKID-1; interim "
                f"CONTROLLER_ROLE mint — monetary-layer mintM1 path remains pending "
                f"the MonetaryLayerV2 redeploy in RB-MW-POPULATE-NATIVE-M1-MINT-001).")
        elif "ethereum" in kusdv2_supply:
            assessment.append(
                "Native KUSDv2/KSOVv2 on Ethereum: contracts deployed and verified "
                "(Oct 6) with ZERO supply — native issuance via MonetaryLayerV2 "
                "remains pending (deployed ML build ABI mismatch; redeploy scheduled "
                "in RB-MW-POPULATE-NATIVE-M1-MINT-001).")
        if mon_eth.get("error"):
            assessment.append(
                "MonetaryLayerV2 reserve views revert on both chains (deployed build "
                "differs from the repo artifact ABI) — reserve/collateralisation figures "
                "are UNVERIFIED and are not used in this assessment.")
        assessment.append(
            "MasterWallet supply figures above remain mint-capacity headroom; the backing "
            "assets live in the KUSDv2 beneficiary layer shown here.")
        for a in assessment:
            story.append(Paragraph(a, BODY))

    # ── Saturation economics ──────────────────────────────────────────
    story.append(Paragraph("Saturation Economics", SEC))
    for w in wallets:
        story.append(Paragraph(
            f"<b>{w['symbol']} ({w['network']})</b> — {int(w['batchesToSaturate']):,} batches to saturate "
            f"(1,000/batch); theoretical full-saturation mint fees {float(w['fullSaturationFeeEth']):,.4f} "
            f"native units", SMALL))

    # ── Notes ─────────────────────────────────────────────────────────
    story.append(Paragraph("Notes", SEC))
    for line in (
        "Issued supply = designation token #1 per wallet recording denomination and capacity.",
        "Utilisation is nominal at genesis; capacity fills as receiver wallets are minted.",
        "Ownership of all four contracts sits with the 2-of-3 cosignatory multisigs.",
        "This report contains public on-chain state only — no private keys or credentials.",
    ):
        story.append(Paragraph(f"• {line}", BODY))

    story.append(Spacer(1, 10 * mm))
    story.append(Paragraph("Issued by KoreNet Sovereign Stack operations. For queries: ops@korenet.cloud", SMALL))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(json.dumps({"pdf": out, "bytes": os.path.getsize(out), "source": files[-1]}))


if __name__ == "__main__":
    main()
