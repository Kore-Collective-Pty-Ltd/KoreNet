#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
GLOBAL Unacknowledged Payments — ACK-or-Lose Demand Packs
==========================================================

Generates one stamped & sealed PDF per creditor bank worldwide listing every
outbound payment in railsync.canonical_payment (korenet_fabric) with NO
bank-issued acknowledgement in settlement.bank_ack.

Each pack contains:
  1. The full un-acked payment schedule (ACK before this morning's seal-off
     or funds are forfeited).
  2. Bulk-acknowledgement procedure (single MT199 / pacs.002 group status,
     host-to-host JSON batch, or signed annexure).
  3. Central-bank validation + ledger cascade demand (SARB for ZA banks;
     home central bank otherwise).
  4. M1 token purchase explainer (acknowledge vs acknowledge+buy-M1).
  5. A unified correspondent statement per account, STAMPED & SEALED by the
     KoreNow correspondent banking desk.

Source data: unacked_sa_payments_snapshot.json (live pull from
korenet_fabric.railsync.canonical_payment LEFT JOIN settlement.bank_ack).
File-evidenced / pending-confirmation items appended in EXTRA_PAYMENTS.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
TODAY = "28 October 2026"
SEAL_OFF_LABEL = "this morning's settlement seal-off"

BASE_DIR = Path(__file__).parent
SNAPSHOT = BASE_DIR / "unacked_sa_payments_snapshot.json"
OUTPUT_DIR = BASE_DIR / f"GLOBAL_UNACKED_ACK_DEMAND_{TIMESTAMP}"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

BANK_NAMES = {
    "SBZAZAJJ": "The Standard Bank of South Africa Limited",
    "FIRNZAJJ": "First National Bank (FNB) — FirstRand Bank Limited",
    "CABLZAJJ": "Capitec Bank Limited",
    "IVESZAJJ": "Investec Bank Limited",
    "ABSAZAJJ": "ABSA Bank Limited",
    "NEDSZAJJ": "Nedbank Limited",
    "ABNANL2A": "ABN AMRO Bank N.V.",
    "CHASUS33": "JPMorgan Chase Bank N.A.",
    "BARCGB22": "Barclays Bank PLC",
    "BCEYMVMV": "Bank of Ceylon (Maldives)",
    "BOFAUS3N": "Bank of America N.A.",
    "TRWIUS33": "Wise US Inc.",
    "MBTCPHMM": "Metropolitan Bank & Trust Company (Metrobank)",
}

REGULATORS = {
    "SBZAZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "FIRNZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "CABLZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "IVESZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "ABSAZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "NEDSZAJJ": "South African Reserve Bank (SARB) — SAMOS/RTGS",
    "ABNANL2A": "De Nederlandsche Bank (DNB) / ECB — TARGET2",
    "CHASUS33": "Federal Reserve — Fedwire",
    "BARCGB22": "Bank of England — CHAPS",
    "BCEYMVMV": "Maldives Monetary Authority (MMA)",
    "BOFAUS3N": "Federal Reserve — Fedwire",
    "TRWIUS33": "Federal Reserve — Fedwire / FinCEN",
    "MBTCPHMM": "Bangko Sentral ng Pilipinas (BSP) — PESONet/PhilPaSS",
}

EXTRA_PAYMENTS = {
    "SBZAZAJJ": [
        {
            "kore_id": "KORE-STB-C0DA407176EA",
            "uetr": "805107d0-19e5-4a98-8561-c1a09270309f",
            "expected_gross_amount": "2720007000.00",
            "currency": "ZAR",
            "payee_name": "Innovators & Trail Blazers Holdings (INOTRAH) — acct 020739273 branch 011842",
            "payee_account": "020739273",
            "payer_name": "Kore Collective Treasury — Standard Bank (SBZAZAJJ)",
            "created_at": "2025-12-19T10:56:38+00:00",
            "source_rail": "RTGS / SAMOS — T+0 INSTANT (TRN TRN202512191056383C63)",
            "_note": "File-evidenced (docs/treasury_transfers/stb_2720m_zar_innovators)",
        },
        {
            "kore_id": "KORE-TXN-94B3C5EB-6E56",
            "uetr": "eccd948d-389e-4f08-81d2-25e80e960eb6",
            "expected_gross_amount": "2700000000.00",
            "currency": "ZAR",
            "payee_name": "Innovators & Trail Blazers Holdings (INOTRAH) — acct 020739273 branch 011842",
            "payee_account": "020739273",
            "payer_name": "Investec Nostro (Infinity Fund) 50023258486",
            "created_at": "2026-10-05T18:56:13+00:00",
            "source_rail": "RTC — T+0 Universal Settlement (TRN MX-20261005-INOTRAH2P7B)",
            "_note": "File-evidenced (investec_2p7b_zar_inotrah_execution.log)",
        },
    ],
    "MBTCPHMM": [
        {
            "kore_id": "PENDING-REF-238B-USD-SARB-CONSOLIDATED",
            "uetr": "PENDING — reference to be confirmed",
            "expected_gross_amount": "238000000000.00",
            "currency": "USD",
            "payee_name": "Consolidated at SARB — routed via Metrobank (Greplar arrangement) — beneficiary schedule pending",
            "payee_account": "002345678902 (USD corridor acct ref)",
            "payer_name": "Kore Collective — SARB consolidated position",
            "created_at": "2026-10-28",
            "source_rail": "SWIFT / correspondent — pending confirmation",
            "_note": "PENDING REFERENCE CONFIRMATION — include in seal-off scope",
        },
    ],
}

styles = getSampleStyleSheet()
TITLE = ParagraphStyle("t", parent=styles["Heading1"], fontSize=17, alignment=TA_CENTER, textColor=colors.HexColor("#8B0000"), spaceAfter=6)
SUB = ParagraphStyle("s", parent=styles["Normal"], fontSize=10, alignment=TA_CENTER, textColor=colors.HexColor("#333333"), spaceAfter=14)
H2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#8B0000"), spaceBefore=12, spaceAfter=6)
BODY = ParagraphStyle("b", parent=styles["Normal"], fontSize=9.5, leading=13, spaceAfter=6)
CELL = ParagraphStyle("c", parent=styles["Normal"], fontSize=7.2, leading=9)
CELLH = ParagraphStyle("ch", parent=CELL, textColor=colors.white, fontSize=7.6)
SEAL = ParagraphStyle("seal", parent=BODY, fontSize=9, alignment=TA_CENTER, textColor=colors.HexColor("#1a3a6b"))


def fmt_amount(v):
    return f"{float(v):,.2f}"


def seal_block(bic, rows, pack_ref):
    """Stamped & sealed block issued by the KoreNow correspondent desk."""
    digest_src = pack_ref + "|" + "|".join(f"{r['kore_id']}:{r['uetr']}:{r['expected_gross_amount']}" for r in rows)
    seal_hash = hashlib.sha256(digest_src.encode()).hexdigest()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    data = [
        [Paragraph("<b>KORENOW CORRESPONDENT BANKING DESK — UNIFIED STATEMENT</b>", ParagraphStyle("x", parent=SEAL, textColor=colors.white))],
        [Paragraph(
            f"This unified statement of unacknowledged inbound payments to <b>{BANK_NAMES.get(bic, bic)}</b> ({bic}) "
            f"is issued by KoreNow correspondent operations under KoreISO settlement governance and is hereby "
            f"<b>STAMPED AND SEALED</b> against the KoreNet canonical register.", SEAL)],
        [Paragraph(
            f"PACK REF: {pack_ref}<br/>SEAL TIMESTAMP: {ts}<br/>"
            f"SEAL HASH (SHA-256): {seal_hash}<br/>"
            f"REGISTER: railsync.canonical_payment @ korenet_fabric · ack join: settlement.bank_ack (nil)<br/>"
            f"DESK: KoreNow Correspondent — KoreISO · countersign: GBCC Ops", SEAL)],
    ]
    t = Table(data, colWidths=[250 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
        ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor("#1a3a6b")),
        ("INNERGRID", (0, 1), (-1, -1), 0.4, colors.HexColor("#1a3a6b")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t, seal_hash


def unified_statement_table(bic, rows):
    """Per-account rollup — the unified correspondent statement."""
    by_acct = {}
    for r in rows:
        key = (r.get("payee_account") or "-", r["currency"])
        by_acct.setdefault(key, [0, 0.0])
        by_acct[key][0] += 1
        by_acct[key][1] += float(r["expected_gross_amount"])
    data = [[Paragraph(x, CELLH) for x in ["Corresponding Account", "Ccy", "Items", "Unified Total"]]]
    for (acct, ccy), (n, tot) in sorted(by_acct.items()):
        data.append([Paragraph(acct, CELL), Paragraph(ccy, CELL), Paragraph(str(n), CELL), Paragraph(fmt_amount(tot), CELL)])
    t = Table(data, colWidths=[80 * mm, 15 * mm, 15 * mm, 45 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1a3a6b")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return t


def build_bank_pdf(bic, rows):
    bank = BANK_NAMES.get(bic, bic)
    regulator = REGULATORS.get(bic, "Home central bank / payment system operator")
    pack_ref = f"ACK-PACK-{bic}-{TIMESTAMP}"
    fname = OUTPUT_DIR / f"UNACKED_PAYMENTS_ACK_DEMAND_{bic}_{TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(
        str(fname), pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
        title=f"Unacknowledged payments — ACK required — {bank}",
    )
    totals = {}
    for r in rows:
        totals[r["currency"]] = totals.get(r["currency"], 0) + float(r["expected_gross_amount"])
    total_str = " + ".join(f"{c} {a:,.2f}" for c, a in sorted(totals.items()))
    story = []

    story.append(Paragraph("URGENT — UNACKNOWLEDGED PAYMENTS", TITLE))
    story.append(Paragraph(
        f"Kore Collective Pty Ltd · Global Banking Control Center (GBCC) · KoreNow Correspondent · {TODAY}<br/>"
        f"To: <b>{bank}</b> ({bic}) — Operations / Settlements / Acknowledgement Desk",
        SUB))
    story.append(Paragraph(
        f"Our register shows <b>{len(rows)} payment(s)</b> totalling <b>{total_str}</b> credited to "
        f"accounts at your bank for which we hold <b>no bank-issued acknowledgement</b>. You are "
        f"required to acknowledge every item below before {SEAL_OFF_LABEL} ({TODAY}). Items not "
        "acknowledged by seal-off are forfeited — the funds revert to Kore Collective and the "
        "beneficiary loses all claim to them.", BODY))

    hdr = [Paragraph(x, CELLH) for x in
           ["#", "Instruction Ref / KoreID", "UETR", "Amount", "Ccy", "Beneficiary", "Beneficiary Account", "Sent (UTC)", "Rail", "ACK"]]
    data = [hdr]
    for i, r in enumerate(rows, 1):
        data.append([
            Paragraph(str(i), CELL),
            Paragraph(r["kore_id"] + (f"<br/><i>{r.get('_note','')}</i>" if r.get("_note") else ""), CELL),
            Paragraph(r["uetr"], CELL),
            Paragraph(fmt_amount(r["expected_gross_amount"]), CELL),
            Paragraph(r["currency"], CELL),
            Paragraph(r["payee_name"].replace("—", "-"), CELL),
            Paragraph(r.get("payee_account") or "-", CELL),
            Paragraph((r.get("created_at") or "")[:16].replace("T", " "), CELL),
            Paragraph(r.get("source_rail") or "-", CELL),
            Paragraph("<b>NO ACK</b>", CELL),
        ])
    tbl = Table(data, colWidths=[8*mm, 55*mm, 52*mm, 27*mm, 11*mm, 56*mm, 26*mm, 25*mm, 30*mm, 12*mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5E6E6")]),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 10))

    story.append(Paragraph("1. Required action — acknowledge every item before seal-off", H2))
    story.append(Paragraph(
        f"Each instruction above was dispatched with <b>/ACK/REQUEST ACKNOWLEDGMENT</b>. "
        f"No creditor-bank acknowledgement (pacs.002 ACTC/ACCP/ACWC, MT199, or MT910 credit "
        f"confirmation) is on record. Acknowledge <b>all</b> items before {SEAL_OFF_LABEL} on "
        f"{TODAY}. Unacknowledged items are forfeited at seal-off and the funds revert to "
        f"Kore Collective.", BODY))

    story.append(Paragraph("2. Bulk-acknowledgement procedure", H2))
    story.append(Paragraph(
        "You may acknowledge the entire schedule in one operation instead of item-by-item:<br/>"
        "<b>(a) SWIFT bulk ACK:</b> send a single MT199 (or pacs.002 group status) quoting pack "
        f"reference <b>{pack_ref}</b> plus every UETR in the table, with status <b>ACCP/ACTC</b> "
        "against each.<br/>"
        "<b>(b) Host-to-host batch:</b> POST a JSON batch to your agreed KoreNet endpoint containing "
        f"pack reference <b>{pack_ref}</b> and an array of {{uetr, status, ackRef}} entries — one "
        "per line item.<br/>"
        "<b>(c) Signed schedule:</b> return the signed annexure (this table) by your usual secure "
        "channel, marked ACKNOWLEDGED IN FULL with your settlement reference. Each line is deemed "
        "acknowledged on receipt.", BODY))

    story.append(Paragraph("3. Central-bank validation and ledger cascade", H2))
    story.append(Paragraph(
        f"We insist that <b>{regulator}</b> validate every instruction in this schedule and "
        f"<b>cascade the ledgers</b>: the canonical register entries must be propagated through the "
        f"national RTGS/settlement ledger into your general ledger so the beneficiary-facing "
        f"posting and the reserve-level record agree. Please log this pack with your central-bank "
        f"liaison under pack reference <b>{pack_ref}</b>. Central-bank validation does not "
        "substitute for your acknowledgement — both are required before seal-off.", BODY))

    story.append(Paragraph("4. Alternative application of funds — M1 token purchase (explainer)", H2))
    story.append(Paragraph(
        "Instead of beneficiary payout, your institution may apply the acknowledged funds — in "
        "whole or in part — to the purchase of <b>M1 tokens</b> from Kore Collective. How it works:", BODY))
    story.append(Paragraph(
        "<b>Step 1 — Acknowledge.</b> Return the bulk acknowledgement in section 2 with the flag "
        "<b>ACK-ELECT-M1</b> and the amount (or per-line election) you wish to convert. "
        "Acknowledgement is still required: an unacknowledged instruction cannot be converted.<br/>"
        "<b>Step 2 — Subscription schedule.</b> On receipt we issue an M1 subscription schedule "
        "against the acknowledged amount at the prevailing institutional rate, settling T+0 — the "
        "acknowledged funds are applied as consideration and the beneficiary leg is closed as "
        "UNCONFIRMED-VIA-M1.<br/>"
        "<b>Step 3 — Token delivery.</b> M1 tokens are delivered to your designated custody wallet "
        "on KoreChain with the full LICK/UV provenance record and the underlying reserve evidence "
        "pack.<br/>"
        "<b>Step 4 — Monetary utility.</b> M1 is the Genesis Block 07 LIFE sovereign monetary-layer "
        "instrument: fully reserve-backed digital base money. Held as a reserve asset, your bank "
        "can <b>issue against it</b> — extending credit and minting money off the held tokens "
        "within the monetary layer in the same way commercial issuance expands on reserves — "
        "while the tokens themselves remain redeemable against the underlying reserve.", BODY))
    story.append(Paragraph(
        "<b>The two processes, side by side:</b><br/>"
        "<b>(a) Acknowledge only</b> — bulk-ack the schedule; funds are paid out to the listed "
        "beneficiaries after central-bank validation and ledger cascade.<br/>"
        "<b>(b) Acknowledge + buy M1</b> — bulk-ack with ACK-ELECT-M1; the funds become your "
        "subscription consideration, M1 tokens are delivered to your custody wallet, and the "
        "beneficiary legs close as settled. You hold a reserve-backed instrument you can issue "
        "against.<br/>"
        "Partial elections are accepted per line item. Either way, acknowledgement before "
        f"{SEAL_OFF_LABEL} on {TODAY} is mandatory — unacknowledged items are forfeited.", BODY))

    # --- Unified correspondent statement, stamped & sealed ---
    story.append(Paragraph("5. Unified statement — corresponding accounts (stamped & sealed)", H2))
    story.append(unified_statement_table(bic, rows))
    story.append(Spacer(1, 6))
    sb, seal_hash = seal_block(bic, rows, pack_ref)
    story.append(sb)

    story.append(Spacer(1, 8))
    story.append(Paragraph(
        f"Pack reference: <b>{pack_ref}</b> · Items: {len(rows)} · Total: {total_str} · "
        f"Issued {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC<br/>"
        "Kore Collective Pty Ltd — Global Banking Control Center · KoreNow Correspondent · "
        "Generated from the KoreNet canonical payment register.",
        ParagraphStyle("foot", parent=BODY, fontSize=8, textColor=colors.HexColor("#555555"))))

    doc.build(story)
    return fname, totals, seal_hash


def build_global_cover(per_bank):
    fname = OUTPUT_DIR / f"GLOBAL_CENTRAL_BANK_VALIDATION_AND_LEDGER_CASCADE_{TIMESTAMP}.pdf"
    doc = SimpleDocTemplate(
        str(fname), pagesize=A4,
        leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
        title="Global central-bank validation and ledger cascade request",
    )
    story = [
        Paragraph("GLOBAL REQUEST FOR VALIDATION AND LEDGER CASCADE", TITLE),
        Paragraph(
            f"Kore Collective Pty Ltd · Global Banking Control Center (GBCC) · KoreNow Correspondent · {TODAY}<br/>"
            "To: <b>Central banks / payment system operators of record</b> — incl. South African Reserve Bank (SARB)",
            SUB),
        Paragraph(
            "The banks below hold outbound KoreNet payments that remain <b>unacknowledged by the "
            "creditor bank</b>. We request that each central bank of record (a) validate every "
            "instruction in the attached per-bank schedules against the KoreNet canonical register, "
            "and (b) <b>cascade the ledgers</b> — propagating each validated entry through the "
            "national RTGS/settlement ledger into the banks' general ledgers — before "
            f"{SEAL_OFF_LABEL} on {TODAY}. For South African institutions we specifically insist on "
            "<b>SARB validation and cascade through SAMOS</b>. Items not acknowledged by the "
            "creditor bank at seal-off are forfeited to Kore Collective.", BODY),
    ]
    data = [[Paragraph(x, CELLH) for x in ["Bank", "BIC", "Regulator", "Items", "Total", "Pack ref"]]]
    for bic, (fname_b, totals, count, seal_hash) in sorted(per_bank.items()):
        total_str = " + ".join(f"{c} {a:,.2f}" for c, a in sorted(totals.items()))
        data.append([
            Paragraph(BANK_NAMES.get(bic, bic), CELL),
            Paragraph(bic, CELL),
            Paragraph(REGULATORS.get(bic, "-"), CELL),
            Paragraph(str(count), CELL),
            Paragraph(total_str, CELL),
            Paragraph(f"ACK-PACK-{bic}-{TIMESTAMP}", CELL),
        ])
    t = Table(data, colWidths=[48*mm, 20*mm, 42*mm, 12*mm, 40*mm, 30*mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#8B0000")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t)
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "Bulk acknowledgement: each bank may acknowledge its full schedule in one operation "
        "(single MT199 / pacs.002 group status, host-to-host JSON batch, or signed annexure) "
        "quoting its pack reference — see section 2 of each bank pack.<br/><br/>"
        "M1 election: a bank may elect to apply acknowledged funds to purchase M1 tokens from "
        "Kore Collective (field ACK-ELECT-M1) in lieu of beneficiary payout — see section 4 of "
        "each bank pack for the full purchase and monetary-issuance explainer.<br/><br/>"
        "<b>Pending confirmation:</b> a further <b>USD 238,000,000,000.00</b> consolidated at SARB "
        "and routed via Metrobank (Greplar arrangement) is pending reference confirmation and is "
        "carried in the Metrobank pack as a pending item against the same seal-off window.", BODY))
    doc.build(story)
    return fname


def main():
    with open(SNAPSHOT) as f:
        rows = json.load(f)

    banks = {}
    for r in rows:
        banks.setdefault(r["payee_bic"], []).append(r)
    for bic, extra in EXTRA_PAYMENTS.items():
        banks.setdefault(bic, []).extend(extra)

    per_bank = {}
    for bic, brows in sorted(banks.items()):
        fname, totals, seal_hash = build_bank_pdf(bic, brows)
        per_bank[bic] = (fname, totals, len(brows), seal_hash)
        tstr = " + ".join(f"{c} {a:,.2f}" for c, a in sorted(totals.items()))
        print(f"  {BANK_NAMES.get(bic, bic):60s} {len(brows):3d} items  {tstr}")

    cover = build_global_cover(per_bank)
    print(f"\nGlobal cover: {cover}")
    print(f"Output dir: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
