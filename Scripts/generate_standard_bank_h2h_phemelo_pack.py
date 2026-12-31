#!/usr/bin/env python3
"""
Standard Bank H2H / Rail Enablement Pack for Phemelo — PDF generator.

Renders the full KoreNet operations-requirements document for Standard Bank
plus a verified live-state annex (endpoints, egress IPs, credential and rail
status as measured today), the remaining H2H enablement blockers, and the
BIC request. Output: docs/bank-onboarding/.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "docs" / "bank-onboarding" / "STANDARD_BANK_OPS_REQUIREMENTS_FOR_PHEMELO_2026-08-08.md"
OUT = REPO / "docs" / "bank-onboarding" / "STANDARD_BANK_H2H_ENABLEMENT_PACK_PHEMELO_2026-11-08.pdf"

ACCENT = colors.HexColor("#0a3d62")
LIGHT = colors.HexColor("#eaf2f8")
OK = colors.HexColor("#1e7d32")
WARN = colors.HexColor("#b26a00")
BAD = colors.HexColor("#b71c1c")

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=ACCENT, spaceBefore=14, spaceAfter=8)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=ACCENT, spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=styles["Heading3"], textColor=ACCENT, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("BODY", parent=styles["BodyText"], fontSize=9.5, leading=13)
LI = ParagraphStyle("LI", parent=BODY, leftIndent=14, bulletIndent=4, spaceBefore=2)
CELL = ParagraphStyle("CELL", parent=BODY, fontSize=8.5, leading=11)
MONO = ParagraphStyle("MONO", parent=CELL, fontName="Courier", fontSize=8)


def tbl(rows, widths, header=True):
    data = [[Paragraph(str(c), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9bb3c8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white)]
    t.setStyle(TableStyle(style))
    return t


def md_to_flowables(md: str):
    story = []
    for line in md.splitlines():
        raw = line.rstrip()
        s = raw.strip()
        if not s:
            story.append(Spacer(1, 4))
            continue
        esc = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
        esc = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", esc)
        if s.startswith("### "):
            story.append(Paragraph(esc[4:], H3))
        elif s.startswith("## "):
            story.append(Paragraph(esc[3:], H2))
        elif s.startswith("# "):
            story.append(Paragraph(esc[2:], H1))
        elif re.match(r"^\d+\.\s", s):
            story.append(Paragraph(esc, LI, bulletText=s.split(".", 1)[0] + "."))
        elif s.startswith("- "):
            story.append(Paragraph(esc[2:], LI, bulletText="•"))
        elif s.startswith("|"):
            story.append(Paragraph(esc, MONO))
        else:
            story.append(Paragraph(esc, BODY))
    return story


def build() -> Path:
    today = "8 November 2026"
    doc = SimpleDocTemplate(str(OUT), pagesize=A4,
                            leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Standard Bank H2H Enablement Pack — Phemelo")
    story = []

    # ---- Cover -------------------------------------------------------------
    story.append(Spacer(1, 40))
    story.append(Paragraph("STANDARD BANK", ParagraphStyle(
        "bank", parent=H1, fontSize=26, alignment=1, spaceAfter=2)))
    story.append(Paragraph("H2H &amp; Rail Enablement Pack — for Phemelo", ParagraphStyle(
        "sub", parent=H2, fontSize=15, alignment=1)))
    story.append(Spacer(1, 16))
    story.append(Paragraph(
        "Kore Collective Pty Ltd — KoreNet sovereign payment platform<br/>"
        f"Prepared: {today} — supersedes the 2026-08-08 checklist<br/>"
        "Purpose: give Standard Bank everything needed to enable the API/H2H, "
        "SFTP, ledger-sync, reconciliation and acknowledgement rails — plus "
        "KoreNet's current verified network state and remaining asks.", BODY))
    story.append(Spacer(1, 18))
    story.append(Paragraph(
        "<b>Confidential.</b> No secrets, private keys, passwords or complete "
        "certificates appear in this pack. Credential material is exchanged "
        "only through the bank's approved secure channel.", BODY))
    story.append(PageBreak())

    # ---- Annex A: verified live state --------------------------------------
    story.append(Paragraph("Annex A — KoreNet Verified Live State", H1))
    story.append(Paragraph(
        f"Measured {today} from the production Standard Bank edge pod "
        "(<font face='Courier'>bank-sbzazajj / standardbank-agent-node</font> "
        "on aks-korenet-banks-southafricanorth).", BODY))
    story.append(Spacer(1, 6))

    story.append(Paragraph("A.1 Endpoints — DNS and reachability (verified today)", H2))
    story.append(tbl([
        ["Hostname", "DNS", "HTTP", "Assessment"],
        ["api.standardbank.co.za", "NXDOMAIN", "—",
         "Does not exist. Do not use; not an allowlist issue."],
        ["identity.standardbank.co.za", "NXDOMAIN", "—",
         "Does not exist. OAuth host must come from the bank."],
        ["openbanking.standardbank.co.za", "104.17.173.38", "403",
         "Resolves and responds; edge/WAF refuses datacenter-ASN egress."],
        ["www.standardbank.co.za", "104.17.172.38", "301", "Reachable."],
        ["businessonline.standardbank.co.za", "104.17.172.38", "200", "Reachable."],
    ], [48 * mm, 30 * mm, 16 * mm, 84 * mm]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("A.2 KoreNet outbound addresses for allowlisting (verified)", H2))
    story.append(Paragraph(
        "Live-measured Standard Bank edge egress: "
        "<b>102.133.202.254</b> (verified today from the running pod). "
        "Please allowlist the full KoreNet egress set — load-balancer egress "
        "addresses, all static:", BODY))
    story.append(tbl([
        ["IP", "Role"],
        ["102.133.202.254", "SA bank-edge egress (aks-korenet-banks-southafricanorth) — measured live today"],
        ["102.133.238.195", "AKS egress (bank-edge fleet)"],
        ["20.87.36.166", "AKS egress"],
        ["48.216.137.226", "AKS egress (shared/UAT candidate)"],
        ["4.156.232.176", "AKS egress — previously observed hitting bank WAF"],
        ["13.92.69.153", "AKS egress (shared/UAT candidate)"],
        ["128.203.68.11", "AKS egress (shared/UAT candidate)"],
        ["48.216.145.180", "AKS egress (shared/UAT candidate)"],
        ["135.237.67.215", "AKS egress (shared/UAT candidate)"],
    ], [50 * mm, 128 * mm]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("A.3 Rail status — all rails", H2))
    story.append(tbl([
        ["Rail", "Transport", "Credential / config state", "Status"],
        ["H2H API (pain.001 / pain.002)", "REST + OAuth2 over TLS",
         "STANDARD-BANK-H2H-CLIENT-ID, -CLIENT-SECRET, -API-KEY, -API-BASE-URL, -AUTH-URL all provisioned; ARMED=true",
         "PROVISIONED — blocked on TrustedTopology/AP allowlist (or bank QWAC) + WAF egress 403"],
        ["Open Banking API (AIS/PIS v3.1)", "REST + OAuth2 over TLS",
         "STANDARD-BANK-API-BASE-URL (…/open-banking/v3.1), CLIENT-ID, CLIENT-SECRET, API-KEY provisioned",
         "PROVISIONED — same WAF egress 403; needs egress allowlist"],
        ["Intra-bank book transfer (on-us)", "Internal book entry",
         "Treasury pairing PAIR-SBZAZAJJ active; vault STANDBANK_ZAR_CORRIDOR funded",
         "ACTIVE — instructions recorded, placed manually in bank channel today"],
        ["SWIFT (MT103 / gpi)", "SWIFT network",
         "SWIFT-STANDARD-BANK-API-KEY provisioned; SBZAZAJJ as agent",
         "PARTIAL — requires KoreNet BIC (see Annex C)"],
        ["SAMOS RTGS", "ZA RTGS",
         "Corridor config registered (rtgs: SAMOS)",
         "CONFIGURED — not used for on-us transfers"],
        ["PASA EFT", "ZA retail clearing",
         "Corridor config registered",
         "CONFIGURED — bank enablement outstanding"],
        ["PayShap", "ZA instant payments",
         "payshap-egress-relay running (rail-egress namespace)",
         "DEPLOYED — bank participation/consent outstanding"],
        ["SFTP / managed file transfer", "SFTP",
         "No credentials issued yet",
         "REQUESTED — see section 3"],
        ["Acknowledgements (pain.002 / pacs.002 / MT910 / camt.054)", "Inbound / callback",
         "Persister + /api/v1/standardbank/iso20022/inbound/pacs002 endpoint defined",
         "READY — awaiting bank contract (see section 4)"],
        ["Ledger / statement sync (camt.052/053/054, MT940/942)", "API or SFTP",
         "ledger-sync subscription 'standardbank-ledger-sync' configured on edge node",
         "REQUESTED — see section 5"],
    ], [34 * mm, 28 * mm, 62 * mm, 54 * mm]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("A.4 Remaining H2H blockers — what Standard Bank must supply", H2))
    story.append(tbl([
        ["#", "Blocker", "Bank action requested"],
        ["1", "StandardBankApi:TrustedTopology — KoreNet has no bank-issued QWAC/OBWAC client "
         "certificate; the bank-approved alternative is source-IP trusted topology.",
         "Written approval of trusted-topology / source-IP admission + the bank ticket/policy "
         "reference, OR issue the QWAC/OBWAC client certificate profile instead."],
        ["2", "KORENET_AP_NUMBER unset — the AP/ASN the bank allowlists is unknown.",
         "Confirm the AP/ASN value KoreNet should present, tied to the allowlist reference."],
        ["3", "StandardBankApi:TrustedTopologyReference unset.",
         "The bank-issued reference number/ticket for the allowlist approval."],
        ["4", "Bank WAF returns HTTP 403 to Azure datacenter egress.",
         "Allowlist the KoreNet egress set in A.2 (or confirm the approved relay route)."],
        ["5", "api.standardbank.co.za / identity.standardbank.co.za are NXDOMAIN.",
         "Confirm authoritative API and OAuth hostnames (base + token endpoints)."],
    ], [8 * mm, 80 * mm, 90 * mm]))
    story.append(PageBreak())

    # ---- Annex B: BIC request ----------------------------------------------
    story.append(Paragraph("Annex B — KoreNet BIC (bank-sponsored)", H1))
    story.append(Paragraph(
        "Standard Bank is sponsoring KoreNet's BIC (owner-confirmed "
        "2026-11-08). A locally generated BIC string is not a SWIFT identity "
        "and we will not manufacture one — the value below must come from the "
        "bank's registration record. We request confirmation of:", BODY))
    for item in [
        "The bank-issued BIC assigned to Kore Collective / KoreNet under "
        "Standard Bank sponsorship (8 or 11 characters, exactly as registered).",
        "Its activation status and effective date — registered, pending "
        "activation, or live on FIN / InterAct / FileAct.",
        "Scope: which message families the sponsored BIC may send and receive "
        "(pain/pacs via H2H, MT103/gpi, camt statements), and any branch or "
        "test-vs-live distinction.",
        "The BIC/branch identifier Standard Bank expects in pain.001 creditor "
        "agent fields for on-us transfers to beneficiary accounts (e.g. account "
        "335405991, branch 051001).",
        "Confirmation whether SBZAZAJJXXX vs SBZAZAJJ matters in the bank's "
        "message validation for the H2H channel.",
        "The bank reference/ticket covering the sponsorship so it can be "
        "recorded as StandardBankApi evidence.",
    ]:
        story.append(Paragraph(item, LI, bulletText="•"))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Once the sponsored BIC value is confirmed, KoreNet will register it "
        "as the debtor-agent/instructing-party identity and record the bank "
        "reference in the credential and topology configuration.", BODY))
    story.append(PageBreak())

    # ---- Main document ------------------------------------------------------
    story.append(Paragraph("Standard Bank Operations Requirements", H1))
    story.append(Paragraph(
        "The complete checklist follows. Every item answered or marked N/A by an "
        "authorised Standard Bank owner moves the rail toward READY.", BODY))
    story.append(Spacer(1, 8))
    md = SRC.read_text(encoding="utf-8")
    # Skip the doc's own H1 + prepared/purpose block (already covered by cover)
    body_lines = md.splitlines()
    start = next(i for i, l in enumerate(body_lines) if l.startswith("## Rules"))
    story.extend(md_to_flowables("\n".join(body_lines[start:])))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.build(story)
    return OUT


if __name__ == "__main__":
    out = build()
    print(f"PDF: {out}")
