#!/usr/bin/env python3
"""Generate the ABN AMRO ISO 20022 credential request pack (PDF) for the bank contact."""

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

API_BASE = "https://abnamro.korenet.cloud"
PORTAL_UI = "https://abnamro.korenet.cloud/iso20022-credentials"
STATUS_PATH = "/api/v1/abnamro/iso20022/credentials/status"
UPLOAD_PATH = "/api/v1/abnamro/iso20022/credentials"
INTEGRATION_PATH = "/api/v1/abnamro/iso20022/integration"
CONFIRMATION_PHRASE = "CONFIRM ABN AMRO PORTAL CREDENTIALS"
TOKEN_HEADER = "X-AbnAmro-Portal-Credential-Token"


def build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "title", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=19, leading=23, textColor=NAVY, spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "subtitle", parent=base["Normal"], fontName="Helvetica",
            fontSize=10.5, leading=14, textColor=GREY, spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=12.5, leading=16, textColor=NAVY, spaceBefore=12, spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=10, leading=14.5, alignment=TA_LEFT, spaceAfter=6,
        ),
        "mono": ParagraphStyle(
            "mono", parent=base["Normal"], fontName="Courier",
            fontSize=8.6, leading=11.5, textColor=NAVY,
        ),
        "note": ParagraphStyle(
            "note", parent=base["Normal"], fontName="Helvetica-Oblique",
            fontSize=9, leading=12.5, textColor=GREY, spaceBefore=4,
        ),
    }


def _table(rows: list[list], widths: list[float], s: dict[str, ParagraphStyle]) -> Table:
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


def credential_table(s: dict[str, ParagraphStyle]) -> Table:
    p = lambda x: Paragraph(x, s["body"])  # noqa: E731
    return _table([
        [p("<b>Item</b>"), p("<b>Description</b>")],
        [p("Client ID"), p("OAuth client identifier issued for the KoreNet ISO 20022 integration.")],
        [p("Client Secret"), p("OAuth client secret paired with the Client ID above.")],
        [p("API Key"), p("Subscription / gateway key presented on each API call.")],
        [p("API Base URL"), p("ISO 20022 endpoint KoreNet should call for this rail.")],
    ], [42 * mm, 118 * mm], s)


def entity_table(s: dict[str, ParagraphStyle]) -> Table:
    p = lambda x: Paragraph(x, s["body"])  # noqa: E731
    return _table([
        [p("<b>Entity</b>"), p("<b>BIC</b>"), p("<b>Country</b>")],
        [p("ABN AMRO Bank N.V. (UK Branch)"), p("FTSBGB2L"), p("GB")],
        [p("ABN AMRO Clearing Bank N.V."), p("ABNCSGSG"), p("SG")],
        [p("ABN AMRO Clearing Bank N.V., Singapore Branch"), p("FGCISGS1"), p("SG")],
    ], [96 * mm, 34 * mm, 30 * mm], s)


def code_block(text: str, s: dict[str, ParagraphStyle]) -> Table:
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


def bullets(items: list[str], s: dict[str, ParagraphStyle]) -> ListFlowable:
    return ListFlowable(
        [ListItem(Paragraph(i, s["body"]), leftIndent=12) for i in items],
        bulletType="bullet", start="•", leftIndent=14,
    )


def build(output: Path, contact: str, contact_email: str, sender: str, reference: str) -> Path:
    s = build_styles()
    generated = datetime.now(timezone.utc).strftime("%d %B %Y")

    doc = SimpleDocTemplate(
        str(output), pagesize=A4,
        leftMargin=25 * mm, rightMargin=25 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title="ABN AMRO ISO 20022 Credential Request",
        author="KoreNet",
    )

    f: list = []
    f.append(Paragraph("ABN AMRO &mdash; ISO 20022 Integration", s["title"]))
    f.append(Paragraph(
        f"Credential request and onboarding instructions &nbsp;|&nbsp; "
        f"Reference {reference} &nbsp;|&nbsp; {generated}", s["subtitle"]))
    f.append(HRFlowable(width="100%", thickness=1.1, color=ACCENT, spaceAfter=10))

    f.append(Paragraph(f"For the attention of: {contact} &lt;{contact_email}&gt;", s["body"]))
    f.append(Paragraph(f"From: {sender}, KoreNet", s["body"]))

    f.append(Paragraph("1. Why we are writing", s["h2"]))
    f.append(Paragraph(
        "KoreNet's ISO 20022 integration to ABN AMRO is built and deployed, but the rail is "
        "<b>inactive</b> because no credentials have been captured. The rail is deliberately "
        "fail-closed: without credentials it refuses to open a session, and it cannot be "
        "overridden from our side. This is a control, not a defect.", s["body"]))
    f.append(Paragraph(
        "We are therefore requesting the ISO 20022 credential set so the rail can be activated "
        "and tested.", s["body"]))

    f.append(Paragraph("2. Entities in scope", s["h2"]))
    f.append(Paragraph(
        "KoreNet holds the following ABN AMRO entities in its correspondent reference data. "
        "Please confirm which the credentials cover.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(entity_table(s))

    f.append(Paragraph("3. What we need", s["h2"]))
    f.append(Paragraph(
        "Four values, issued for the <b>ISO 20022</b> payment-initiation channel.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(credential_table(s))
    f.append(Spacer(1, 6))
    f.append(Paragraph(
        "If a <b>sandbox</b> credential set is also available, please issue both. KoreNet stores "
        "sandbox and production under separate Key Vault entries and resolves them independently, "
        "so loading one cannot affect the other. Sandbox lets us prove the integration end-to-end "
        "before anything is pointed at production.", s["body"]))
    f.append(Paragraph("ABN AMRO developer program", s["h2"]))
    f.append(Paragraph(
        "An ABN AMRO developer-program subscription is directly useful for the <b>sandbox rail</b>. "
        "Please provide the sandbox Client ID, Client Secret, API/subscription key and API base URL, "
        "and confirm the OAuth token URL, OAuth scope, payment-initiation path and payment-status "
        "path shown in the developer portal. These values let KoreNet prove OAuth, API-key "
        "presentation and ISO 20022 request/response handling without production authority.", s["body"]))
    f.append(Paragraph(
        "Developer credentials are <b>sandbox-only</b>. They must never be loaded into the "
        "production rail and cannot authorize a production payment.", s["note"]))

    f.append(Paragraph("4. How to deliver them securely", s["h2"]))
    f.append(Paragraph("Please do <b>not</b> send these by email. Any option below is acceptable:", s["body"]))
    f.append(bullets([
        "<b>Option A &mdash; secure upload page (recommended).</b> Open the page below, select "
        "sandbox or production, and enter the credentials plus the upload token supplied separately.",
        "<b>Option B &mdash; verbal handover.</b> Call the KoreNet contact below and read the values out.",
        "<b>Option C &mdash; API.</b> If your team prefers machine-to-machine, see section 6.",
    ], s))
    f.append(code_block(PORTAL_UI, s))
    f.append(Paragraph(
        "The upload token is not embedded in the page. It remains reusable for authorised "
        "credential rotation or replacement.", s["note"]))

    f.append(Paragraph("5. Checking the current state", s["h2"]))
    f.append(Paragraph("These endpoints are read-only and return no secret values:", s["body"]))
    f.append(code_block(f"GET {API_BASE}{STATUS_PATH}\nGET {API_BASE}{INTEGRATION_PATH}", s))
    f.append(Paragraph(
        "Before onboarding, <font face='Courier'>clientIdConfigured</font>, "
        "<font face='Courier'>clientSecretConfigured</font> and "
        "<font face='Courier'>apiKeyConfigured</font> all read <font face='Courier'>false</font>. "
        "After a successful upload, <font face='Courier'>fullyConfigured</font> becomes "
        "<font face='Courier'>true</font> for that rail.", s["body"]))

    f.append(PageBreak())

    f.append(Paragraph("6. API upload (optional, for your integration team)", s["h2"]))
    f.append(Paragraph(
        "This route requires the upload token KoreNet will supply separately. Without "
        "it the endpoint returns HTTP 401 and no credentials are accepted.", s["body"]))
    f.append(code_block(f"""
POST {API_BASE}{UPLOAD_PATH}
Content-Type: application/json
{TOKEN_HEADER}: <upload token supplied separately>

{{
  "clientId": "<client id>",
  "clientSecret": "<client secret>",
  "apiKey": "<api key>",
  "baseUrl": "<endpoint URL, optional>",
  "rail": "production",
  "confirmationPhrase": "{CONFIRMATION_PHRASE}"
}}
""", s))
    f.append(Paragraph(
        f"The <font face='Courier'>confirmationPhrase</font> must match exactly, character for "
        f"character: <b>{CONFIRMATION_PHRASE}</b>. Any variation is rejected and nothing is "
        f"stored. <font face='Courier'>baseUrl</font> may be omitted to accept the default.", s["body"]))
    f.append(Paragraph(
        "Set <font face='Courier'>\"rail\": \"sandbox\"</font> to load the sandbox set. The two "
        "rails are stored under different Key Vault entries, so loading one does not overwrite "
        "the other. Omitting the field targets production.", s["body"]))

    f.append(Paragraph("7. What happens after you upload", s["h2"]))
    f.append(bullets([
        "Credentials are written directly to KoreNet's Azure Key Vault. They are never logged, "
        "never written to disk, and are not retrievable by KoreNet operators.",
        "The rail remains <b>inactive</b>. Capturing credentials does not enable payments.",
        "A second, separate authorisation step arms the rail, performed by KoreNet's sovereign "
        "signer and independently audited.",
        "Both steps are reversible &mdash; the rail can be disarmed and credentials rotated at "
        "any time by repeating the upload.",
        "No value moves until both steps are complete and a test exchange has been agreed with you.",
    ], s))

    f.append(Paragraph("8. Messages supported", s["h2"]))
    f.append(Paragraph(
        "The rail is built for the following ISO 20022 messages: "
        "<font face='Courier'>pacs.008.001.08</font> (customer credit transfer), "
        "<font face='Courier'>pacs.002.001.10</font> (payment status report), and "
        "<font face='Courier'>camt.054.001.08</font> (debit/credit notification). "
        "If ABN AMRO requires different versions, please tell us and we will align.", s["body"]))

    f.append(Paragraph("9. Security notes", s["h2"]))
    f.append(bullets([
        "The upload endpoint is authenticated and rejects unauthenticated requests.",
        "Every upload is written to an immutable audit trail with a correlation identifier.",
        "If you receive the error <i>&ldquo;ABN AMRO portal credential upload is not "
        "configured&rdquo;</i>, this is a KoreNet-side configuration issue and not a problem with "
        "your credentials. Stop and notify the contact below.",
        "Should credentials be exposed at any point, notify KoreNet immediately &mdash; rotation "
        "is a single operation on our side.",
    ], s))

    f.append(Paragraph("10. Summary of what we are asking for", s["h2"]))
    f.append(bullets([
        "<b>Production credential set</b> &mdash; Client ID, Client Secret, API Key, API Base URL. Required.",
        "<b>Sandbox credential set</b> &mdash; the same four items for the sandbox environment. "
        "Optional, but strongly preferred so we can prove the integration without touching production.",
        "<b>Entity confirmation</b> &mdash; which of the BICs in section 2 the credentials cover.",
        "Delivered verbally or by API &mdash; never by email.",
    ], s))

    f.append(Spacer(1, 8))
    f.append(HRFlowable(width="100%", thickness=0.7, color=ACCENT, spaceAfter=8))
    f.append(Paragraph(
        f"KoreNet contact: {sender} &nbsp;|&nbsp; Reference {reference}", s["body"]))
    f.append(Paragraph(
        "This document contains no credentials or secret values.", s["note"]))

    doc.build(f)
    return output


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path,
                    default=Path("docs/abn_amro/KoreNet_AbnAmro_ISO20022_Credential_Request.pdf"))
    ap.add_argument("--contact", default="ABN AMRO Integration Team")
    ap.add_argument("--contact-email", default="integration@abnamro.com")
    ap.add_argument("--sender", default="Bryan Maiden")
    ap.add_argument("--reference", default="KN-ABNAMRO-ISO20022-001")
    args = ap.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    out = build(args.output, args.contact, args.contact_email, args.sender, args.reference)
    print(f"written: {out.resolve()}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
