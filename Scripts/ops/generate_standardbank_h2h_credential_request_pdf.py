#!/usr/bin/env python3
"""Generate the Standard Bank H2H credential request pack (PDF) for the bank contact."""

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

<<<<<<< HEAD
PORTAL_UI = "https://standardbank.korenet.cloud/h2h-credentials"
API_BASE = "https://standardbank.korenet.cloud"
=======
PORTAL_UI = "https://standardbank.edge.korenet.cloud/h2h-credentials"
API_BASE = "https://standardbank.edge.korenet.cloud"
>>>>>>> origin/main
STATUS_PATH = "/api/v1/standardbank/h2h/credentials/status"
UPLOAD_PATH = "/api/v1/standardbank/h2h/credentials"
CONFIRMATION_PHRASE = "CONFIRM STANDARD BANK PORTAL CREDENTIALS"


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


def credential_table(s: dict[str, ParagraphStyle]) -> Table:
    rows = [
        [Paragraph("<b>Item</b>", s["body"]), Paragraph("<b>Description</b>", s["body"])],
        [Paragraph("Client ID", s["body"]),
         Paragraph("OAuth client identifier issued for the KoreNet H2H integration.", s["body"])],
        [Paragraph("Client Secret", s["body"]),
         Paragraph("OAuth client secret paired with the Client ID above.", s["body"])],
        [Paragraph("API Key", s["body"]),
         Paragraph("Subscription / gateway key presented on each H2H API call.", s["body"])],
        [Paragraph("API Base URL", s["body"]),
         Paragraph("Host-to-Host endpoint KoreNet should call for this rail.", s["body"])],
    ]
    t = Table(rows, colWidths=[42 * mm, 118 * mm])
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


<<<<<<< HEAD
def build(output: Path, contact: str, contact_email: str, sender: str, reference: str) -> Path:
=======
def build(output: Path, contact: str, sender: str, reference: str) -> Path:
>>>>>>> origin/main
    s = build_styles()
    generated = datetime.now(timezone.utc).strftime("%d %B %Y")

    doc = SimpleDocTemplate(
        str(output), pagesize=A4,
        leftMargin=25 * mm, rightMargin=25 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title="Standard Bank Host-to-Host Credential Request",
        author="KoreNet",
    )

    f: list = []
    f.append(Paragraph("Standard Bank &mdash; Host-to-Host Integration", s["title"]))
    f.append(Paragraph(
        f"Credential request and onboarding instructions &nbsp;|&nbsp; "
        f"Reference {reference} &nbsp;|&nbsp; {generated}", s["subtitle"]))
    f.append(HRFlowable(width="100%", thickness=1.1, color=ACCENT, spaceAfter=10))

<<<<<<< HEAD
    f.append(Paragraph(f"For the attention of: {contact} &lt;{contact_email}&gt;", s["body"]))
=======
    f.append(Paragraph(f"For the attention of: {contact}", s["body"]))
>>>>>>> origin/main
    f.append(Paragraph(
        "This document sets out what KoreNet requires from Standard Bank to complete the "
        "Host-to-Host (H2H) integration, how the credentials should be delivered, and what "
        "happens once they are received.", s["body"]))

    f.append(Paragraph("1. Purpose", s["h2"]))
    f.append(Paragraph(
        "KoreNet's integration to Standard Bank is built and deployed, but the Host-to-Host rail "
        "cannot be activated because no credentials have been issued to us for it. The platform is "
        "deliberately fail-closed: without captured credentials the rail refuses to open a session, "
        "and it cannot be armed or overridden from our side. This is a control, not a defect.", s["body"]))
    f.append(Paragraph(
        "We are therefore requesting the H2H credential set so the rail can be activated and tested.", s["body"]))

    f.append(Paragraph("2. What we need", s["h2"]))
    f.append(Paragraph(
        "Four values, issued for the <b>Host-to-Host (ISO 20022 / SWIFT dispatch)</b> rail specifically. "
        "If Standard Bank issues separate credentials for general Open Banking and for H2H, it is the "
        "H2H set we require.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(credential_table(s))
    f.append(Spacer(1, 6))
    f.append(Paragraph(
<<<<<<< HEAD
        "Please send <b>one set only</b> &mdash; the live H2H set. The build currently deployed stores a "
        "single credential set, so a sandbox set sent now would <b>replace</b> the live one rather than "
        "sit alongside it. If Standard Bank also issues sandbox credentials, please hold them; KoreNet "
        "will request them once separate storage is released.", s["body"]))

    f.append(Paragraph("3. How to deliver them securely", s["h2"]))
    f.append(Paragraph("Please do <b>not</b> send these by email. Any option below is acceptable:", s["body"]))
    f.append(bullets([
        "<b>Option A &mdash; secure upload page (recommended).</b> Open the page below, paste "
        "the four values and the upload token KoreNet sent you separately, and submit. Nothing "
        "is stored in your browser.",
        "<b>Option B &mdash; verbal handover.</b> Call the KoreNet contact below and read the "
        "values out.",
        "<b>Option C &mdash; API.</b> If your team prefers machine-to-machine, see section 5.",
    ], s))
    f.append(Spacer(1, 4))
    f.append(code_block(PORTAL_UI, s))
    f.append(Paragraph(
        "The page is served over TLS on KoreNet's own domain and posts directly to the capture "
        "endpoint. It requires the upload token, which is deliberately not embedded in the page.",
        s["note"]))
=======
        "If a <b>sandbox</b> credential set is also available, please issue both. KoreNet keeps sandbox "
        "and production as fully independent rails, and having sandbox lets us prove the integration "
        "end-to-end before anything is pointed at production.", s["body"]))

    f.append(Paragraph("3. How to deliver them securely", s["h2"]))
    f.append(Paragraph("Please do <b>not</b> send these by email. Either option below is acceptable:", s["body"]))
    f.append(bullets([
        f"<b>Option A &mdash; secure upload page.</b> Enter them directly at "
        f"<font color='#1B6CA8'>{PORTAL_UI}</font>. Values are written straight into our "
        "Azure Key Vault and are not visible to KoreNet staff in transit or at rest.",
        "<b>Option B &mdash; verbal handover.</b> Call the KoreNet contact below and read the values out.",
        "<b>Option C &mdash; API.</b> If your team prefers machine-to-machine, see section 5.",
    ], s))
    f.append(Paragraph(
        "Options A and C require a one-time upload token, which KoreNet will issue to you directly "
        "and separately from this document.", s["note"]))
>>>>>>> origin/main

    f.append(Paragraph("4. Checking the current state", s["h2"]))
    f.append(Paragraph("This endpoint is read-only and returns no secret values:", s["body"]))
    f.append(code_block(f"GET {API_BASE}{STATUS_PATH}", s))
    f.append(Paragraph(
<<<<<<< HEAD
        "Before onboarding, <font face='Courier'>clientIdConfigured</font>, "
        "<font face='Courier'>clientSecretConfigured</font> and "
        "<font face='Courier'>apiKeyConfigured</font> all read <font face='Courier'>false</font>. "
        "After a successful upload, <font face='Courier'>fullyConfigured</font> becomes "
        "<font face='Courier'>true</font>.", s["body"]))
=======
        "Before onboarding, every <font face='Courier'>h2H*Configured</font> flag reads "
        "<font face='Courier'>false</font>. After a successful upload, "
        "<font face='Courier'>h2HFullyConfigured</font> becomes <font face='Courier'>true</font>.", s["body"]))
>>>>>>> origin/main

    f.append(PageBreak())

    f.append(Paragraph("5. API upload (optional, for your integration team)", s["h2"]))
<<<<<<< HEAD
    f.append(Paragraph(
        "This route requires the one-time upload token KoreNet will supply separately. Without "
        "it the endpoint returns HTTP 503 and no credentials are accepted.", s["body"]))
=======
>>>>>>> origin/main
    f.append(code_block(f"""
POST {API_BASE}{UPLOAD_PATH}
Content-Type: application/json
X-StandardBank-Portal-Credential-Token: <upload token supplied separately>

{{
<<<<<<< HEAD
  "clientId": "<client id>",
  "clientSecret": "<client secret>",
  "apiKey": "<api key>",
  "baseUrl": "<endpoint URL, optional>",
=======
  "rail": "h2h",
  "clientId": "<H2H client id>",
  "clientSecret": "<H2H client secret>",
  "apiKey": "<H2H api key>",
  "baseUrl": "<H2H endpoint URL>",
>>>>>>> origin/main
  "confirmationPhrase": "{CONFIRMATION_PHRASE}"
}}
""", s))
    f.append(Paragraph(
        f"The <font face='Courier'>confirmationPhrase</font> must match exactly, character for "
        f"character: <b>{CONFIRMATION_PHRASE}</b>. Any variation is rejected. "
        f"<font face='Courier'>baseUrl</font> may be omitted to accept the default.", s["body"]))
    f.append(Paragraph(
<<<<<<< HEAD
        "<b>Do not send a <font face='Courier'>rail</font> field.</b> The deployed build ignores it and "
        "always writes the live slot, so naming a rail does not create a separate set &mdash; it "
        "silently replaces the live one.", s["body"]))
    f.append(Paragraph(
        "Send this call <b>once</b>. Each successful upload overwrites the previous values. To correct "
        "a value later, resend the complete set of four rather than a partial update.", s["body"]))
=======
        "Set <font face='Courier'>\"rail\": \"sandbox\"</font> to load the sandbox set. Each rail is "
        "stored independently &mdash; loading one does not affect the other.", s["body"]))
>>>>>>> origin/main

    f.append(Paragraph("6. What happens after you upload", s["h2"]))
    f.append(bullets([
        "Credentials are written directly to KoreNet's Azure Key Vault. They are never logged, "
        "never written to disk, and are not retrievable by KoreNet operators.",
        "The rail remains <b>inactive</b>. Capturing credentials does not enable payments.",
<<<<<<< HEAD
        "The rail starts <b>disarmed</b>. A second, separate authorisation step arms it, performed "
        "by KoreNet's sovereign signer and independently audited.",
=======
        "Each rail is independent and starts <b>disarmed</b>. A second, separate authorisation "
        "step arms it, performed by KoreNet's sovereign signer and independently audited.",
>>>>>>> origin/main
        "A disarmed rail cannot transmit, but its payment statuses remain readable &mdash; so "
        "anything already in flight can still be reconciled.",
        "Both steps are reversible &mdash; the rail can be disarmed and credentials rotated at any time.",
        "No value moves until both steps are complete and a test exchange has been agreed with you.",
    ], s))

    f.append(Paragraph("7. Security notes", s["h2"]))
    f.append(bullets([
        "The upload endpoint is authenticated and rejects unauthenticated requests.",
        "Every upload is written to an immutable audit trail with a correlation identifier.",
        "If you receive the error <i>&ldquo;Standard Bank portal credential upload is not "
        "configured&rdquo;</i>, this is a KoreNet-side configuration issue and not a problem with "
        "your credentials. Stop and notify the contact below.",
        "Should credentials be exposed at any point, notify KoreNet immediately &mdash; rotation is "
        "a single operation on our side.",
    ], s))

    f.append(Paragraph("8. Summary of what we are asking for", s["h2"]))
    f.append(bullets([
        "<b>H2H credential set</b> &mdash; Client ID, Client Secret, API Key, API Base URL. Required.",
<<<<<<< HEAD
        "<b>One set only</b> &mdash; please do not send sandbox credentials at this stage. They would "
        "replace the live set rather than sit alongside it.",
        "Delivered via the secure upload page, verbally, or by API &mdash; never by email.",
        "Delivered verbally or by API &mdash; never by email.",
=======
        "<b>Sandbox credential set</b> &mdash; the same four items for the sandbox environment. "
        "Optional, but strongly preferred so we can prove the integration without touching production.",
        "Delivered via the secure upload page, verbally, or by API &mdash; never by email.",
>>>>>>> origin/main
    ], s))

    f.append(Paragraph("9. Contact", s["h2"]))
    f.append(Paragraph(
        f"{sender}<br/>KoreNet &mdash; Banking Integration<br/>"
        f"Reference: {reference}", s["body"]))

    f.append(Spacer(1, 10))
    f.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#C6D2DE")))
    f.append(Paragraph(
        "This document contains no credentials or secret material and may be forwarded within "
        "Standard Bank as required.", s["note"]))

    doc.build(f)
    return output


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path,
                    default=Path("docs/standard_bank/KoreNet_StandardBank_H2H_Credential_Request.pdf"))
    ap.add_argument("--contact", default="Phemelo")
<<<<<<< HEAD
    ap.add_argument("--contact-email", dest="contact_email", default="phemelo@korenet.cloud")
=======
>>>>>>> origin/main
    ap.add_argument("--sender", default="Bryan Maiden")
    ap.add_argument("--reference", default="KN-SB-H2H-ONBOARD-001")
    args = ap.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
<<<<<<< HEAD
    out = build(args.output, args.contact, args.contact_email, args.sender, args.reference)
=======
    out = build(args.output, args.contact, args.sender, args.reference)
>>>>>>> origin/main
    print(f"written: {out.resolve()}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
