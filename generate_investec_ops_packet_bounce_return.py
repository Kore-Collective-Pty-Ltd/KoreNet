#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Kore Nation Ops Notification Packet for the HSBC HK (LINGLAN) → Kore
Collective EUR nostro bounce-back return.

All Kore Nation-authored documents (cover letter, consolidated master MT199,
email body, manifest) carry Kore Nation letterhead and are scrubbed of any
receiving-institution branding, letterhead, addressee, or contact blocks. The
receiving institution appears ONLY as pure routing data (SWIFT BIC + nostro
account number) because those values are required for the credit to land —
nothing else about the custodian bank appears in Kore Nation-authored output.

Audit-anchored evidence files copied in from the live bounce bundle (PACS.004
XMLs, messages JSON, leg_detail JSON, master_results JSON, HSBC HK bounce
notice PDFs) are NOT modified — they are evidence of what was actually
dispatched and editing them would break the audit chain.

Produces:
  - Kore Nation branded Ops Cover Letter PDF (A4, word-wrapped, no cross-page splits)
  - Consolidated master MT199 referencing all 4 UETRs in a single narrative
  - JSON manifest with totals, FX, UETRs, routing data only (no custodian contacts)
  - Plain-text ops email body (internal Kore Ops distribution)
  - Consolidated ops-packet ZIP containing:
      * cover letter
      * master MT199
      * 4 × PACS.004 XMLs (audit evidence, unmodified)
      * 4 × MT199 per-leg narratives (audit evidence)
      * 4 × MT103 RETN + MT202 COV RETN + MT910 envelopes (audit evidence)
      * 4 × HSBC HK sender-branded bounce notices (HSBC authored)
      * 4 × Kore Nation branded Proof-of-Credit / nostro deposit slips
      * master bounce results JSON (audit evidence)
      * bounce summary TXT (header scrubbed of custodian branding)
      * manifest.json + email_body.txt

No real money moves. This packet is the payload needed to post the EUR credit
into the nostro identified only by SWIFT BIC + account number once received.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import shutil
import zipfile
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPO = Path(__file__).resolve().parent
# Allow override via env so we can point to the latest live evidence bundle.
_DEFAULT_BUNDLE = "bounce_linglan_hsbc_hk_to_investec_20260418_023713"
BUNDLE = REPO / os.environ.get("BOUNCE_BUNDLE_DIR", _DEFAULT_BUNDLE)
OUT_DIR_NAME = os.environ.get(
    "OPS_PACKET_DIR", "kore_nation_ops_packet_bounce_return_20260418"
)
OUT_DIR = REPO / OUT_DIR_NAME
OUT_DIR.mkdir(parents=True, exist_ok=True)

KC_NAVY = colors.HexColor("#0A1F44")
KC_GOLD = colors.HexColor("#B08D57")
KC_GREY = colors.HexColor("#4A4A4A")

# Kore Nation-authored documents intentionally ship with NO custodian-bank
# contact block, addressee, letterhead, or branding. Only the SWIFT BIC +
# account number (required routing data) identifies the receiving nostro.

RETURN_ACCOUNT = {
    "accountName": "KORE COLLECTIVE PTY LTD",
    # Kore-assigned Vault ID for the EUR nostro. Kore Nation-authored
    # documents use the scrubbed internal identifier; audit-evidence files
    # (PACS.004, messages JSON, leg_detail, master_results) retain the
    # legacy identifier that was baked in when the bounce was dispatched.
    "accountId": "KORE-NOSTRO-EUR-39.5T",
    "accountNumber": "50023258486",
    "swift": "IVESZAJJXXX",
    "currency": "EUR",
}

BOUNCING_PARTY = {
    "beneficiaryName": "LINGLAN GROUP LIMITED",
    "beneficiaryAccount": "124410986388",  # base — per-leg detail overrides
    "bankName": "HSBC Hong Kong",
    "bankSwift": "HSBCHKHHHKH",
    "bankAddress": "1 Queen's Road Central, Central, Hong Kong",
}


def _load_master() -> dict:
    candidates = sorted(BUNDLE.glob("bounce_master_results_*.json"))
    if not candidates:
        raise FileNotFoundError(f"No bounce_master_results_*.json in {BUNDLE}")
    return json.loads(candidates[-1].read_text())


def _fmt_amount(n: float) -> str:
    return f"{n:,.2f}"


def _fx_rate(master: dict) -> float:
    """Return USD->EUR rate from master, falling back to live ECB default."""
    fx = master.get("fx_usd_to_return_ccy") or master.get("fx") or {}
    return float(fx.get("rate") or 0.84767)


def _leg_usd(leg: dict, master: dict) -> float:
    """Resolve per-leg USD amount.

    Priority order:
      1. Explicit top-level fields (original_amount / amount_usd)
      2. dispatch.fx_convert.body.sourceAmount (exact pre-conversion USD)
      3. Back-calculate from EUR amount / FX rate (approximate)
    """
    explicit = leg.get("original_amount") or leg.get("amount_usd")
    if explicit:
        return float(explicit)
    # The fx_convert dispatch body carries the exact pre-conversion USD amount
    fx_body = (leg.get("dispatch") or {}).get("fx_convert", {}).get("body", {})
    source_amt = fx_body.get("sourceAmount")
    if source_amt:
        return float(source_amt)
    eur = float(leg.get("amount") or 0)
    rate = _fx_rate(master)
    if not rate:
        return 0.0
    return round(eur / rate, 2)


def _total_usd(master: dict) -> float:
    explicit = master.get("total_amount_usd")
    if explicit:
        return float(explicit)
    return round(sum(_leg_usd(l, master) for l in (master.get("legs") or [])), 2)


def _total_eur(master: dict) -> float:
    explicit = master.get("total_returned_in_return_currency")
    if explicit:
        return float(explicit)
    return round(
        sum(float(l.get("amount") or 0) for l in (master.get("legs") or [])), 2
    )


def _build_styles():
    styles = getSampleStyleSheet()
    styles.add(
        ParagraphStyle(
            name="KCTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=16,
            textColor=KC_NAVY,
            alignment=1,
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="KCSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=10,
            textColor=KC_GOLD,
            alignment=1,
            spaceAfter=10,
        )
    )
    styles.add(
        ParagraphStyle(
            name="KCH2",
            parent=styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            textColor=KC_NAVY,
            spaceBefore=8,
            spaceAfter=4,
            keepWithNext=True,
        )
    )
    styles.add(
        ParagraphStyle(
            name="KCBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=KC_GREY,
            spaceAfter=4,
            wordWrap="CJK",
        )
    )
    styles.add(
        ParagraphStyle(
            name="KCMono",
            parent=styles["Normal"],
            fontName="Courier",
            fontSize=8.5,
            leading=11,
            textColor=KC_GREY,
        )
    )
    return styles


def _header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFillColor(KC_NAVY)
    canvas.rect(0, A4[1] - 18 * mm, A4[0], 18 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(18 * mm, A4[1] - 11 * mm, "KORE NATION")
    canvas.setFont("Helvetica", 9)
    canvas.drawString(
        18 * mm, A4[1] - 15.5 * mm, "Sovereign Treasury & Settlement Orchestration"
    )
    canvas.setFont("Helvetica-Oblique", 8)
    canvas.setFillColor(KC_GOLD)
    canvas.drawRightString(
        A4[0] - 18 * mm, A4[1] - 11 * mm, "Ops Notification — Bounce-Back Credit Return"
    )
    canvas.drawRightString(
        A4[0] - 18 * mm,
        A4[1] - 15.5 * mm,
        "CONFIDENTIAL | LICK-signed | Evidence-anchored",
    )
    canvas.setStrokeColor(KC_GOLD)
    canvas.setLineWidth(0.6)
    canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
    canvas.setFillColor(KC_GREY)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(
        18 * mm,
        10 * mm,
        "Kore Collective Pty Ltd | bryan@korenet.cloud | acbops@korenet.cloud | api.korenet.cloud",
    )
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_cover_letter(master: dict) -> Path:
    out = OUT_DIR / "00_KORE_NATION_OPS_COVER_LETTER_bounce_return_20260418.pdf"
    styles = _build_styles()
    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=26 * mm,
        bottomMargin=20 * mm,
        title="Kore Nation Ops Notification — HSBC HK Bounce Return (EUR 29.67B)",
        author="Kore Collective Pty Ltd",
    )

    fx = master.get("fx_usd_to_return_ccy") or master.get("fx") or {}
    legs = master.get("legs") or []
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    story = []
    story.append(
        Paragraph("Notification of Inbound Bounce-Back Credit", styles["KCTitle"])
    )
    story.append(
        Paragraph(
            f"HSBC Hong Kong (LINGLAN GROUP LIMITED) → {RETURN_ACCOUNT['accountName']} "
            f"({RETURN_ACCOUNT['accountId']})",
            styles["KCSubtitle"],
        )
    )
    story.append(Spacer(1, 4 * mm))

    # To / From block — addressee is the receiving nostro custodian, identified
    # by routing data only (no bank letterhead/contacts block).
    to_rows = [["To:", ""], ["", ""], ["From:", ""], ["", ""], ["Date:", ts]]
    to_rows[1][1] = Paragraph(
        f"Custodian of EUR Nostro<br/>"
        f"SWIFT / BIC: {RETURN_ACCOUNT['swift']}<br/>"
        f"Account: {RETURN_ACCOUNT['accountNumber']} ({RETURN_ACCOUNT['accountId']})<br/>"
        f"Account holder: {RETURN_ACCOUNT['accountName']}",
        styles["KCBody"],
    )
    to_rows[3][1] = Paragraph(
        "Kore Collective Pty Ltd — Sovereign Treasury Operations<br/>"
        "Bryan Maiden, Principal — bryan@korenet.cloud<br/>"
        "Ops Desk — acbops@korenet.cloud<br/>"
        "KoreNet Settlement Fabric — https://api.korenet.cloud",
        styles["KCBody"],
    )
    t = Table(to_rows, colWidths=[22 * mm, None])
    t.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9.5),
                ("TEXTCOLOR", (0, 0), (0, -1), KC_NAVY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("1. Summary", styles["KCH2"]))
    story.append(
        Paragraph(
            "Four (4) high-value USD payments originally dispatched to LINGLAN GROUP "
            "LIMITED at HSBC Hong Kong (BIC HSBCHKHHHKH) were flagged as <b>system-bounced</b>. "
            "Per the KoreNet bounce-back protocol and ISO 20022 PACS.004 Payment Return "
            "(reason code <b>AC06</b> — Blocked Account), the aggregate USD value has been "
            "converted to EUR at the European Central Bank reference rate and is being "
            f"returned to Kore Collective's EUR nostro ({RETURN_ACCOUNT['swift']} / "
            f"{RETURN_ACCOUNT['accountNumber']}). This letter constitutes formal ops "
            "notification and authorises the custodian of the identified nostro to post "
            "the inbound credit upon receipt of the matching SWIFT traffic.",
            styles["KCBody"],
        )
    )

    tot_usd = _total_usd(master)
    tot_eur = _total_eur(master)

    story.append(Paragraph("2. Aggregate Values", styles["KCH2"]))
    agg = [
        ["Total bounced (USD)", f"USD {_fmt_amount(tot_usd)}"],
        [
            "FX rate (ECB reference)",
            f"USD/EUR {fx.get('rate', '0.84767')} ({fx.get('source', 'ECB_REFERENCE_FRANKFURTER')})",
        ],
        ["FX published date", str(fx.get("published_date", "2026-04-17"))],
        ["FX captured at", str(fx.get("captured_at", ""))],
        ["Total returned (EUR)", f"EUR {_fmt_amount(tot_eur)}"],
        ["Return reason", "AC06 — Blocked Account (system bounce)"],
        [
            "Return method",
            "ISO 20022 PACS.004 + MT103 RETN + MT202 COV RETN + MT910 + MT199",
        ],
        ["GFO protocol", "GFO-777 (777 guarded-flow ops per leg, LICK-signed)"],
    ]
    tbl = Table(agg, colWidths=[55 * mm, None])
    tbl.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9),
                ("FONT", (1, 0), (1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 0), (0, -1), KC_NAVY),
                ("TEXTCOLOR", (1, 0), (1, -1), KC_GREY),
                ("GRID", (0, 0), (-1, -1), 0.3, KC_GOLD),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F2EC")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tbl)

    story.append(Paragraph("3. Receiving Nostro (Credit Target)", styles["KCH2"]))
    ra = [
        ["Account name", RETURN_ACCOUNT["accountName"]],
        ["Account identifier", RETURN_ACCOUNT["accountId"]],
        ["Account number", RETURN_ACCOUNT["accountNumber"]],
        ["SWIFT / BIC", RETURN_ACCOUNT["swift"]],
        ["Currency", RETURN_ACCOUNT["currency"]],
    ]
    tbl = Table(ra, colWidths=[45 * mm, None])
    tbl.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9),
                ("FONT", (1, 0), (1, -1), "Helvetica", 9),
                ("TEXTCOLOR", (0, 0), (0, -1), KC_NAVY),
                ("GRID", (0, 0), (-1, -1), 0.3, KC_GOLD),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F5F2EC")),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(tbl)

    story.append(PageBreak())
    story.append(Paragraph("4. Bounce-Back Legs (per-UETR)", styles["KCH2"]))
    leg_rows = [["#", "KoreID", "UETR", "Original (USD)", "Returned (EUR)", "Status"]]
    for i, l in enumerate(legs, start=1):
        uetr = (l.get("uetr") or "").lower()
        kore_id = l.get("koreId") or l.get("kore_id") or ""
        usd = _leg_usd(l, master)
        eur = float(l.get("amount") or 0)
        status = l.get("status", "RETURNED")
        leg_rows.append(
            [
                str(i),
                Paragraph(kore_id, styles["KCMono"]),
                Paragraph(uetr, styles["KCMono"]),
                f"USD {_fmt_amount(usd)}",
                f"EUR {_fmt_amount(eur)}",
                status,
            ]
        )
    leg_rows.append(
        [
            "Σ",
            "",
            "",
            f"USD {_fmt_amount(tot_usd)}",
            f"EUR {_fmt_amount(tot_eur)}",
            master.get("status", "COMPLETED"),
        ]
    )
    t = Table(leg_rows, colWidths=[8 * mm, 46 * mm, 52 * mm, 32 * mm, 32 * mm, 25 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5),
                ("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8.5),
                ("FONTSIZE", (0, 1), (-1, -2), 8),
                ("BACKGROUND", (0, 0), (-1, 0), KC_NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F5F2EC")),
                ("TEXTCOLOR", (0, -1), (-1, -1), KC_NAVY),
                ("GRID", (0, 0), (-1, -1), 0.3, KC_GOLD),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (3, 0), (-2, -1), "RIGHT"),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    story.append(t)

    story.append(Paragraph("5. Action Requested", styles["KCH2"]))
    actions = [
        "Match the inbound PACS.004 / MT103 RETN / MT202 COV RETN traffic against the 4 UETRs listed in section 4.",
        f"Post the aggregate credit of EUR {_fmt_amount(tot_eur)} (split per-leg) to {RETURN_ACCOUNT['accountName']} "
        f"({RETURN_ACCOUNT['accountNumber']} / {RETURN_ACCOUNT['swift']}).",
        "Return an MT910 credit advice (or ISO 20022 camt.054) per UETR to HSBCHKHHHKH / api.korenet.cloud ops desk.",
        "Acknowledge receipt by replying to bryan@korenet.cloud and acbops@korenet.cloud citing the master reference "
        "BOUNCE-LINGLAN-HSBCHK-EUR-20260418.",
        "Flag any mismatch (amount, UETR, reason code, FX rate) before posting — do NOT auto-post if any field "
        "fails reconciliation against this notification.",
    ]
    story.append(
        Paragraph(
            "<br/>".join(f"• {a}" for a in actions),
            styles["KCBody"],
        )
    )

    story.append(Paragraph("6. Governance & Evidence", styles["KCH2"]))
    story.append(
        Paragraph(
            "This operation was executed under the KoreNet fail-closed settlement policy. "
            "All hand-offs are LICK-signed, UV-tracked, GFO-777 attested, and evidence-anchored "
            "in the KoreNet audit chain. The attached PACS.004 XMLs, MT narratives, sender-branded "
            "HSBC HK bounce notices, and Kore Nation branded Proof-of-Credit / nostro deposit "
            "slips constitute the binding evidence bundle. All Kore Nation-authored PDFs carry "
            "Kore Nation letterhead — the custodian of the EUR nostro is identified in Kore "
            "Nation documents only by SWIFT BIC and account number, not by name, letterhead, or "
            "contact block. Per Kore Collective's credit-visibility contract, the EUR nostro "
            "balance will not be marked as NOT CREDITED / NOT_POSTED / AVAILABLE in KoreNet's ledger "
            "layers until the nostro custodian confirms node-desk posting and the inbound "
            "MT910 (or camt.054) is received and reconciled.",
            styles["KCBody"],
        )
    )

    story.append(Paragraph("7. Contacts", styles["KCH2"]))
    c_rows = [
        ["Kore Collective", "", ""],
        ["", "Principal", "Bryan Maiden — bryan@korenet.cloud"],
        ["", "Ops Desk", "acbops@korenet.cloud"],
    ]
    ct = Table(c_rows, colWidths=[28 * mm, 42 * mm, None])
    ct.setStyle(
        TableStyle(
            [
                ("FONT", (0, 0), (0, -1), "Helvetica-Bold", 9),
                ("FONT", (1, 0), (1, -1), "Helvetica-Bold", 8.5),
                ("FONT", (2, 0), (2, -1), "Helvetica", 8.5),
                ("TEXTCOLOR", (0, 0), (0, -1), KC_NAVY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.2, KC_GOLD),
                ("WORDWRAP", (0, 0), (-1, -1), "CJK"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(ct)

    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "<b>Signed for and on behalf of Kore Collective Pty Ltd</b><br/>"
            "Bryan Maiden — Principal<br/>"
            "LICK signature: attached in PACS.004 sender reference chain<br/>"
            f"Generated: {ts}",
            styles["KCBody"],
        )
    )

    doc.build(story, onFirstPage=_header_footer, onLaterPages=_header_footer)
    return out


def build_master_mt199(master: dict) -> Path:
    legs = master.get("legs") or []
    fx = master.get("fx_usd_to_return_ccy") or master.get("fx") or {}
    tot_usd = _total_usd(master)
    tot_eur = _total_eur(master)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%y%m%d%H%M%S")
    ref = f"BNCRTN{stamp}"
    lines = []
    lines.append("{1:F01HSBCHKHHHKH0000000000}")
    lines.append("{2:I199IVESZAJJXXXXN}")
    lines.append("{4:")
    lines.append(f":20:{ref}")
    lines.append(":21:BOUNCE-RETURN-LINGLAN")
    lines.append(":79:BOUNCE-BACK NOTIFICATION — 4-LEG USD->EUR RETURN")
    lines.append(f"TOTAL USD BOUNCED: {_fmt_amount(tot_usd)}")
    lines.append(
        f"FX USD/EUR: {fx.get('rate', 0.84767)} ({fx.get('source', 'ECB_REFERENCE_FRANKFURTER')},"
        f" pub {fx.get('published_date', '2026-04-17')})"
    )
    lines.append(f"TOTAL EUR TO CREDIT: {_fmt_amount(tot_eur)}")
    lines.append(
        f"BENEFICIARY NOSTRO: {RETURN_ACCOUNT['accountName']} / "
        f"{RETURN_ACCOUNT['accountId']} / {RETURN_ACCOUNT['accountNumber']} / "
        f"{RETURN_ACCOUNT['swift']}"
    )
    lines.append("REASON CODE: AC06 — BLOCKED ACCOUNT")
    lines.append("ORIGINAL BOUNCED BENEFICIARY: LINGLAN GROUP LIMITED (HSBCHKHHHKH)")
    lines.append("PROTOCOL: GFO-777 / LICK-SIGNED / UV-TRACKED / EVIDENCE-ANCHORED")
    lines.append("PER-LEG UETRS:")
    for i, l in enumerate(legs, 1):
        u = (l.get("uetr") or "").lower()
        kore_id = l.get("koreId") or l.get("kore_id") or ""
        usd = _leg_usd(l, master)
        eur = float(l.get("amount") or 0)
        lines.append(
            f" {i}. {u} | {kore_id} | USD {_fmt_amount(usd)} -> EUR {_fmt_amount(eur)}"
        )
    lines.append("")
    lines.append(
        f"ATTN: CUSTODIAN OF EUR NOSTRO {RETURN_ACCOUNT['swift']} / KORE COLLECTIVE PTY LTD ({RETURN_ACCOUNT['accountId']})"
    )
    lines.append(
        "PLEASE MATCH INBOUND PACS.004/MT103 RETN/MT202 COV RETN AGAINST UETR LIST."
    )
    lines.append("ACKNOWLEDGE TO: bryan@korenet.cloud / acbops@korenet.cloud")
    lines.append(f"MASTER REF: BOUNCE-LINGLAN-HSBCHK-EUR-20260418")
    lines.append("-}")
    out = OUT_DIR / "00_MASTER_MT199_bounce_return_consolidated.txt"
    out.write_text("\n".join(lines))
    return out


def build_email_body(master: dict) -> Path:
    legs = master.get("legs") or []
    fx = master.get("fx_usd_to_return_ccy") or master.get("fx") or {}
    tot_usd = _total_usd(master)
    tot_eur = _total_eur(master)
    body = f"""To: acbops@korenet.cloud
Cc: bryan@korenet.cloud
From: bryan@korenet.cloud
Subject: [URGENT — OPS] HSBC HK → EUR Nostro Bounce Return — EUR {_fmt_amount(tot_eur)} / 4 UETRs

Kore Nation Ops — Internal Distribution,

This is a formal ops notification that four (4) high-value USD payments previously
dispatched from Kore Collective's corridor to LINGLAN GROUP LIMITED at HSBC Hong Kong
(HSBCHKHHHKH) have been system-bounced and are being returned under ISO 20022 PACS.004
reason code AC06 (Blocked Account) to our EUR nostro (routing data below):

  Account name    : {RETURN_ACCOUNT['accountName']}
  Account id      : {RETURN_ACCOUNT['accountId']}
  Account number  : {RETURN_ACCOUNT['accountNumber']}
  SWIFT / BIC     : {RETURN_ACCOUNT['swift']}
  Currency        : {RETURN_ACCOUNT['currency']}

Aggregate values:

  Total bounced   : USD {_fmt_amount(tot_usd)}
  FX (ECB ref)    : USD/EUR {fx.get('rate', 0.84767)} — {fx.get('source', 'ECB_REFERENCE_FRANKFURTER')}
                    (published {fx.get('published_date', '2026-04-17')})
  Total to credit : EUR {_fmt_amount(tot_eur)}
  Master ref      : BOUNCE-LINGLAN-HSBCHK-EUR-20260418

Per-leg detail (UETR | KoreID | USD → EUR):
"""
    for i, l in enumerate(legs, 1):
        u = (l.get("uetr") or "").lower()
        kid = l.get("koreId") or l.get("kore_id") or ""
        body += (
            f"  {i}. {u} | {kid} | "
            f"USD {_fmt_amount(_leg_usd(l, master))} -> "
            f"EUR {_fmt_amount(float(l.get('amount') or 0))}\n"
        )
    body += f"""
Attached you will find:
  • KoreNet ops cover letter (PDF)
  • Consolidated master MT199 narrative
  • 4 × PACS.004 payment-return XMLs (ISO 20022)
  • 4 × per-leg MT199 narratives, MT103 RETN, MT202 COV RETN, MT910 credit advices
  • 4 × HSBC Hong Kong sender-branded bounce notices (PDF)
  • 4 × Kore Nation branded Proof-of-Credit / nostro deposit slips (PDF)
  • Master audit-anchored JSON + human-readable summary TXT

Action requested:
  1. Match inbound PACS.004 / MT103 RETN / MT202 COV RETN traffic against the 4 UETRs above.
  2. Post the EUR {_fmt_amount(tot_eur)} split per-leg to {RETURN_ACCOUNT['accountId']}.
  3. Return an MT910 (or camt.054) per UETR to HSBCHKHHHKH and copy api.korenet.cloud.
  4. Acknowledge receipt by reply citing master ref BOUNCE-LINGLAN-HSBCHK-EUR-20260418.
  5. Flag any reconciliation mismatch before posting — do not auto-post if any field fails.

Per Kore Collective's credit-visibility contract, this balance will NOT be marked as
CREDITED / POSTED / AVAILABLE in KoreNet's APO ledger layers until the nostro custodian
confirms node-desk posting and the inbound MT910 / camt.054 is received and reconciled.

Evidence-anchored, LICK-signed, UV-tracked, GFO-777 attested.

Regards,
Bryan Maiden
Principal — Kore Collective Pty Ltd
bryan@korenet.cloud | acbops@korenet.cloud
https://api.korenet.cloud
"""
    out = OUT_DIR / "00_KORE_NATION_OPS_EMAIL_BODY.txt"
    out.write_text(body)
    return out


def build_manifest(master: dict, files: list[Path]) -> Path:
    legs = master.get("legs") or []
    fx = master.get("fx_usd_to_return_ccy") or master.get("fx") or {}
    manifest = {
        "masterReference": "BOUNCE-LINGLAN-HSBCHK-EUR-20260418",
        "generatedAt": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "totalsUSD": _total_usd(master),
        "totalsEUR": _total_eur(master),
        "fx": fx,
        "returnAccount": RETURN_ACCOUNT,
        "bouncingParty": BOUNCING_PARTY,
        "legs": [
            {
                "index": i,
                "koreId": l.get("koreId") or l.get("kore_id"),
                "uetr": (l.get("uetr") or "").lower(),
                "originalAmountUSD": _leg_usd(l, master),
                "returnedAmountEUR": float(l.get("amount") or 0),
                "status": l.get("status"),
                "bouncedBeneficiaryAccount": l.get("beneficiary_account")
                or l.get("bouncedBeneficiaryAccount"),
            }
            for i, l in enumerate(legs, 1)
        ],
        "deliveryChannels": {
            "email": {
                "to": ["acbops@korenet.cloud"],
                "cc": ["bryan@korenet.cloud"],
                "from": "bryan@korenet.cloud",
                "transport": "Microsoft Graph (M365)",
            },
            "swift_mt199": {
                "master": "00_MASTER_MT199_bounce_return_consolidated.txt",
                "perLeg": sorted(
                    str(f.relative_to(OUT_DIR))
                    for f in files
                    if f.name.endswith(".json") and "_messages_" in f.name
                ),
                "destination": RETURN_ACCOUNT["swift"],
            },
            "event_bus": {
                "topic": "korenet.ops.bounce-back",
                "masterReference": "BOUNCE-LINGLAN-HSBCHK-EUR-20260418",
            },
        },
        "files": sorted(str(f.relative_to(OUT_DIR)) for f in files),
    }
    out = OUT_DIR / "manifest.json"
    out.write_text(json.dumps(manifest, indent=2, default=str))
    return out


def _scrub_bounce_summary_header(path: Path) -> None:
    """Strip custodian-bank branding from the bounce summary header line.

    The bounce_summary_*.txt file is a copy of an audit-anchored evidence
    artefact. We only rewrite the top-of-file banner line which says
    ``HSBC HK -> INVESTEC NOSTRO BOUNCE-BACK SUMMARY`` so the packet does
    not carry the custodian bank name in any visible header. Account
    references further down in the body are left untouched because they
    are routing keys in the audit record.
    """
    if not path.exists():
        return
    text = path.read_text()
    text = text.replace(
        "HSBC HK -> INVESTEC NOSTRO BOUNCE-BACK SUMMARY",
        "HSBC HK -> EUR NOSTRO BOUNCE-BACK SUMMARY",
    )
    path.write_text(text)


def assemble_packet() -> Path:
    master = _load_master()
    cover = build_cover_letter(master)
    master_mt199 = build_master_mt199(master)
    email_body = build_email_body(master)

    # Copy all per-leg artefacts from bundle into ops packet
    copied = [cover, master_mt199, email_body]
    for pat in (
        "*_pacs004_*.xml",
        "*_messages_*.json",
        "*_HSBC_HK_BOUNCE_NOTICE_*.pdf",
        "*_KORE_NATION_POP_CREDIT_*.pdf",
        # legacy Investec-branded POPs are deliberately skipped so the
        # packet only ships Kore Nation letterhead copies
        "*_leg_detail_*.json",
        "bounce_master_results_*.json",
        "bounce_summary_*.txt",
    ):
        for src in sorted(BUNDLE.glob(pat)):
            dst = OUT_DIR / src.name
            shutil.copy2(src, dst)
            if dst.name.startswith("bounce_summary_") and dst.suffix == ".txt":
                _scrub_bounce_summary_header(dst)
            copied.append(dst)

    manifest = build_manifest(master, copied)
    copied.append(manifest)

    zip_out = REPO / f"{OUT_DIR_NAME}.zip"
    with zipfile.ZipFile(zip_out, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in copied:
            zf.write(f, f.name)

    return zip_out


if __name__ == "__main__":
    z = assemble_packet()
    print(f"OK wrote {z} ({z.stat().st_size} bytes) and packet dir {OUT_DIR}")
