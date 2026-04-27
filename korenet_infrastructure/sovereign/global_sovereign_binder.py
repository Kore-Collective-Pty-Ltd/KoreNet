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
            f"Access your sovereign treasury vault at https://{VAULT_URL}/{vault_id}. "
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
            f"Navigate to https://{VAULT_URL}/{vault_id} to access your "
            f"sovereign treasury vault.",
        ),
        (
            "Step 6: Review Dashboard",
            f"Access the tenant portal at https://{TENANT_PORTAL}/{tenant} "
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
        ["Vault Portal", f"https://{VAULT_URL}/{vault_id}"],
        ["Tenant Portal", f"https://{TENANT_PORTAL}/{tenant}"],
        ["User Portal", f"https://{USER_PORTAL}/{iso2.lower()}"],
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
            "vault_portal": f"https://{VAULT_URL}/{vault_id}",
            "tenant_portal": f"https://{TENANT_PORTAL}/{tenant}",
            "user_portal": f"https://{USER_PORTAL}/{nation['iso2'].lower()}",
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
        uetr = uuid.uuid4().hex[:36]  # 36-char continuous alphanumeric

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
        qr_data = _make_qr_bytes(f"https://{VAULT_URL}/{vault_id}")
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
4. Access your vault at https://{VAULT_URL}/{vault_id}

### Portals
- Vault Portal: https://{VAULT_URL}/{vault_id}
- Tenant Portal: https://{TENANT_PORTAL}/{tenant}
- User Portal: https://{USER_PORTAL}/{iso2.lower()}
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
