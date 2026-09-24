#!/usr/bin/env python3
"""Generate the FNB <-> Standard Bank corridor and pipeline document (PDF)."""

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

API_HOST_FNB = "https://fnb.korenet.cloud"
API_HOST_SB = "https://standardbank.korenet.cloud"
BACKEND = "korenet/korenet-akskoreneet-korenet-api:8080"
VAULT = "koreconfigsa"


def build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold",
                                fontSize=19, leading=23, textColor=NAVY, spaceAfter=2),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontName="Helvetica",
                                   fontSize=10.5, leading=14, textColor=GREY, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold",
                             fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=5),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName="Helvetica-Bold",
                             fontSize=10.8, leading=14, textColor=ACCENT, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica",
                               fontSize=10, leading=14.5, alignment=TA_LEFT, spaceAfter=6),
        "mono": ParagraphStyle("mono", parent=base["Normal"], fontName="Courier",
                               fontSize=8.4, leading=11.2, textColor=NAVY),
        "note": ParagraphStyle("note", parent=base["Normal"], fontName="Helvetica-Oblique",
                               fontSize=9, leading=12.5, textColor=GREY, spaceBefore=4),
    }


def _grid(rows, widths, s):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C6D2DE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def code_block(text: str, s) -> Table:
    body = "<br/>".join(
        line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        for line in text.strip("\n").split("\n")
    )
    t = Table([[Paragraph(body, s["mono"])]], colWidths=[160 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C6D2DE")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def bullets(items, s):
    return ListFlowable([ListItem(Paragraph(i, s["body"]), leftIndent=12) for i in items],
                        bulletType="bullet", start="•", leftIndent=14)


def pipeline_table(s, bank: str, host: str, routes: list[str], upload: str,
                   header: str, phrase: str, state: str, colour) -> Table:
    p = lambda x: Paragraph(x, s["body"])  # noqa: E731
    return _grid([
        [p("<b>Stage</b>"), p(f"<b>{bank}</b>")],
        [p("1. Edge / DNS"), p(f"<font face='Courier'>{host}</font> resolves to the ingress "
                               "load balancer via the zone wildcard record.")],
        [p("2. Ingress"), p("nginx ingress terminates TLS using the "
                            "<font face='Courier'>wildcardcloudcert-fullchain</font> secret and "
                            f"routes <font face='Courier'>/api</font> to <font face='Courier'>{BACKEND}</font>.")],
        [p("3. API"), p("Routes served: " + ", ".join(
            f"<font face='Courier'>{r}</font>" for r in routes))],
        [p("4. Credential capture"), p(
            f"<font face='Courier'>POST {upload}</font><br/>"
            f"Header <font face='Courier'>{header}</font><br/>"
            f"Phrase <font face='Courier'>{phrase}</font>")],
        [p("5. Secret store"), p(f"Written to Azure Key Vault <font face='Courier'>{VAULT}</font> "
                                  "using the pod's federated workload identity. Values are never "
                                  "logged and are not retrievable by operators.")],
        [p("6. Arming"), p("Separate authorisation step. Credential capture alone does not enable "
                           "payments; the rail stays disarmed until armed by the sovereign signer.")],
        [p("Current state"), Paragraph(f"<b>{state}</b>", ParagraphStyle(
            "st", parent=s["body"], textColor=colour, fontName="Helvetica-Bold"))],
    ], [34 * mm, 126 * mm], s)


def build(output: Path, reference: str, author: str) -> Path:
    s = build_styles()
    generated = datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")

    doc = SimpleDocTemplate(
        str(output), pagesize=A4,
        leftMargin=25 * mm, rightMargin=25 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        title="KoreNet ZAR Corridor - FNB and Standard Bank Pipelines", author="KoreNet")

    f: list = []
    f.append(Paragraph("KoreNet ZAR Corridor", s["title"]))
    f.append(Paragraph(
        f"FNB and Standard Bank integration pipelines &nbsp;|&nbsp; Reference {reference} "
        f"&nbsp;|&nbsp; {generated}", s["subtitle"]))
    f.append(HRFlowable(width="100%", thickness=1.1, color=ACCENT, spaceAfter=10))

    f.append(Paragraph("1. Scope", s["h2"]))
    f.append(Paragraph(
        "This document describes the South African ZAR corridor as it is actually deployed, and "
        "the two bank pipelines that terminate it: First National Bank and The Standard Bank of "
        "South Africa. Every endpoint, host and route below was verified against the running "
        "system on the date shown. Where something is not yet working it is stated plainly "
        "rather than omitted.", s["body"]))

    f.append(Paragraph("2. Corridor at a glance", s["h2"]))
    p = lambda x: Paragraph(x, s["body"])  # noqa: E731
    f.append(_grid([
        [p("<b>Attribute</b>"), p("<b>Value</b>")],
        [p("Corridor"), p("Domestic South Africa, ZAR")],
        [p("Counterparties"), p("FNB (FIRNZAJJ) and Standard Bank (SBZAZAJJ)")],
        [p("Message standard"), p("ISO 20022 &mdash; pacs.008 initiation, pacs.002 status")],
        [p("Shared platform"), p("Both pipelines are served by a single .NET API deployment; "
                                 "they are separated by host and route, not by cluster")],
        [p("Secret store"), p(f"Azure Key Vault <font face='Courier'>{VAULT}</font>, one vault "
                               "for both banks, separate secret names")],
        [p("Identity"), p("AKS federated workload identity; no client secrets in the pod")],
    ], [40 * mm, 120 * mm], s))

    f.append(Paragraph("3. Why both pipelines share one backend", s["h2"]))
    f.append(Paragraph(
        "Both bank hosts route to the same API deployment. This is deliberate: the credential "
        "store, audit trail, workload identity and Key Vault access are implemented once and "
        "inherited by every bank. The consequence is that a change to that deployment affects "
        "both banks at once, so image changes are staged rather than rolled out together with "
        "new bank onboarding.", s["body"]))
    f.append(code_block(f"""
{API_HOST_FNB}/api  ->  {BACKEND}
{API_HOST_SB}/api  ->  {BACKEND}
                              |
                              +--> Azure Key Vault {VAULT}  (federated workload identity)
                              +--> immutable audit trail    (correlationId per upload)
""", s))

    f.append(PageBreak())

    f.append(Paragraph("4. Pipeline A &mdash; First National Bank", s["h2"]))
    f.append(pipeline_table(
        s, "FNB", API_HOST_FNB,
        ["api/v1/fnb", "api/v1/fnb/portal", "api/v1/fnb/treasury", "api/v1/fnb/iso20022"],
        "/api/v1/fnb/portal/credentials",
        "X-Fnb-Portal-Credential-Token",
        "CONFIRM FNB PORTAL CREDENTIALS",
        "LIVE - credentials captured, fullyConfigured = true", GREEN))
    f.append(Spacer(1, 4))
    f.append(Paragraph(
        "FNB additionally exposes a treasury surface (<font face='Courier'>api/v1/fnb/treasury</font>) "
        "and an ISO 20022 surface (<font face='Courier'>api/v1/fnb/iso20022</font>). A browser-based "
        "credential page exists for FNB at <font face='Courier'>/fnb-credentials</font>, served by the "
        "elite-bank front end.", s["body"]))

    f.append(Paragraph("5. Pipeline B &mdash; Standard Bank", s["h2"]))
    f.append(pipeline_table(
        s, "Standard Bank", API_HOST_SB,
        ["api/v1/standardbank/h2h", "api/v1/standardbank/iso20022", "api/v1/standardbank/rails"],
        "/api/v1/standardbank/h2h/credentials",
        "X-StandardBank-Portal-Credential-Token",
        "CONFIRM STANDARD BANK PORTAL CREDENTIALS",
        "AWAITING CREDENTIALS - fullyConfigured = false (fail-closed)", AMBER))
    f.append(Spacer(1, 4))
    f.append(Paragraph(
        "Standard Bank exposes an additional rails surface "
        "(<font face='Courier'>api/v1/standardbank/rails</font>) used for the arming step. Unlike "
        "FNB, there is <b>no browser page</b> for Standard Bank credential capture &mdash; the "
        "routes are API-only, with verbal handover as the alternative.", s["body"]))

    f.append(Paragraph("6. End-to-end sequence", s["h2"]))
    f.append(code_block("""
  bank contact            KoreNet API                  Key Vault            rail
       |                       |                           |                  |
       |  POST credentials     |                           |                  |
       |  + upload token       |                           |                  |
       |  + confirmation phrase|                           |                  |
       |---------------------->|                           |                  |
       |                       | verify token (constant time)                 |
       |                       | verify phrase (exact match)                  |
       |                       |-------------------------->| write 4 secrets  |
       |                       |                           |   (federated WI) |
       |   200 + status        |<--------------------------|                  |
       |<----------------------|                           |                  |
       |                       |   ---- separate authorisation step ----      |
       |                       |  sovereign signer arms the rail  ----------->|
       |                       |                           |                  | ARMED
""", s))

    f.append(Paragraph("7. Control gates", s["h2"]))
    f.append(bullets([
        "<b>Upload token</b> &mdash; per bank, compared in constant time. Absent or wrong token "
        "means no credentials are accepted.",
        "<b>Confirmation phrase</b> &mdash; must match exactly, character for character. Any "
        "variation is rejected and nothing is written.",
        "<b>Fail-closed rails</b> &mdash; an unconfigured rail refuses to open a session. It "
        "cannot be forced open from the KoreNet side.",
        "<b>Separate arming</b> &mdash; capturing credentials never enables payments. Arming is a "
        "distinct, independently audited action.",
        "<b>Audit trail</b> &mdash; every upload records a correlation identifier, the operator "
        "and the secret names written. Secret values are never recorded.",
    ], s))

    f.append(PageBreak())

    f.append(Paragraph("8. Known constraints", s["h2"]))
    f.append(Paragraph(
        "These are properties of the build currently deployed. They are recorded here because "
        "each one has already caused, or could cause, a misleading result.", s["body"]))
    f.append(_grid([
        [p("<b>Constraint</b>"), p("<b>Effect</b>")],
        [p("<font face='Courier'>rail</font> field ignored"),
         p("The deployed image writes the live slot regardless of the rail requested. A second "
           "upload replaces the first rather than creating a parallel set. Bank contacts are "
           "instructed to send one set and omit the field.")],
        [p("No Standard Bank page"),
         p("<font face='Courier'>/h2h-credentials</font> returns 404 on every backend. Capture is "
           "API or verbal only.")],
        [p("Missing token returns 500"),
         p("The authorisation filter dereferences an absent <font face='Courier'>X-Source</font> "
           "header. The request is still rejected, but the status code is wrong and the message "
           "is unhelpful to a bank engineer.")],
        [p("Shared deployment"),
         p("An image change affects both banks simultaneously. New bank onboarding is therefore "
           "staged onto a separate deployment first.")],
    ], [40 * mm, 120 * mm], s))

    f.append(Paragraph("9. Current status", s["h2"]))
    f.append(_grid([
        [p("<b>Item</b>"), p("<b>FNB</b>"), p("<b>Standard Bank</b>")],
        [p("Host and TLS"), p("live"), p("live")],
        [p("API routes"), p("live"), p("live")],
        [p("Upload token"), p("configured"), p("configured")],
        [p("Credential capture"), p("complete"), p("awaiting bank")],
        [p("Rail armed"), p("no"), p("no")],
        [p("Browser page"), p("yes"), p("no")],
    ], [56 * mm, 52 * mm, 52 * mm], s))

    f.append(Spacer(1, 8))
    f.append(HRFlowable(width="100%", thickness=0.7, color=ACCENT, spaceAfter=8))
    f.append(Paragraph(f"Prepared by {author}, KoreNet &nbsp;|&nbsp; Reference {reference}", s["body"]))
    f.append(Paragraph(
        "Internal document. Contains no credentials, tokens or secret values.", s["note"]))

    doc.build(f)
    return output


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path,
                    default=Path("docs/corridors/KoreNet_ZAR_Corridor_FNB_StandardBank.pdf"))
    ap.add_argument("--reference", default="KN-CORRIDOR-ZAR-001")
    ap.add_argument("--author", default="Bryan Maiden")
    args = ap.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    out = build(args.output, args.reference, args.author)
    print(f"written: {out.resolve()}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
