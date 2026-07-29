#!/usr/bin/env python3
"""Generate audience-specific FNB, Standard Bank and ABN AMRO corridor topology packs."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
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
BLUE = colors.HexColor("#1B6CA8")
LIGHT = colors.HexColor("#EEF3F8")
GREY = colors.HexColor("#5A6672")
GREEN = colors.HexColor("#1E7B4D")
AMBER = colors.HexColor("#9A6700")
RED = colors.HexColor("#8B1A1A")
OUT_DIR = Path("docs/corridors/final-bank-packs")

BANKS = {
    "fnb": {
        "name": "First National Bank",
        "short": "FNB",
        "bic": "FIRNZAJJ",
        "host": "fnb.korenet.cloud",
        "routes": "api/v1/fnb, /portal, /treasury, /iso20022",
        "upload": "/api/v1/fnb/portal/credentials",
        "page": "https://fnb.korenet.cloud/fnb-credentials",
        "token": "X-Fnb-Portal-Credential-Token",
        "phrase": "CONFIRM FNB PORTAL CREDENTIALS",
        "secret": "BANK-FNB-*",
        "state": "Credentials captured; rail remains disarmed",
        "state_color": GREEN,
    },
    "standardbank": {
        "name": "The Standard Bank of South Africa",
        "short": "Standard Bank",
        "bic": "SBZAZAJJ",
        "host": "standardbank.korenet.cloud",
        "routes": "api/v1/standardbank/h2h, /iso20022, /rails",
        "upload": "/api/v1/standardbank/h2h/credentials",
        "page": "https://standardbank.korenet.cloud/h2h-credentials",
        "token": "X-StandardBank-Portal-Credential-Token",
        "phrase": "CONFIRM STANDARD BANK PORTAL CREDENTIALS",
        "secret": "STANDARD-BANK-*",
        "state": "Upload page live; awaiting credentials; rail disarmed",
        "state_color": AMBER,
    },
    "abnamro": {
        "name": "ABN AMRO Bank N.V.",
        "short": "ABN AMRO",
        "bic": "FTSBGB2L / ABNCSGSG / FGCISGS1",
        "host": "abnamro.korenet.cloud",
        "routes": "api/v1/abnamro/iso20022",
        "upload": "/api/v1/abnamro/iso20022/credentials",
        "page": "API credential capture (web page not yet published)",
        "token": "X-AbnAmro-Portal-Credential-Token",
        "phrase": "CONFIRM ABN AMRO PORTAL CREDENTIALS",
        "secret": "ABN-AMRO-* / ABN-AMRO-SANDBOX-*",
        "state": "API live; production and sandbox credentials awaiting capture",
        "state_color": GREEN,
    },
}


def styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Helvetica-Bold",
                                fontSize=19, leading=23, textColor=NAVY, spaceAfter=2),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontName="Helvetica",
                              fontSize=10.5, leading=14, textColor=GREY, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold",
                             fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=5),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica",
                               fontSize=9.6, leading=13.8, spaceAfter=6),
        "mono": ParagraphStyle("mono", parent=base["Normal"], fontName="Courier",
                               fontSize=7.6, leading=10.1, textColor=NAVY),
        "note": ParagraphStyle("note", parent=base["Normal"], fontName="Helvetica-Oblique",
                               fontSize=8.8, leading=12.2, textColor=GREY, spaceAfter=5),
    }


def p(text: str, s: dict[str, ParagraphStyle]) -> Paragraph:
    return Paragraph(text, s["body"])


def table(rows: list[list[Paragraph]], widths: list[float]) -> Table:
    result = Table(rows, colWidths=widths, repeatRows=1)
    result.setStyle(TableStyle([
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
    return result


def code(text: str, s: dict[str, ParagraphStyle]) -> Table:
    escaped = "<br/>".join(
        line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;")
        for line in text.strip("\n").split("\n")
    )
    result = Table([[Paragraph(escaped, s["mono"])]], colWidths=[162 * mm])
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C6D2DE")),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return result


def bullets(items: list[str], s: dict[str, ParagraphStyle]) -> ListFlowable:
    return ListFlowable(
        [ListItem(p(item, s), leftIndent=12) for item in items],
        bulletType="bullet", start="•", leftIndent=14,
    )


def build(audience_key: str) -> Path:
    audience = BANKS[audience_key]
    s = styles()
    generated = datetime.now(timezone.utc).strftime("%d %B %Y %H:%M UTC")
    output = OUT_DIR / f"KoreNet_ThreeBank_Corridor_Topology_for_{audience['short'].replace(' ', '')}.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output), pagesize=A4,
        leftMargin=24 * mm, rightMargin=24 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
        title=f"KoreNet Three-Bank Corridor Topology for {audience['short']}", author="KoreNet",
    )
    flow: list = []
    flow.append(Paragraph(f"KoreNet Corridor Pack &mdash; {audience['short']}", s["title"]))
    flow.append(Paragraph(
        f"Three-bank topology, pipelines and rails &nbsp;|&nbsp; Prepared for {audience['name']} "
        f"&nbsp;|&nbsp; {generated}", s["sub"]))
    flow.append(HRFlowable(width="100%", thickness=1.1, color=BLUE, spaceAfter=10))
    flow.append(p(
        f"This version is addressed to <b>{audience['name']}</b>. It shows that bank's pipeline "
        "in the wider KoreNet corridor with FNB, Standard Bank and ABN AMRO. It contains no "
        "credentials, upload tokens or secret values.", s))

    flow.append(Paragraph("1. Three-bank topology", s["h2"]))
    flow.append(code("""
 FNB (FIRNZAJJ)               STANDARD BANK (SBZAZAJJ)          ABN AMRO
 fnb.korenet.cloud            standardbank.korenet.cloud        abnamro.korenet.cloud
       | /api                         | /api                           | /api
       +------------------------------+--------------------------------+
                                      v
                    +-----------------------------------+
                    | KoreNet ingress + .NET API fabric |
                    | FNB + Standard: shared deployment |
                    | ABN AMRO: isolated staged deploy  |
                    +-----------------+-----------------+
                                      |
                    +-----------------v-----------------+
                    | Azure Key Vault: koreconfigsa     |
                    | federated workload identity       |
                    +--------+-------------+------------+
                             |             |
                  BANK-FNB-* | STANDARD-*  | ABN-AMRO-*
                             |             | ABN-AMRO-SANDBOX-*
                             v             v
                    BANK-SPECIFIC GATEWAYS / RAILS
""", s))
    flow.append(p(
        "The corridor shares infrastructure, not bank credentials. Each institution retains an "
        "independent OAuth client, upload token, confirmation phrase, secret namespace and rail state.", s))

    flow.append(Paragraph("2. Pipelines", s["h2"]))
    rows = [[p("<b>Bank pipeline</b>", s), p("<b>Host / routes</b>", s),
             p("<b>Capture / current state</b>", s)]]
    for bank in BANKS.values():
        state_style = ParagraphStyle(
            f"state-{bank['short']}", parent=s["body"], textColor=bank["state_color"],
            fontName="Helvetica-Bold")
        rows.append([
            p(f"<b>{bank['short']}</b><br/>{bank['bic']}", s),
            p(f"<font face='Courier'>{bank['host']}</font><br/>{bank['routes']}", s),
            Paragraph(f"{bank['state']}<br/><font face='Courier'>{bank['page']}</font>", state_style),
        ])
    flow.append(table(rows, [37 * mm, 61 * mm, 64 * mm]))

    flow.append(PageBreak())
    flow.append(Paragraph("3. Rails", s["h2"]))
    flow.append(table([
        [p("<b>Bank</b>", s), p("<b>Rail</b>", s), p("<b>Purpose</b>", s), p("<b>Credential slot</b>", s)],
        [p("FNB", s), p("production", s), p("Live ZAR payment initiation and treasury", s), p("BANK-FNB-*", s)],
        [p("Standard Bank", s), p("production", s), p("Live ZAR / H2H dispatch", s), p("STANDARD-BANK-*", s)],
        [p("Standard Bank", s), p("sandbox / h2h", s), p("Defined in rail-aware source; not independently writable on the serving image", s), p("STANDARD-BANK-SANDBOX-* / H2H-*", s)],
        [p("ABN AMRO", s), p("production", s), p("Live ISO 20022", s), p("ABN-AMRO-*", s)],
        [p("ABN AMRO", s), p("sandbox", s), p("Developer credentials and non-production proving", s), p("ABN-AMRO-SANDBOX-*", s)],
    ], [31 * mm, 30 * mm, 67 * mm, 34 * mm]))
    flow.append(Spacer(1, 5))
    flow.append(p(
        "ABN AMRO developer credentials belong in the <b>sandbox</b> rail. They are useful: they "
        "let KoreNet prove OAuth, API-key presentation, endpoint compatibility and ISO 20022 "
        "request/response handling without touching production. They do not authorize production "
        "payments and must never be copied into the production slot.", s))

    flow.append(Paragraph("4. Credential isolation", s["h2"]))
    flow.append(table([
        [p("<b>Control</b>", s), p("<b>FNB</b>", s), p("<b>Standard Bank</b>", s), p("<b>ABN AMRO</b>", s)],
        [p("Secret prefix", s), p("BANK-FNB-*", s), p("STANDARD-BANK-*", s), p("ABN-AMRO-*", s)],
        [p("Upload header", s), p(BANKS["fnb"]["token"], s), p(BANKS["standardbank"]["token"], s), p(BANKS["abnamro"]["token"], s)],
        [p("Phrase", s), p(BANKS["fnb"]["phrase"], s), p(BANKS["standardbank"]["phrase"], s), p(BANKS["abnamro"]["phrase"], s)],
        [p("Can share credentials?", s), p("No", s), p("No", s), p("No", s)],
    ], [31 * mm, 42 * mm, 45 * mm, 44 * mm]))
    flow.append(Paragraph("Can the pipelines share credentials? No.", s["h2"]))
    flow.append(p(
        "A bank credential authenticates only to the issuing bank's gateway. Sharing credentials "
        "between pipelines cannot work and would breach the issuing banks' integration controls. "
        "The shared elements are the KoreNet platform, Key Vault and workload identity only.", s))

    flow.append(PageBreak())
    flow.append(Paragraph("5. Pipeline control sequence", s["h2"]))
    flow.append(code("""
 BANK CONTACT                 KORENET                       BANK GATEWAY
      |                          |                                |
      | credentials + token     |                                |
      | + exact phrase          |                                |
      |------------------------>| validate, write Key Vault      |
      |<------------------------| status + correlationId         |
      |                          |                                |
      |          SEPARATE ARMING GATE (not performed by upload)  |
      |                          |                                |
      |                          | pacs.008 initiation ---------->|
      |                          |<---------- pacs.002 status     |
      |                          |<---------- camt.054 notice     |
      |                          | reconcile / audit              |

 No credentials -> fail closed.  Not armed -> dispatch refused.
""", s))

    flow.append(Paragraph("6. Corridor relationships", s["h2"]))
    flow.append(bullets([
        "<b>FNB ↔ Standard Bank:</b> domestic ZAR corridor. Each endpoint authenticates to its own bank; KoreNet correlates status and reconciliation across the shared API fabric.",
        "<b>FNB ↔ ABN AMRO:</b> cross-border/correspondent corridor through ABN AMRO's ISO 20022 production or sandbox rail. Developer credentials support sandbox proving only.",
        "<b>Standard Bank ↔ ABN AMRO:</b> correspondent ISO 20022 corridor. Standard Bank H2H and ABN AMRO credentials remain independent even where one payment traverses both pipelines.",
        "<b>Three-bank route:</b> KoreNet can orchestrate a route across all three only after every participating rail is configured, armed and compliant. No upload step arms a rail.",
    ], s))

    flow.append(Paragraph("7. Audience-specific handoff", s["h2"]))
    flow.append(table([
        [p("<b>Item</b>", s), p(f"<b>{audience['short']}</b>", s)],
        [p("Host", s), p(f"https://{audience['host']}", s)],
        [p("Credential page / method", s), p(audience["page"], s)],
        [p("Upload endpoint", s), p(audience["upload"], s)],
        [p("Upload header", s), p(audience["token"], s)],
        [p("Confirmation phrase", s), p(audience["phrase"], s)],
        [p("Current state", s), p(audience["state"], s)],
    ], [49 * mm, 113 * mm]))
    if audience_key == "abnamro":
        flow.append(p(
            "ABN AMRO corridors in this pack: <b>ABN AMRO ↔ FNB</b> and "
            "<b>ABN AMRO ↔ Standard Bank</b>, plus the complete three-bank route. Developer "
            "credentials should be loaded only into ABN AMRO's sandbox rail.", s))

    flow.append(Spacer(1, 8))
    flow.append(HRFlowable(width="100%", thickness=0.7, color=BLUE, spaceAfter=8))
    flow.append(p("Prepared by Bryan Maiden, KoreNet. Internal/partner integration document.", s))
    flow.append(Paragraph("Contains no credentials, tokens or secret values.", s["note"]))

    doc.build(flow)
    return output


def main() -> None:
    for audience in BANKS:
        output = build(audience)
        print(f"written: {output.resolve()} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
