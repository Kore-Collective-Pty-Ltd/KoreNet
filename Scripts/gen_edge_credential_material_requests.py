"""Generate bank-credential-material request letters on the Kore Collective letterhead.

Targets the banks whose KoreNet edge gateways are PENDING_BANK_CERTS: the four
Japan banks, BBVA S.A., Charles Schwab, Revolut and Swazi Bank. The letters ask
the bank to (a) trust/enrol the KoreNet-issued mTLS client certificate chain
(client certificates are OUR certificates, issued by the KoreNet CA in Key
Vault), (b) supply their bank-side server endpoint/TLS expectations, and (c)
issue the scoped read-only API token or channel credentials needed to complete
the mutually-authenticated edge channel.

Advisory drafting only: these letters authorize nothing and must be reviewed
and signed off by the owner before dispatch.
"""

import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEADER_IMG = os.path.join(ROOT, "assets", "letterhead", "header_with_logo.png")
FOOTER_IMG = os.path.join(ROOT, "assets", "letterhead", "footer_with_logo.png")
SIGNATURE_IMG = os.path.join(ROOT, "assets", "signatures", "bw_maiden_signature.png")

NOW = datetime.now(timezone.utc)
TS = NOW.strftime("%Y%m%d_%H%M%S")

BANKS = [
    {
        "code": "BOJPJPJT",
        "name": "Bank of Japan",
        "country": "JP",
        "bic": "BOJPJPJT",
        "namespace": "bank-bojpjpjt",
        "edge_host": "boj.edge.korenet.cloud",
        "dir": "ASIA/Japan (JP)/Bank Of Japan (BOJPJPJT)",
        "note": "central bank of Japan - statistics/data relationship",
    },
    {
        "code": "BOTKJPJT",
        "name": "MUFG Bank, Ltd.",
        "country": "JP",
        "bic": "BOTKJPJT",
        "namespace": "bank-botkjpjt",
        "edge_host": "mufg.edge.korenet.cloud",
        "dir": "ASIA/Japan (JP)/Mufg Bank, Ltd. (BOTKJPJT)",
        "note": "",
    },
    {
        "code": "MHCBJPJT",
        "name": "Mizuho Bank, Ltd.",
        "country": "JP",
        "bic": "MHCBJPJT",
        "namespace": "bank-mhcbjpjt",
        "edge_host": "mizuho.edge.korenet.cloud",
        "dir": "ASIA/Japan (JP)/Mizuho Bank, Ltd. (MHCBJPJT)",
        "note": "",
    },
    {
        "code": "SMBCJPJT",
        "name": "Sumitomo Mitsui Banking Corporation",
        "country": "JP",
        "bic": "SMBCJPJT",
        "namespace": "bank-smbcjpjt",
        "edge_host": "smbc.edge.korenet.cloud",
        "dir": "ASIA/Japan (JP)/Sumitomo Mitsui Banking Corporation (SMBCJPJT)",
        "note": "SMBC Connect channel in scope",
    },
    {
        "code": "BBVAESMM",
        "name": "Banco Bilbao Vizcaya Argentaria, S.A.",
        "country": "ES",
        "bic": "BBVAESMM",
        "namespace": "bank-bbvaesmm",
        "edge_host": "bbva.edge.korenet.cloud",
        "dir": "EUROPE/Spain (ES)/Banco Bilbao Vizcaya Argentaria S.A (BBVAESMM)",
        "note": "API_Market corporate channel elected",
    },
    {
        "code": "CSCHUS6S",
        "name": "Charles Schwab & Co., Inc.",
        "country": "US",
        "bic": "CSCHUS6S",
        "namespace": "bank-cschus6s",
        "edge_host": "charles-schwab-ny.edge.korenet.cloud",
        "dir": "AMERICAS/United States (US)/Charles Schwab And Co Inc (CSCHUS6S)",
        "note": "",
    },
    {
        "code": "REVONL22",
        "name": "Revolut Ltd",
        "country": "GB",
        "bic": "REVONL22",
        "namespace": "bank-revonl22",
        "edge_host": "revolut.edge.korenet.cloud",
        "dir": "EUROPE/United Kingdom (GB)/Revolut Ltd (REVOLUT)",
        "note": "",
    },
    {
        "code": "SDSBSZMB",
        "name": "Swazi Bank (Eswatini Development and Savings Bank)",
        "country": "SZ",
        "bic": "SDSBSZMB",
        "namespace": "bank-sdsbszmb",
        "edge_host": "swazi-bank.edge.korenet.cloud",
        "dir": "AFRICA/Eswatini (SZ)/Eswatini Development And Savings Bank (SDSBSZMB)",
        "note": "",
    },
]


def styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontSize=15),
        "section": ParagraphStyle(
            "s",
            parent=ss["Heading2"],
            fontSize=10.5,
            spaceBefore=8,
            spaceAfter=4,
            textColor=colors.HexColor("#1a1a1a"),
        ),
    }


def build(bank, out_root):
    out_dir = os.path.join(out_root, bank["dir"], "letters")
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(
        out_dir, f"{bank['code']}_Edge_Credential_Material_Request_{TS}.pdf"
    )
    st = styles()
    body = ParagraphStyle(
        "LBody",
        parent=getSampleStyleSheet()["Normal"],
        fontSize=9.5,
        leading=13,
        spaceAfter=6,
    )
    item = ParagraphStyle("LItem", parent=body, leftIndent=14, firstLineIndent=-14)
    story = []

    if os.path.isfile(HEADER_IMG):
        iw = 500
        story.append(Image(HEADER_IMG, width=iw, height=iw * 120 / 1869.0))
        story.append(Spacer(1, 10))
    else:
        story.append(Paragraph("<b>KORE COLLECTIVE (PTY) LTD</b>", st["title"]))

    story.append(Paragraph(f"<b>{NOW.strftime('%d %B %Y')}</b>", body))
    story.append(
        Paragraph(
            f"{bank['name']}<br/>Security / PKI onboarding team<br/>"
            f"SWIFT: {bank['bic']}",
            body,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"<b>Subject: Mutual TLS enrolment of the KoreNet-issued client "
            f"certificate chain and channel credential issuance - for the KoreNet "
            f"bank-facing edge ({bank['edge_host']})</b>",
            body,
        )
    )
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Dear {bank['name']} security and onboarding team,", body))
    story.append(
        Paragraph(
            "Kore Collective Pty Ltd operates the KoreNet settlement observability "
            "platform. Our bank-facing edge gateway serving your institution is fully "
            "provisioned. Kore Collective issues its own client certificates from the "
            "KoreNet Certification Authority for the client side of mutual TLS - we do "
            "not ask your institution to issue our certificates. What we require from "
            "you is the enrolment and trust of our certificate chain on your side, "
            "your bank-side endpoint details, and the scoped channel credentials "
            "that only your institution can issue.",
            body,
        )
    )
    story.append(
        Paragraph(
            f"Reference coordinates (for your records): platform namespace "
            f"<b>{bank['namespace']}</b>; edge hostname <b>{bank['edge_host']}</b>; "
            f"BIC <b>{bank['bic']}</b>."
            + (f" Note: {bank['note']}." if bank["note"] else ""),
            body,
        )
    )

    story.append(Paragraph("<b>Material requested</b>", st["section"]))
    for i, txt in enumerate(
        [
            "<b>Enrolment of our client certificate chain.</b> KoreNet presents its "
            "own client certificates, issued by the KoreNet Certification Authority "
            "(X.509, TLS 1.2+, client authentication EKU). The CA chain (root and "
            "intermediate, PEM) is supplied with this letter or through the approved "
            "secure channel. We ask you to trust this chain for inbound mTLS "
            "connections from the edge gateway and to confirm the enrolment "
            "procedure, certificate-validity expectations and revocation-checking "
            "requirements on your side.",
            "<b>Your bank-side endpoint details.</b> The hostname(s), port and TLS "
            "expectations of the bank-side server our edge connects to, including "
            "whether you pin or restrict the server certificate chain we must "
            "expect, and whether you require our edge hostname "
            f"({bank['edge_host']}) to present a certificate from a specific public "
            "CA for any outbound connections you make to us.",
            "<b>API token / credential issuance.</b> The scoped read-only API token "
            "(or OAuth2 client credentials where your channel requires them) for "
            "balance and transaction reporting, issued through your approved secure "
            "channel. We do not send or receive secrets over ordinary email.",
            "<b>Approved exchange channel.</b> The secure channel and format for "
            "delivering the above (managed file transfer, key ceremony, or your "
            "developer portal issuance flow), plus your certificate-rotation and "
            "revocation contacts.",
        ],
        1,
    ):
        story.append(Paragraph(f"{i}. {txt}", item))

    story.append(Paragraph("<b>What KoreNet provides in return</b>", st["section"]))
    story.append(
        Paragraph(
            "Our client certificates are generated per-institution, held in Azure Key "
            "Vault under workload-identity control, installed into sealed Kubernetes "
            "secrets within the namespace dedicated to your institution (never "
            "shared across banks) and rotated per KoreNet certificate policy. Once "
            "your enrolment confirmation and channel credentials arrive, the gateway "
            "transitions out of PENDING_BANK_CERTS into the pre-grant dormant state, "
            "and - only after written grant - the external surface is published. No "
            "payment authority is conferred at any stage: the surface is read-only "
            "observability.",
            body,
        )
    )

    story.append(Paragraph("<b>Acceptance boundary</b>", st["section"]))
    story.append(
        Paragraph(
            "Receipt of this letter authorizes nothing. No account access, "
            "credential use, certificate installation or value movement occurs until "
            "your written confirmation and issuance of the requested material "
            "through the approved channel. This letter is advisory drafting prepared "
            "by KoreNet Treasury Operations and carries no payment instruction.",
            body,
        )
    )

    story.append(Spacer(1, 10))
    story.append(Paragraph("Kind regards,", body))
    story.append(Spacer(1, 8))
    if os.path.isfile(SIGNATURE_IMG):
        story.append(Image(SIGNATURE_IMG, width=90, height=90 * 74 / 224))
    story.append(
        Paragraph(
            "<b>Bryan Maiden</b><br/>Director - Kore Collective Pty Ltd<br/>"
            "KoreNet Treasury Operations<br/>bryan@korenet.cloud",
            body,
        )
    )

    if os.path.isfile(FOOTER_IMG):
        story.append(Spacer(1, 14))
        iw = 500
        story.append(Image(FOOTER_IMG, width=iw, height=iw * 80 / 1869.0))

    doc = SimpleDocTemplate(
        fp,
        pagesize=(595.2756, 841.8898),
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    doc.build(story)
    print(f"  -> {bank['code']}: {os.path.basename(fp)}")
    return fp


def main():
    out_root = os.path.join(ROOT, "bank_edge_docs_all")
    written = [build(b, out_root) for b in BANKS]
    print(f"\n{len(written)} credential-material request letters written.")


if __name__ == "__main__":
    main()
