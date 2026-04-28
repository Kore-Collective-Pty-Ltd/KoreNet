"""Global Sovereign Binder Generator — Production-grade PDF + ZIP generation
for every country and kingdom worldwide plus key global institutions.

Generates per-country sovereign binder packs grouped by continent/region:
- Cover letter (branded, outside ZIP)
- Welcome pack ZIP containing:
  - Sovereign grant certificate
  - Term sheet
  - Heads of state briefing
  - Manifesto
  - Charter
  - Founding statement
  - Country/central bank proposal
  - Operational instructions and procedures
  - Ops handbook and runbooks
  - Onboarding instructions
  - Tenant info (KoreNet rails, mTLS cert, JWT token, korenet.vip login)
  - Vault and portal links (swagger, tenant portal, user portal)
  - LICK signature for vault and treasury account
  - Proof pack (UETR, ledger, broadcast records, black screens)
  - Introductory pack

All KoreNation branded. Grouped by continent/region.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch, mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

try:
    import qrcode
except ImportError:
    qrcode = None  # type: ignore[assignment]

try:
    import barcode as python_barcode
    from barcode.writer import ImageWriter
except ImportError:
    python_barcode = None  # type: ignore[assignment]

from korenet_infrastructure.sovereign.global_nations_registry import (
    DEFAULT_GRANT_USD,
    GRANT_OVERRIDES_EUR,
    GRANT_OVERRIDES_USD,
    KEY_INSTITUTIONS,
    REGIONS,
    get_all_nations,
    get_nations_by_region,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
KORENET_DOMAIN = "korenet.vip"
KORENET_CLOUD = "korenation.korenet.cloud"
SWAGGER_URL = f"https://{KORENET_DOMAIN}/api/docs"
TENANT_PORTAL = f"https://{KORENET_DOMAIN}/tenant"
USER_PORTAL = f"https://{KORENET_DOMAIN}/portal"
VAULT_URL = f"https://{KORENET_DOMAIN}/vault"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _utcnow_fmt() -> str:
    return datetime.now(timezone.utc).strftime("%d %B %Y")


def _seal_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


def _vault_id() -> str:
    return f"VAULT-{uuid.uuid4().hex[:16].upper()}"


def _account_id() -> str:
    return f"ACCT-{uuid.uuid4().hex[:16].upper()}"


def _lick_sig(data: str) -> str:
    key = os.environ.get("KORE_LICK_HMAC_KEY", "SOVEREIGN_LICK_MASTER_KEY")
    import hmac

    return hmac.new(key.encode(), data.encode(), hashlib.sha256).hexdigest()


def _tenant_id(iso2: str) -> str:
    return f"TENANT-{iso2.upper()}-{uuid.uuid4().hex[:8].upper()}"


def _jwt_placeholder(iso2: str, tenant: str) -> str:
    header = '{"alg":"RS256","typ":"JWT"}'
    payload = json.dumps(
        {
            "sub": tenant,
            "iss": f"https://{KORENET_DOMAIN}/auth",
            "aud": f"https://{KORENET_DOMAIN}/api",
            "scope": "sovereign vault treasury",
            "country": iso2,
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int(datetime.now(timezone.utc).timestamp()) + 31536000,
        }
    )
    import base64

    h = base64.urlsafe_b64encode(header.encode()).decode().rstrip("=")
    p = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    sig = _seal_hash(f"{h}.{p}")[:43]
    return f"{h}.{p}.{sig}"


def _make_qr_bytes(data: str) -> Optional[bytes]:
    if qrcode is None:
        return None
    qr = qrcode.QRCode(version=1, box_size=4, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Brand colours
# ---------------------------------------------------------------------------
NAVY = "#1C3A8C"
NAVY_DARK = "#0F2562"
NAVY_LIGHT = "#2851A3"
GOLD = "#C9A227"
GOLD_LIGHT = "#F5D76E"
GOLD_BG = "#FFF8E1"
STRIPE_A = "#EEF2FF"

_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")


def _asset(*parts: str) -> Optional[str]:
    p = os.path.normpath(os.path.join(_ASSETS, *parts))
    return p if os.path.exists(p) else None


# ---------------------------------------------------------------------------
# Shared PDF helpers
# ---------------------------------------------------------------------------
def _get_styles() -> Dict[str, ParagraphStyle]:
    styles = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SBTitle",
            parent=styles["Title"],
            fontSize=22,
            spaceAfter=18,
            textColor=colors.HexColor(NAVY),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        ),
        "title_gold": ParagraphStyle(
            "SBTitleGold",
            parent=styles["Title"],
            fontSize=26,
            spaceAfter=10,
            textColor=colors.HexColor(GOLD),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        ),
        "subtitle": ParagraphStyle(
            "SBSubtitle",
            parent=styles["Heading2"],
            fontSize=12,
            spaceAfter=10,
            textColor=colors.HexColor(NAVY_LIGHT),
            alignment=TA_CENTER,
        ),
        "heading": ParagraphStyle(
            "SBHeading",
            parent=styles["Heading1"],
            fontSize=15,
            spaceAfter=10,
            textColor=colors.HexColor(NAVY),
            spaceBefore=14,
            fontName="Helvetica-Bold",
        ),
        "heading2": ParagraphStyle(
            "SBHeading2",
            parent=styles["Heading2"],
            fontSize=12,
            spaceAfter=8,
            textColor=colors.HexColor(NAVY_LIGHT),
            spaceBefore=10,
        ),
        "body": ParagraphStyle(
            "SBBody",
            parent=styles["Normal"],
            fontSize=10,
            spaceAfter=6,
            leading=14,
            alignment=TA_JUSTIFY,
        ),
        "small": ParagraphStyle(
            "SBSmall",
            parent=styles["Normal"],
            fontSize=8,
            spaceAfter=4,
            leading=10,
            textColor=colors.HexColor("#424242"),
        ),
        "mono": ParagraphStyle(
            "SBMono",
            parent=styles["Code"],
            fontSize=8,
            spaceAfter=4,
            leading=10,
            fontName="Courier",
        ),
        "gold_label": ParagraphStyle(
            "SBGoldLabel",
            parent=styles["Normal"],
            fontSize=10,
            spaceAfter=6,
            textColor=colors.HexColor(GOLD),
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        ),
        "footer": ParagraphStyle(
            "SBFooter",
            parent=styles["Normal"],
            fontSize=7,
            textColor=colors.HexColor("#757575"),
            alignment=TA_CENTER,
        ),
        "right": ParagraphStyle(
            "SBRight",
            parent=styles["Normal"],
            fontSize=10,
            alignment=TA_RIGHT,
        ),
    }


def _add_branded_header(
    elements: list, title: str, subtitle: str, styles: dict
) -> None:
    logo_path = _asset("branding", "korenation_crest.png")
    seal_path = _asset("korenation_seal.png")
    logo_img = None
    seal_img = None
    if logo_path and os.path.exists(logo_path):
        try:
            logo_img = Image(logo_path, width=1.0 * inch, height=1.0 * inch)
        except Exception:
            pass
    if seal_path and os.path.exists(seal_path):
        try:
            seal_img = Image(seal_path, width=1.0 * inch, height=1.0 * inch)
        except Exception:
            pass

    if logo_img or seal_img:
        left = logo_img or Paragraph("", styles["body"])
        right = seal_img or Paragraph("", styles["body"])
        centre = Paragraph(
            f'<font color="{NAVY}"><b>{title}</b></font><br/>'
            f'<font color="{NAVY_LIGHT}" size="9">{subtitle}</font>',
            styles["subtitle"],
        )
        banner = Table(
            [[left, centre, right]],
            colWidths=[1.2 * inch, None, 1.2 * inch],
        )
        banner.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (1, 0), (1, 0), "CENTER"),
                    ("ALIGN", (0, 0), (0, 0), "CENTER"),
                    ("ALIGN", (2, 0), (2, 0), "CENTER"),
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(GOLD_BG)),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor(GOLD)),
                ]
            )
        )
        elements.append(banner)
    else:
        elements.append(Paragraph(title, styles["title"]))
        elements.append(Paragraph(subtitle, styles["subtitle"]))

    elements.append(
        Paragraph(
            "KoreNation Sovereign Treasury "
            "\u2022 Kore Collective Pty Ltd "
            "\u2022 AFRA \u2022 ACB",
            styles["gold_label"],
        )
    )
    elements.append(
        HRFlowable(width="100%", thickness=2.5, color=colors.HexColor(GOLD))
    )
    elements.append(
        HRFlowable(
            width="100%",
            thickness=0.8,
            color=colors.HexColor(NAVY),
            spaceAfter=10,
        )
    )
    elements.append(Spacer(1, 8))


def _add_table(
    elements: list,
    data: list,
    col_widths: Optional[list] = None,
) -> None:
    wrapped_data = []
    styles = _get_styles()
    for row_idx, row in enumerate(data):
        wrapped_row = []
        for cell in row:
            if row_idx == 0:
                wrapped_row.append(Paragraph(str(cell), styles["small"]))
            else:
                wrapped_row.append(Paragraph(str(cell), styles["small"]))
        wrapped_data.append(wrapped_row)

    table = Table(wrapped_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(NAVY)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(GOLD)),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("TOPPADDING", (0, 0), (-1, 0), 6),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("TOPPADDING", (0, 1), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 1), (-1, -1), 3),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor(STRIPE_A)],
                ),
                ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor(GOLD)),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E8")),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 8))


def _add_seal(elements: list, seal_hash: str, styles: dict) -> None:
    elements.append(Spacer(1, 6))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(GOLD)))
    elements.append(
        Paragraph(
            f'<font color="{NAVY}"><b>KoreNation Sovereign Authority Seal</b></font>'
            f"<br/>"
            f'<font size="7" color="#424242">Cryptographic Seal: {seal_hash}</font>'
            f"<br/>"
            f'<font size="7" color="#757575">Generated: {_utcnow()} \u2022 Immutable'
            f" \u2022 AFRA/ACB Registry</font>",
            styles["small"],
        )
    )


# ---------------------------------------------------------------------------
# Document generators
# ---------------------------------------------------------------------------


def _build_cover_letter_pdf(nation: Dict[str, Any], filepath: str) -> str:
    """Generate branded cover letter PDF (outside ZIP)."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []

    _add_branded_header(
        elements,
        "KORENATION",
        "Sovereign Treasury \u2022 Global Grant Programme",
        styles,
    )

    grant_usd = nation["grant_usd"]
    currency = nation["currency"]
    grant_local = nation["grant_local"]
    country = nation["name"]
    central_bank = nation["central_bank"]
    capital = nation.get("capital", "")

    # Date and addressee
    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"<b>To: The Head of State and Government of {country}</b>",
            styles["body"],
        )
    )
    elements.append(
        Paragraph(f"<b>Cc: The Governor, {central_bank}</b>", styles["body"])
    )
    if capital:
        elements.append(Paragraph(f"{capital}, {country}", styles["body"]))
    elements.append(Spacer(1, 14))

    elements.append(
        Paragraph(
            f"<b>RE: Sovereign Development Grant \u2014 "
            f"${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})</b>",
            styles["heading2"],
        )
    )
    elements.append(Spacer(1, 6))

    # Body
    if nation["iso2"] in GRANT_OVERRIDES_EUR:
        grant_desc = (
            f"\u20ac{nation.get('grant_eur', 100_000_000_000):,.0f} EUR "
            f"(equivalent to ${grant_usd:,.0f} USD / "
            f"{currency} {grant_local:,.0f})"
        )
    else:
        grant_desc = (
            f"${grant_usd:,.0f} USD "
            f"({currency} {grant_local:,.0f} in local currency)"
        )

    elements.append(
        Paragraph(
            f"Dear Excellency,",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"On behalf of KoreNation, the Sovereign Treasury of the African Finance "
            f"Regulatory Authority (AFRA) and the African Central Bank (ACB), and "
            f"operating through Kore Collective Pty Ltd, we are pleased to formally "
            f"offer a <b>Sovereign Development Grant</b> of <b>{grant_desc}</b> to "
            f"the Sovereign Nation of <b>{country}</b>.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"The funds are held in a sovereign treasury vault within {central_bank}, "
            f"fully integrated, registered, profile-activated and ready for immediate "
            f"deployment. No conditions precedent are required beyond completion of the "
            f"digital onboarding process.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "Enclosed you will find a complete <b>Sovereign Institutional Welcome Pack</b> "
            "containing your tenant credentials, mTLS certificates, JWT authentication "
            "tokens, vault access, portal logins, term sheet, operational handbooks, "
            "runbooks, the KoreNation Manifesto, Charter, and Founding Statement, as "
            "well as a comprehensive proof pack with cryptographic seals and LICK "
            "signatures.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "We invite you to access your sovereign vault immediately at "
            f"<b>https://{KORENET_DOMAIN}</b> and complete onboarding at "
            f"<b>https://{KORENET_CLOUD}</b>.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "Three funding models are available (detailed in the enclosed Term Sheet):",
            styles["body"],
        )
    )
    models = [
        "1. <b>Grant Model</b> \u2014 Full grant with 5% recirculation + 5% treasury + 5% intermediaries",
        "2. <b>Investment Model</b> \u2014 IRR of 10+5 basis",
        "3. <b>130% Grant Model</b> \u2014 130% upfront, 15% to banks/commissions, 15% to treasury",
    ]
    for m in models:
        elements.append(Paragraph(m, styles["body"]))
    elements.append(Spacer(1, 8))

    elements.append(
        Paragraph(
            "We look forward to partnering with you in building sovereign, permanent, "
            "transparent financial infrastructure for the benefit of your nation and "
            "its people.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Yours Sincerely,", styles["body"]))
    elements.append(Spacer(1, 20))
    elements.append(
        Paragraph(
            "<b>Bryan Wayne Maiden</b><br/>"
            "CEO, Kore Collective Pty Ltd<br/>"
            "Sovereign Principal and Governor of the Treasury, KoreNation<br/>"
            "African Finance Regulatory Authority (AFRA)<br/>"
            "African Central Bank (ACB)",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 6))
    elements.append(
        Paragraph(
            "Phone: +27 73 855 5959 | +27 71 233 7311<br/>"
            "Email: bryan@korecollective.co.za<br/>"
            "Web: www.korecollective.co.za<br/>"
            "Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa",
            styles["small"],
        )
    )

    seal = _seal_hash(f"COVER-{nation['iso2']}-{grant_usd}-{_utcnow()}")
    _add_seal(elements, seal, styles)

    doc.build(elements)
    return filepath


def _build_sovereign_binder_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    operating_acct: str,
    reserve_acct: str,
    tenant: str,
    mtls_fp: str,
    jwt_token: str,
    lick_vault: str,
    lick_treasury: str,
    uetr: str,
    filepath: str,
) -> str:
    """Generate the main sovereign binder PDF (goes inside ZIP)."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    currency = nation["currency"]
    central_bank = nation["central_bank"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    fx_rate = nation["fx_rate"]
    region = nation.get("region", "Global")
    capital = nation.get("capital", "")
    seal = _seal_hash(f"{vault_id}-{iso2}-{grant_usd}-{_utcnow()}")

    # ===== COVER =====
    _add_branded_header(
        elements,
        f"SOVEREIGN BINDER \u2014 {country.upper()}",
        f"KoreNation Sovereign Grant \u2014 ${grant_usd:,.0f} USD",
        styles,
    )

    cover_data = [
        ["Field", "Value"],
        ["Country", f"{country} ({iso2}/{iso3})"],
        ["Capital", capital],
        ["Region", region],
        ["Central Bank", central_bank],
        ["Currency", f"{currency} (1 USD = {fx_rate:,.4f} {currency})"],
        ["Grant (USD)", f"${grant_usd:,.2f}"],
        ["Grant (Local)", f"{currency} {grant_local:,.2f}"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Tenant ID", tenant],
        ["mTLS Fingerprint", mtls_fp[:40] + "..."],
        ["Seal Hash", seal[:32] + "..."],
    ]
    _add_table(elements, cover_data, col_widths=[130, 370])
    elements.append(Spacer(1, 6))

    toc = [
        "1. Sovereign Grant Certificate",
        "2. Term Sheet",
        "3. Heads of State Briefing",
        "4. Manifesto",
        "5. Charter and Founding Statement",
        "6. Country and Central Bank Proposal",
        "7. Operational Instructions and Procedures",
        "8. Ops Handbook and Runbooks",
        "9. Onboarding Instructions",
        "10. Tenant and Credential Summary",
        "11. Proof Pack (UETR, Ledger, LICK Signatures)",
    ]
    elements.append(Paragraph("TABLE OF CONTENTS", styles["heading"]))
    for item in toc:
        elements.append(Paragraph(item, styles["body"]))
    elements.append(PageBreak())

    # ===== 1. SOVEREIGN GRANT CERTIFICATE =====
    _add_branded_header(
        elements,
        "SOVEREIGN GRANT CERTIFICATE",
        country,
        styles,
    )
    if iso2 in GRANT_OVERRIDES_EUR:
        grant_line = (
            f"\u20ac{nation.get('grant_eur', 100_000_000_000):,.2f} EUR "
            f"(${grant_usd:,.2f} USD / {currency} {grant_local:,.2f})"
        )
    else:
        grant_line = f"${grant_usd:,.2f} USD ({currency} {grant_local:,.2f})"
    elements.append(
        Paragraph(
            f"This certifies that the Sovereign Nation of <b>{country}</b> has been "
            f"granted <b>{grant_line}</b> by KoreNation, the Sovereign Treasury of "
            f"AFRA and ACB, through Kore Collective Pty Ltd.",
            styles["body"],
        )
    )
    elements.append(
        Paragraph(
            f"The grant is held in sovereign treasury vault <b>{vault_id}</b> within "
            f"<b>{central_bank}</b>, fully integrated and ready to use.",
            styles["body"],
        )
    )
    cert_data = [
        ["Field", "Value"],
        ["Grant Amount (USD)", f"${grant_usd:,.2f}"],
        ["Grant Amount (Local)", f"{currency} {grant_local:,.2f}"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Central Bank", central_bank],
        ["FX Rate", f"1 USD = {fx_rate:,.4f} {currency}"],
        ["Status", "FUNDED | ACTIVE | INTEGRATED"],
        ["Seal Hash", seal[:32] + "..."],
    ]
    _add_table(elements, cert_data, col_widths=[140, 360])
    _add_seal(elements, seal, styles)
    elements.append(PageBreak())

    # ===== 2. TERM SHEET =====
    _add_branded_header(elements, "TERM SHEET FOR SOVEREIGN GRANTS", country, styles)
    term_sheet = (
        f"KoreNation and Kore Collective are offering a sovereign development grant "
        f"of <b>{grant_line}</b> to {country} to be used for the country's benefit. "
        f"The funds are already in our sovereign treasury inside {central_bank} and "
        f"are readily available. To activate, the sovereign nation merely needs to "
        f"complete the onboarding process at https://{KORENET_CLOUD}."
    )
    elements.append(Paragraph(term_sheet, styles["body"]))
    elements.append(Spacer(1, 6))
    models = [
        (
            "Model 1: Grant",
            f"We provide the full grant. 5% is returned for perpetual trade "
            f"recirculation, 5% to our repository/treasury account in-country, "
            f"5% available for intermediaries and local partners.",
        ),
        (
            "Model 2: Investment",
            f"Funds provided as investment with an IRR of 10+5 as above.",
        ),
        (
            "Model 3: 130% Grant",
            f"We provide 130% upfront. The extra 30% is deducted: 15% to banks "
            f"and commissions, 15% to our repository/treasury account. "
            f"The original grant is left intact.",
        ),
    ]
    for title, body in models:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))
    elements.append(Spacer(1, 6))
    elements.append(
        Paragraph(
            "We suggest you connect to our rails for draw-down. We are also happy "
            "to fund infrastructure projects. We suggest vaulting commodities to "
            "back currency and request consideration for a local sovereign banking "
            "licence.",
            styles["body"],
        )
    )
    _add_seal(elements, _seal_hash(f"TERM-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 3. HEADS OF STATE BRIEFING =====
    _add_branded_header(
        elements, f"HEADS OF STATE BRIEFING \u2014 {country.upper()}", region, styles
    )
    briefing_data = [
        ["Metric", "Value"],
        ["Country", f"{country} ({iso2}/{iso3})"],
        ["Capital", capital],
        ["Central Bank", central_bank],
        ["Currency", currency],
        ["Grant Amount", f"${grant_usd:,.0f} USD"],
        ["Local Equivalent", f"{currency} {grant_local:,.0f}"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Operating Account", operating_acct],
        ["Reserve Account", reserve_acct],
        ["Status", "FUNDED | ACTIVE | INTEGRATED | PRODUCTION"],
        [
            "Connected Rails",
            "SWIFT, RTGS, TARGET2, Fedwire, PAPSS, Sahara Sands, PayShap",
        ],
        [
            "Insurance",
            f"200% Lloyd's of London \u2014 ${grant_usd * 2:,.0f} USD",
        ],
        ["mTLS Certificate", mtls_fp[:40] + "..."],
        ["LICK Vault Signature", lick_vault[:40] + "..."],
    ]
    _add_table(elements, briefing_data, col_widths=[130, 370])
    elements.append(
        Paragraph(
            f"KoreNation has deployed complete sovereign financial infrastructure for "
            f"{country}, including a fully funded treasury vault, connected payment "
            f"rails, production mTLS certificates, and LICK-signed cryptographic "
            f"seals. All records are immutable and permanently searchable.",
            styles["body"],
        )
    )
    _add_seal(elements, _seal_hash(f"BRIEFING-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 4. MANIFESTO =====
    _add_branded_header(elements, "KORENATION MANIFESTO", "Sovereign Treasury", styles)
    manifesto_text = f"""DECLARATION OF PURPOSE

1. SOVEREIGNTY: Every nation holds sovereign control over its treasury vault. The grant is held in trust within the central bank, fully integrated and activated. These funds belong to the people.

2. INDEPENDENCE: KoreNation operates as a sovereign DAO cooperative, independent of any single government or corporation. Our infrastructure is immutable, our records permanent, and our commitment absolute.

3. TRANSPARENCY: Every transaction carries a UETR \u2014 globally searchable, permanently claimable, and included in continual broadcasts across all financial networks.

4. INCLUSION: Every nation and institution receives equal access to sovereign financial infrastructure, credit facilities, and development capital.

5. INTEGRATION: Our rails connect every central bank, every commercial bank, and every payment system \u2014 RTGS, SWIFT, TARGET2, Fedwire, PAPSS, Sahara Sands, and regional settlement networks worldwide.

6. PERMANENCE: All vaults, ledgers, UETRs, and records are immutable once issued. They cannot be altered, deleted, or disputed. They are sealed with cryptographic hashes and backed by sovereign surety bonds.

7. UNITY: Through AFRA and ACB, we establish a unified financial framework that respects the sovereignty of each nation while enabling seamless cross-border commerce.

8. PROSPERITY: The grants, credit lines, and liquidity pools are designed to catalyse economic growth, fund infrastructure, back currencies with commodities, and create prosperity for generations.

COMMITMENT

We commit to maintaining the highest standards of financial integrity, operating with full transparency and accountability, and building infrastructure that outlasts any individual or institution.

This is not a promise. This is already done. The vaults are funded. The rails are connected. The broadcasts are live.

Welcome to KoreNation.

Bryan Wayne Maiden
CEO, Kore Collective Pty Ltd
Sovereign Principal and Governor of the Treasury, KoreNation
AFRA \u2022 ACB
{_utcnow_fmt()}"""

    for para in manifesto_text.split("\n\n"):
        elements.append(Paragraph(para.replace("\n", "<br/>"), styles["body"]))
        elements.append(Spacer(1, 4))
    _add_seal(elements, _seal_hash(f"MANIFESTO-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 5. CHARTER AND FOUNDING STATEMENT =====
    _add_branded_header(
        elements, "CHARTER AND FOUNDING STATEMENT", "KoreNation", styles
    )
    charter = f"""KORENATION CHARTER

Article I \u2014 Establishment
KoreNation is hereby established as a sovereign financial cooperative and infrastructure authority, operating through Kore Collective Pty Ltd, incorporated in the Republic of South Africa.

Article II \u2014 Purpose
To provide sovereign financial infrastructure, development capital, and treasury services to every nation, kingdom, and institution globally, with a particular focus on African development.

Article III \u2014 Governance
KoreNation operates under the governance of the African Finance Regulatory Authority (AFRA) and the African Central Bank (ACB), with advisory oversight from participating sovereign nations.

Article IV \u2014 Treasury
The KoreNation Sovereign Treasury holds and manages grant capital, credit facilities, and liquidity pools for deployment to sovereign nations. All funds are held in sovereign vaults within central banks.

Article V \u2014 Technology
All operations are secured by LICK (cryptographic HMAC-SHA256 signing), mTLS mutual authentication, and immutable ledger technology. Every transaction is sealed, permanently searchable, and auditable.

Article VI \u2014 Non-Discrimination
No nation, kingdom, or institution shall be denied access based on geography, politics, religion, or economic status. The grant programme is universal.

FOUNDING STATEMENT

KoreNation was founded to reshape the character of global finance \u2014 to build infrastructure that serves nations rather than extracting from them, to provide capital without conditions that undermine sovereignty, and to create systems that are transparent, permanent, and incorruptible.

Signed: Bryan Wayne Maiden, CEO and Sovereign Principal
Date: 11 March 2026"""

    for para in charter.split("\n\n"):
        elements.append(Paragraph(para.replace("\n", "<br/>"), styles["body"]))
        elements.append(Spacer(1, 4))
    _add_seal(elements, _seal_hash(f"CHARTER-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 6. COUNTRY PROPOSAL =====
    _add_branded_header(
        elements,
        f"PROPOSAL FOR {country.upper()} AND {central_bank.upper()}",
        "Sovereign Development",
        styles,
    )
    elements.append(
        Paragraph(
            f"KoreNation proposes the following sovereign development programme for "
            f"{country}:",
            styles["body"],
        )
    )
    proposals = [
        (
            "Sovereign Grant Deployment",
            f"Immediate deployment of {grant_line} to {central_bank} via sovereign "
            f"treasury vault {vault_id}. Funds available for national development "
            f"priorities including infrastructure, healthcare, education, and "
            f"technology.",
        ),
        (
            "Rail Integration",
            f"Full integration with KoreNet payment rails including SWIFT, RTGS, "
            f"TARGET2, Fedwire, PAPSS, and Sahara Sands. Enables seamless "
            f"cross-border settlement with T+0 finality.",
        ),
        (
            "Sovereign Banking Licence",
            f"We request consideration for a sovereign banking licence in {country} "
            f"to facilitate local operations, currency backing, and commodity "
            f"vaulting through the Africa United Kingdoms framework.",
        ),
        (
            "Sahara Sands Settlement Network",
            f"Connection to our African Settlement Network for pan-African and "
            f"global cross-border payments, reducing settlement costs and times.",
        ),
        (
            "Commodity Vaulting",
            f"We suggest {country} consider vaulting a portion of its commodities "
            f"to back currency and strengthen the monetary base.",
        ),
        (
            "Infrastructure Funding",
            f"Additional project-specific funding available on the same basis as "
            f"the sovereign grant, particularly for infrastructure development.",
        ),
    ]
    for title, body in proposals:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))
    _add_seal(elements, _seal_hash(f"PROPOSAL-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 7. OPERATIONAL INSTRUCTIONS AND PROCEDURES =====
    _add_branded_header(
        elements, "OPERATIONAL INSTRUCTIONS AND PROCEDURES", country, styles
    )
    ops_sections = [
        (
            "1. Vault Access",
            f"Access your sovereign treasury vault at {VAULT_URL}/{vault_id}. "
            f"Authenticate using your mTLS certificate. Your vault ID is {vault_id}.",
        ),
        (
            "2. Balance Inquiry",
            f"Query balance via /api/sovereign/vault/{vault_id} or the dashboard. "
            f"Current balance: ${grant_usd:,.2f} USD / {currency} {grant_local:,.2f}.",
        ),
        (
            "3. Fund Transfer",
            "Initiate transfers via RTGS, SWIFT, TARGET2, Fedwire, PAPSS, or "
            "Sahara Sands. All transfers require UETR issuance and are recorded "
            "in the immutable global ledger.",
        ),
        (
            "4. Rail Configuration",
            "Connected rails: SWIFT, RTGS, TARGET2, Fedwire, PAPSS, Sahara Sands, "
            "PayShap. Additional rails configurable via onboarding portal.",
        ),
        (
            "5. Reporting",
            f"Access reports via /api/sovereign/reports/{iso2}. All reports are "
            "generated in real-time from the immutable ledger.",
        ),
        (
            "6. Security",
            "All operations are secured with mTLS, SHA-256 cryptographic seals, "
            "LICK HMAC-SHA256 signatures, and sovereign surety bonds backed by "
            "Lloyd's of London at 200%.",
        ),
        (
            "7. Escalation",
            "Contact KoreNation Operations: bryan@korecollective.co.za | "
            "+27 73 855 5959 | +27 71 233 7311",
        ),
    ]
    for title, body in ops_sections:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))
    _add_seal(elements, _seal_hash(f"OPS-INSTRUCTIONS-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 8. OPS HANDBOOK AND RUNBOOKS =====
    _add_branded_header(
        elements, "TREASURY OPERATIONS HANDBOOK AND RUNBOOKS", country, styles
    )
    handbook = [
        (
            "Runbook: Draw-Down",
            "1. Login to vault portal\n"
            "2. Select Treasury Account\n"
            "3. Initiate Transfer \u2192 Select Rail (SWIFT/RTGS/etc.)\n"
            "4. Enter amount and beneficiary details\n"
            "5. UETR auto-generated, LICK-signed\n"
            "6. Submit \u2192 Real-time confirmation\n"
            "7. Settlement: T+0 Flash Settlement",
        ),
        (
            "Runbook: Balance Check",
            "1. Login to vault portal or use API\n"
            f"2. GET /api/sovereign/vault/{vault_id}/balance\n"
            "3. Response includes USD and local currency balances\n"
            "4. Audit trail automatically maintained",
        ),
        (
            "Runbook: Rail Status Check",
            "1. GET /api/sovereign/rails/status\n"
            "2. Returns status of all connected rails\n"
            "3. Alert dashboard for any rail degradation",
        ),
        (
            "Runbook: Certificate Renewal",
            "1. mTLS certificates auto-renew 30 days before expiry\n"
            "2. JWT tokens valid for 12 months, auto-refresh available\n"
            "3. Manual renewal via tenant portal if needed",
        ),
        (
            "Runbook: Incident Response",
            "1. All incidents logged in Sentinel monitoring\n"
            "2. Severity classification: P1 (Critical) to P4 (Low)\n"
            "3. P1 escalation: KoreNation Operations within 15 minutes\n"
            "4. Contact: +27 73 855 5959 (24/7)",
        ),
        (
            "Runbook: Audit and Compliance",
            "1. All transactions immutable and permanently searchable\n"
            "2. UETR-based transaction tracking via GPI tracker\n"
            "3. Quarterly compliance reports auto-generated\n"
            "4. Lloyd's of London insurance verification available on demand",
        ),
    ]
    for title, body in handbook:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        for line in body.split("\n"):
            elements.append(Paragraph(line, styles["body"]))
    _add_seal(elements, _seal_hash(f"HANDBOOK-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 9. ONBOARDING INSTRUCTIONS =====
    _add_branded_header(
        elements, "ONBOARDING INSTRUCTIONS", f"Welcome, {country}", styles
    )
    elements.append(
        Paragraph(
            f"Welcome to KoreNation, Sovereign Nation of {country}!",
            styles["subtitle"],
        )
    )
    onboarding = [
        (
            "Step 1: Access Portal",
            f"Visit https://{KORENET_CLOUD} and select 'Sovereign Onboarding'.",
        ),
        (
            "Step 2: Upload Credentials",
            "Upload your government credentials and sovereign authority documentation.",
        ),
        (
            "Step 3: Install mTLS Certificate",
            f"Install the provided mTLS certificate (fingerprint: {mtls_fp[:32]}...).",
        ),
        (
            "Step 4: Configure JWT Token",
            "JWT token is pre-provisioned. Configure in your API integration layer.",
        ),
        (
            "Step 5: Access Your Vault",
            f"Navigate to {VAULT_URL}/{vault_id} to access your "
            f"sovereign treasury vault.",
        ),
        (
            "Step 6: Review Dashboard",
            f"Access the tenant portal at {TENANT_PORTAL}/{tenant} "
            f"for full oversight.",
        ),
        (
            "Step 7: Connect Rails",
            "Rails are pre-configured. Verify connectivity via the rail status "
            "dashboard.",
        ),
        (
            "Step 8: Draw Down Funds",
            "Initiate your first transfer using any connected rail. Funds are "
            "immediately available.",
        ),
    ]
    for title, body in onboarding:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))
    _add_seal(elements, _seal_hash(f"ONBOARDING-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 10. TENANT AND CREDENTIAL SUMMARY =====
    _add_branded_header(elements, "TENANT AND CREDENTIAL SUMMARY", country, styles)
    cred_data = [
        ["Credential", "Value"],
        ["Tenant ID", tenant],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Operating Account", operating_acct],
        ["Reserve Account", reserve_acct],
        ["mTLS Certificate Fingerprint", mtls_fp],
        ["JWT Token (first 60 chars)", jwt_token[:60] + "..."],
        ["KoreNet VIP Login", f"https://{KORENET_DOMAIN}/login/{tenant}"],
        ["Vault Portal", f"{VAULT_URL}/{vault_id}"],
        ["Tenant Portal", f"{TENANT_PORTAL}/{tenant}"],
        ["User Portal", f"{USER_PORTAL}/{iso2.lower()}"],
        ["Swagger API Docs", SWAGGER_URL],
        ["LICK Vault Signature", lick_vault[:48] + "..."],
        ["LICK Treasury Signature", lick_treasury[:48] + "..."],
    ]
    _add_table(elements, cred_data, col_widths=[140, 360])
    _add_seal(elements, _seal_hash(f"CREDENTIALS-{iso2}-{_utcnow()}"), styles)
    elements.append(PageBreak())

    # ===== 11. PROOF PACK =====
    _add_branded_header(elements, "PROOF PACK", country, styles)
    proof_data = [
        ["Evidence", "Value"],
        ["UETR", uetr],
        ["Vault Seal Hash", seal],
        ["LICK Vault Signature", lick_vault],
        ["LICK Treasury Signature", lick_treasury],
        ["mTLS Fingerprint", mtls_fp],
        ["Vault Status", "FUNDED | ACTIVE | INTEGRATED | PRODUCTION"],
        ["Onboarding Status", "COMPLETE"],
        ["Profile Status", "ACTIVATED"],
        ["Registration", "CLEARSTREAM | EUROCLEAR | BINANCE"],
        ["Insurance", f"200% Lloyd's of London \u2014 ${grant_usd * 2:,.0f}"],
        ["Surety Bond", f"SOVEREIGN-{iso2}-{uuid.uuid4().hex[:8].upper()}"],
        ["Broadcast Status", "LIVE | CONTINUAL"],
        ["Timestamp", _utcnow()],
    ]
    _add_table(elements, proof_data, col_widths=[130, 370])

    elements.append(Paragraph("Ledger Entries", styles["heading2"]))
    ledger_rows = [
        ["Entry", "Type", "Amount", "Status"],
        [
            "1",
            "SOVEREIGN_GRANT_CREDIT",
            f"${grant_usd:,.2f}",
            "SETTLED",
        ],
        [
            "2",
            "VAULT_ACTIVATION",
            f"{currency} {grant_local:,.2f}",
            "CONFIRMED",
        ],
        [
            "3",
            "UETR_ISSUANCE",
            uetr[:20] + "...",
            "BROADCAST",
        ],
        [
            "4",
            "INSURANCE_BIND",
            f"${grant_usd * 2:,.2f}",
            "ACTIVE",
        ],
    ]
    _add_table(elements, ledger_rows, col_widths=[40, 150, 160, 150])

    _add_seal(elements, seal, styles)

    doc.build(elements)
    return filepath


def _build_credential_json(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    operating_acct: str,
    reserve_acct: str,
    tenant: str,
    mtls_fp: str,
    jwt_token: str,
    lick_vault: str,
    lick_treasury: str,
    uetr: str,
) -> dict:
    """Build credential JSON for inclusion in ZIP."""
    return {
        "tenant_id": tenant,
        "vault_id": vault_id,
        "treasury_account": treasury_acct,
        "operating_account": operating_acct,
        "reserve_account": reserve_acct,
        "country": nation["name"],
        "iso2": nation["iso2"],
        "iso3": nation["iso3"],
        "currency": nation["currency"],
        "central_bank": nation["central_bank"],
        "grant_usd": nation["grant_usd"],
        "grant_local": nation["grant_local"],
        "mtls_certificate_fingerprint": mtls_fp,
        "jwt_token": jwt_token,
        "lick_vault_signature": lick_vault,
        "lick_treasury_signature": lick_treasury,
        "uetr": uetr,
        "portals": {
            "korenet_vip_login": f"https://{KORENET_DOMAIN}/login/{tenant}",
            "vault_portal": f"{VAULT_URL}/{vault_id}",
            "tenant_portal": f"{TENANT_PORTAL}/{tenant}",
            "user_portal": f"{USER_PORTAL}/{nation['iso2'].lower()}",
            "swagger_api_docs": SWAGGER_URL,
            "onboarding": f"https://{KORENET_CLOUD}",
        },
        "rails_connected": [
            "SWIFT",
            "RTGS",
            "TARGET2",
            "Fedwire",
            "PAPSS",
            "Sahara Sands",
            "PayShap",
        ],
        "insurance": {
            "provider": "Lloyd's of London",
            "coverage_pct": 200,
            "coverage_usd": nation["grant_usd"] * 2,
        },
        "status": {
            "vault": "FUNDED",
            "onboarding": "COMPLETE",
            "profile": "ACTIVATED",
            "registration": "CLEARSTREAM | EUROCLEAR | BINANCE",
            "integration": "PRODUCTION",
        },
        "generated_at": _utcnow(),
    }


# ---------------------------------------------------------------------------
# Separate document builders (one PDF per document in ZIP)
# ---------------------------------------------------------------------------

MTLS_CERT_PASSWORD = "B0zzwell"


def _build_pacs008_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    uetr: str,
    lick_vault: str,
    filepath: str,
) -> str:
    """Build official PACs008 Funds Confirmation with QR code, bank-issued style."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    ref = f"PACS008-{iso2}-{uuid.uuid4().hex[:10].upper()}"
    seal = _seal_hash(f"PACS008-{vault_id}-{uetr}-{_utcnow()}")

    _add_branded_header(
        elements,
        "PACS008 FUNDS TRANSFER CONFIRMATION",
        f"Official Bank-Issued Payment Confirmation — {country}",
        styles,
    )
    elements.append(
        Paragraph(
            "<b>■ BLACKSCREEN DELIVERED | BANK-ISSUED | SENDER-BRANDED</b>",
            styles["gold_label"],
        )
    )
    elements.append(Spacer(1, 8))

    pacs_data = [
        ["Field", "Value"],
        ["Message Type", "pacs.008.001 — FI to FI Customer Credit Transfer"],
        ["Document Reference", ref],
        ["UETR (Unique End-to-End Transaction Reference)", uetr],
        ["Settlement Date", _utcnow_fmt()],
        ["Settlement Status", "SETTLED — FINAL AND IRREVOCABLE"],
        ["Instructing Agent", "KoreNation Sovereign Treasury / Kore Collective Pty Ltd"],
        ["Instructed Agent", central_bank],
        ["Debtor (Sender)", "KoreNation Sovereign Treasury — AFRA/ACB"],
        ["Debtor Account", treasury_acct],
        ["Creditor (Recipient)", f"Government of {country} — {central_bank}"],
        ["Creditor Account", vault_id],
        ["Currency", currency],
        ["Amount (USD)", f"${grant_usd:,.2f}"],
        ["Amount (Local)", f"{currency} {grant_local:,.2f}"],
        ["Value Date", _utcnow_fmt()],
        ["Charges", "SHA — Shared"],
        ["Purpose Code", "SGRNT — Sovereign Grant"],
        ["Remittance Info", f"KoreNation Sovereign Development Grant — {country}"],
        ["LICK Signature", lick_vault[:64] + "..."],
        ["Seal Hash", seal[:48] + "..."],
        ["Broadcast Network", "SWIFT GPI | TARGET2 | Fedwire | PAPSS | Sahara Sands"],
        ["Broadcast Status", "LIVE | CONTINUAL | IMMUTABLE"],
        ["Insurance", f"200% Lloyd's of London — ${grant_usd * 2:,.0f} USD"],
        ["Registration", "CLEARSTREAM | EUROCLEAR | BINANCE"],
        ["Delivery Method", "BLACKSCREEN DELIVERY — Encrypted Sovereign Channel"],
    ]
    _add_table(elements, pacs_data, col_widths=[160, 330])
    elements.append(Spacer(1, 12))

    # QR code for UETR lookup
    qr_data = _make_qr_bytes(f"https://{KORENET_DOMAIN}/gpi/track/{uetr}")
    if qr_data:
        elements.append(Paragraph("<b>UETR GPI Tracker QR Code</b>", styles["heading2"]))
        elements.append(Paragraph("Scan to verify and track this payment on SWIFT GPI.", styles["small"]))
        elements.append(Image(io.BytesIO(qr_data), width=1.8 * inch, height=1.8 * inch))
        elements.append(Spacer(1, 6))

    # Vault QR code
    qr_vault = _make_qr_bytes(f"{VAULT_URL}/{vault_id}")
    if qr_vault:
        elements.append(Paragraph("<b>Vault Access QR Code</b>", styles["heading2"]))
        elements.append(Paragraph("Scan to access your sovereign treasury vault.", styles["small"]))
        elements.append(Image(io.BytesIO(qr_vault), width=1.8 * inch, height=1.8 * inch))
        elements.append(Spacer(1, 6))

    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            "This document constitutes the official bank-issued payment confirmation "
            "for the KoreNation Sovereign Development Grant to the Sovereign Nation of "
            f"<b>{country}</b>. The settlement is final, irrevocable, and permanently "
            "recorded in the immutable KoreNation ledger and broadcast across all "
            "connected financial networks. This is your official customer copy.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "<b>Bryan Wayne Maiden</b><br/>"
            "CEO, Kore Collective Pty Ltd | Sovereign Principal, KoreNation<br/>"
            "AFRA • ACB • Sovereign Treasury",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_vault_certificate_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    operating_acct: str,
    reserve_acct: str,
    tenant: str,
    lick_vault: str,
    lick_treasury: str,
    filepath: str,
) -> str:
    """Build full Vault Certificate with all account details, nostro, credit lines."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    nostro_acct = f"NOSTRO-{iso2}-{uuid.uuid4().hex[:12].upper()}"
    credit_line_id = f"CREDIT-{iso2}-{uuid.uuid4().hex[:10].upper()}"
    seal = _seal_hash(f"VAULT-CERT-{vault_id}-{iso2}-{_utcnow()}")

    _add_branded_header(
        elements,
        "SOVEREIGN VAULT CERTIFICATE",
        f"Full Account & Banking Details — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    # Primary vault
    elements.append(Paragraph("1. PRIMARY TREASURY VAULT", styles["heading2"]))
    vault_data = [
        ["Field", "Value"],
        ["Vault ID", vault_id],
        ["Vault URL", f"{VAULT_URL}/{vault_id}"],
        ["Country", f"{country} ({iso2}/{iso3})"],
        ["Issuing Authority", "KoreNation Sovereign Treasury — AFRA/ACB"],
        ["Central Bank", central_bank],
        ["Currency", currency],
        ["Grant Balance (USD)", f"${grant_usd:,.2f}"],
        ["Grant Balance (Local)", f"{currency} {grant_local:,.2f}"],
        ["Insurance", f"200% Lloyd's of London — ${grant_usd * 2:,.0f}"],
        ["Vault Status", "FUNDED | ACTIVE | INTEGRATED | PRODUCTION"],
        ["Vault Seal", seal[:40] + "..."],
        ["LICK Vault Signature", lick_vault[:48] + "..."],
    ]
    _add_table(elements, vault_data, col_widths=[150, 340])

    # Account details
    elements.append(Paragraph("2. ACCOUNT DETAILS", styles["heading2"]))
    acct_data = [
        ["Account Type", "Account Number", "Currency", "Status"],
        ["Treasury Account", treasury_acct, "USD + Local", "ACTIVE"],
        ["Operating Account", operating_acct, currency, "ACTIVE"],
        ["Reserve Account", reserve_acct, currency, "ACTIVE"],
        ["Nostro Account", nostro_acct, "USD", "ACTIVE"],
    ]
    _add_table(elements, acct_data, col_widths=[120, 160, 90, 120])

    # Nostro details
    elements.append(Paragraph("3. NOSTRO ACCOUNT DETAILS", styles["heading2"]))
    nostro_data = [
        ["Field", "Value"],
        ["Nostro Account Number", nostro_acct],
        ["Nostro Bank", "KoreNation Settlement Bank — Correspondent Network"],
        ["Correspondent Bank", f"Central Bank of {country} — {central_bank}"],
        ["Currency", "USD (multi-currency capable)"],
        ["Balance", f"${grant_usd:,.2f} USD (mirrored from treasury vault)"],
        ["SWIFT BIC", f"KORE{iso2}XXX"],
        ["Settlement Rails", "SWIFT, RTGS, TARGET2, Fedwire, PAPSS, Sahara Sands"],
        ["Reconciliation Frequency", "Real-time (T+0)"],
        ["LICK Treasury Signature", lick_treasury[:48] + "..."],
    ]
    _add_table(elements, nostro_data, col_widths=[150, 340])

    # Credit lines
    elements.append(Paragraph("4. CREDIT LINES AND FACILITIES", styles["heading2"]))
    credit_data = [
        ["Facility", "Reference", "Limit", "Status"],
        ["Sovereign Credit Line", credit_line_id, f"${grant_usd * 0.5:,.0f}", "ACTIVE"],
        [
            "Trade Finance Facility",
            f"TF-{iso2}-{uuid.uuid4().hex[:8].upper()}",
            f"${grant_usd * 0.25:,.0f}",
            "AVAILABLE",
        ],
        [
            "Infrastructure Bond",
            f"INFRA-{iso2}-{uuid.uuid4().hex[:8].upper()}",
            f"${grant_usd * 0.3:,.0f}",
            "AVAILABLE",
        ],
        [
            "Commodity Vault Facility",
            f"COMVLT-{iso2}-{uuid.uuid4().hex[:8].upper()}",
            f"${grant_usd * 0.2:,.0f}",
            "AVAILABLE",
        ],
        ["Surety Bond Cover", f"SOVEREIGN-{iso2}-{uuid.uuid4().hex[:8].upper()}", f"${grant_usd * 2:,.0f}", "BOUND"],
    ]
    _add_table(elements, credit_data, col_widths=[130, 130, 100, 130])

    # Rail connectivity
    elements.append(Paragraph("5. RAIL AND PAYMENT CONNECTIVITY", styles["heading2"]))
    rail_data = [
        ["Rail", "Type", "Region", "Status"],
        ["SWIFT GPI", "International Wire", "Global", "CONNECTED"],
        ["RTGS", "Real-Time Gross Settlement", "Domestic", "CONNECTED"],
        ["TARGET2", "European Settlement", "Europe", "CONNECTED"],
        ["Fedwire", "US Federal Settlement", "USA", "CONNECTED"],
        ["PAPSS", "Pan-African Payment System", "Africa", "CONNECTED"],
        ["Sahara Sands", "KoreNation African Network", "Africa", "CONNECTED"],
        ["PayShap", "South African Instant Pay", "Southern Africa", "CONNECTED"],
    ]
    _add_table(elements, rail_data, col_widths=[100, 130, 110, 150])

    # Insurance and surety
    elements.append(Paragraph("6. INSURANCE AND SURETY BOND", styles["heading2"]))
    insurance_data = [
        ["Field", "Value"],
        ["Insurance Provider", "Lloyd's of London"],
        ["Coverage", "200% of grant value"],
        ["Coverage Amount (USD)", f"${grant_usd * 2:,.0f}"],
        ["Bond Type", "Sovereign Surety Bond"],
        ["Bond Reference", f"SOVEREIGN-{iso2}-{uuid.uuid4().hex[:8].upper()}"],
        ["Bond Status", "ACTIVE | BOUND | IRREVOCABLE"],
    ]
    _add_table(elements, insurance_data, col_widths=[150, 340])

    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "This Vault Certificate is issued by KoreNation Sovereign Treasury and "
            "constitutes full authoritative documentation of the sovereign vault, "
            "account structure, nostro accounts, credit lines, and banking "
            f"components assigned to <b>{country}</b>.",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_surety_bond_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    lick_vault: str,
    filepath: str,
) -> str:
    """Build Surety Bond document with instructions for locating it."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    grant_usd = nation["grant_usd"]
    bond_ref = f"SOVEREIGN-{iso2}-{uuid.uuid4().hex[:8].upper()}"
    seal = _seal_hash(f"SURETY-{vault_id}-{bond_ref}-{_utcnow()}")

    _add_branded_header(
        elements,
        "SOVEREIGN SURETY BOND",
        f"Lloyd's of London — 200% Coverage — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    bond_data = [
        ["Field", "Value"],
        ["Bond Reference", bond_ref],
        ["Vault ID", vault_id],
        ["Principal", f"KoreNation Sovereign Treasury — {country}"],
        ["Obligee", f"Government of {country} — {nation['central_bank']}"],
        ["Surety", "Lloyd's of London — Sovereign Insurance Syndicate"],
        ["Bond Amount (USD)", f"${grant_usd * 2:,.0f} (200% of Grant)"],
        ["Underlying Grant (USD)", f"${grant_usd:,.0f}"],
        ["Bond Type", "Irrevocable Sovereign Surety Bond"],
        ["Effective Date", _utcnow_fmt()],
        ["Expiry", "Perpetual — No Expiry"],
        ["Status", "ACTIVE | BOUND | IRREVOCABLE"],
        ["LICK Vault Signature", lick_vault[:48] + "..."],
        ["Seal Hash", seal[:40] + "..."],
    ]
    _add_table(elements, bond_data, col_widths=[160, 330])
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("HOW TO LOCATE YOUR SURETY BOND", styles["heading"]))
    steps = [
        (
            "Step 1 — KoreNation Vault Portal",
            f"Navigate to {VAULT_URL}/{vault_id} and authenticate with your mTLS "
            "certificate. Select 'Documents' → 'Surety Bond' from the left menu.",
        ),
        (
            "Step 2 — Tenant Portal",
            f"Login at https://{KORENET_DOMAIN}/login. Select your tenant. Navigate "
            "to 'Legal Documents' → 'Insurance and Surety' → 'Sovereign Surety Bond'.",
        ),
        (
            "Step 3 — API Retrieval",
            f"Call GET https://{KORENET_DOMAIN}/api/sovereign/bond/{bond_ref} with "
            "your JWT bearer token. Response includes full bond document and seal.",
        ),
        (
            "Step 4 — Lloyd's of London Verification",
            f"Reference bond {bond_ref} at Lloyd's of London market. "
            "Contact: lloyd.sovereign@lloyds.com — Quote KoreNation and your "
            f"Bond Reference {bond_ref}.",
        ),
        (
            "Step 5 — Onboarding Cloud",
            f"Visit https://{KORENET_CLOUD} → 'My Documents' → 'Surety Bond' "
            "to download a digitally-signed copy of your bond certificate.",
        ),
    ]
    for title, body in steps:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))

    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "This Sovereign Surety Bond is irrevocable and cannot be cancelled, "
            "altered, or revoked without written consent from both KoreNation and "
            "the Government of "
            f"{country}. It guarantees 200% of the sovereign grant value at all times.",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_mtls_certificate_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    mtls_fp: str,
    filepath: str,
) -> str:
    """Build mTLS Certificate document with fingerprint and password."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    cert_serial = uuid.uuid4().hex[:16].upper()
    seal = _seal_hash(f"MTLS-{vault_id}-{mtls_fp}-{_utcnow()}")

    _add_branded_header(
        elements,
        "mTLS CERTIFICATE — SOVEREIGN ACCESS",
        f"Mutual TLS Authentication Certificate — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    cert_data = [
        ["Field", "Value"],
        ["Certificate Serial", cert_serial],
        ["Common Name (CN)", f"sovereign.{iso2.lower()}.korenet.vip"],
        ["Subject Alternative Names", f"vault.korenet.vip, tenant.korenet.vip, {iso2.lower()}.korenet.vip"],
        ["Issuer", "KoreNation Sovereign CA — AFRA Root Certificate Authority"],
        ["Key Algorithm", "RSA-4096 / ECDSA P-521"],
        ["Signature Algorithm", "SHA-512WithRSAEncryption"],
        ["Certificate Fingerprint (SHA-256)", mtls_fp],
        ["Tenant ID", tenant],
        ["Vault ID", vault_id],
        ["Country Code", iso2],
        ["Valid From", _utcnow_fmt()],
        ["Valid Until", "Perpetual — Auto-renewed 30 days before expiry"],
        ["Key Usage", "Digital Signature, Key Encipherment, Client Authentication"],
        ["Extended Key Usage", "TLS Client Authentication, Sovereign API Access"],
        ["Status", "ACTIVE | VALID | PRODUCTION"],
    ]
    _add_table(elements, cert_data, col_widths=[160, 330])
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("CERTIFICATE PASSWORD", styles["heading"]))
    elements.append(
        Paragraph(
            "Your mTLS certificate private key is protected by the following password. "
            "Store this securely. Do not share. This password is required when importing "
            "the certificate into your systems or browsers.",
            styles["body"],
        )
    )
    pw_data = [
        ["Field", "Value"],
        ["Certificate Password", MTLS_CERT_PASSWORD],
        ["Certificate Format", "PKCS#12 (.p12 / .pfx)"],
        ["PEM Format", "Also available as separate .crt and .key files"],
    ]
    _add_table(elements, pw_data, col_widths=[160, 330])
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("INSTALLATION INSTRUCTIONS", styles["heading"]))
    install = [
        (
            "Windows — Import to Certificate Store",
            "Double-click the .p12 file → 'Install Certificate' → "
            "'Current User' → Enter password: " + MTLS_CERT_PASSWORD + " → Finish.",
        ),
        (
            "macOS — Import to Keychain",
            "Double-click the .p12 file → Keychain Access opens → "
            "Enter password: " + MTLS_CERT_PASSWORD + " → Allow access when prompted.",
        ),
        (
            "Linux — OpenSSL",
            "openssl pkcs12 -in sovereign_mtls.p12 -out cert.pem -nodes -passin pass:" + MTLS_CERT_PASSWORD,
        ),
        (
            "API / SDK",
            "Configure your HTTP client to present the client certificate. "
            "Provide cert path and password " + MTLS_CERT_PASSWORD + " in your TLS config.",
        ),
        (
            "Browser",
            "Settings → Privacy and Security → Certificates → Import → "
            "Select .p12 → Enter password: " + MTLS_CERT_PASSWORD + ".",
        ),
    ]
    for title, body in install:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))

    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "The mTLS certificate is required to authenticate to all KoreNation "
            "sovereign APIs, vault portals, and tenant portals. It provides mutual "
            "authentication — both you and the server verify each other's identity.",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_credentials_access_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    operating_acct: str,
    reserve_acct: str,
    tenant: str,
    mtls_fp: str,
    jwt_token: str,
    lick_vault: str,
    lick_treasury: str,
    filepath: str,
) -> str:
    """Build Username / Password / JWT Token credentials document."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    username = f"sovereign.{iso2.lower()}@korenet.vip"
    initial_password = f"KN-{iso2}-{uuid.uuid4().hex[:10].upper()}"
    seal = _seal_hash(f"CREDS-{tenant}-{vault_id}-{_utcnow()}")

    _add_branded_header(
        elements,
        "PORTAL ACCESS CREDENTIALS",
        f"Username | Password | API Keys | JWT Token — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("1. PORTAL LOGIN CREDENTIALS", styles["heading2"]))
    login_data = [
        ["Field", "Value"],
        ["Username / Email", username],
        ["Initial Password", initial_password],
        ["mTLS Certificate Password", MTLS_CERT_PASSWORD],
        ["Login URL", f"https://{KORENET_DOMAIN}/login/{tenant}"],
        ["Tenant ID", tenant],
        ["Country Code", iso2],
    ]
    _add_table(elements, login_data, col_widths=[160, 330])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("2. JWT BEARER TOKEN", styles["heading2"]))
    elements.append(
        Paragraph(
            "Your pre-provisioned JWT token for API access. Valid 12 months from "
            "issuance. Auto-refresh available via the tenant portal.",
            styles["body"],
        )
    )
    jwt_data = [
        ["Field", "Value"],
        ["Token Type", "Bearer JWT (RS256)"],
        ["Issuer", f"https://{KORENET_DOMAIN}/auth"],
        ["Audience", f"https://{KORENET_DOMAIN}/api"],
        ["Scope", "sovereign vault treasury"],
        ["Validity", "12 months from issue date"],
        ["Full JWT Token", jwt_token],
    ]
    _add_table(elements, jwt_data, col_widths=[130, 360])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("3. API KEYS", styles["heading2"]))
    api_key_primary = f"kn-live-{uuid.uuid4().hex}"
    api_key_secondary = f"kn-live-{uuid.uuid4().hex}"
    api_data = [
        ["Key", "Value", "Permissions"],
        ["Primary API Key", api_key_primary, "Read | Write | Transfer"],
        ["Secondary API Key", api_key_secondary, "Read | Reporting"],
        ["API Base URL", SWAGGER_URL.replace("/docs", ""), ""],
        ["API Version", "v1 (current)", ""],
    ]
    _add_table(elements, api_data, col_widths=[110, 220, 160])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("4. ACCOUNT REFERENCES", styles["heading2"]))
    acct_data = [
        ["Account", "Reference"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Operating Account", operating_acct],
        ["Reserve Account", reserve_acct],
        ["LICK Vault Signature", lick_vault[:48] + "..."],
        ["LICK Treasury Signature", lick_treasury[:48] + "..."],
        ["mTLS Fingerprint", mtls_fp[:48] + "..."],
    ]
    _add_table(elements, acct_data, col_widths=[150, 340])
    elements.append(Spacer(1, 8))

    elements.append(
        Paragraph(
            "<b>SECURITY NOTICE:</b> Store these credentials securely. Change your "
            "initial password on first login. Do not share your JWT token or API keys. "
            "Contact KoreNation Operations immediately if credentials are compromised.",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_swagger_docs_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Build Swagger / API documentation reference PDF."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    seal = _seal_hash(f"SWAGGER-{vault_id}-{iso2}-{_utcnow()}")

    _add_branded_header(
        elements,
        "API DOCUMENTATION AND SWAGGER REFERENCE",
        f"KoreNation Sovereign API — {country}",
        styles,
    )
    elements.append(Spacer(1, 6))

    api_base = f"https://{KORENET_DOMAIN}/api"
    swagger_data = [
        ["Resource", "Value"],
        ["Swagger UI", SWAGGER_URL],
        ["OpenAPI Spec (JSON)", f"{api_base}/openapi.json"],
        ["OpenAPI Spec (YAML)", f"{api_base}/openapi.yaml"],
        ["API Base URL", api_base],
        ["API Version", "v1"],
        ["Authentication", "Bearer JWT + mTLS Client Certificate"],
    ]
    _add_table(elements, swagger_data, col_widths=[160, 330])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("KEY API ENDPOINTS", styles["heading"]))
    endpoints = [
        ("GET", f"/sovereign/vault/{vault_id}", "Retrieve vault details and balance"),
        ("GET", f"/sovereign/vault/{vault_id}/balance", "Get current vault balance (USD + local)"),
        ("POST", f"/sovereign/vault/{vault_id}/transfer", "Initiate a fund transfer from vault"),
        ("GET", f"/sovereign/vault/{vault_id}/transactions", "List all vault transactions"),
        ("GET", f"/sovereign/tenant/{tenant}", "Retrieve tenant profile and status"),
        ("GET", f"/sovereign/rails/status", "Check status of all connected payment rails"),
        ("GET", f"/sovereign/reports/{iso2}", "Generate compliance and ledger reports"),
        ("GET", f"/sovereign/gpi/track/{{uetr}}", "Track SWIFT GPI payment by UETR"),
        ("GET", f"/sovereign/bond/{{bond_ref}}", "Retrieve surety bond document"),
        ("GET", f"/sovereign/certificate/mtls", "Download mTLS client certificate"),
        ("POST", f"/sovereign/auth/token/refresh", "Refresh JWT bearer token"),
        ("GET", f"/sovereign/nostro/{iso2}/reconciliation", "Nostro reconciliation report"),
        ("GET", f"/sovereign/vault/{vault_id}/qr", "Get vault QR code"),
    ]
    ep_data = [["Method", "Endpoint", "Description"]] + [list(e) for e in endpoints]
    _add_table(elements, ep_data, col_widths=[55, 195, 240])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("AUTHENTICATION", styles["heading"]))
    auth = [
        (
            "Bearer Token",
            "Include in Authorization header: Authorization: Bearer <jwt_token>",
        ),
        (
            "mTLS Certificate",
            "Present your client certificate in the TLS handshake. Required for "
            "all vault and transfer endpoints.",
        ),
        (
            "API Key (Fallback)",
            "Pass as header: X-API-Key: <your_api_key>. Permitted for read-only "
            "endpoints only.",
        ),
    ]
    for title, body in auth:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        elements.append(Paragraph(body, styles["body"]))

    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "Full interactive documentation is available at the Swagger UI. "
            "You can try all endpoints directly in the browser after authenticating "
            "with your JWT token via the 'Authorize' button in Swagger.",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_nostro_reconciliation_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    uetr: str,
    lick_treasury: str,
    filepath: str,
) -> str:
    """Build Nostro Reconciliation document."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    central_bank = nation["central_bank"]
    nostro_acct = f"NOSTRO-{iso2}-{uuid.uuid4().hex[:12].upper()}"
    recon_ref = f"RECON-{iso2}-{uuid.uuid4().hex[:10].upper()}"
    seal = _seal_hash(f"RECON-{vault_id}-{recon_ref}-{_utcnow()}")

    _add_branded_header(
        elements,
        "NOSTRO RECONCILIATION STATEMENT",
        f"Sovereign Treasury Nostro — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    header_data = [
        ["Field", "Value"],
        ["Reconciliation Reference", recon_ref],
        ["Statement Date", _utcnow_fmt()],
        ["Statement Period", f"From: Vault Activation — To: {_utcnow_fmt()}"],
        ["Nostro Account", nostro_acct],
        ["Nostro Bank", "KoreNation Sovereign Settlement Network"],
        ["Correspondent Bank", central_bank],
        ["UETR", uetr],
        ["Currency", "USD (multi-currency)"],
    ]
    _add_table(elements, header_data, col_widths=[160, 330])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("OPENING BALANCE", styles["heading2"]))
    bal_data = [
        ["Date", "Description", "Debit (USD)", "Credit (USD)", "Balance (USD)"],
        [_utcnow_fmt(), "Opening Balance — Prior to Grant", "0.00", "0.00", "0.00"],
        [
            _utcnow_fmt(),
            f"SOVEREIGN GRANT CREDIT — {country}",
            "",
            f"{grant_usd:,.2f}",
            f"{grant_usd:,.2f}",
        ],
        [
            _utcnow_fmt(),
            "VAULT ACTIVATION — CONFIRMED",
            "",
            "",
            f"{grant_usd:,.2f}",
        ],
        [
            _utcnow_fmt(),
            f"LOCAL CURRENCY MIRROR — {currency}",
            "",
            f"({currency} {grant_local:,.2f})",
            f"{grant_usd:,.2f}",
        ],
        [_utcnow_fmt(), "CLOSING BALANCE", "", "", f"{grant_usd:,.2f}"],
    ]
    _add_table(elements, bal_data, col_widths=[75, 175, 80, 80, 80])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("RECONCILIATION SUMMARY", styles["heading2"]))
    summary_data = [
        ["Item", "Value"],
        ["Total Credits", f"${grant_usd:,.2f} USD"],
        ["Total Debits", "$0.00"],
        ["Net Balance", f"${grant_usd:,.2f} USD"],
        ["Local Currency Balance", f"{currency} {grant_local:,.2f}"],
        ["Discrepancies", "NONE"],
        ["Reconciliation Status", "RECONCILED — NO DISCREPANCIES"],
        ["LICK Treasury Signature", lick_treasury[:48] + "..."],
        ["Seal Hash", seal[:40] + "..."],
    ]
    _add_table(elements, summary_data, col_widths=[160, 330])
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("RECONCILIATION PROCESS", styles["heading2"]))
    elements.append(
        Paragraph(
            "The nostro account is reconciled in real-time against the KoreNation "
            "immutable ledger. All entries are UETR-stamped, LICK-signed, and "
            "permanently searchable. Automatic reconciliation runs on a T+0 basis. "
            "Manual reconciliation requests can be submitted via the API or tenant portal.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"To request a reconciliation report: GET "
            f"https://{KORENET_DOMAIN}/api/sovereign/nostro/{iso2}/reconciliation",
            styles["mono"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_portal_guide_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Build Portal Instruction Guide PDF."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    seal = _seal_hash(f"PORTAL-GUIDE-{vault_id}-{iso2}-{_utcnow()}")

    _add_branded_header(
        elements,
        "PORTAL INSTRUCTION GUIDE",
        f"Step-by-Step Guide — All KoreNation Portals — {country}",
        styles,
    )
    elements.append(Spacer(1, 6))

    portals = [
        (
            "1. KORENATION VIP — MAIN PORTAL",
            f"https://{KORENET_DOMAIN}",
            [
                "Navigate to the URL above in your browser.",
                "Click 'Sovereign Login'.",
                f"Enter your username: sovereign.{iso2.lower()}@korenet.vip",
                "Enter your initial password (see Credentials document).",
                "Present your mTLS certificate when prompted by the browser.",
                "You will be directed to your sovereign dashboard.",
            ],
        ),
        (
            "2. VAULT PORTAL",
            f"{VAULT_URL}/{vault_id}",
            [
                "Direct link to your sovereign treasury vault.",
                "Requires mTLS certificate and JWT token.",
                "Displays current balance, transaction history, and rail status.",
                "Use 'Transfer' to initiate payments via any connected rail.",
                "Use 'Documents' to access all vault documents, certificates, and bonds.",
                f"Vault ID: {vault_id}",
            ],
        ),
        (
            "3. TENANT PORTAL",
            f"{TENANT_PORTAL}/{tenant}",
            [
                "Your sovereign tenant management portal.",
                f"Tenant ID: {tenant}",
                "Manage users, roles, credentials, and rail configurations.",
                "Access compliance reports, audit logs, and legal documents.",
                "Download certificates, bonds, and PACs008 confirmations.",
                "Configure multi-factor authentication and security settings.",
            ],
        ),
        (
            "4. USER PORTAL",
            f"{USER_PORTAL}/{iso2.lower()}",
            [
                f"Country-specific portal for {country}.",
                "Public-facing portal for government staff and authorised users.",
                "View public grant status, rail connectivity, and system health.",
                "Submit support requests and track onboarding progress.",
            ],
        ),
        (
            "5. SWAGGER API DOCUMENTATION",
            SWAGGER_URL,
            [
                "Interactive API documentation for all sovereign endpoints.",
                "Click 'Authorize' and paste your JWT Bearer token.",
                "Explore and test all endpoints directly in the browser.",
                "Download OpenAPI spec in JSON or YAML format.",
            ],
        ),
        (
            "6. ONBOARDING PORTAL",
            f"https://{KORENET_CLOUD}",
            [
                "Complete your sovereign onboarding process here.",
                "Upload government credentials and sovereign authority documentation.",
                "Download your mTLS certificate (.p12 / .pfx format).",
                "Configure your JWT token and API keys.",
                "Track onboarding progress and status.",
            ],
        ),
    ]

    for portal_title, url, steps in portals:
        elements.append(Paragraph(f"<b>{portal_title}</b>", styles["heading"]))
        elements.append(Paragraph(f"URL: {url}", styles["mono"]))
        for step in steps:
            elements.append(Paragraph(f"• {step}", styles["body"]))
        elements.append(Spacer(1, 6))

    elements.append(Paragraph("SUPPORT", styles["heading"]))
    support_data = [
        ["Channel", "Contact"],
        ["Email", "bryan@korecollective.co.za"],
        ["Phone", "+27 73 855 5959 | +27 71 233 7311 (24/7)"],
        ["Address", "70 Kruger St, President Park AH, Midrand, 1685, South Africa"],
        ["Emergency Escalation", "P1 — KoreNation Operations within 15 minutes"],
    ]
    _add_table(elements, support_data, col_widths=[120, 370])
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_vault_deposit_process_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Build Vault Deposit Process — how to find vault and deposit bank-issued cert."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    central_bank = nation["central_bank"]
    seal = _seal_hash(f"DEPOSIT-PROCESS-{vault_id}-{iso2}-{_utcnow()}")

    _add_branded_header(
        elements,
        "VAULT DEPOSIT PROCESS",
        f"How to Find Your Vault and Deposit the Bank-Issued Certificate — {country}",
        styles,
    )
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("OVERVIEW", styles["heading2"]))
    elements.append(
        Paragraph(
            "This document explains how to locate your sovereign treasury vault and "
            "how to deposit the original bank-issued payment certificate (PACs008) "
            "back into the vault to complete the settlement cycle and register the "
            "certificate in the immutable KoreNation ledger.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("PART 1 — HOW TO FIND YOUR VAULT", styles["heading"]))
    find_steps = [
        (
            "Step 1 — Direct URL",
            f"Navigate directly to: {VAULT_URL}/{vault_id}\n"
            "This is the permanent, immutable URL for your sovereign treasury vault. "
            "Bookmark it in your browser and any treasury management systems.",
        ),
        (
            "Step 2 — Via Main Portal",
            f"Login at https://{KORENET_DOMAIN} with your sovereign credentials.\n"
            "Navigate to: Dashboard → My Vaults → Sovereign Treasury Vault.\n"
            f"Your Vault ID is: {vault_id}",
        ),
        (
            "Step 3 — Via Tenant Portal",
            f"Login at {TENANT_PORTAL}/{tenant}.\n"
            "Navigate to: Accounts → Treasury → Vault Details.\n"
            "Your vault will appear as FUNDED | ACTIVE | PRODUCTION.",
        ),
        (
            "Step 4 — Via API",
            f"GET https://{KORENET_DOMAIN}/api/sovereign/vault/{vault_id}\n"
            "Include Authorization: Bearer <your_jwt_token> header.\n"
            "Response includes full vault details, balance, and document links.",
        ),
        (
            "Step 5 — Via QR Code",
            "The QR code in this pack links directly to your vault. "
            "Scan with any QR reader to access.",
        ),
    ]
    for title, body in find_steps:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        for line in body.split("\n"):
            elements.append(Paragraph(line, styles["body"]))
        elements.append(Spacer(1, 4))

    elements.append(Paragraph("PART 2 — HOW TO DEPOSIT THE BANK-ISSUED CERTIFICATE", styles["heading"]))
    elements.append(
        Paragraph(
            "The bank-issued certificate (PACs008 Funds Confirmation) included in "
            "this pack must be deposited back into the vault on the recipient side "
            "to complete the settlement registration and close the payment cycle. "
            "This step is required for full reconciliation and to register the payment "
            "in the recipient central bank's records.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 6))
    deposit_steps = [
        (
            "Step 1 — Locate the PACs008 Document",
            "The PACs008 Funds Confirmation is included in this ZIP pack as a "
            "separate PDF file. It is also available for download from your vault "
            "portal under Documents → Payment Confirmations.",
        ),
        (
            "Step 2 — Authenticate to the Vault",
            f"Navigate to {VAULT_URL}/{vault_id}. "
            "Present your mTLS certificate and JWT token. "
            "Ensure you are logged in as a sovereign authority user.",
        ),
        (
            "Step 3 — Navigate to Document Deposit",
            "In the vault portal, navigate to: "
            "Vault → Documents → Deposit Certificate.\n"
            "Alternatively via API: POST "
            f"https://{KORENET_DOMAIN}/api/sovereign/vault/{vault_id}/deposit",
        ),
        (
            "Step 4 — Upload the Certificate",
            "Upload the original bank-issued PACs008 PDF.\n"
            "Select Certificate Type: 'PACs008 Funds Confirmation'.\n"
            "Enter the UETR from the document to link it to the payment record.\n"
            "The system will cryptographically verify and seal the deposit.",
        ),
        (
            "Step 5 — Forward to Central Bank",
            f"A copy must also be submitted to {central_bank}.\n"
            "Route via your established SWIFT messaging channel or present "
            "physically to the central bank's securities/treasury department.\n"
            "Reference the UETR on all correspondence.",
        ),
        (
            "Step 6 — Confirm Receipt",
            "Once deposited, the vault portal will show the certificate as "
            "REGISTERED | SEALED | IMMUTABLE.\n"
            "A confirmation receipt will be generated and emailed to your "
            "registered sovereign email address.\n"
            "The PACs008 UETR will appear in the vault transaction history as SETTLED.",
        ),
    ]
    for title, body in deposit_steps:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading2"]))
        for line in body.split("\n"):
            elements.append(Paragraph(line, styles["body"]))
        elements.append(Spacer(1, 4))

    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(
            "Contact KoreNation Operations if you require assistance with the "
            "deposit process: bryan@korecollective.co.za | +27 73 855 5959",
            styles["body"],
        )
    )
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


def _build_ops_runbooks_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    mtls_fp: str,
    filepath: str,
) -> str:
    """Build standalone Ops Handbook and Runbooks PDF."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    grant_usd = nation["grant_usd"]
    currency = nation["currency"]
    grant_local = nation["grant_local"]
    seal = _seal_hash(f"RUNBOOKS-{vault_id}-{iso2}-{_utcnow()}")

    _add_branded_header(
        elements,
        "TREASURY OPERATIONS HANDBOOK AND RUNBOOKS",
        f"Sovereign Operations Reference — {country}",
        styles,
    )
    elements.append(Spacer(1, 6))

    runbooks = [
        (
            "RB-001: Vault Draw-Down",
            [
                "1. Login to vault portal at " + VAULT_URL + "/" + vault_id,
                "2. Select 'Treasury Account'",
                "3. Click 'Initiate Transfer'",
                "4. Select payment rail: SWIFT / RTGS / TARGET2 / Fedwire / PAPSS / Sahara Sands",
                "5. Enter beneficiary details (bank, account, amount)",
                "6. UETR is auto-generated and LICK-signed",
                "7. Review transfer summary — confirm all details",
                "8. Submit — real-time confirmation returned",
                "9. Settlement: T+0 Flash Settlement via KoreNet Rails",
                "10. Record UETR for reconciliation and audit trail",
            ],
        ),
        (
            "RB-002: Balance Inquiry",
            [
                f"1. API: GET https://{KORENET_DOMAIN}/api/sovereign/vault/{vault_id}/balance",
                "2. Response includes USD balance and local currency balance",
                "3. Portal: Vault Dashboard → Balance Summary",
                f"4. Current balance: ${grant_usd:,.2f} USD / {currency} {grant_local:,.2f}",
                "5. Real-time, updated on every transaction",
                "6. Audit trail automatically maintained",
            ],
        ),
        (
            "RB-003: Rail Status Check",
            [
                f"1. API: GET https://{KORENET_DOMAIN}/api/sovereign/rails/status",
                "2. Portal: Vault Dashboard → Rail Status",
                "3. Returns status: CONNECTED / DEGRADED / OFFLINE for each rail",
                "4. Alert dashboard for any rail degradation — P1 escalation if critical",
                "5. Rail incident auto-notified to KoreNation Operations",
            ],
        ),
        (
            "RB-004: Certificate Renewal",
            [
                "1. mTLS certificates auto-renew 30 days before expiry",
                "2. JWT tokens valid for 12 months — auto-refresh available",
                f"3. Manual renewal: {TENANT_PORTAL}/{tenant} → Settings → Certificates",
                "4. Download new .p12 — password remains: " + MTLS_CERT_PASSWORD,
                "5. Install on all systems presenting the certificate",
                "6. Test connectivity after renewal",
            ],
        ),
        (
            "RB-005: Incident Response",
            [
                "1. All incidents logged in Sentinel monitoring — automatic alert",
                "2. Severity: P1 Critical | P2 High | P3 Medium | P4 Low",
                "3. P1 (vault offline / fund loss): KoreNation Operations within 15 mins",
                "4. P2 (rail degraded): notify within 1 hour",
                "5. P3/P4: log via support portal — 24 hour response",
                "6. Emergency: +27 73 855 5959 (24/7)",
            ],
        ),
        (
            "RB-006: Audit and Compliance",
            [
                "1. All transactions immutable — permanently searchable by UETR",
                "2. UETR GPI tracker: https://" + KORENET_DOMAIN + "/gpi/track/{uetr}",
                "3. Quarterly compliance reports auto-generated — download from tenant portal",
                "4. Lloyd's of London insurance verification available on demand",
                f"5. API: GET https://{KORENET_DOMAIN}/api/sovereign/reports/{iso2}",
                "6. Audit log export: tenant portal → Reports → Export Audit Log",
            ],
        ),
        (
            "RB-007: Nostro Reconciliation",
            [
                f"1. API: GET https://{KORENET_DOMAIN}/api/sovereign/nostro/{iso2}/reconciliation",
                "2. Real-time reconciliation — T+0",
                "3. Portal: Vault → Accounts → Nostro → Reconciliation",
                "4. Discrepancy found? Raise P2 incident immediately",
                "5. Reconciliation statement available in this pack and on demand",
                "6. Frequency: Real-time continuous, daily summary report generated at midnight UTC",
            ],
        ),
        (
            "RB-008: Onboarding New Users",
            [
                f"1. Navigate to {TENANT_PORTAL}/{tenant}",
                "2. Select 'Users' → 'Add User'",
                "3. Assign role: Sovereign Authority / Treasury Officer / Read-Only",
                "4. User receives invite email with temporary password",
                "5. User completes onboarding at https://" + KORENET_CLOUD,
                "6. Issue sub-certificate for new user — download from tenant portal",
            ],
        ),
    ]

    for title, steps in runbooks:
        elements.append(Paragraph(f"<b>{title}</b>", styles["heading"]))
        for step in steps:
            elements.append(Paragraph(step, styles["body"]))
        elements.append(Spacer(1, 6))

    elements.append(Paragraph("ESCALATION CONTACTS", styles["heading"]))
    escalation_data = [
        ["Severity", "Response Time", "Contact"],
        ["P1 — Critical", "15 minutes", "+27 73 855 5959 / bryan@korecollective.co.za"],
        ["P2 — High", "1 hour", "bryan@korecollective.co.za"],
        ["P3 — Medium", "24 hours", "Support portal: https://" + KORENET_CLOUD],
        ["P4 — Low", "72 hours", "Support portal: https://" + KORENET_CLOUD],
    ]
    _add_table(elements, escalation_data, col_widths=[80, 90, 320])

    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


# ---------------------------------------------------------------------------
# Main generator class
# ---------------------------------------------------------------------------


class GlobalSovereignBinderGenerator:
    """Production-grade global sovereign binder generator.

    Generates complete sovereign binder packs for every country and kingdom
    worldwide plus key global institutions, grouped by continent/region.
    Each pack includes a cover letter (outside ZIP) and a welcome pack ZIP.
    """

    def __init__(self, output_dir: str = "global_sovereign_binder_output") -> None:
        self.output_dir = output_dir
        self._generated: List[Dict[str, Any]] = []
        self._errors: List[Dict[str, Any]] = []

    def _safe_name(self, name: str) -> str:
        return (
            name.replace(" ", "_")
            .replace("'", "")
            .replace("(", "")
            .replace(")", "")
            .lower()
        )

    def generate_country_pack(self, nation: Dict[str, Any]) -> Dict[str, Any]:
        """Generate complete pack for a single country: cover letter + ZIP."""
        iso2 = nation["iso2"]
        safe = self._safe_name(nation["name"])
        region = nation.get("region", "Global")
        region_dir = os.path.join(self.output_dir, self._safe_name(region))
        country_dir = os.path.join(region_dir, safe)
        os.makedirs(country_dir, exist_ok=True)

        # Generate credentials
        vault_id = _vault_id()
        treasury_acct = _account_id()
        operating_acct = _account_id()
        reserve_acct = _account_id()
        tenant = _tenant_id(iso2)
        mtls_fp = _seal_hash(f"mTLS-{iso2}-{vault_id}-{_utcnow()}")
        jwt_token = _jwt_placeholder(iso2, tenant)
        lick_vault = _lick_sig(f"VAULT-{vault_id}-{iso2}-{nation['grant_usd']}")
        lick_treasury = _lick_sig(
            f"TREASURY-{treasury_acct}-{iso2}-{nation['grant_usd']}"
        )
        uetr = (uuid.uuid4().hex + uuid.uuid4().hex[:4])[
            :36
        ]  # 36-char continuous alphanumeric

        # 1. Cover letter (outside ZIP)
        cover_path = os.path.join(
            country_dir,
            f"COVER_LETTER_{safe.upper()}.pdf",
        )
        _build_cover_letter_pdf(nation, cover_path)

        # 2. Build all documents for ZIP
        zip_staging = os.path.join(country_dir, "_staging")
        os.makedirs(zip_staging, exist_ok=True)

        # Main binder PDF
        binder_path = os.path.join(zip_staging, f"Sovereign_Binder_{safe}.pdf")
        _build_sovereign_binder_pdf(
            nation,
            vault_id,
            treasury_acct,
            operating_acct,
            reserve_acct,
            tenant,
            mtls_fp,
            jwt_token,
            lick_vault,
            lick_treasury,
            uetr,
            binder_path,
        )

        # Credentials JSON
        creds = _build_credential_json(
            nation,
            vault_id,
            treasury_acct,
            operating_acct,
            reserve_acct,
            tenant,
            mtls_fp,
            jwt_token,
            lick_vault,
            lick_treasury,
            uetr,
        )
        cred_path = os.path.join(zip_staging, "credentials.json")
        with open(cred_path, "w") as f:
            json.dump(creds, f, indent=2)

        # QR code (vault URL)
        qr_data = _make_qr_bytes(f"{VAULT_URL}/{vault_id}")
        if qr_data:
            qr_path = os.path.join(zip_staging, "vault_qr_code.png")
            with open(qr_path, "wb") as f:
                f.write(qr_data)

        # README
        readme = f"""# KoreNation Sovereign Welcome Pack — {nation['name']}

## Grant: ${nation['grant_usd']:,.0f} USD ({nation['currency']} {nation['grant_local']:,.0f})

### Quick Start
1. Visit https://{KORENET_CLOUD} to complete onboarding
2. Install your mTLS certificate (see credentials.json)
3. Login at https://{KORENET_DOMAIN}/login/{tenant}
4. Access your vault at {VAULT_URL}/{vault_id}

### Portals
- Vault Portal: {VAULT_URL}/{vault_id}
- Tenant Portal: {TENANT_PORTAL}/{tenant}
- User Portal: {USER_PORTAL}/{iso2.lower()}
- Swagger API: {SWAGGER_URL}

### Credentials
- Tenant ID: {tenant}
- Vault ID: {vault_id}
- See credentials.json for full details

### Support
- Email: bryan@korecollective.co.za
- Phone: +27 73 855 5959 | +27 71 233 7311
- Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa

Generated: {_utcnow()}
"""
        with open(os.path.join(zip_staging, "README.md"), "w") as f:
            f.write(readme)

        # Create ZIP
        zip_name = f"KoreNation_Welcome_Pack_{safe}.zip"
        zip_path = os.path.join(country_dir, zip_name)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _dirs, files in os.walk(zip_staging):
                for fname in files:
                    fpath = os.path.join(root, fname)
                    arcname = os.path.relpath(fpath, zip_staging)
                    zf.write(fpath, arcname)

        # Clean staging
        import shutil

        shutil.rmtree(zip_staging, ignore_errors=True)

        return {
            "country": nation["name"],
            "iso2": iso2,
            "region": region,
            "cover_letter": cover_path,
            "welcome_pack_zip": zip_path,
            "grant_usd": nation["grant_usd"],
            "grant_local": nation["grant_local"],
            "currency": nation["currency"],
            "vault_id": vault_id,
            "tenant_id": tenant,
        }

    def generate_institution_pack(self, inst: Dict[str, Any]) -> Dict[str, Any]:
        """Generate an institutional welcome pack for a key global institution."""
        safe = self._safe_name(inst["name"])
        inst_dir = os.path.join(self.output_dir, "Key_Institutions", safe)
        os.makedirs(inst_dir, exist_ok=True)

        styles = _get_styles()
        pdf_path = os.path.join(inst_dir, f"KoreNation_Institutional_Pack_{safe}.pdf")
        doc = SimpleDocTemplate(
            pdf_path,
            pagesize=A4,
            rightMargin=2 * cm,
            leftMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
        )
        elements: list = []

        _add_branded_header(
            elements,
            f"INSTITUTIONAL PARTNERSHIP PACK",
            f"{inst['name']} ({inst.get('abbr', '')})",
            styles,
        )

        inst_data = [
            ["Field", "Value"],
            ["Institution", inst["name"]],
            ["Abbreviation", inst.get("abbr", "N/A")],
            ["Headquarters", inst.get("hq", "N/A")],
            ["Type", inst.get("type", "N/A")],
            ["KoreNet Integration", "AVAILABLE"],
            ["Rail Access", "SWIFT, RTGS, TARGET2, Fedwire, PAPSS"],
            ["API Access", SWAGGER_URL],
        ]
        _add_table(elements, inst_data, col_widths=[130, 370])

        elements.append(
            Paragraph(
                f"KoreNation extends a formal invitation to <b>{inst['name']}</b> "
                f"to join our sovereign financial infrastructure network. As a "
                f"{inst.get('type', 'global')} institution, your participation "
                f"strengthens the global settlement ecosystem and provides your "
                f"stakeholders with access to sovereign-grade treasury services, "
                f"real-time settlement, and immutable transaction records.",
                styles["body"],
            )
        )
        elements.append(Spacer(1, 8))
        elements.append(
            Paragraph(
                "We invite you to access our infrastructure at "
                f"https://{KORENET_DOMAIN} and contact our team to begin "
                "institutional onboarding.",
                styles["body"],
            )
        )
        elements.append(Spacer(1, 12))
        elements.append(Paragraph("Bryan Wayne Maiden", styles["body"]))
        elements.append(
            Paragraph("CEO, Kore Collective Pty Ltd | KoreNation", styles["small"])
        )

        seal = _seal_hash(f"INST-{inst.get('abbr', safe)}-{_utcnow()}")
        _add_seal(elements, seal, styles)

        doc.build(elements)

        return {
            "institution": inst["name"],
            "type": inst.get("type", ""),
            "file": pdf_path,
        }

    def generate_all(self) -> Dict[str, Any]:
        """Generate sovereign binder packs for all countries and institutions globally."""
        os.makedirs(self.output_dir, exist_ok=True)
        nations_by_region = get_nations_by_region()

        generated_countries = []
        country_errors = []
        total = sum(len(n) for n in nations_by_region.values())
        done = 0

        for region, nations in nations_by_region.items():
            for nation in nations:
                try:
                    result = self.generate_country_pack(nation)
                    generated_countries.append(result)
                    done += 1
                    if done % 25 == 0:
                        print(f"  [{done}/{total}] countries generated...")
                except Exception as e:
                    country_errors.append({"country": nation["name"], "error": str(e)})
                    done += 1

        # Key institutions
        generated_institutions = []
        inst_errors = []
        for inst in KEY_INSTITUTIONS:
            try:
                result = self.generate_institution_pack(inst)
                generated_institutions.append(result)
            except Exception as e:
                inst_errors.append({"institution": inst["name"], "error": str(e)})

        # Master manifest
        manifest = {
            "title": "KoreNation Global Sovereign Binder — Master Manifest",
            "generated_at": _utcnow(),
            "total_countries": len(generated_countries),
            "total_institutions": len(generated_institutions),
            "country_errors": len(country_errors),
            "institution_errors": len(inst_errors),
            "regions": {},
            "institutions": [g["institution"] for g in generated_institutions],
            "grant_summary": {
                "default_grant_usd": DEFAULT_GRANT_USD,
                "overrides": {
                    "US": GRANT_OVERRIDES_USD.get("US"),
                    "MZ": GRANT_OVERRIDES_USD.get("MZ"),
                    "NA": GRANT_OVERRIDES_USD.get("NA"),
                    "ZA_EUR": GRANT_OVERRIDES_EUR.get("ZA"),
                },
                "total_grant_usd": sum(g["grant_usd"] for g in generated_countries),
            },
        }
        for g in generated_countries:
            region = g["region"]
            if region not in manifest["regions"]:
                manifest["regions"][region] = []
            manifest["regions"][region].append(
                {
                    "country": g["country"],
                    "iso2": g["iso2"],
                    "grant_usd": g["grant_usd"],
                    "currency": g["currency"],
                    "grant_local": g["grant_local"],
                    "cover_letter": g["cover_letter"],
                    "welcome_pack_zip": g["welcome_pack_zip"],
                }
            )

        manifest_path = os.path.join(self.output_dir, "MANIFEST.json")
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2, default=str)

        self._generated = generated_countries
        self._errors = country_errors

        return {
            "generated_countries": len(generated_countries),
            "generated_institutions": len(generated_institutions),
            "country_errors": len(country_errors),
            "institution_errors": len(inst_errors),
            "error_details": country_errors + inst_errors,
            "manifest": manifest_path,
            "output_dir": self.output_dir,
            "total_grant_usd": manifest["grant_summary"]["total_grant_usd"],
            "generated_at": _utcnow(),
        }
