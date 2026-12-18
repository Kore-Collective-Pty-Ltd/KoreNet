#!/usr/bin/env python3
"""Generate the ZAR corridor topology PDF: pipelines, rails and credential isolation."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0B2545")
ACCENT = colors.HexColor("#1B6CA8")
LIGHT = colors.HexColor("#EEF3F8")
GREY = colors.HexColor("#5A6672")
GREEN = colors.HexColor("#1E7B4D")
AMBER = colors.HexColor("#9A6700")
RED = colors.HexColor("#8B1A1A")


def styles() -> dict[str, ParagraphStyle]:
    b = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=b["Title"], fontName="Helvetica-Bold",
                                fontSize=19, leading=23, textColor=NAVY, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=b["Normal"], fontName="Helvetica",
                              fontSize=10.5, leading=14, textColor=GREY, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=b["Heading2"], fontName="Helvetica-Bold",
                             fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("b", parent=b["Normal"], fontName="Helvetica",
                               fontSize=10, leading=14.5, alignment=TA_LEFT, spaceAfter=6),
        "mono": ParagraphStyle("m", parent=b["Normal"], fontName="Courier",
                               fontSize=7.9, leading=10.4, textColor=NAVY),
        "note": ParagraphStyle("n", parent=b["Normal"], fontName="Helvetica-Oblique",
                               fontSize=9, leading=12.5, textColor=GREY, spaceBefore=4),
    }


def grid(rows, widths):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C6D2DE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def code(text, s):
    body = "<br/>".join(
        ln.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        for ln in text.strip("\n").split("\n"))
    t = Table([[Paragraph(body, s["mono"])]], colWidths=[162 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C6D2DE")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def bullets(items, s):
    return ListFlowable([ListItem(Paragraph(i, s["body"]), leftIndent=12) for i in items],
                        bulletType="bullet", start="•", leftIndent=14)


def build(output: Path, reference: str, author: str) -> Path:
    s = styles()
    gen = datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")
    p = lambda x: Paragraph(x, s["body"])  # noqa: E731

    doc = SimpleDocTemplate(str(output), pagesize=A4,
                            leftMargin=24 * mm, rightMargin=24 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="KoreNet ZAR Corridor Topology", author="KoreNet")
    f: list = []
    f.append(Paragraph("KoreNet ZAR Corridor &mdash; Topology", s["title"]))
    f.append(Paragraph(f"Pipelines, rails and credential isolation &nbsp;|&nbsp; "
                       f"Reference {reference} &nbsp;|&nbsp; {gen}", s["sub"]))
    f.append(HRFlowable(width="100%", thickness=1.1, color=ACCENT, spaceAfter=10))

    f.append(Paragraph("1. Corridor topology", s["h2"]))
    f.append(code("""
                         +===========================================+
                        |        KoreNet ZAR Corridor (domestic)     |
                        +===========================================+
                                          |
        +-----------------------------+---+---+-----------------------------+
        |                                                                   |
 [ PIPELINE A: FNB ]                                        [ PIPELINE B: STANDARD BANK ]
        |                                                                   |
 fnb.korenet.cloud                                          standardbank.korenet.cloud
        |  TLS (wildcardcloudcert-fullchain)                        |  TLS (same cert)
        v                                                           v
 +--------------+                                          +--------------+
 | nginx ingress|                                          | nginx ingress|
 +------+-------+                                          +------+-------+
        |  /api                                                    |  /api
        +---------------------+          +-------------------------+
                              v          v
                    +-------------------------------+
                    |  korenet-akskoreneet-korenet-api :8080   |   <-- ONE deployment
                    |  api/v1/fnb/*     api/v1/standardbank/*  |       serves BOTH
                    +---------------+---------------+
                                    |
                    +---------------v----------------+
                    |  Azure Key Vault  koreconfigsa |
                    |  (federated workload identity) |
                    +---------------+----------------+
                                    |
              +---------------------+---------------------+
              |                                           |
     BANK-FNB-CLIENT-ID                        STANDARD-BANK-CLIENT-ID
     BANK-FNB-CLIENT-SECRET                    STANDARD-BANK-CLIENT-SECRET
              |                                  STANDARD-BANK-API-KEY
              v                                           v
       FNB gateway  (FIRNZAJJ)              Standard Bank gateway (SBZAZAJJ)
""", s))

    f.append(Paragraph("2. Can the two pipelines share credentials?", s["h2"]))
    f.append(Paragraph(
        "<b>No.</b> Each bank issues its own OAuth client to KoreNet. FNB's credentials "
        "authenticate only against FNB's gateway and Standard Bank's only against Standard "
        "Bank's. They are different institutions, different BICs and different endpoints. "
        "Sharing is not merely discouraged &mdash; it cannot work, and attempting it would "
        "breach both banks' integration terms.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(grid([
        [p("<b>Element</b>"), p("<b>FNB</b>"), p("<b>Standard Bank</b>"), p("<b>Shared?</b>")],
        [p("BIC"), p("FIRNZAJJ"), p("SBZAZAJJ"), Paragraph("<b>No</b>", ParagraphStyle("x", parent=s["body"], textColor=RED))],
        [p("Client ID / Secret"), p("BANK-FNB-*"), p("STANDARD-BANK-*"), Paragraph("<b>No</b>", ParagraphStyle("x", parent=s["body"], textColor=RED))],
        [p("API key"), p("not used"), p("required"), Paragraph("<b>No</b>", ParagraphStyle("x", parent=s["body"], textColor=RED))],
        [p("Upload token"), p("X-Fnb-...-Token"), p("X-StandardBank-...-Token"), Paragraph("<b>No</b>", ParagraphStyle("x", parent=s["body"], textColor=RED))],
        [p("Confirmation phrase"), p("CONFIRM FNB PORTAL CREDENTIALS"), p("CONFIRM STANDARD BANK PORTAL CREDENTIALS"), Paragraph("<b>No</b>", ParagraphStyle("x", parent=s["body"], textColor=RED))],
        [p("API deployment"), p("korenet-api"), p("korenet-api"), Paragraph("<b>Yes</b>", ParagraphStyle("y", parent=s["body"], textColor=GREEN))],
        [p("Key Vault"), p("koreconfigsa"), p("koreconfigsa"), Paragraph("<b>Yes</b>", ParagraphStyle("y", parent=s["body"], textColor=GREEN))],
        [p("Workload identity"), p("id-korenet-api-kv"), p("id-korenet-api-kv"), Paragraph("<b>Yes</b>", ParagraphStyle("y", parent=s["body"], textColor=GREEN))],
        [p("TLS certificate"), p("wildcard"), p("wildcard"), Paragraph("<b>Yes</b>", ParagraphStyle("y", parent=s["body"], textColor=GREEN))],
    ], [34 * mm, 44 * mm, 52 * mm, 22 * mm]))
    f.append(Paragraph(
        "The pattern is: <b>shared platform, isolated credentials</b>. One deployment, one vault "
        "and one identity carry both banks, but the bank secrets never mix.", s["note"]))

    f.append(PageBreak())

    f.append(Paragraph("3. Rails per pipeline", s["h2"]))
    f.append(Paragraph(
        "A rail is a named credential set plus an arming state. Capturing credentials populates "
        "a rail; arming it is a separate, independently audited action.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(grid([
        [p("<b>Pipeline</b>"), p("<b>Rail</b>"), p("<b>Purpose</b>"), p("<b>State</b>")],
        [p("FNB"), p("production"), p("Live ZAR payment initiation"),
         Paragraph("<b>captured</b>", ParagraphStyle("g", parent=s["body"], textColor=GREEN))],
        [p("Standard Bank"), p("production"), p("Live ZAR / H2H dispatch"),
         Paragraph("<b>awaiting bank</b>", ParagraphStyle("a", parent=s["body"], textColor=AMBER))],
        [p("Standard Bank"), p("sandbox"), p("Non-production proving"),
         Paragraph("<b>empty</b>", ParagraphStyle("a2", parent=s["body"], textColor=AMBER))],
        [p("Standard Bank"), p("h2h"), p("Host-to-Host ISO 20022"),
         Paragraph("<b>empty</b>", ParagraphStyle("a3", parent=s["body"], textColor=AMBER))],
    ], [30 * mm, 26 * mm, 70 * mm, 36 * mm]))
    f.append(Paragraph(
        "<b>Important for the deployed build:</b> the running image ignores the "
        "<font face='Courier'>rail</font> field and always writes the production slot. Until the "
        "rail-aware image is promoted, a second upload replaces the first rather than filling a "
        "second rail. Bank contacts are therefore told to send one set only.", s["note"]))

    f.append(Paragraph("4. Message and control flow", s["h2"]))
    f.append(code("""
  CAPTURE                    ARM                        DISPATCH
  -------                    ---                        --------
  bank supplies 4 values     sovereign signer arms      pacs.008.001.08  ->  bank
       |                     the named rail                   |
       v                            |                         v
  upload token checked              |                  pacs.002.001.10  <-  bank
  phrase checked (exact)            |                    (status report)
       |                            |                         |
       v                            v                         v
  Key Vault write            rail state = ARMED         camt.054 notification
  (audit: correlationId)     (independently audited)    reconciled to ledger

  Gate 1: no credentials  -> session refused (fail-closed)
  Gate 2: not armed       -> dispatch refused, status reads still allowed
""", s))

    f.append(Paragraph("5. Why one deployment carries both", s["h2"]))
    f.append(bullets([
        "The credential store, audit trail, Key Vault access and workload identity are "
        "implemented once and inherited by every bank pipeline.",
        "Adding a bank is then routing plus a controller, not a new platform.",
        "The trade-off is blast radius: an image change affects both banks at once. New bank "
        "onboarding is therefore staged onto a separate deployment first, which is how ABN AMRO "
        "is being introduced.",
        "Credential isolation is unaffected by the shared deployment &mdash; separation is by "
        "secret name and access path, not by process.",
    ], s))

    f.append(Paragraph("6. Corridor status", s["h2"]))
    f.append(grid([
        [p("<b>Checkpoint</b>"), p("<b>FNB</b>"), p("<b>Standard Bank</b>")],
        [p("Host, DNS, TLS"), p("live"), p("live")],
        [p("API routes"), p("live"), p("live")],
        [p("Upload token"), p("configured"), p("configured")],
        [p("Key Vault write path"), p("verified"), p("verified")],
        [p("Credentials captured"), p("yes"), p("awaiting bank")],
        [p("Rail armed"), p("no"), p("no")],
        [p("Value can move"), p("no"), p("no")],
    ], [58 * mm, 51 * mm, 51 * mm]))
    f.append(Paragraph(
        "No value can move on either pipeline today: FNB is captured but unarmed, Standard Bank "
        "is neither.", s["note"]))

    f.append(Spacer(1, 8))
    f.append(HRFlowable(width="100%", thickness=0.7, color=ACCENT, spaceAfter=8))
    f.append(Paragraph(f"Prepared by {author}, KoreNet &nbsp;|&nbsp; Reference {reference}", s["body"]))
    f.append(Paragraph("Internal document. Contains no credentials, tokens or secret values.", s["note"]))

    doc.build(f)
    return output


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path,
                    default=Path("docs/corridors/KoreNet_ZAR_Corridor_Topology.pdf"))
    ap.add_argument("--reference", default="KN-CORRIDOR-ZAR-TOPO-001")
    ap.add_argument("--author", default="Bryan Maiden")
    a = ap.parse_args()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    out = build(a.output, a.reference, a.author)
    print(f"written: {out.resolve()}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
