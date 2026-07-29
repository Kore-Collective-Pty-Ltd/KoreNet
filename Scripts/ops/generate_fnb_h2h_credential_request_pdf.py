#!/usr/bin/env python3
"""Generate the FNB Host-to-Host credential request pack (PDF) for the bank contact."""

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

PORTAL_UI = "https://fnb.korenet.cloud/fnb-credentials"
API_BASE = "https://api.korenet.cloud"
STATUS_PATH = "/api/v1/fnb/portal/credentials/status"
UPLOAD_PATH = "/api/v1/fnb/portal/credentials"
CONFIRMATION_PHRASE = "CONFIRM FNB PORTAL CREDENTIALS"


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
        [Paragraph("<b>Item</b>", s["body"]),
         Paragraph("<b>Description</b>", s["body"]),
         Paragraph("<b>Required</b>", s["body"])],
        [Paragraph("Client ID", s["body"]),
         Paragraph("OAuth client identifier issued for the KoreNet H2H integration.", s["body"]),
         Paragraph("Yes", s["body"])],
        [Paragraph("Client Secret", s["body"]),
         Paragraph("OAuth client secret paired with the Client ID above.", s["body"]),
         Paragraph("Yes", s["body"])],
        [Paragraph("API Base URL", s["body"]),
         Paragraph("Host-to-Host endpoint KoreNet should call. Optional &mdash; a default "
                   "is applied if omitted.", s["body"]),
         Paragraph("No", s["body"])],
    ]
    t = Table(rows, colWidths=[34 * mm, 106 * mm, 20 * mm])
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
def build(output: Path, contact: str, contact_email: str, sender: str, reference: str, reissue: bool) -> Path:
=======
def build(output: Path, contact: str, sender: str, reference: str, reissue: bool) -> Path:
>>>>>>> origin/main
    s = build_styles()
    generated = datetime.now(timezone.utc).strftime("%d %B %Y")

    doc = SimpleDocTemplate(
        str(output), pagesize=A4,
        leftMargin=25 * mm, rightMargin=25 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title="FNB Host-to-Host Credential Request",
        author="KoreNet",
    )

    f: list = []
    f.append(Paragraph("FNB &mdash; Host-to-Host Integration", s["title"]))
    f.append(Paragraph(
        f"Credential {'re-issue' if reissue else 'request'} and onboarding instructions "
        f"&nbsp;|&nbsp; Reference {reference} &nbsp;|&nbsp; {generated}", s["subtitle"]))
    f.append(HRFlowable(width="100%", thickness=1.1, color=ACCENT, spaceAfter=10))

<<<<<<< HEAD
    f.append(Paragraph(f"For the attention of: {contact} &lt;{contact_email}&gt;", s["body"]))
=======
    f.append(Paragraph(f"For the attention of: {contact}", s["body"]))
>>>>>>> origin/main
    f.append(Paragraph(
        "This document sets out what KoreNet requires from First National Bank (BIC FIRNZAJJ) "
        "to complete the Host-to-Host integration, how the credentials should be delivered, "
        "and what happens once they are received.", s["body"]))

    f.append(Paragraph("1. Purpose", s["h2"]))
    if reissue:
        f.append(Paragraph(
            "KoreNet holds a set of FNB client credentials that were loaded some time ago. They "
            "have never successfully completed an authenticated call, and we are unable to confirm "
            "from our side whether they are current, superseded, or were only ever provisional.", s["body"]))
        f.append(Paragraph(
            "Rather than repeatedly attempt authentication against your gateway with credentials "
            "that may be invalid, we are asking you to <b>confirm or re-issue</b> the set below.", s["body"]))
    else:
        f.append(Paragraph(
            "KoreNet's integration to FNB is built and deployed, but the Host-to-Host rail cannot "
            "be activated until client credentials are issued to us. The platform is deliberately "
            "fail-closed: without captured credentials the rail refuses to open a session, and it "
            "cannot be overridden from our side. This is a control, not a defect.", s["body"]))

    f.append(Paragraph("2. What we need", s["h2"]))
    f.append(Paragraph(
        "FNB uses a single credential set for this integration &mdash; there is no separate "
        "sandbox or production pair to supply unless FNB issues them as distinct clients.", s["body"]))
    f.append(Spacer(1, 3))
    f.append(credential_table(s))
    f.append(Spacer(1, 6))
    f.append(Paragraph(
        "If FNB also issues <b>test or sandbox</b> credentials, please supply them as well and "
        "label them clearly. Proving the integration without touching production is preferable "
        "for both sides.", s["body"]))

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

    f.append(Paragraph("4. Checking the current state", s["h2"]))
    f.append(Paragraph("This endpoint is read-only and returns no secret values:", s["body"]))
    f.append(code_block(f"GET {API_BASE}{STATUS_PATH}", s))
    f.append(Paragraph(
<<<<<<< HEAD
        "A successful upload is confirmed by <font face='Courier'>fullyConfigured</font> reading "
        "<font face='Courier'>true</font>.", s["body"]))
    f.append(Paragraph(
=======
>>>>>>> origin/main
        "It reports only whether each item is <i>present</i>. It does not and cannot assert that "
        "FNB will accept them &mdash; that is only established by a live authenticated call.", s["body"]))

    f.append(PageBreak())

    f.append(Paragraph("5. API upload (optional, for your integration team)", s["h2"]))
    f.append(code_block(f"""
POST {API_BASE}{UPLOAD_PATH}
Content-Type: application/json
X-Fnb-Portal-Credential-Token: <upload token supplied separately>

{{
  "clientId": "<FNB client id>",
  "clientSecret": "<FNB client secret>",
  "baseUrl": "<H2H endpoint URL, optional>",
  "confirmationPhrase": "{CONFIRMATION_PHRASE}"
}}
""", s))
    f.append(Paragraph(
        f"The <font face='Courier'>confirmationPhrase</font> must match exactly, character for "
        f"character: <b>{CONFIRMATION_PHRASE}</b>. Any variation is rejected.", s["body"]))

    f.append(Paragraph("6. What happens after you upload", s["h2"]))
    f.append(bullets([
        "Credentials are written directly to KoreNet's Azure Key Vault. They are never logged, "
        "never written to disk, and are not retrievable by KoreNet operators.",
        "Supplying credentials does <b>not</b> authorise any payment. It establishes that KoreNet "
        "can authenticate to FNB, nothing more.",
        "Payment execution is separately gated and gated again by KoreNet's own governance "
        "controls, with an audited confirmation step per transaction.",
        "Credentials can be rotated or revoked by FNB at any time; we will re-capture on request.",
        "We will agree a low-value test transaction with you before any operational volume.",
    ], s))

    f.append(Paragraph("7. Security notes", s["h2"]))
    f.append(bullets([
        "The upload endpoint is authenticated and rejects unauthenticated requests.",
        "Every upload is written to an immutable audit trail with a correlation identifier.",
        "If you receive the error <i>&ldquo;FNB portal credential upload is not configured&rdquo;</i>, "
        "this is a KoreNet-side configuration issue and not a problem with your credentials. "
        "Stop and notify the contact below.",
        "Should credentials be exposed at any point, notify KoreNet immediately &mdash; rotation "
        "is a single operation on our side.",
    ], s))

    f.append(Paragraph("8. Summary of what we are asking for", s["h2"]))
    f.append(bullets([
        "<b>Client ID</b> and <b>Client Secret</b> for the KoreNet H2H integration. Required.",
        "<b>API Base URL</b> if it differs from the FNB default. Optional.",
        "<b>Test/sandbox credentials</b> if FNB issues them. Optional but preferred.",
        "Delivered via the secure upload page, verbally, or by API &mdash; never by email.",
    ], s))

    f.append(Paragraph("9. Contact", s["h2"]))
    f.append(Paragraph(
        f"{sender}<br/>KoreNet &mdash; Banking Integration<br/>Reference: {reference}", s["body"]))
<<<<<<< HEAD
    f.append(Paragraph(
        f"Correspondence for this onboarding should be addressed to "
        f"<b>{contact_email}</b>.", s["body"]))
=======
>>>>>>> origin/main

    f.append(Spacer(1, 10))
    f.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#C6D2DE")))
    f.append(Paragraph(
        "This document contains no credentials or secret material and may be forwarded within "
        "First National Bank as required.", s["note"]))

    doc.build(f)
    return output


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path,
                    default=Path("docs/fnb/KoreNet_FNB_H2H_Credential_Request.pdf"))
    ap.add_argument("--contact", default="Shaun")
<<<<<<< HEAD
    ap.add_argument("--contact-email", dest="contact_email", default="shaun@korenet.cloud")
=======
>>>>>>> origin/main
    ap.add_argument("--sender", default="Bryan Maiden")
    ap.add_argument("--reference", default="KN-FNB-H2H-ONBOARD-001")
    ap.add_argument("--reissue", action="store_true", default=True,
                    help="Frame as confirm/re-issue of credentials we already hold (default)")
    ap.add_argument("--new", dest="reissue", action="store_false",
                    help="Frame as a first-time request instead")
    args = ap.parse_args()

    args.output.parent.mkdir(parents=True, exist_ok=True)
<<<<<<< HEAD
    out = build(args.output, args.contact, args.contact_email, args.sender, args.reference, args.reissue)
=======
    out = build(args.output, args.contact, args.sender, args.reference, args.reissue)
>>>>>>> origin/main
    print(f"written: {out.resolve()}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
