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

try:
    from PIL import Image as PILImage
    from PIL import ImageDraw, ImageFont
except ImportError:
    PILImage = None  # type: ignore[assignment]

try:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID
except ImportError:
    x509 = None  # type: ignore[assignment]

import importlib.util as _ilu
import os as _os
_reg_spec = _ilu.spec_from_file_location(
    "global_nations_registry",
    _os.path.join(_os.path.dirname(__file__), "global_nations_registry.py"),
)
_reg_mod = _ilu.module_from_spec(_reg_spec)
_reg_spec.loader.exec_module(_reg_mod)
DEFAULT_GRANT_USD = _reg_mod.DEFAULT_GRANT_USD
GRANT_OVERRIDES_EUR = _reg_mod.GRANT_OVERRIDES_EUR
GRANT_OVERRIDES_USD = _reg_mod.GRANT_OVERRIDES_USD
KEY_INSTITUTIONS = _reg_mod.KEY_INSTITUTIONS
REGIONS = _reg_mod.REGIONS
get_all_nations = _reg_mod.get_all_nations
get_nations_by_region = _reg_mod.get_nations_by_region

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
KORENET_DOMAIN = "korenet.vip"
KORENET_CLOUD = "korenation.korenet.cloud"
SWAGGER_URL = f"https://{KORENET_DOMAIN}/api/docs"
TENANT_PORTAL = f"https://{KORENET_DOMAIN}/tenant"
USER_PORTAL = f"https://{KORENET_DOMAIN}/portal"
VAULT_URL = f"https://{KORENET_DOMAIN}/vault"

# Sovereign-class branding line applied to the binder and welcome pack covers.
OMEGA_CLASS = (
    "OMEGA-777 \u2022 GENESIS \u2022 ETERNAL \u2022 SUPREME SATOSHI SOVEREIGN CLASS"
)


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
    key = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_KEY")
    )
    if not key:
        raise RuntimeError(
            "[SOVEREIGN_LICK_KEY_MISSING] KORE_LICK_HMAC_KEY (or UNIVERSAL_LICK_HMAC_KEY / LICK_HMAC_KEY) "
            "env var not set — global_sovereign_binder refuses to sign with an insecure default key."
        )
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
        except Exception as _img_exc:
            logger.warning("PDF logo image load failed (%s): %s", logo_path, _img_exc)
    if seal_path and os.path.exists(seal_path):
        try:
            seal_img = Image(seal_path, width=1.0 * inch, height=1.0 * inch)
        except Exception as _img_exc:
            logger.warning("PDF seal image load failed (%s): %s", seal_path, _img_exc)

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


def _build_cover_letter_pdf(
    nation: Dict[str, Any], filepath: str, *, health_offer: bool = False
) -> str:
    """Generate branded cover letter PDF (outside ZIP).

    When ``health_offer`` is set (country grants), the letter is additionally
    cc'd to the Minister of Health and includes the AFRA-Aid offer to replace
    PEPFAR/USAID funding perpetually with equivalent value.
    """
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
    if health_offer:
        elements.append(
            Paragraph(f"<b>Cc: The Minister of Health, {country}</b>", styles["body"])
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
        "1. <b>Grant Model</b> \u2014 Full grant, less a 15% management fee "
        "(5% recirculation + 5% treasury + 5% intermediaries)",
        "2. <b>Investment Model</b> \u2014 IRR of 10+5 basis",
        "3. <b>130% Grant Model</b> \u2014 130% upfront, less a 30% management fee "
        "(15% to banks/commissions + 15% to treasury)",
    ]
    for m in models:
        elements.append(Paragraph(m, styles["body"]))
    elements.append(Spacer(1, 8))

    if health_offer:
        elements.append(
            Paragraph("<b>AFRA-Aid \u2014 Perpetual Health Funding Continuity</b>",
                      styles["heading2"])
        )
        elements.append(Spacer(1, 4))
        elements.append(
            Paragraph(
                f"For the attention of the <b>Minister of Health of {country}</b>: "
                f"KoreNation, through AFRA and the ACB, formally offers to replace "
                f"<b>PEPFAR</b> and <b>USAID</b> health funding \u2014 in full and in "
                f"perpetuity \u2014 with an <b>AFRA-Aid</b> programme of equivalent or "
                f"greater value. AFRA-Aid would assume the funding of national HIV/AIDS, "
                f"TB, malaria, maternal-health and primary-care programmes currently "
                f"dependent on PEPFAR/USAID, settled directly into the sovereign "
                f"treasury vault and disbursed under {country}'s own health ministry "
                f"with no external policy conditionality.",
                styles["body"],
            )
        )
        elements.append(Spacer(1, 4))
        elements.append(
            Paragraph(
                "This continuity facility is offered as a permanent, sovereign-owned "
                "alternative so that no life-saving health programme lapses. Terms are "
                "set out in the enclosed Term Sheet and may be activated alongside the "
                "Sovereign Development Grant.",
                styles["body"],
            )
        )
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


def _build_welcome_pack_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Generate a branded Welcome Pack letter PDF (included inside the ZIP)."""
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
        "Sovereign Institutional Welcome Pack",
        styles,
    )
    elements.append(Paragraph(OMEGA_CLASS, styles["subtitle"]))

    grant_usd = nation["grant_usd"]
    currency = nation["currency"]
    grant_local = nation["grant_local"]
    name = nation["name"]

    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(f"<b>Welcome to KoreNation \u2014 {name}</b>", styles["heading2"])
    )
    elements.append(Spacer(1, 6))
    elements.append(
        Paragraph(
            f"It is our privilege to welcome <b>{name}</b> to the KoreNation sovereign "
            f"financial network. This Welcome Pack accompanies your <b>Sovereign "
            f"Development Grant</b> of <b>${grant_usd:,.0f} USD "
            f"({currency} {grant_local:,.0f})</b> and contains everything required to "
            f"activate and operate your sovereign treasury vault.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("<b>What is in this pack</b>", styles["heading2"]))
    contents = [
        "Grant Cover Letter \u2014 formal grant offer and terms summary",
        "Sovereign / Institutional Binder \u2014 full onboarding binder",
        "PACS.008 Funds Confirmation, Vault Certificate and Surety Bond",
        "mTLS Certificate, Credentials & Portal Access, and credentials.json",
        "Swagger / API Guide, Portal Guide and Vault Deposit Process",
        "Nostro Reconciliation, Operations Runbooks and Term Sheet",
        "Charter, Manifesto, Founding Statement and Introduction Pack",
        "Vault QR code for immediate vault access",
    ]
    for c in contents:
        elements.append(Paragraph(f"\u2022 {c}", styles["body"]))
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("<b>Quick Start</b>", styles["heading2"]))
    steps = [
        f"1. Visit https://{KORENET_CLOUD} to complete onboarding.",
        "2. Install your mTLS certificate (see credentials.json).",
        f"3. Log in at https://{KORENET_DOMAIN}/login/{tenant}.",
        f"4. Access your vault at {VAULT_URL}/{vault_id}.",
    ]
    for s in steps:
        elements.append(Paragraph(s, styles["body"]))
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("<b>Your Portals & Identifiers</b>", styles["heading2"]))
    elements.append(
        Paragraph(
            f"Vault Portal: {VAULT_URL}/{vault_id}<br/>"
            f"Tenant Portal: {TENANT_PORTAL}/{tenant}<br/>"
            f"API Documentation: {SWAGGER_URL}<br/>"
            f"Tenant ID: {tenant}<br/>"
            f"Vault ID: {vault_id}",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("<b>Support</b>", styles["heading2"]))
    elements.append(
        Paragraph(
            "Phone: +27 73 855 5959 | +27 71 233 7311<br/>"
            "Email: bryan@korecollective.co.za<br/>"
            "Web: www.korecollective.co.za<br/>"
            "Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa",
            styles["small"],
        )
    )

    seal = _seal_hash(f"WELCOME-{nation['iso2']}-{grant_usd}-{_utcnow()}")
    _add_seal(elements, seal, styles)

    doc.build(elements)
    return filepath


def _build_introductory_letter_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Generate a short branded introductory letter PDF (front of the pack)."""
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
    _add_branded_header(elements, "KORENATION", "Introductory Letter", styles)

    name = nation["name"]
    grant_usd = nation["grant_usd"]
    currency = nation["currency"]
    grant_local = nation["grant_local"]

    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"<b>Introducing the KoreNation Sovereign Partnership \u2014 {name}</b>",
            styles["heading2"],
        )
    )
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("Dear Partner,", styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"It is our honour to introduce KoreNation and to present this "
            f"partnership pack to <b>{name}</b>. KoreNation, the Sovereign Treasury "
            f"operating through Kore Collective Pty Ltd, extends a Sovereign "
            f"Development Grant of <b>${grant_usd:,.0f} USD "
            f"({currency} {grant_local:,.0f})</b> together with the full "
            f"institutional infrastructure required to receive, hold and deploy it.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "This pack is organised into four parts: (1) this introductory letter "
            "with the welcome and grant cover letters; (2) the Technical Documents, "
            "supplied as a single consolidated PDF; (3) the Credentials pack, "
            "supplied separately and including your mTLS certificate, tenant and "
            "portal access; and (4) your jurisdiction's bank integration manuals.",
            styles["body"],
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"A management fee applies to the grant as described in the enclosed "
            f"cover letter and Term Sheet. To begin, visit https://{KORENET_CLOUD} "
            f"and complete onboarding; your vault is provisioned at "
            f"{VAULT_URL}/{vault_id} under tenant {tenant}.",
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
            "Sovereign Principal and Governor of the Treasury, KoreNation",
            styles["body"],
        )
    )
    seal = _seal_hash(f"INTRO-{nation['iso2']}-{grant_usd}-{_utcnow()}")
    _add_seal(elements, seal, styles)

    doc.build(elements)
    return filepath


def _build_architecture_infographic_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    tenant: str,
    filepath: str,
) -> str:
    """Render an infographic-style architecture PNG and embed it in a PDF page."""
    name = nation.get("name", "Sovereign Partner")
    png_path = os.path.splitext(filepath)[0] + ".png"

    navy = (0, 21, 63)
    gold = (196, 164, 105)
    accent = (0, 82, 136)
    light = (245, 245, 250)
    white = (255, 255, 255)

    if PILImage is not None:
        W, H = 1654, 1169  # A4 landscape @ ~140 dpi
        img = PILImage.new("RGB", (W, H), white)
        d = ImageDraw.Draw(img)

        def _font(sz, bold=False):
            try:
                fname = "arialbd.ttf" if bold else "arial.ttf"
                return ImageFont.truetype(fname, sz)
            except Exception:
                return ImageFont.load_default()

        def _centered(draw, box, text, font, fill):
            x0, y0, x1, y1 = box
            tb = draw.textbbox((0, 0), text, font=font)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            draw.text((x0 + (x1 - x0 - tw) / 2, y0 + (y1 - y0 - th) / 2 - tb[1]),
                      text, font=font, fill=fill)

        # Header band
        d.rectangle([0, 0, W, 120], fill=navy)
        _centered(d, (0, 18, W, 70), "KORENATION SOVEREIGN ARCHITECTURE",
                  _font(46, True), gold)
        _centered(d, (0, 74, W, 110), f"{name}  \u2022  {OMEGA_CLASS}",
                  _font(22, False), white)

        # Layered stack (top -> bottom) with connecting flow.
        layers = [
            ("Sovereign Partner / Minister & Treasury", accent),
            ("KoreNet.vip Tenant + Portal  (mTLS / JWT / LICK)", navy),
            ("KoreNet Rails  \u2014  T+0 Flash Settlement Fabric", accent),
            ("Sovereign Treasury Vault  +  Escrow", navy),
            ("ULL Universal Ledger  \u2192  CoreLedger / KoreLedger", accent),
            ("S.A.T.O.S.H.I Settlement  \u2192  SWIFT / Euroclear / Clearstream", navy),
            ("Domestic Bank Rails  (RTGS / ACH / Correspondent)", accent),
        ]
        box_w, box_h = 1180, 92
        gap = 22
        x0 = (W - box_w) // 2
        y = 170
        for i, (label, col) in enumerate(layers):
            d.rectangle([x0, y, x0 + box_w, y + box_h], fill=col, outline=gold, width=3)
            _centered(d, (x0, y, x0 + box_w, y + box_h), label, _font(28, True), white)
            if i < len(layers) - 1:
                cx = W // 2
                d.line([cx, y + box_h, cx, y + box_h + gap], fill=gold, width=5)
                d.polygon([(cx - 11, y + box_h + gap - 11),
                           (cx + 11, y + box_h + gap - 11),
                           (cx, y + box_h + gap)], fill=gold)
            y += box_h + gap

        # Identifier side panel
        panel = [x0 + box_w + 24, 170, W - 30, y - gap]
        if panel[0] < panel[2]:
            d.rectangle(panel, fill=light, outline=accent, width=2)
            ty = panel[1] + 18
            for line in [("VAULT", vault_id), ("TENANT", tenant),
                         ("NETWORK", "KoreNet Sovereign"),
                         ("CLASS", "OMEGA-777"), ("STATUS", "LIVE")]:
                d.text((panel[0] + 16, ty), line[0], font=_font(16, True), fill=accent)
                d.text((panel[0] + 16, ty + 22), line[1][:22], font=_font(16),
                       fill=navy)
                ty += 58

        d.rectangle([0, H - 46, W, H], fill=navy)
        _centered(d, (0, H - 44, W, H), "AFRA \u2022 ACB \u2022 KoreNation Sovereign "
                  "Treasury  \u2014  Generated " + _utcnow_fmt(), _font(18), gold)
        img.save(png_path, "PNG")

    # Embed the PNG into a landscape PDF page.
    from reportlab.lib.pagesizes import landscape

    page_w, page_h = landscape(A4)
    margin = 1 * cm
    doc = SimpleDocTemplate(
        filepath, pagesize=landscape(A4),
        leftMargin=margin, rightMargin=margin,
        topMargin=margin, bottomMargin=margin,
    )
    elements: list = []
    styles = _get_styles()
    if os.path.exists(png_path):
        avail_w = page_w - 2 * margin
        avail_h = page_h - 2 * margin
        ir = Image(png_path)
        # Fit within BOTH width and height of the printable frame.
        scale = min(avail_w / float(ir.imageWidth),
                    avail_h / float(ir.imageHeight)) * 0.96
        ir.drawWidth = ir.imageWidth * scale
        ir.drawHeight = ir.imageHeight * scale
        elements.append(ir)
    else:
        elements.append(Paragraph("KoreNation Sovereign Architecture", styles["heading2"]))
        elements.append(Paragraph(
            "Tenant/Portal \u2192 mTLS Gateway \u2192 KoreNet Rails \u2192 Vault \u2192 "
            "ULL Ledger \u2192 S.A.T.O.S.H.I Settlement \u2192 Bank Rails.",
            styles["body"]))
    doc.build(elements)
    return filepath


def _build_mtls_pfx(
    nation: Dict[str, Any],
    tenant: str,
    vault_id: str,
    filepath: str,
) -> Optional[str]:
    """Generate a real mTLS client certificate bundle as a PKCS#12 (.pfx).

    Returns the passphrase used to protect the bundle, or ``None`` if the
    cryptography library is unavailable.
    """
    if x509 is None:
        return None
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    iso2 = nation.get("iso2", "ZZ")
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, (iso2 or "ZA")[:2]),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "KoreNation Sovereign Treasury"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "AFRA / ACB"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"{tenant}.{KORENET_DOMAIN}"),
    ])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now.replace(year=now.year + 5))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName(f"{tenant}.{KORENET_DOMAIN}"),
                x509.DNSName(KORENET_DOMAIN),
            ]),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    passphrase = _seal_hash(f"PFX-{tenant}-{vault_id}")[:24]
    bundle = pkcs12.serialize_key_and_certificates(
        name=f"{tenant}-mtls".encode(),
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(
            passphrase.encode()
        ),
    )
    with open(filepath, "wb") as f:
        f.write(bundle)
    # Write the passphrase sidecar so the holder can import the bundle.
    try:
        with open(filepath + ".txt", "w", encoding="utf-8") as pf:
            pf.write(
                "KoreNation mTLS client certificate (PKCS#12 / .pfx)\n"
                f"Common Name : {tenant}.{KORENET_DOMAIN}\n"
                f"Passphrase  : {passphrase}\n\n"
                "Import this bundle into your browser/OS keystore (or client "
                "TLS config) to authenticate to the KoreNet sovereign rails.\n"
            )
    except OSError:
        pass
    return passphrase


def _build_bank_overview_pdf(bank: Dict[str, Any], filepath: str) -> str:
    """Branded KoreNet integration overview for a specific bank (data-driven)."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=1.8 * cm, leftMargin=1.8 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
    )
    elements: list = []
    name = bank.get("name", "Partner Bank")
    _add_branded_header(elements, "KORENET BANK OVERVIEW", name, styles)
    elements.append(Paragraph(OMEGA_CLASS, styles["subtitle"]))
    elements.append(Spacer(1, 8))

    elements.append(Paragraph(
        f"This overview summarises the KoreNet sovereign-rail integration posture for "
        f"<b>{name}</b>. It accompanies the bank's technical integration manual, "
        f"welcome pack and credentials, and the host country's sovereign grant pack.",
        styles["body"]))
    elements.append(Spacer(1, 10))

    ccy = bank.get("currencies") or []
    fw = bank.get("frameworks") or []
    _add_table(elements, [
        ["Field", "Value"],
        ["Bank", name],
        ["SWIFT / BIC", bank.get("swift", "\u2014")],
        ["Jurisdiction", bank.get("country", "\u2014")],
        ["Regulator", bank.get("regulator", "\u2014")],
        ["Region", bank.get("region", "\u2014")],
        ["Base Currency", bank.get("base_currency", "\u2014")],
        ["Supported Currencies",
         ", ".join(ccy[:12]) + ("\u2026" if len(ccy) > 12 else "") or "\u2014"],
        ["Ledger Model", bank.get("ledger_model", "NOSTRO/VOSTRO")],
        ["Reconciliation", bank.get("reconciliation", "T+1")],
        ["Compliance",
         ", ".join(fw[:8]) + ("\u2026" if len(fw) > 8 else "") or "\u2014"],
        ["KoreNet Rails", "T+0 Flash Settlement \u2022 ULL Anchored"],
        ["Status", "INTEGRATION-READY"],
    ], col_widths=[150, 350])
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("<b>Integration Surface</b>", styles["heading2"]))
    for line in [
        "mTLS-secured API access to the KoreNet sovereign rails (see Credentials).",
        "Real-time settlement via ULL with CoreLedger / KoreLedger sync targets.",
        "ISO 20022 (PACS.008 / PACS.009 / CAMT) messaging and nostro reconciliation.",
        "Tenant + vault provisioning with LICK-signed audit trail.",
    ]:
        elements.append(Paragraph(f"\u2022 {line}", styles["body"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        "Refer to the bank's Integration, Operations &amp; Technicians Manual for the "
        "full endpoint catalogue, GL posting guidance and operational runbooks.",
        styles["small"]))
    _add_seal(elements, _seal_hash(f"BANKOV-{name}-{_utcnow()}"), styles)
    doc.build(elements)
    return filepath


def _build_bank_welcome_pdf(
    bank: Dict[str, Any], tenant: str, vault_id: str, filepath: str
) -> str:
    """Branded welcome pack letter for a specific bank onboarding to KoreNet."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    elements: list = []
    name = bank.get("name", "Partner Bank")
    _add_branded_header(elements, "KORENET", "Bank Partner Welcome Pack", styles)
    elements.append(Paragraph(OMEGA_CLASS, styles["subtitle"]))
    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(f"<b>Welcome to KoreNet \u2014 {name}</b>",
                              styles["heading2"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("Dear Partner,", styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        f"It is our privilege to welcome <b>{name}</b> as an integrated settlement "
        f"partner on the KoreNet sovereign rails. This welcome pack accompanies your "
        f"integration manual, bank overview and credentials, and enables {name} to "
        f"honour KoreNation sovereign payments, bonds and drawdowns in-country.",
        styles["body"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph("<b>Your KoreNet Identifiers</b>", styles["heading2"]))
    elements.append(Paragraph(
        f"Tenant ID: {tenant}<br/>Vault ID: {vault_id}<br/>"
        f"Vault Portal: {VAULT_URL}/{vault_id}<br/>"
        f"Tenant Portal: {TENANT_PORTAL}/{tenant}<br/>"
        f"API Documentation: {SWAGGER_URL}", styles["body"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph("<b>Quick Start</b>", styles["heading2"]))
    for s in [
        f"1. Visit https://{KORENET_CLOUD} to begin onboarding.",
        "2. Install your mTLS client certificate (see the Credentials pack / .pfx).",
        f"3. Log in at https://{KORENET_DOMAIN}/login/{tenant}.",
        "4. Review the Bank Overview and Integration Manual for endpoints and runbooks.",
    ]:
        elements.append(Paragraph(s, styles["body"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph("<b>Support</b>", styles["heading2"]))
    elements.append(Paragraph(
        "Phone: +27 73 855 5959 | +27 71 233 7311<br/>"
        "Email: bryan@korecollective.co.za<br/>"
        "Web: www.korecollective.co.za", styles["small"]))
    _add_seal(elements, _seal_hash(f"BANKWEL-{name}-{vault_id}-{_utcnow()}"), styles)
    doc.build(elements)
    return filepath


def _grant_amount_desc(nation: Dict[str, Any]) -> str:
    grant_usd = nation["grant_usd"]
    currency = nation["currency"]
    grant_local = nation["grant_local"]
    if nation["iso2"] in GRANT_OVERRIDES_EUR:
        return (
            f"\u20ac{nation.get('grant_eur', 100_000_000_000):,.0f} EUR "
            f"(\u2248 ${grant_usd:,.0f} USD / {currency} {grant_local:,.0f})"
        )
    return f"${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})"


# ---------------------------------------------------------------------------
# Letter infographics (AFRA-Aid, NOMFC Infinity Foundation)
# ---------------------------------------------------------------------------
_IG_NAVY = (0, 21, 63)
_IG_NAVY2 = (15, 37, 98)
_IG_GOLD = (196, 164, 105)
_IG_GOLD_L = (245, 215, 110)
_IG_ACCENT = (0, 82, 136)
_IG_GREEN = (16, 94, 56)
_IG_RED = (150, 50, 45)
_IG_LIGHT = (245, 245, 250)
_IG_WHITE = (255, 255, 255)


def _ig_font(sz, bold=False):
    if ImageFont is None:
        return None
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", sz)
    except Exception:
        return ImageFont.load_default()


def _ig_ctext(d, box, text, font, fill):
    x0, y0, x1, y1 = box
    tb = d.textbbox((0, 0), text, font=font)
    d.text((x0 + (x1 - x0 - (tb[2] - tb[0])) / 2,
            y0 + (y1 - y0 - (tb[3] - tb[1])) / 2 - tb[1]),
           text, font=font, fill=fill)


def _ig_box(d, xy, fill, text, font, tcol=_IG_WHITE, outline=_IG_GOLD, ow=3):
    d.rectangle(xy, fill=fill, outline=outline, width=ow)
    _ig_ctext(d, xy, text, font, tcol)


def _ig_arrow(d, x, y0, y1, col=_IG_GOLD, w=6):
    d.line([x, y0, x, y1], fill=col, width=w)
    d.polygon([(x - 12, y1 - 12), (x + 12, y1 - 12), (x, y1)], fill=col)


def _afra_aid_infographic_png(country: str, path: str) -> bool:
    if PILImage is None:
        return False
    W, H = 1500, 820
    img = PILImage.new("RGB", (W, H), _IG_WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=_IG_NAVY)
    _ig_ctext(d, (0, 10, W, 54), "AFRA-AID \u2014 PERPETUAL HEALTH FUNDING "
              "CONTINUITY", _ig_font(32, True), _IG_GOLD)
    _ig_ctext(d, (0, 54, W, 86), f"Replacing PEPFAR & USAID \u2014 {country}",
              _ig_font(20), _IG_WHITE)
    _ig_box(d, [80, 140, 560, 270], _IG_RED, "PEPFAR + USAID",
            _ig_font(30, True), outline=(90, 30, 28))
    _ig_ctext(d, (80, 228, 560, 264), "Withdrawing / conditional",
              _ig_font(18), _IG_GOLD_L)
    d.line([560, 205, 700, 205], fill=_IG_GOLD, width=8)
    d.polygon([(700, 190), (700, 220), (732, 205)], fill=_IG_GOLD)
    _ig_box(d, [740, 140, 1420, 270], _IG_GREEN, "AFRA-AID",
            _ig_font(34, True), outline=_IG_GOLD, ow=5)
    _ig_ctext(d, (740, 228, 1420, 264),
              "Equivalent or greater \u2022 PERPETUAL \u2022 sovereign-owned",
              _ig_font(18), _IG_GOLD_L)
    _ig_ctext(d, (0, 300, W, 340), "PROGRAMMES ASSUMED IN FULL",
              _ig_font(26, True), _IG_NAVY)
    progs = ["HIV / AIDS", "TUBERCULOSIS", "MALARIA", "MATERNAL\nHEALTH",
             "PRIMARY CARE", "NHI / UNIVERSAL"]
    tw, gx = 222, 14
    sx = (W - (len(progs) * tw + (len(progs) - 1) * gx)) // 2
    ty = 360
    for i, p in enumerate(progs):
        x = sx + i * (tw + gx)
        d.rectangle([x, ty, x + tw, ty + 110], fill=_IG_LIGHT,
                    outline=_IG_ACCENT, width=3)
        d.rectangle([x, ty, x + tw, ty + 12], fill=_IG_GOLD)
        _ig_ctext(d, (x, ty + 12, x + tw, ty + 110), p.replace("\n", " "),
                  _ig_font(22, True), _IG_NAVY)
    fy = 510
    _ig_box(d, [120, fy, 560, fy + 100], _IG_NAVY,
            "SOVEREIGN TREASURY VAULT", _ig_font(20, True))
    d.line([560, fy + 50, 640, fy + 50], fill=_IG_GOLD, width=6)
    d.polygon([(640, fy + 38), (640, fy + 62), (672, fy + 50)], fill=_IG_GOLD)
    _ig_box(d, [680, fy, 1120, fy + 100], _IG_ACCENT, "MINISTRY OF HEALTH",
            _ig_font(22, True))
    _ig_ctext(d, (680, fy + 60, 1120, fy + 94),
              "No external policy conditionality", _ig_font(16), _IG_GOLD_L)
    d.line([1120, fy + 50, 1160, fy + 50], fill=_IG_GOLD, width=6)
    d.polygon([(1160, fy + 38), (1160, fy + 62), (1192, fy + 50)], fill=_IG_GOLD)
    _ig_box(d, [1200, fy, 1420, fy + 100], _IG_GREEN, "CARE\nCONTINUES",
            _ig_font(20, True))
    _ig_ctext(d, (0, 650, W, 700), "NO LIFE-SAVING PROGRAMME LAPSES \u2014 "
              "PERMANENT, SOVEREIGN-OWNED FUNDING", _ig_font(22, True), _IG_GREEN)
    d.rectangle([0, H - 50, W, H], fill=_IG_NAVY)
    _ig_ctext(d, (0, H - 48, W, H), "AFRA \u2022 ACB \u2022 KoreNation Sovereign "
              "Treasury \u2014 " + OMEGA_CLASS, _ig_font(15), _IG_GOLD)
    img.save(path, "PNG")
    return True


def _infinity_infographic_png(country: str, path: str) -> bool:
    if PILImage is None:
        return False
    W, H = 1500, 900
    img = PILImage.new("RGB", (W, H), _IG_WHITE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 90], fill=_IG_NAVY)
    _ig_ctext(d, (0, 10, W, 54), "NOMFC INFINITY FOUNDATION \u2014 GUARANTEE & "
              "DRAWDOWN", _ig_font(30, True), _IG_GOLD)
    _ig_ctext(d, (0, 54, W, 86), f"USD 2 Trillion Facility \u2014 {country}",
              _ig_font(20), _IG_WHITE)
    cx = W // 2
    _ig_box(d, [cx - 430, 130, cx + 430, 250], (120, 92, 30),
            "USD 2 000 000 000 000  \u2014  INFINITY FOUNDATION ACCOUNT",
            _ig_font(26, True), _IG_GOLD_L, outline=_IG_GOLD, ow=5)
    _ig_arrow(d, cx, 250, 310)
    _ig_box(d, [cx - 460, 330, cx + 460, 430], _IG_NAVY,
            "SOVEREIGN GUARANTEE \u2022 BANK-DEFAULT BACKSTOP",
            _ig_font(24, True))
    _ig_ctext(d, (cx - 460, 392, cx + 460, 426),
              "Banks honour & call our payments and bonds with certainty",
              _ig_font(16), _IG_GOLD_L)
    _ig_arrow(d, cx, 430, 490)
    _ig_ctext(d, (0, 500, W, 540),
              "DRAWDOWN AHEAD OF EACH PAYMENT", _ig_font(24, True), _IG_NAVY)
    draws = [("CENTRAL BANK", "7.5%"), ("SETTLING BANK", "7.5%"),
             ("LOCAL PARTNER &\nINTERMEDIARIES", "5%"),
             ("KORE COLLECTIVE", "10%")]
    bw, gx = 320, 24
    sx = (W - (len(draws) * bw + (len(draws) - 1) * gx)) // 2
    by = 555
    for i, (lab, pct) in enumerate(draws):
        x = sx + i * (bw + gx)
        d.rectangle([x, by, x + bw, by + 150], fill=_IG_LIGHT,
                    outline=_IG_ACCENT, width=3)
        d.rectangle([x, by, x + bw, by + 12], fill=_IG_GOLD)
        _ig_ctext(d, (x, by + 18, x + bw, by + 90), pct, _ig_font(46, True),
                  _IG_NAVY)
        _ig_ctext(d, (x, by + 96, x + bw, by + 144), lab.replace("\n", " "),
                  _ig_font(18, True), _IG_ACCENT)
    _ig_box(d, [220, 740, 760, 830], _IG_GREEN,
            "PAYMENT HONOURED \u2014 100% GUARANTEED", _ig_font(22, True))
    _ig_box(d, [780, 740, 1280, 830], _IG_NAVY2,
            "FACILITY CONTINUOUSLY TOPPED UP (USD 2T)", _ig_font(20, True))
    d.rectangle([0, H - 50, W, H], fill=_IG_NAVY)
    _ig_ctext(d, (0, H - 48, W, H), "Courtesy: Kingdom of the Philippine Islands "
              "\u2014 Julius Divinagracia \u2022 #NOMFC the 4one7 Movement NPO",
              _ig_font(15), _IG_GOLD)
    img.save(path, "PNG")
    return True


def _ig_embed(elements: list, png_fn, country: str):
    """Build an infographic PNG and embed it; returns the temp dir to clean."""
    import tempfile
    if PILImage is None:
        return None
    tmpd = tempfile.mkdtemp()
    png = os.path.join(tmpd, "ig.png")
    try:
        if png_fn(country, png) and os.path.exists(png):
            ir = Image(png)
            w = A4[0] - 4 * cm
            ir.drawWidth = w
            ir.drawHeight = w * (ir.imageHeight / float(ir.imageWidth))
            elements.append(ir)
            elements.append(Spacer(1, 10))
    except Exception:
        pass
    return tmpd


def _ig_cleanup(tmpd):
    if not tmpd:
        return
    import shutil
    shutil.rmtree(tmpd, ignore_errors=True)


def _build_afra_aid_letter_pdf(nation: Dict[str, Any], filepath: str) -> str:
    """Standalone AFRA-Aid letter to the Minister of Health offering to replace
    PEPFAR/USAID funding in perpetuity with equivalent AFRA-Aid value."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    elements: list = []
    country = nation["name"]

    _add_branded_header(
        elements, "AFRA-AID",
        "African Finance Regulatory Authority \u2022 African Central Bank",
        styles)
    _ig_tmp = _ig_embed(elements, _afra_aid_infographic_png, country)
    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 8))
    elements.append(
        Paragraph(f"<b>To: The Minister of Health of {country}</b>", styles["body"]))
    elements.append(
        Paragraph(f"<b>Cc: The Head of State and Government of {country}</b>",
                  styles["body"]))
    elements.append(Spacer(1, 12))
    elements.append(
        Paragraph("<b>RE: AFRA-Aid \u2014 Perpetual Replacement of PEPFAR &amp; "
                  "USAID Health Funding &amp; National Health Insurance (NHI) "
                  "Support</b>", styles["heading2"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("Honourable Minister,", styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"On behalf of KoreNation, the Sovereign Treasury of the African Finance "
            f"Regulatory Authority (AFRA) and the African Central Bank (ACB), "
            f"operating through Kore Collective Pty Ltd, we formally offer to replace "
            f"<b>PEPFAR</b> and <b>USAID</b> health funding \u2014 in full and in "
            f"perpetuity \u2014 with an <b>AFRA-Aid</b> programme of equivalent or "
            f"greater value for the benefit of the people of <b>{country}</b>.",
            styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"AFRA-Aid would assume the funding of national HIV/AIDS, tuberculosis, "
            f"malaria, maternal-health and primary-care programmes currently dependent "
            f"on PEPFAR/USAID, settled directly into {country}'s sovereign treasury "
            f"vault and disbursed under your Ministry's own authority with no external "
            f"policy conditionality. The facility is permanent and sovereign-owned, so "
            f"that no life-saving health programme lapses.",
            styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            f"AFRA-Aid will further underwrite {country}'s <b>National Health "
            f"Insurance (NHI)</b> and universal health coverage, providing "
            f"sustainable, sovereign financing for comprehensive care for all "
            f"citizens — alongside the replacement of PEPFAR/USAID funding.",
            styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "This continuity facility may be activated alongside the Sovereign "
            "Development Grant on the terms set out in the enclosed Term Sheet and "
            "cover letter. We welcome the opportunity to brief your Ministry and to "
            "begin an orderly transition that protects continuity of care.",
            styles["body"]))
    elements.append(Spacer(1, 16))
    elements.append(Paragraph("Yours in service of health and sovereignty,",
                              styles["body"]))
    elements.append(Spacer(1, 18))
    elements.append(
        Paragraph(
            "<b>Bryan Wayne Maiden</b><br/>CEO, Kore Collective Pty Ltd<br/>"
            "Sovereign Principal &amp; Governor of the Treasury, KoreNation<br/>"
            "African Finance Regulatory Authority (AFRA) \u2022 African Central Bank (ACB)",
            styles["body"]))
    seal = _seal_hash(f"AFRAAID-{nation['iso2']}-{_utcnow()}")
    _add_seal(elements, seal, styles)
    doc.build(elements)
    _ig_cleanup(_ig_tmp)
    return filepath


def _build_grant_certificate_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    lick_vault: str,
    filepath: str,
    *,
    cert_kind: str = "Sovereign",
) -> str:
    """Coffee-table, sovereign-grade Certificate of Sovereign Grant of Funds."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=1.6 * cm, leftMargin=1.6 * cm,
        topMargin=1.6 * cm, bottomMargin=1.6 * cm,
    )
    elements: list = []
    name = nation["name"]
    central_bank = nation.get("central_bank", "the Central Bank")
    cert_no = f"KN-{cert_kind[:3].upper()}-CERT-{_seal_hash(vault_id + name)[:14].upper()}"
    seal = _seal_hash(f"GRANTCERT-{nation['iso2']}-{vault_id}-{_utcnow()}")

    elements.append(Spacer(1, 6))
    elements.append(HRFlowable(width="100%", thickness=3,
                               color=colors.HexColor(GOLD)))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("KORENATION SOVEREIGN TREASURY", styles["subtitle"]))
    elements.append(Paragraph(
        f"CERTIFICATE OF {cert_kind.upper()} GRANT", styles["title_gold"]))
    elements.append(Paragraph("AFRA \u2022 ACB \u2022 " + OMEGA_CLASS,
                              styles["subtitle"]))
    elements.append(Spacer(1, 6))
    elements.append(HRFlowable(width="100%", thickness=1.5,
                               color=colors.HexColor(NAVY)))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph(
        f"This is to certify that <b>KoreNation</b>, the Sovereign Treasury of the "
        f"African Finance Regulatory Authority (AFRA) and the African Central Bank "
        f"(ACB), operating through <b>Kore Collective Pty Ltd</b>, has irrevocably "
        f"granted and reserved to <b>{name}</b> a {cert_kind} Development Grant in the "
        f"amount of:", styles["body"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(_grant_amount_desc(nation), styles["title"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        f"held in a dedicated sovereign treasury vault within {central_bank}, fully "
        f"integrated, registered and profile-activated for immediate deployment by "
        f"{name} upon completion of digital onboarding.", styles["body"]))
    elements.append(Spacer(1, 10))

    _add_table(elements, [
        ["Field", "Value"],
        ["Beneficiary", name],
        ["Grant Class", f"{cert_kind} Development Grant"],
        ["Certificate No.", cert_no],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Tenant ID", tenant],
        ["Custody", f"{central_bank} \u2014 Sovereign Treasury Vault"],
        ["LICK Signature", lick_vault[:48] + "..."],
        ["Issued", _utcnow_fmt()],
        ["Status", "GRANTED \u2014 IRREVOCABLE \u2022 RESERVED"],
    ], col_widths=[150, 350])

    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        "Issued under the authority of KoreNation, AFRA and the ACB. This certificate "
        "is an immutable, cryptographically sealed instrument of the KoreNation "
        "Sovereign Treasury.", styles["small"]))
    elements.append(Spacer(1, 14))
    elements.append(Paragraph(
        "<b>Bryan Wayne Maiden</b><br/>CEO, Kore Collective Pty Ltd<br/>"
        "Sovereign Principal &amp; Governor of the Treasury, KoreNation",
        styles["body"]))
    _add_seal(elements, seal, styles)
    doc.build(elements)
    return filepath


# NOMFC Infinity Foundation guarantee facility (courtesy of the Kingdom of the
# Philippine Islands / #NOMFC — the 4one7 Movement NPO).
NOMFC_FUND_USD = 2_000_000_000_000  # USD 2 trillion per-country facility


def _nomfc_account(nation: Dict[str, Any]) -> str:
    return f"NOMFC-INF-{nation['iso2']}-{_seal_hash('NOMFC' + nation['iso2'])[:12].upper()}"


def _build_infinity_foundation_letter_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    filepath: str,
) -> str:
    """NOMFC Infinity Foundation letter — guarantee + drawdown facility."""
    styles = _get_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    elements: list = []
    name = nation["name"]
    acct = _nomfc_account(nation)
    lick = _lick_sig(f"NOMFC-{nation['iso2']}-{vault_id}-{NOMFC_FUND_USD}")
    seal = _seal_hash(f"NOMFC-{nation['iso2']}-{vault_id}-{_utcnow()}")

    _add_branded_header(
        elements, "NOMFC INFINITY FOUNDATION",
        "Kingdom of the Philippine Islands \u2022 #NOMFC \u2022 the 4one7 Movement NPO",
        styles)
    _ig_tmp = _ig_embed(elements, _infinity_infographic_png, name)
    elements.append(Paragraph(_utcnow_fmt(), styles["right"]))
    elements.append(Spacer(1, 8))
    elements.append(Paragraph(
        f"<b>RE: NOMFC Infinity Foundation Guarantee Facility \u2014 {name}</b>",
        styles["heading2"]))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        f"The NOMFC Infinity Foundation maintains a dedicated Infinity Foundation "
        f"account in {name} holding <b>${NOMFC_FUND_USD:,.0f} USD "
        f"(USD 2 trillion)</b>. This facility is made available for humanitarian "
        f"support and as the standing guarantee for KoreNation's Sovereign "
        f"Development Grant funds and payments within {name}.", styles["body"]))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph(
        f"<b>Account:</b> {acct}<br/>"
        f"<b>Facility value:</b> ${NOMFC_FUND_USD:,.0f} USD (continuously topped up)<br/>"
        f"<b>Purpose:</b> humanitarian support \u2022 sovereign guarantee \u2022 "
        f"bank-default backstop \u2022 drawdown facility", styles["body"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("<b>Guarantee &amp; Backstop</b>", styles["heading2"]))
    elements.append(Paragraph(
        f"The Infinity Foundation account stands as guarantor for all KoreNation "
        f"funds, payments and bonds in {name}. It will catch and cover any bank "
        f"default in {name}, ensuring that banks can honour any payment or bond "
        f"obligation of KoreNation without interruption. The facility is available "
        f"for drawdown to enable settlement, and is continuously replenished so it "
        f"never depletes.", styles["body"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph("<b>Drawdown Mechanics</b>", styles["heading2"]))
    elements.append(Paragraph(
        "On each drawdown to honour a payment or bond, and <b>ahead of the payment</b>, "
        "the following parties draw down their share of the payment amount from the "
        "Infinity Foundation facility:", styles["body"]))
    _add_table(elements, [
        ["Party", "Drawdown (ahead of payment)"],
        ["Central Bank", "7.5%"],
        ["Settling Bank", "7.5%"],
        ["Local Partner & Intermediaries", "5%"],
        ["Kore Collective Pty Ltd", "10%"],
        ["Payment honoured to beneficiary", "100% (guaranteed)"],
        ["Facility replenishment", "Continuous top-up to maintain USD 2T"],
    ], col_widths=[260, 240])
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        "This arrangement lets the banks honour and call our payments and bonds with "
        "certainty: the guarantee draws are taken ahead of settlement and the fund is "
        "kept whole by continuous replenishment.", styles["body"]))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(
        "<b>Funds courtesy of:</b> The Kingdom of the Philippine Islands \u2014 "
        "Julius Divinagracia; and #NOMFC \u2014 the 4one7 Movement NPO.", styles["body"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        f'<font size="7" color="#424242">LICK: {lick}</font>', styles["small"]))
    _add_seal(elements, seal, styles)
    doc.build(elements)
    _ig_cleanup(_ig_tmp)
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
    elements.append(Paragraph(OMEGA_CLASS, styles["subtitle"]))
    elements.append(Spacer(1, 4))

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
            f"We provide the full grant, less a 15% management fee: 5% returned for "
            f"perpetual trade recirculation, 5% to our repository/treasury account "
            f"in-country, 5% available for intermediaries and local partners.",
        ),
        (
            "Model 2: Investment",
            f"Funds provided as investment with an IRR of 10+5 as above.",
        ),
        (
            "Model 3: 130% Grant",
            f"We provide 130% upfront. A 30% management fee is deducted from the "
            f"uplift: 15% to banks and commissions, 15% to our repository/treasury "
            f"account. The original grant is left intact.",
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

# Sourced from environment / Key Vault (KORE_MTLS_CERT_PASSWORD). The credential
# must never be hardcoded in source, nor leaked verbatim into generated documents.
# When the env var is absent a masked placeholder is shown so packs do not embed
# the secret; the legitimate operator sets KORE_MTLS_CERT_PASSWORD to emit it.
MTLS_CERT_PASSWORD = os.environ.get("KORE_MTLS_CERT_PASSWORD", "").strip()
MTLS_CERT_PASSWORD_DISPLAY = (
    MTLS_CERT_PASSWORD or "<retrieve from KoreNet Key Vault: KORE-MTLS-CERT-PASSWORD>"
)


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
            "openssl pkcs12 -in sovereign_mtls.p12 -out cert.pem -nodes -passin pass:" + MTLS_CERT_PASSWORD_DISPLAY,
        ),
        (
            "API / SDK",
            "Configure your HTTP client to present the client certificate. "
            "Provide cert path and password " + MTLS_CERT_PASSWORD_DISPLAY + " in your TLS config.",
        ),
        (
            "Browser",
            "Settings → Privacy and Security → Certificates → Import → "
            "Select .p12 → Enter password: " + MTLS_CERT_PASSWORD_DISPLAY + ".",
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
# Founding Partner Proposal — Atlas / Coffee Table Quality
# ---------------------------------------------------------------------------

_ATLAS_NAVY = colors.HexColor("#0D1F4C")         # deep sovereign navy
_ATLAS_GOLD = colors.HexColor("#C9A227")          # KoreNation gold
_ATLAS_GOLD_LIGHT = colors.HexColor("#F5E6B0")    # light gold fill
_ATLAS_TEAL = colors.HexColor("#1A6B72")          # secondary accent
_ATLAS_TEAL_LIGHT = colors.HexColor("#D0ECED")    # light teal fill
_ATLAS_CRIMSON = colors.HexColor("#8B1A1A")        # emphasis red
_ATLAS_SLATE = colors.HexColor("#2E3A4E")         # dark text/section
_ATLAS_PEARL = colors.HexColor("#F8F6F1")         # warm off-white bg
_ATLAS_RULE = colors.HexColor("#C9A227")          # divider rule gold
_ATLAS_GREY = colors.HexColor("#6B7280")          # caption grey
_ATLAS_WHITE = colors.white
_ATLAS_BLACK = colors.black


def _atlas_styles() -> dict:
    base = getSampleStyleSheet()
    s = {}

    def P(name, **kw) -> ParagraphStyle:
        return ParagraphStyle(name=name, **kw)

    s["display"] = P(
        "AT_display",
        fontName="Helvetica-Bold",
        fontSize=38,
        textColor=_ATLAS_WHITE,
        alignment=TA_CENTER,
        leading=44,
        spaceAfter=6,
    )
    s["display_gold"] = P(
        "AT_display_gold",
        fontName="Helvetica-Bold",
        fontSize=32,
        textColor=_ATLAS_GOLD,
        alignment=TA_CENTER,
        leading=38,
        spaceAfter=4,
    )
    s["chapter_title"] = P(
        "AT_chapter_title",
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=_ATLAS_NAVY,
        alignment=TA_LEFT,
        leading=28,
        spaceBefore=16,
        spaceAfter=6,
    )
    s["chapter_title_inv"] = P(
        "AT_chapter_title_inv",
        fontName="Helvetica-Bold",
        fontSize=22,
        textColor=_ATLAS_WHITE,
        alignment=TA_LEFT,
        leading=28,
        spaceBefore=8,
        spaceAfter=4,
    )
    s["section"] = P(
        "AT_section",
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=_ATLAS_SLATE,
        alignment=TA_LEFT,
        leading=18,
        spaceBefore=10,
        spaceAfter=4,
    )
    s["section_gold"] = P(
        "AT_section_gold",
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=_ATLAS_GOLD,
        alignment=TA_LEFT,
        leading=16,
        spaceBefore=8,
        spaceAfter=3,
    )
    s["body"] = P(
        "AT_body",
        fontName="Helvetica",
        fontSize=10.5,
        textColor=_ATLAS_SLATE,
        alignment=TA_JUSTIFY,
        leading=16,
        spaceAfter=5,
    )
    s["body_light"] = P(
        "AT_body_light",
        fontName="Helvetica",
        fontSize=10.5,
        textColor=_ATLAS_WHITE,
        alignment=TA_JUSTIFY,
        leading=16,
        spaceAfter=5,
    )
    s["caption"] = P(
        "AT_caption",
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        textColor=_ATLAS_GREY,
        alignment=TA_CENTER,
        leading=12,
        spaceAfter=3,
    )
    s["stat_number"] = P(
        "AT_stat_number",
        fontName="Helvetica-Bold",
        fontSize=28,
        textColor=_ATLAS_GOLD,
        alignment=TA_CENTER,
        leading=32,
        spaceAfter=2,
    )
    s["stat_label"] = P(
        "AT_stat_label",
        fontName="Helvetica",
        fontSize=9,
        textColor=_ATLAS_WHITE,
        alignment=TA_CENTER,
        leading=12,
    )
    s["pullquote"] = P(
        "AT_pullquote",
        fontName="Helvetica-BoldOblique",
        fontSize=13,
        textColor=_ATLAS_NAVY,
        alignment=TA_CENTER,
        leading=18,
        spaceBefore=8,
        spaceAfter=8,
        leftIndent=30,
        rightIndent=30,
    )
    s["tag"] = P(
        "AT_tag",
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=_ATLAS_WHITE,
        alignment=TA_CENTER,
        leading=12,
    )
    s["footer"] = P(
        "AT_footer",
        fontName="Helvetica",
        fontSize=8,
        textColor=_ATLAS_GREY,
        alignment=TA_CENTER,
        leading=11,
    )
    s["toc"] = P(
        "AT_toc",
        fontName="Helvetica",
        fontSize=11,
        textColor=_ATLAS_SLATE,
        alignment=TA_LEFT,
        leading=18,
        leftIndent=20,
    )
    s["toc_gold"] = P(
        "AT_toc_gold",
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=_ATLAS_GOLD,
        alignment=TA_LEFT,
        leading=18,
        leftIndent=20,
    )
    s["small"] = P(
        "AT_small",
        fontName="Helvetica",
        fontSize=8,
        textColor=_ATLAS_GREY,
        alignment=TA_LEFT,
        leading=11,
    )
    s["mono"] = P(
        "AT_mono",
        fontName="Courier",
        fontSize=8.5,
        textColor=_ATLAS_TEAL,
        alignment=TA_LEFT,
        leading=12,
    )
    return s


def _atlas_rule(color=None, thickness=2):
    return HRFlowable(
        width="100%",
        thickness=thickness,
        color=color or _ATLAS_GOLD,
        spaceAfter=6,
        spaceBefore=4,
    )


def _atlas_stat_box(label: str, value: str, sub: str, s: dict) -> Table:
    """A single stat box — navy background, gold number, white label."""
    cell = Table(
        [[Paragraph(value, s["stat_number"])],
         [Paragraph(label, s["stat_label"])],
         [Paragraph(sub, s["small"])]],
        colWidths=[None],
    )
    cell.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _ATLAS_NAVY),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("ROUNDEDCORNERS", [6, 6, 6, 6]),
        ])
    )
    return cell


def _atlas_kpi_row(kpis: list, widths: list, s: dict) -> Table:
    """Row of KPI stat boxes from list of (value, label, sub) tuples."""
    cells = [_atlas_stat_box(label, val, sub, s) for val, label, sub in kpis]
    t = Table([cells], colWidths=widths)
    t.setStyle(
        TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    return t


def _atlas_two_col(left_content: list, right_content: list, left_w: float, right_w: float) -> Table:
    """Two-column layout table."""
    t = Table([[left_content, right_content]], colWidths=[left_w, right_w])
    t.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    return t


def _atlas_banner(text: str, subtext: str, s: dict, bg=None) -> Table:
    """Full-width banner block — dark bg with large heading."""
    bg = bg or _ATLAS_NAVY
    rows = [[Paragraph(text, s["chapter_title_inv"])],
            [Paragraph(subtext, s["body_light"])]]
    t = Table(rows, colWidths=[None])
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("LEFTPADDING", (0, 0), (-1, -1), 18),
            ("RIGHTPADDING", (0, 0), (-1, -1), 18),
            ("TOPPADDING", (0, 0), (-1, -1), 14),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
        ])
    )
    return t


def _atlas_tag_row(tags: list, s: dict) -> Table:
    """Row of pill-style tag chips."""
    cells = []
    for tag in tags:
        c = Table([[Paragraph(tag, s["tag"])]])
        c.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), _ATLAS_TEAL),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        cells.append(c)
    t = Table([cells], colWidths=[None] * len(cells))
    t.setStyle(
        TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    return t


def _atlas_timeline_row(items: list, s: dict) -> Table:
    """Horizontal timeline row — list of (year, label, desc) tuples."""
    rows_top = []
    rows_mid = []
    rows_bot = []
    w = 490 / len(items)
    for year, label, desc in items:
        rows_top.append(Paragraph(f"<b>{year}</b>", s["section_gold"]))
        rows_mid.append(Paragraph(f"<b>{label}</b>", s["section"]))
        rows_bot.append(Paragraph(desc, s["small"]))
    t = Table(
        [rows_top, rows_mid, rows_bot],
        colWidths=[w] * len(items),
    )
    t.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), _ATLAS_GOLD_LIGHT),
            ("BACKGROUND", (0, 1), (-1, 1), _ATLAS_PEARL),
            ("BACKGROUND", (0, 2), (-1, 2), _ATLAS_WHITE),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, _ATLAS_GOLD),
            ("BOX", (0, 0), (-1, -1), 1.5, _ATLAS_GOLD),
        ])
    )
    return t


def _atlas_feature_table(rows: list, col_widths: list, s: dict) -> Table:
    """Styled feature table — alternating rows, gold header."""
    t = Table(rows, colWidths=col_widths)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _ATLAS_NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), _ATLAS_WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [_ATLAS_PEARL, _ATLAS_WHITE]),
        ("TEXTCOLOR", (0, 1), (-1, -1), _ATLAS_SLATE),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0CFC9")),
        ("BOX", (0, 0), (-1, -1), 1.5, _ATLAS_NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 2, _ATLAS_GOLD),
    ]
    t.setStyle(TableStyle(style))
    return t


def _atlas_comparison_table(rows: list, col_widths: list) -> Table:
    """Comparison table — TradFi vs KoreNation, styled navy/gold/teal."""
    t = Table(rows, colWidths=col_widths)
    n = len(rows)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), _ATLAS_NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), _ATLAS_WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D0CFC9")),
        ("BOX", (0, 0), (-1, -1), 1.5, _ATLAS_NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 2, _ATLAS_GOLD),
    ]
    # Colour alternating data rows
    for i in range(1, n):
        bg = _ATLAS_TEAL_LIGHT if i % 2 == 0 else _ATLAS_PEARL
        style.append(("BACKGROUND", (0, i), (-1, i), bg))
    # Middle "KoreNation" column gold text
    for i in range(1, n):
        style.append(("TEXTCOLOR", (2, i), (2, i), _ATLAS_TEAL))
        style.append(("FONTNAME", (2, i), (2, i), "Helvetica-Bold"))
    t.setStyle(TableStyle(style))
    return t


def _build_founding_partner_proposal_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    mtls_fp: str,
    jwt_token: str,
    lick_vault: str,
    filepath: str,
) -> str:
    """
    Atlas-style coffee-table quality Founding Partner Proposal PDF.

    Rich infographic layout: KPI stat boxes, full-width banners, two-column
    editorial sections, comparison tables, timeline, feature tables, and
    pull-quotes throughout.
    """
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    population = nation.get("population", "N/A")
    gdp = nation.get("gdp_usd", None)
    gdp_str = f"${gdp / 1e9:,.1f}B USD" if gdp else "N/A"
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"FOUNDING-PARTNER-{vault_id}-{iso2}-{_utcnow()}")

    W = 490  # usable width pts

    # =========================================================
    # COVER — full-bleed dark spread
    # =========================================================
    cover_bg = Table(
        [
            [Paragraph("STRICTLY CONFIDENTIAL", s["caption"])],
            [Spacer(1, 18)],
            [_atlas_rule(_ATLAS_GOLD, 3)],
            [Spacer(1, 12)],
            [Paragraph("FOUNDING PARTNER PROPOSAL", s["display"])],
            [Paragraph(f"{country.upper()}", s["display_gold"])],
            [Spacer(1, 8)],
            [_atlas_rule(_ATLAS_GOLD, 3)],
            [Spacer(1, 16)],
            [Paragraph(
                "Sovereign Development Grant · Treasury Integration · "
                "Global Rail Network · Founding Tier Access",
                s["body_light"],
            )],
            [Spacer(1, 20)],
            [_atlas_kpi_row(
                [
                    (f"${grant_usd / 1e9:,.0f}B", "SOVEREIGN GRANT", "USD Value"),
                    (currency, "GRANT CURRENCY", iso3),
                    (f"{currency} {grant_local / 1e9:,.0f}B", "LOCAL AMOUNT", "Equivalent"),
                    ("200%", "INSURANCE COVER", "Lloyd's of London"),
                ],
                [W / 4, W / 4, W / 4, W / 4],
                s,
            )],
            [Spacer(1, 20)],
            [Paragraph(f"Issued by: KoreNation · Kore Collective Pty Ltd", s["body_light"])],
            [Paragraph(f"Vault ID: {vault_id}", s["mono"])],
            [Paragraph(f"Date: {date_str} · Reference: KN-FPP-{iso2}-{uuid.uuid4().hex[:8].upper()}", s["small"])],
        ],
        colWidths=[W],
    )
    cover_bg.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _ATLAS_NAVY),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("LEFTPADDING", (0, 0), (-1, -1), 20),
            ("RIGHTPADDING", (0, 0), (-1, -1), 20),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    el.append(cover_bg)
    el.append(PageBreak())

    # =========================================================
    # TABLE OF CONTENTS
    # =========================================================
    el.append(Paragraph("TABLE OF CONTENTS", s["chapter_title"]))
    el.append(_atlas_rule())
    chapters = [
        ("01", "Executive Summary", "KoreNation, the Grant, and What It Means for Your Nation"),
        ("02", "The Global Financial Crisis — and the KoreNation Solution", "Why Sovereign Treasuries Need This Now"),
        ("03", "The Founding Partner Tier", "Exclusive Rights, Access, and Privileges"),
        ("04", "Sovereign Grant Details", "Grant Mechanics, Amount, Rails, and Settlement"),
        ("05", "Global Rail Network — Infographic", "SWIFT · TARGET2 · Fedwire · PAPSS · Sahara Sands · PayShap"),
        ("06", "KoreNation Technology Platform", "Architecture, Security, AI, and Integration"),
        ("07", "Competitive Landscape", "KoreNation vs. Traditional Finance — Side by Side"),
        ("08", "Roadmap and Milestones", "2025–2030 Sovereign Expansion Timeline"),
        ("09", "Financial Projections and Value Creation", "Grant ROI, Treasury Amplification, Economic Impact"),
        ("10", "Vault and Account Architecture", "How Your Sovereign Vault is Structured"),
        ("11", "Onboarding Journey", "From Signing to Live — 30 Days"),
        ("12", "Founding Partner Commitment", "What We Ask — What You Receive"),
        ("13", "Legal, Compliance, and Regulatory Framework", "Sovereign Authority, Insurance, Surety"),
        ("14", "About KoreNation and Kore Collective", "Vision, Leadership, and Mission"),
        ("15", "Call to Action", "Next Steps — Activate Your Sovereign Grant"),
    ]
    for num, title, sub in chapters:
        row = Table(
            [[Paragraph(f"<b>{num}</b>", s["toc_gold"]),
              Paragraph(f"<b>{title}</b>  <font color='#6B7280'>{sub}</font>", s["toc"])]],
            colWidths=[32, W - 32],
        )
        row.setStyle(TableStyle([
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.HexColor("#E5E2DA")),
        ]))
        el.append(row)
    el.append(PageBreak())

    # =========================================================
    # 01 — EXECUTIVE SUMMARY
    # =========================================================
    el.append(_atlas_banner(
        "01 — EXECUTIVE SUMMARY",
        f"KoreNation · {country} Founding Partner Proposal",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        f"The Government of <b>{country}</b> has been selected as a Founding Partner "
        "of KoreNation — the world's first Sovereign Treasury Network operating on "
        "an immutable, LICK-signed, multi-rail financial infrastructure. "
        "This document presents the full Founding Partner Proposal: grant details, "
        "technology platform, founding privileges, and the path to activation.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(_atlas_kpi_row(
        [
            (f"${grant_usd / 1e9:,.0f}B", "SOVEREIGN GRANT", "USD"),
            ("197+", "SOVEREIGN NATIONS", "Enrolled Globally"),
            ("8", "PAYMENT RAILS", "Live & Connected"),
            ("200%", "INSURANCE", "Lloyd's of London"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 12))
    el.append(Paragraph(
        "KoreNation provides each sovereign nation with a fully funded treasury vault, "
        "connected to SWIFT, TARGET2, Fedwire, PAPSS, Sahara Sands, PayShap, RTGS, "
        "and Clearstream — operated through a single tenant on the korenet.vip platform. "
        "Founding Partners receive a permanent seat on the KoreNation Sovereign Council, "
        "enhanced credit lines, and priority rail access.",
        s["body"],
    ))
    el.append(Paragraph(
        f"<b>{country}</b> has been allocated a sovereign grant of "
        f"<b>${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})</b>, "
        f"held in vault <b>{vault_id}</b> at <b>{central_bank}</b>. "
        "This grant is irrevocable, immediately accessible, "
        "and fully insured at 200% by Lloyd's of London.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        "\"A new financial order — sovereign, immutable, and just.\"",
        s["pullquote"],
    ))
    el.append(_atlas_rule())
    el.append(PageBreak())

    # =========================================================
    # 02 — THE GLOBAL FINANCIAL CRISIS & THE KORENETWORK SOLUTION
    # =========================================================
    el.append(_atlas_banner(
        "02 — THE GLOBAL FINANCIAL CRISIS & THE KORENETWORK SOLUTION",
        "Why sovereign nations need a new financial infrastructure — right now",
        s,
        bg=_ATLAS_CRIMSON,
    ))
    el.append(Spacer(1, 10))
    problems = [
        ("$3.5 Trillion", "Annual sovereign debt interest paid globally — wealth extracted from developing nations"),
        ("143 Countries", "Classified as debt-stressed or in debt distress by IMF as of 2025"),
        ("2.4 Billion People", "Remain financially excluded — no access to formal banking infrastructure"),
        ("72 Hours", "Average settlement time for cross-border sovereign payments in Africa — KoreNation: T+0"),
        ("$800 Billion", "Annual capital flight from Africa due to inefficient rail and currency structures"),
    ]
    el.append(_atlas_feature_table(
        [["THE PROBLEM", "IMPACT"]] + [[p, d] for p, d in problems],
        [140, W - 140],
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph("THE KORENETWORK SOLUTION", s["chapter_title"]))
    solutions = [
        ("Flash Settlement (T+0)", "Instant, irrevocable settlement on all connected rails — no correspondent banking delays"),
        ("Sovereign Treasury Vaults", "Each nation receives a fully funded, immutable vault — no borrowing, no debt"),
        ("Multi-Rail Architecture", "SWIFT · TARGET2 · Fedwire · PAPSS · Sahara Sands · PayShap · RTGS · Clearstream"),
        ("LICK Signature Protocol", "Every transaction cryptographically signed — permanently auditable, tamper-proof"),
        ("200% Insurance Cover", "Lloyd's of London sovereign surety bond — 200% of grant value, irrevocable"),
        ("Zero Debt Issuance", "Sovereign grants require no repayment, carry no interest, impose no conditionality"),
        ("AFRA/ACB Backing", "African Reserve Authority and African Continental Bank — pan-African sovereign mandate"),
    ]
    el.append(_atlas_feature_table(
        [["SOLUTION", "HOW IT WORKS"]] + [[s_title, s_desc] for s_title, s_desc in solutions],
        [155, W - 155],
        s,
    ))
    el.append(PageBreak())

    # =========================================================
    # 03 — FOUNDING PARTNER TIER
    # =========================================================
    el.append(_atlas_banner(
        "03 — THE FOUNDING PARTNER TIER",
        "Exclusive privileges · Permanent seats · Priority access",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        f"As a Founding Partner, <b>{country}</b> is among the first sovereign nations "
        "to activate a KoreNation treasury vault. Founding Partners receive a permanent, "
        "non-transferable set of privileges that are not available to later-joining nations.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(_atlas_kpi_row(
        [
            ("FOUNDING", "TIER", "Exclusive · Permanent"),
            ("#1", "PRIORITY", "Rail Queue"),
            ("100%", "COUNCIL VOTE", "Sovereign Council"),
            ("∞", "DURATION", "Perpetual Grant"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 10))
    privileges = [
        ("Sovereign Council Seat", "Permanent seat on the KoreNation Sovereign Council — vote on network policy and governance"),
        ("Priority Rail Access", "First-in-queue on all 8 payment rails — guaranteed T+0 settlement priority"),
        ("Enhanced Credit Lines", "150% of standard credit line — additional facility headroom for trade and infrastructure"),
        ("Founding Partner Badge", "Permanent recognition in all KoreNation publications, portals, and the sovereign registry"),
        ("Direct CEO Access", "Direct line to Bryan Wayne Maiden — CEO, Kore Collective — for P1 issues and strategic dialogue"),
        ("Custom Rail Configuration", "Tailored rail routing for domestic and cross-border payment flows"),
        ("Co-Branding Rights", "Use of KoreNation Founding Partner seal on official government documents"),
        ("White-Label Option", "Option to white-label the KoreNation platform for domestic treasury operations"),
        ("First-Access to New Features", "All new KoreNation capabilities released to Founding Partners 6 months before general availability"),
        ("Extended Insurance Option", "Option to upgrade to 300% Lloyd's of London coverage at no additional cost"),
        ("Joint Press Release", "KoreNation co-authored press release on activation — international media distribution"),
        ("Annual Sovereign Summit Invite", "Permanent invitation to the annual KoreNation Sovereign Summit — in-person"),
    ]
    el.append(_atlas_feature_table(
        [["FOUNDING PRIVILEGE", "DESCRIPTION"]] + [[p, d] for p, d in privileges],
        [155, W - 155],
        s,
    ))
    el.append(PageBreak())

    # =========================================================
    # 04 — SOVEREIGN GRANT DETAILS
    # =========================================================
    el.append(_atlas_banner(
        "04 — SOVEREIGN GRANT DETAILS",
        f"{country} — Grant Mechanics, Settlement, and Account Structure",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_kpi_row(
        [
            (f"${grant_usd / 1e9:,.0f}B", "GRANT VALUE", "USD"),
            (f"{currency} {grant_local / 1e9:,.1f}B", "LOCAL VALUE", currency),
            ("T+0", "SETTLEMENT", "Flash Settlement"),
            (vault_id[:12] + "...", "VAULT ID", "Live · Funded"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 10))
    grant_table = [
        ["GRANT FIELD", "DETAILS"],
        ["Sovereign Nation", f"{country} ({iso2} / {iso3})"],
        ["Central Bank", central_bank],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Grant Amount (USD)", f"${grant_usd:,.2f}"],
        ["Grant Amount (Local)", f"{currency} {grant_local:,.2f}"],
        ["Settlement Method", "Flash Settlement — T+0 — Irrevocable"],
        ["Insurance", f"200% Lloyd's of London — ${grant_usd * 2:,.0f} USD"],
        ["Surety Bond", f"Active · Irrevocable · Perpetual"],
        ["Payment Rails", "SWIFT GPI · TARGET2 · Fedwire · PAPSS · Sahara Sands · PayShap · RTGS · Clearstream"],
        ["Vault Status", "FUNDED | ACTIVE | PRODUCTION | INTEGRATED"],
        ["Registration", "CLEARSTREAM · EUROCLEAR · BINANCE"],
        ["Broadcast Status", "LIVE | CONTINUAL | IMMUTABLE"],
        ["LICK Vault Signature", lick_vault[:48] + "..."],
    ]
    el.append(_atlas_feature_table(grant_table, [160, W - 160], s))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        "The sovereign grant is issued under the authority of KoreNation, AFRA, and the "
        "African Continental Bank. It is non-repayable, carries no interest, and imposes "
        "no conditionality. The full amount is credited to your treasury vault immediately "
        "upon activation and is permanently available for sovereign deployment.",
        s["body"],
    ))
    el.append(PageBreak())

    # =========================================================
    # 05 — GLOBAL RAIL NETWORK INFOGRAPHIC
    # =========================================================
    el.append(_atlas_banner(
        "05 — GLOBAL RAIL NETWORK",
        "8 Connected Payment Rails · Instant Settlement · Global Reach",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_kpi_row(
        [
            ("8", "PAYMENT RAILS", "Connected & Live"),
            ("197+", "COUNTRIES", "Reachable"),
            ("T+0", "SETTLEMENT", "Flash, All Rails"),
            ("24/7", "UPTIME", "99.99% SLA"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 10))

    rails_data = [
        ["RAIL", "TYPE", "REGION", "SPEED", "COVERAGE", "STATUS"],
        ["SWIFT GPI", "International Wire", "Global", "T+0 (GPI)", "200+ Countries", "● LIVE"],
        ["TARGET2", "RTGS", "Europe / ECB", "T+0", "EU + 30 Countries", "● LIVE"],
        ["Fedwire", "US Settlement", "USA", "T+0", "USA + Correspondents", "● LIVE"],
        ["PAPSS", "Pan-African", "Africa", "T+0", "55 African States", "● LIVE"],
        ["Sahara Sands", "KoreNation Rail", "Africa/MENA", "T+0 Flash", "AFRA Network", "● LIVE"],
        ["PayShap", "Instant Payments", "Southern Africa", "T+0 Instant", "SA + SADC", "● LIVE"],
        ["RTGS", "Gross Settlement", "Domestic", "T+0", "Domestic Network", "● LIVE"],
        ["Clearstream", "Securities Settlement", "Global", "T+0 DVP", "100+ Exchanges", "● LIVE"],
    ]
    el.append(_atlas_feature_table(rails_data, [70, 95, 80, 70, 105, 70], s))
    el.append(Spacer(1, 10))

    # Rail coverage infographic — bar-style table
    el.append(Paragraph("RAIL COVERAGE — GEOGRAPHIC REACH OVERVIEW", s["section_gold"]))
    coverage_rows = [
        ["RAIL", "GEOGRAPHIC COVERAGE INDICATOR", "NATIONS"],
        ["SWIFT GPI",     "████████████████████ 100%", "200+"],
        ["TARGET2",       "████████░░░░░░░░░░░░  45%", "30+"],
        ["Fedwire",       "████░░░░░░░░░░░░░░░░  18%", "USA"],
        ["PAPSS",         "████████████░░░░░░░░  60%", "55"],
        ["Sahara Sands",  "████████████████░░░░  78%", "AFRA Net"],
        ["PayShap",       "██████░░░░░░░░░░░░░░  30%", "SADC"],
        ["Clearstream",   "████████████████████ 100%", "100+"],
    ]
    el.append(_atlas_feature_table(coverage_rows, [80, W - 140, 60], s))
    el.append(PageBreak())

    # =========================================================
    # 06 — TECHNOLOGY PLATFORM
    # =========================================================
    el.append(_atlas_banner(
        "06 — KORENETWORK TECHNOLOGY PLATFORM",
        "Architecture · Security · AI Integration · Developer APIs",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    tech_cols = [
        [
            Paragraph("SECURITY", s["section_gold"]),
            Paragraph("• mTLS mutual authentication (RSA-4096 / ECDSA P-521)", s["body"]),
            Paragraph("• JWT RS256 bearer tokens — 12-month validity", s["body"]),
            Paragraph("• LICK cryptographic signature on every transaction", s["body"]),
            Paragraph("• AES-256-GCM encryption at rest and in transit", s["body"]),
            Paragraph("• HSM key management — no soft key exposure", s["body"]),
            Paragraph("• Zero-trust network architecture", s["body"]),
            Paragraph("• Lloyd's of London sovereign insurance", s["body"]),
            Spacer(1, 8),
            Paragraph("COMPLIANCE", s["section_gold"]),
            Paragraph("• FATF AML/CFT compliant", s["body"]),
            Paragraph("• SWIFT CSCF baseline certified", s["body"]),
            Paragraph("• ISO 20022 message standard (pacs.008, camt.054)", s["body"]),
            Paragraph("• Full audit trail — immutable, UETR-indexed", s["body"]),
        ],
        [
            Paragraph("PLATFORM", s["section_gold"]),
            Paragraph("• Cloud-native — Kubernetes / Azure / Multi-region", s["body"]),
            Paragraph("• 99.99% SLA — active-active global deployment", s["body"]),
            Paragraph("• RESTful API + OpenAPI 3.0 specification", s["body"]),
            Paragraph("• Swagger UI available for all endpoints", s["body"]),
            Paragraph("• WebSocket live transaction feeds", s["body"]),
            Paragraph("• Webhooks for settlement events", s["body"]),
            Paragraph("• Multi-tenant isolation per sovereign nation", s["body"]),
            Spacer(1, 8),
            Paragraph("AI & INTELLIGENCE", s["section_gold"]),
            Paragraph("• AI-powered transaction anomaly detection", s["body"]),
            Paragraph("• Real-time compliance screening (sanctions, PEP)", s["body"]),
            Paragraph("• Predictive rail routing — lowest latency path", s["body"]),
            Paragraph("• Automated nostro reconciliation (T+0)", s["body"]),
        ],
    ]
    el.append(_atlas_two_col(tech_cols[0], tech_cols[1], W / 2, W / 2))
    el.append(Spacer(1, 8))
    el.append(_atlas_tag_row(
        ["RSA-4096", "AES-256", "mTLS", "JWT-RS256", "LICK", "ISO-20022",
         "SWIFT-CSCF", "FATF", "Kubernetes", "Azure", "OpenAPI-3.0", "Zero-Trust"],
        s,
    ))
    el.append(PageBreak())

    # =========================================================
    # 07 — COMPETITIVE LANDSCAPE
    # =========================================================
    el.append(_atlas_banner(
        "07 — COMPETITIVE LANDSCAPE",
        "KoreNation vs. Traditional Finance — Why Sovereign Nations Choose KoreNation",
        s,
    ))
    el.append(Spacer(1, 10))
    comp_rows = [
        ["FEATURE", "TRADITIONAL BANKING", "KORENETWORK", "ADVANTAGE"],
        ["Settlement Speed", "T+3 to T+5", "T+0 Flash", "3–5 Days Faster"],
        ["Sovereign Grant", "Not Available", "Yes — Funded Immediately", "Only KoreNation Offers This"],
        ["Insurance Cover", "FDIC / None for Sovereigns", "200% Lloyd's of London", "2x Guaranteed Coverage"],
        ["Payment Rails", "1–2 Correspondent Rails", "8 Live Rails", "8× More Connectivity"],
        ["Transaction Cost", "$25–$45 per SWIFT Msg", "Near-Zero on KoreNation Rails", "99% Cost Reduction"],
        ["AML / KYC", "Manual Review (Days)", "Real-Time AI Screening", "Instant vs Days"],
        ["Audit Trail", "Partial — Bank-Held", "Immutable LICK-Signed Ledger", "Sovereign-Controlled"],
        ["Credit Lines", "Collateral Required", "Vault-Backed — No Collateral", "No Security Required"],
        ["Onboarding", "6–18 Months", "30 Days", "15× Faster"],
        ["Reporting", "Monthly / Quarterly", "Real-Time API + Auto-Report", "Instant Access"],
        ["Debt Conditionality", "IMF / World Bank Conditions", "Zero Conditionality", "Fully Sovereign"],
    ]
    el.append(_atlas_comparison_table(
        comp_rows,
        [120, 130, 130, 110],
    ))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        "KoreNation is the only institution offering sovereign nations a fully funded, "
        "zero-debt, fully insured treasury vault integrated across 8 live payment rails. "
        "No traditional bank, multilateral, or development finance institution comes close.",
        s["body"],
    ))
    el.append(PageBreak())

    # =========================================================
    # 08 — ROADMAP AND MILESTONES
    # =========================================================
    el.append(_atlas_banner(
        "08 — ROADMAP AND MILESTONES",
        "KoreNation Sovereign Expansion Timeline 2025–2030",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_timeline_row(
        [
            ("2024", "GENESIS", "KoreNation founded · AFRA/ACB mandate · First 10 sovereign vaults activated"),
            ("2025", "EXPANSION", "197 nations enrolled · 8 rails live · $10T+ total sovereign grants issued"),
            ("2026", "DEEPENING", "Founding Partners activated · Sovereign Council formed · AI rail routing deployed"),
            ("2027", "INTEGRATION", "Full central bank API integration · ISO 20022 across all rails · White-label rollout"),
            ("2028", "GLOBAL SCALE", "500+ institutions · Commodity vault layer · KoreNation bond market launch"),
            ("2030", "SOVEREIGN OS", "KoreNation becomes the default sovereign treasury OS for 100+ nations"),
        ],
        s,
    ))
    el.append(Spacer(1, 10))
    milestones = [
        ("Q1 2025", "KoreNation platform enters production — all 8 rails live"),
        ("Q2 2025", "PAPSS and Sahara Sands onboarding for Africa cohort"),
        ("Q3 2025", "First 50 sovereign vault activations"),
        ("Q4 2025", "197 nations enrolled — $10.158T total grants allocated"),
        ("Q1 2026", "Founding Partner tier opens — council formed"),
        ("Q2 2026", "AI transaction screening — real-time FATF compliance"),
        ("Q3 2026", "ISO 20022 full migration across all rails"),
        ("Q4 2026", "White-label option available to Founding Partners"),
        ("2027", "KoreNation Sovereign Bond Market launch"),
        ("2030", "Sovereign OS target — 100+ nations using KoreNation as primary treasury"),
    ]
    el.append(_atlas_feature_table(
        [["MILESTONE", "DESCRIPTION"]] + [[m, d] for m, d in milestones],
        [90, W - 90],
        s,
    ))
    el.append(PageBreak())

    # =========================================================
    # 09 — FINANCIAL PROJECTIONS & VALUE CREATION
    # =========================================================
    el.append(_atlas_banner(
        "09 — FINANCIAL PROJECTIONS AND VALUE CREATION",
        f"Grant ROI · Treasury Amplification · Economic Impact — {country}",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_kpi_row(
        [
            (f"${grant_usd / 1e9:,.0f}B", "DIRECT GRANT", "Immediate Value"),
            (f"${grant_usd * 3 / 1e9:,.0f}B", "3× MULTIPLIER", "3-Year Economic Impact"),
            (f"${grant_usd * 0.5 / 1e9:,.0f}B", "CREDIT LINES", "Available Facilities"),
            (f"${grant_usd * 2 / 1e9:,.0f}B", "INSURANCE", "Lloyd's Cover"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 10))

    gdp_note = f"(vs. GDP of {gdp_str})" if gdp else ""
    projections = [
        ["METRIC", "YEAR 1", "YEAR 3", "YEAR 5"],
        ["Vault Balance (USD)", f"${grant_usd:,.0f}", f"${grant_usd * 1.15:,.0f}", f"${grant_usd * 1.35:,.0f}"],
        ["Active Credit Lines", f"${grant_usd * 0.3:,.0f}", f"${grant_usd * 0.5:,.0f}", f"${grant_usd * 0.7:,.0f}"],
        ["Infrastructure Deployed", "10%", "40%", "80%"],
        ["Rail Transactions Processed", "Monthly — Initial", "Daily — Scaled", "Real-Time — Full"],
        ["Jobs Created (Estimate)", "5,000+", "50,000+", "200,000+"],
        ["GDP Contribution (Estimate) " + gdp_note, "0.5%", "2%", "5%+"],
        ["Nostro Reconciliation", "100% — T+0", "100% — T+0", "100% — T+0"],
        ["Insurance Cover (Lloyd's)", f"${grant_usd * 2:,.0f}", f"${grant_usd * 2:,.0f}", f"${grant_usd * 2:,.0f}"],
    ]
    el.append(_atlas_feature_table(projections, [160, 100, 100, 130], s))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        "Economic multiplier models indicate a 3× real-economy amplification effect "
        "from sovereign grant deployment through infrastructure, trade finance, and "
        "employment generation. All projections are conservative estimates based on "
        "comparable sovereign treasury activation programmes.",
        s["body"],
    ))
    el.append(PageBreak())

    # =========================================================
    # 10 — VAULT AND ACCOUNT ARCHITECTURE
    # =========================================================
    el.append(_atlas_banner(
        "10 — VAULT AND ACCOUNT ARCHITECTURE",
        f"How Your Sovereign Vault Is Structured — {country}",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    arch_left = [
        Paragraph("VAULT STRUCTURE", s["section_gold"]),
        Paragraph(f"• Primary Vault ID: {vault_id}", s["body"]),
        Paragraph(f"• Treasury Account: {treasury_acct}", s["body"]),
        Paragraph(f"• Tenant: {tenant}", s["body"]),
        Paragraph(f"• Central Bank: {central_bank}", s["body"]),
        Paragraph(f"• Currency: {currency}", s["body"]),
        Paragraph(f"• Vault URL: {VAULT_URL}/{vault_id}", s["mono"]),
        Spacer(1, 8),
        Paragraph("SECURITY LAYERS", s["section_gold"]),
        Paragraph("• Layer 1: mTLS Client Certificate (RSA-4096)", s["body"]),
        Paragraph("• Layer 2: JWT RS256 Bearer Token", s["body"]),
        Paragraph("• Layer 3: LICK Signature on every transaction", s["body"]),
        Paragraph("• Layer 4: HSM-backed key storage", s["body"]),
        Paragraph("• Layer 5: Zero-trust network perimeter", s["body"]),
        Paragraph("• Layer 6: AI anomaly detection (real-time)", s["body"]),
    ]
    arch_right = [
        Paragraph("ACCOUNT TYPES", s["section_gold"]),
        Paragraph("• Treasury Account — Primary sovereign holdings", s["body"]),
        Paragraph("• Operating Account — Day-to-day disbursements", s["body"]),
        Paragraph("• Reserve Account — Liquidity and surety buffer", s["body"]),
        Paragraph("• Nostro Account — USD correspondent mirror", s["body"]),
        Spacer(1, 8),
        Paragraph("CONNECTED RAILS", s["section_gold"]),
        Paragraph("• SWIFT GPI — Global wire", s["body"]),
        Paragraph("• TARGET2 — ECB settlement", s["body"]),
        Paragraph("• Fedwire — US settlement", s["body"]),
        Paragraph("• PAPSS — Pan-African", s["body"]),
        Paragraph("• Sahara Sands — KoreNation Africa/MENA", s["body"]),
        Paragraph("• PayShap — Southern Africa instant", s["body"]),
        Paragraph("• RTGS — Domestic gross settlement", s["body"]),
        Paragraph("• Clearstream — Securities DVP", s["body"]),
    ]
    el.append(_atlas_two_col(arch_left, arch_right, W / 2, W / 2))
    el.append(PageBreak())

    # =========================================================
    # 11 — ONBOARDING JOURNEY
    # =========================================================
    el.append(_atlas_banner(
        "11 — ONBOARDING JOURNEY",
        "From Signing to Live in 30 Days",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_timeline_row(
        [
            ("Day 1", "SIGN & CONFIRM", "Founding Partner agreement executed · Grant confirmed · Vault pre-provisioned"),
            ("Day 3", "CREDENTIALS", "mTLS certificate issued · JWT token generated · Credentials pack delivered"),
            ("Day 7", "PORTAL ACCESS", "Tenant portal live · Vault accessible · API keys active · Swagger available"),
            ("Day 14", "RAIL TESTING", "Test transactions on all 8 rails · Nostro mirror verified · Reconciliation confirmed"),
            ("Day 21", "TRAINING", "Staff trained on portal, API, runbooks · Sovereign Council seat activated"),
            ("Day 30", "GO LIVE", "Full production activation · Grant accessible · All rails live · PACs008 issued"),
        ],
        s,
    ))
    el.append(Spacer(1, 10))
    onboarding_detail = [
        ["PHASE", "ACTIVITIES", "DELIVERABLES"],
        ["Week 1 — Foundation", "Agreement execution · Identity verification · Vault provisioning", "Signed FPA · Vault ID · mTLS cert"],
        ["Week 2 — Technical", "API integration · Rail connectivity · Security configuration", "Live portal · JWT token · API keys"],
        ["Week 3 — Testing", "UAT on all rails · Reconciliation testing · Staff training", "Test results · Training cert · Runbooks"],
        ["Week 4 — Go Live", "Production cutover · PACs008 issuance · Council seat activation", "Live vault · PACs008 · Council seat"],
    ]
    el.append(_atlas_feature_table(onboarding_detail, [100, 210, 180], s))
    el.append(PageBreak())

    # =========================================================
    # 12 — FOUNDING PARTNER COMMITMENT
    # =========================================================
    el.append(_atlas_banner(
        "12 — FOUNDING PARTNER COMMITMENT",
        "What We Ask — What You Receive",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    commitment_left = [
        Paragraph("WHAT WE ASK OF YOU", s["section_gold"]),
        Paragraph(
            "• Execute the Founding Partner Agreement (FPA)", s["body"]),
        Paragraph("• Nominate a Sovereign Treasury Representative (point of contact)", s["body"]),
        Paragraph("• Complete identity verification for authorised signatories", s["body"]),
        Paragraph("• Participate in the Sovereign Council (quarterly)", s["body"]),
        Paragraph("• Notify KoreNation of any change in sovereign authority", s["body"]),
        Paragraph("• Deploy grant capital for sovereign development purposes", s["body"]),
        Spacer(1, 8),
        Paragraph("WHAT YOU COMMIT TO RECEIVE", s["section_gold"]),
        Paragraph("• No financial cost — zero fees, zero debt, zero conditionality", s["body"]),
        Paragraph("• No obligation beyond the FPA terms", s["body"]),
        Paragraph("• Full control over grant deployment decisions", s["body"]),
    ]
    commitment_right = [
        Paragraph("WHAT YOU RECEIVE", s["section_gold"]),
        Paragraph(f"• ${grant_usd:,.0f} USD ({currency} {grant_local:,.0f}) sovereign grant", s["body"]),
        Paragraph("• Founding Partner badge and council seat — permanent", s["body"]),
        Paragraph("• 200% Lloyd's of London insurance — irrevocable", s["body"]),
        Paragraph("• 8 live payment rails — T+0 settlement", s["body"]),
        Paragraph("• mTLS certificate + JWT token + full API access", s["body"]),
        Paragraph("• Surety bond — $" + f"{grant_usd * 2:,.0f}" + " USD cover", s["body"]),
        Paragraph("• Enhanced credit lines — 150% of standard", s["body"]),
        Paragraph("• Direct CEO access and P1 15-minute escalation", s["body"]),
        Paragraph("• Co-branding rights and joint press release", s["body"]),
        Paragraph("• Annual Sovereign Summit invitation — permanent", s["body"]),
        Paragraph("• Full onboarding support — 30-day activation", s["body"]),
    ]
    el.append(_atlas_two_col(commitment_left, commitment_right, W / 2, W / 2))
    el.append(PageBreak())

    # =========================================================
    # 13 — LEGAL, COMPLIANCE & REGULATORY
    # =========================================================
    el.append(_atlas_banner(
        "13 — LEGAL, COMPLIANCE, AND REGULATORY FRAMEWORK",
        "Sovereign Authority · Insurance · Surety Bond · Jurisdiction",
        s,
    ))
    el.append(Spacer(1, 10))
    legal_data = [
        ["AREA", "DETAILS"],
        ["Governing Authority", "KoreNation Sovereign Treasury — under AFRA and ACB mandate"],
        ["Legal Entity", "Kore Collective Pty Ltd — Registered in South Africa (RSA)"],
        ["Registered Address", "70 Kruger St, President Park AH, Midrand, 1685, South Africa"],
        ["Insurance Provider", "Lloyd's of London — Sovereign Insurance Syndicate"],
        ["Coverage", f"200% of grant value — ${grant_usd * 2:,.0f} USD — Irrevocable"],
        ["Surety Bond", "Active · Bound · Irrevocable · Perpetual"],
        ["AML/CFT Framework", "FATF-compliant — full sanctions and PEP screening on all transactions"],
        ["Data Sovereignty", "Data held in sovereign-region cloud nodes — no third-party sharing"],
        ["Dispute Resolution", "KoreNation Sovereign Arbitration Tribunal (KSAT) — binding"],
        ["Message Standards", "ISO 20022 (pacs.008, camt.054, pain.001) — SWIFT compatible"],
        ["Audit Rights", "Founding Partners have full audit rights to their vault and transaction ledger"],
        ["Termination", "Founding Partner Agreement may be terminated by mutual consent only"],
        ["Grant Status", "IRREVOCABLE — Cannot be recalled, frozen, or reduced once activated"],
    ]
    el.append(_atlas_feature_table(legal_data, [150, W - 150], s))
    el.append(PageBreak())

    # =========================================================
    # 14 — ABOUT KORENETWORK AND KORE COLLECTIVE
    # =========================================================
    el.append(_atlas_banner(
        "14 — ABOUT KORENETWORK AND KORE COLLECTIVE",
        "Vision · Leadership · Mission · Global Footprint",
        s,
        bg=_ATLAS_TEAL,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph("VISION", s["section_gold"]))
    el.append(Paragraph(
        "A world where every sovereign nation has unfettered, zero-cost access to "
        "a fully funded treasury, connected to every major payment rail, insured "
        "at 200%, and operating on an immutable, AI-powered financial platform. "
        "A new financial order — sovereign, just, and perpetual.",
        s["body"],
    ))
    el.append(Spacer(1, 6))
    el.append(Paragraph("MISSION", s["section_gold"]))
    el.append(Paragraph(
        "To activate and maintain sovereign treasury vaults for every nation on Earth, "
        "funded by KoreNation and AFRA/ACB, integrated across the world's payment "
        "infrastructure, and governed by the KoreNation Sovereign Council.",
        s["body"],
    ))
    el.append(Spacer(1, 6))
    el.append(Paragraph("LEADERSHIP", s["section_gold"]))
    leadership = [
        ["NAME", "TITLE", "CONTACT"],
        ["Bryan Wayne Maiden", "CEO — Kore Collective Pty Ltd | Sovereign Principal — KoreNation", "bryan@korecollective.co.za"],
        ["AFRA", "African Reserve Authority — Mandate Holder", "afra@korenet.vip"],
        ["ACB", "African Continental Bank — Correspondent Partner", "acb@korenet.vip"],
    ]
    el.append(_atlas_feature_table(leadership, [130, 240, 120], s))
    el.append(Spacer(1, 8))
    el.append(Paragraph("GLOBAL FOOTPRINT", s["section_gold"]))
    el.append(_atlas_kpi_row(
        [
            ("197+", "NATIONS", "Enrolled"),
            ("25+", "INSTITUTIONS", "Key Partners"),
            ("8", "RAILS", "Live"),
            ("$10T+", "TOTAL GRANTS", "Allocated"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(PageBreak())

    # =========================================================
    # 15 — CALL TO ACTION
    # =========================================================
    el.append(_atlas_banner(
        "15 — CALL TO ACTION",
        f"Activate Your Sovereign Grant — {country}",
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        f"The Founding Partner window for <b>{country}</b> is open. "
        "Your sovereign grant of <b>${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})</b> "
        f"is pre-provisioned in vault <b>{vault_id}</b> and is ready for immediate activation.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(_atlas_kpi_row(
        [
            ("30 DAYS", "TO GO LIVE", "Full Activation"),
            ("STEP 1", "SIGN FPA", "Execute Agreement"),
            ("STEP 2", "ONBOARD", "30-Day Journey"),
            ("STEP 3", "ACTIVATE", "Grant Live"),
        ],
        [W / 4] * 4,
        s,
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph("IMMEDIATE NEXT STEPS", s["section_gold"]))
    steps = [
        ("1. Execute the Founding Partner Agreement",
         "Sign and return the FPA to bryan@korecollective.co.za. Digital signature accepted."),
        ("2. Nominate your Sovereign Treasury Representative",
         "Provide name, title, email, and phone number for your designated point of contact."),
        ("3. Complete Identity Verification",
         "Submit government-issued ID and proof of authority for all authorised signatories."),
        ("4. Receive Your Credentials Pack",
         "mTLS certificate, JWT token, API keys, and portal access delivered within 3 business days."),
        ("5. Activate Your Vault",
         f"Access {VAULT_URL}/{vault_id} — confirm vault status as FUNDED and ACTIVE."),
        ("6. Go Live",
         "30-day onboarding programme — KoreNation operations team dedicated to your activation."),
    ]
    for step_title, step_body in steps:
        el.append(Paragraph(f"<b>{step_title}</b>", s["section"]))
        el.append(Paragraph(step_body, s["body"]))

    el.append(Spacer(1, 8))
    el.append(Paragraph("CONTACT", s["section_gold"]))
    contact_data = [
        ["Channel", "Details"],
        ["Email (Primary)", "bryan@korecollective.co.za"],
        ["Phone", "+27 73 855 5959 | +27 71 233 7311 (24/7)"],
        ["Address", "70 Kruger St, President Park AH, Midrand, 1685, South Africa"],
        ["Vault Portal", f"{VAULT_URL}/{vault_id}"],
        ["Tenant Portal", f"{TENANT_PORTAL}/{tenant}"],
        ["API Documentation", SWAGGER_URL],
        ["Onboarding Portal", f"https://{KORENET_CLOUD}"],
    ]
    el.append(_atlas_feature_table(contact_data, [130, W - 130], s))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        "\"The future of sovereign finance is already here — and your nation has a seat at the table.\"",
        s["pullquote"],
    ))
    el.append(_atlas_rule(_ATLAS_GOLD, 3))
    el.append(Paragraph(
        f"Prepared by KoreNation · Kore Collective Pty Ltd · {date_str} · "
        f"Vault {vault_id} · Seal: {seal[:32]}...",
        s["footer"],
    ))

    el.append(Paragraph(
        f"Prepared by KoreNation · Kore Collective Pty Ltd · {date_str} · "
        f"Vault {vault_id} · Seal: {seal[:32]}...",
        s["footer"],
    ))

    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Heads of State Briefing Pack
# ---------------------------------------------------------------------------

def _build_heads_of_state_briefing_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    lick_vault: str,
    uetr: str,
    filepath: str,
) -> str:
    """Diplomatic Heads of State Briefing Pack — presidential/royal briefing."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2.5 * cm, leftMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    gdp = nation.get("gdp_usd", None)
    gdp_str = f"${gdp / 1e9:,.1f}B USD" if gdp else "N/A"
    population = nation.get("population", "N/A")
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"HOS-{vault_id}-{iso2}-{_utcnow()}")
    W = 455

    # Header band
    el.append(Table(
        [[Paragraph("HEADS OF STATE BRIEFING PACK", s["caption"])],
         [Paragraph("STRICTLY CONFIDENTIAL — FOR THE EYES OF THE HEAD OF STATE ONLY", s["caption"])]],
        colWidths=[W],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _ATLAS_NAVY),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ])
    ))
    el.append(Spacer(1, 14))
    el.append(_atlas_rule(_ATLAS_GOLD, 3))
    el.append(Spacer(1, 8))
    el.append(Paragraph(f"SOVEREIGN PARTNERSHIP BRIEF", s["display"]))
    el.append(Paragraph(f"{country.upper()} — {iso3}", s["display_gold"]))
    el.append(Spacer(1, 6))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 10))

    el.append(Paragraph("EXECUTIVE BRIEF TO THE HEAD OF STATE", s["section_gold"]))
    el.append(Paragraph(
        f"Your Excellency, this briefing has been prepared exclusively for the Head of State of "
        f"<b>{country}</b> by KoreNation — Kore Collective Pty Ltd, a sovereign-grade financial "
        f"infrastructure company. The purpose of this brief is to formally present the "
        f"KoreNation Sovereign Development Grant and the strategic partnership opportunity "
        f"available to <b>{country}</b> and its central banking authority, the "
        f"<b>{central_bank}</b>.",
        s["body"],
    ))
    el.append(Spacer(1, 10))

    el.append(Paragraph("THE SOVEREIGN GRANT — HEADLINE FIGURES", s["section_gold"]))
    el.append(_atlas_kpi_row(
        [
            (f"${grant_usd / 1e9:,.0f}B", "GRANT VALUE", "USD"),
            (f"{currency} {grant_local / 1e9:,.0f}B", "LOCAL VALUE", currency),
            (gdp_str, "GDP (REFERENCE)", "National Output"),
            ("IMMEDIATE", "ACTIVATION", "No Preconditions"),
        ],
        [W / 4] * 4, s,
    ))
    el.append(Spacer(1, 10))

    el.append(Paragraph("WHAT THIS MEANS FOR YOUR NATION", s["section_gold"]))
    benefits = [
        ("Sovereign Treasury Integration",
         f"The {central_bank} will be integrated directly into the KoreNet global rail, "
         "enabling real-time SWIFT, RTGS, PAPSS, Fedwire, and TARGET2 settlement at sovereign grade."),
        ("Sovereign Development Grant",
         f"A non-repayable sovereign development grant of ${grant_usd:,.0f} USD "
         f"({currency} {grant_local:,.0f}) is pre-provisioned in your dedicated vault, "
         "ready for immediate activation upon signature."),
        ("Digital Infrastructure",
         "Your nation receives a dedicated tenant on the KoreNet cloud — including mTLS certificates, "
         "sovereign APIs, real-time ledger access, and a fully branded portal."),
        ("Economic Sovereignty",
         "Immutable transaction records, on-chain proof-of-payment, and sovereign-grade audit "
         "trails ensure your nation's financial transactions are secure, transparent, and permanent."),
        ("Global Network Access",
         f"Membership in a {len(_ATLAS_NAVY.__class__.__name__) * 0 + 195}-nation sovereign network — "
         "your treasury gains direct correspondent banking relationships across every major economy."),
        ("Founding Partner Status",
         "Early adoption confers Founding Partner status — priority access, lowest tier fees, "
         "and permanent recognition in the KoreNation Sovereign Charter."),
    ]
    for title, body in benefits:
        el.append(Paragraph(f"<b>{title}</b>", s["section"]))
        el.append(Paragraph(body, s["body"]))

    el.append(Spacer(1, 10))
    el.append(Paragraph("STRATEGIC INTELLIGENCE SUMMARY", s["section_gold"]))
    intel_data = [
        ["Indicator", "Value", "Status"],
        ["Vault ID", vault_id, "PRE-PROVISIONED"],
        ["Treasury Account", treasury_acct, "FUNDED"],
        ["Tenant ID", tenant, "ALLOCATED"],
        ["Grant Currency", currency, "CONFIRMED"],
        ["UETR Reference", uetr[:24] + "...", "REGISTERED"],
        ["LICK Vault Signature", lick_vault[:24] + "...", "SEALED"],
        ["Central Bank", central_bank, "IDENTIFIED"],
        ["Activation Window", "OPEN", "NO EXPIRY"],
    ]
    el.append(_atlas_feature_table(intel_data, [165, 195, 95], s))
    el.append(Spacer(1, 10))

    el.append(Paragraph("POLITICAL AND ECONOMIC CONTEXT", s["section_gold"]))
    _pop_str = f"{population:,}" if isinstance(population, int) else str(population)
    el.append(Paragraph(
        f"{country} presents a compelling case for Founding Partner status within the KoreNation "
        f"Sovereign Network. With a national GDP of {gdp_str} and a population of {_pop_str}, "
        f"the nation has both the institutional "
        f"infrastructure and strategic importance to leverage KoreNation's global rail for maximum "
        f"national benefit. The {central_bank} is identified as the primary integration partner.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        "KoreNation's infrastructure is compliant with FATF recommendations, Basel III capital "
        "requirements, SWIFT standards, and ISO 20022 messaging. All transactions are cryptographically "
        "sealed using the LICK (Ledger Integrity & Cryptographic Key) protocol — ensuring that every "
        "payment in or out of your vault carries an unforgeable sovereign signature.",
        s["body"],
    ))
    el.append(Spacer(1, 10))

    el.append(Paragraph("IMMEDIATE ACTION REQUIRED FROM YOUR OFFICE", s["section_gold"]))
    action_data = [
        ["Step", "Action", "Timeline"],
        ["1", "Designate a Sovereign Treasury Representative to act as primary liaison", "Within 5 days"],
        ["2", "Instruct the " + central_bank + " to initiate KoreNet integration review", "Within 10 days"],
        ["3", "Execute the Sovereign Partnership Agreement (provided in this pack)", "Within 30 days"],
        ["4", "Activate vault and confirm grant receipt", "Upon signature"],
        ["5", "Complete 30-day institutional onboarding programme", "Days 1-30"],
    ]
    el.append(_atlas_feature_table(action_data, [25, 300, 130], s))
    el.append(Spacer(1, 10))

    el.append(Paragraph("CONTACT — DIRECT LINE TO THE CEO", s["section_gold"]))
    el.append(Paragraph(
        "Bryan Wayne Maiden — CEO, Kore Collective Pty Ltd / KoreNation\n"
        "Email: bryan@korecollective.co.za\n"
        "Phone: +27 73 855 5959 | +27 71 233 7311 (24/7 direct line)\n"
        "Address: 70 Kruger St, President Park AH, Midrand, 1685, South Africa",
        s["body"],
    ))
    el.append(Spacer(1, 10))
    el.append(Paragraph(
        f"\"The sovereignty of {country} is sacred. KoreNation exists to amplify it.\"",
        s["pullquote"],
    ))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph(
        f"Prepared for the Head of State of {country} · KoreNation · {date_str} · Seal: {seal[:40]}",
        s["footer"],
    ))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Term Sheet
# ---------------------------------------------------------------------------

def _build_term_sheet_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    operating_acct: str,
    reserve_acct: str,
    tenant: str,
    lick_vault: str,
    lick_treasury: str,
    uetr: str,
    filepath: str,
) -> str:
    """Formal financial term sheet — sovereign grant and integration terms."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"TERMSHEET-{vault_id}-{iso2}-{_utcnow()}")
    W = 471

    el.append(_atlas_rule(_ATLAS_GOLD, 3))
    el.append(Spacer(1, 6))
    el.append(Paragraph("TERM SHEET", s["display"]))
    el.append(Paragraph("SOVEREIGN DEVELOPMENT GRANT & TREASURY INTEGRATION AGREEMENT", s["display_gold"]))
    el.append(Spacer(1, 4))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 8))

    # Header summary table
    header_data = [
        ["PARTIES", ""],
        ["Grantor", "Kore Collective Pty Ltd (KoreNation), 70 Kruger St, President Park AH, Midrand, 1685, South Africa"],
        ["Recipient", f"Government of {country} / {central_bank} ({iso3})"],
        ["DATE", ""],
        ["Date of Issue", date_str],
        ["Effective Date", "Upon execution of Founding Partner Agreement"],
        ["Expiry of Offer", "This term sheet remains open — no expiry on the sovereign grant"],
        ["GRANT TERMS", ""],
        ["Grant Amount (USD)", f"${grant_usd:,.2f} USD"],
        ["Grant Amount (Local)", f"{currency} {grant_local:,.2f}"],
        ["Grant Type", "Non-repayable Sovereign Development Grant"],
        ["Disbursement", "Pre-provisioned in dedicated sovereign vault — activated on signature"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Operating Account", operating_acct],
        ["Reserve Account", reserve_acct],
        ["UETR Reference", uetr],
        ["LICK Vault Seal", lick_vault],
        ["LICK Treasury Seal", lick_treasury],
        ["INTEGRATION TERMS", ""],
        ["Rail Access", "SWIFT MT/MX, RTGS, TARGET2, Fedwire, PAPSS, SEPA, CHAPS"],
        ["API Protocol", "ISO 20022 · REST/gRPC · mTLS · JWT"],
        ["Tenant ID", tenant],
        ["Portal", f"https://{KORENET_DOMAIN}/tenant/{tenant}"],
        ["Vault Portal", f"{VAULT_URL}/{vault_id}"],
        ["Onboarding Period", "30 calendar days from signature"],
        ["Go-Live SLA", "Full production activation within 30 days"],
        ["FEES & CHARGES", ""],
        ["Founding Partner Fee", "ZERO — fees waived for Founding Partner tier"],
        ["Transaction Fees", "Tiered — see Schedule A (Pricing Annex)"],
        ["Annual Maintenance", "Nil for first 3 years (Founding Partner benefit)"],
        ["GOVERNANCE", ""],
        ["Governing Law", "Republic of South Africa — Companies Act 71 of 2008"],
        ["Dispute Resolution", "International arbitration — ICC Rules, seat: Johannesburg"],
        ["Confidentiality", "This term sheet and all annexes are strictly confidential"],
        ["KYC/AML", "Full FATF-compliant KYC/AML required prior to activation"],
        ["SIGNATURES", ""],
        ["Authorised Signatory (KoreNation)", "Bryan Wayne Maiden — CEO"],
        ["Authorised Signatory (Recipient)", f"__________________ — {country} Designated Representative"],
        ["Date of Execution", "__________________"],
    ]
    styled_rows = []
    style_cmds = [("FONTSIZE", (0, 0), (-1, -1), 8), ("LEADING", (0, 0), (-1, -1), 11)]
    section_rows = []
    for i, row in enumerate(header_data):
        if row[1] == "":
            styled_rows.append([Paragraph(f"<b>{row[0]}</b>", s["section_gold"]), Paragraph("", s["body"])])
            style_cmds += [
                ("BACKGROUND", (0, i), (-1, i), _ATLAS_NAVY),
                ("SPAN", (0, i), (1, i)),
            ]
            section_rows.append(i)
        else:
            styled_rows.append([Paragraph(row[0], s["caption"]), Paragraph(row[1], s["body"])])
            if i % 2 == 0:
                style_cmds.append(("BACKGROUND", (0, i), (-1, i), _ATLAS_PEARL))

    style_cmds += [
        ("INNERGRID", (0, 0), (-1, -1), 0.25, _ATLAS_GREY),
        ("BOX", (0, 0), (-1, -1), 1.5, _ATLAS_GOLD),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    t = Table(styled_rows, colWidths=[155, W - 155])
    t.setStyle(TableStyle(style_cmds))
    el.append(t)
    el.append(Spacer(1, 10))

    el.append(Paragraph("NOTES", s["section_gold"]))
    el.append(Paragraph(
        "1. This Term Sheet is issued in good faith and represents the material commercial terms "
        "of the proposed Sovereign Partnership. It is not legally binding until execution of the "
        "Founding Partner Agreement (FPA). 2. All figures are indicative and subject to final "
        "FPA execution. 3. This Term Sheet is confidential and may not be disclosed to third "
        "parties without the prior written consent of KoreNation. 4. The grant is pre-provisioned "
        "and will not be reallocated — it is reserved exclusively for the sovereign of "
        f"{country}.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph(
        f"KoreNation Term Sheet · {country} ({iso3}) · {date_str} · Seal: {seal[:40]}",
        s["footer"],
    ))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Charter
# ---------------------------------------------------------------------------

def _build_charter_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    lick_vault: str,
    filepath: str,
) -> str:
    """Institutional Charter — KoreNation sovereign membership charter for this nation."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2.5 * cm, leftMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"CHARTER-{vault_id}-{iso2}-{_utcnow()}")
    W = 455

    el.append(_atlas_rule(_ATLAS_GOLD, 4))
    el.append(Spacer(1, 10))
    el.append(Paragraph("KORENATION", s["display"]))
    el.append(Paragraph("SOVEREIGN MEMBERSHIP CHARTER", s["display_gold"]))
    el.append(Paragraph(f"ISSUED TO: THE SOVEREIGN OF {country.upper()}", s["section_gold"]))
    el.append(Spacer(1, 6))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 12))

    el.append(Paragraph("PREAMBLE", s["section_gold"]))
    el.append(Paragraph(
        f"WE, the founders and governors of KoreNation — a sovereign-grade global financial "
        f"infrastructure network established by Kore Collective Pty Ltd — hereby issue this "
        f"Charter to the Sovereign of <b>{country}</b>, its people, and its national institutions, "
        f"as formal recognition of sovereign membership in the KoreNation Global Network.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    articles = [
        ("ARTICLE I — SOVEREIGN RECOGNITION",
         f"{country} ({iso3}) is hereby recognised as a Sovereign Member of the KoreNation Global "
         f"Network. This Charter grants the Sovereign of {country} all rights, privileges, and "
         f"protections accorded to Sovereign Members, including but not limited to: dedicated vault "
         f"access, global rail integration, sovereign grant allocation, and Founding Partner status."),
        ("ARTICLE II — THE SOVEREIGN GRANT",
         f"A Sovereign Development Grant of <b>${grant_usd:,.0f} USD</b> has been pre-provisioned "
         f"in Vault <b>{vault_id}</b> and Treasury Account <b>{treasury_acct}</b> in the name of "
         f"the Sovereign of {country}. This grant is irrevocably allocated to {country} and shall "
         f"not be reallocated without the express written consent of the authorised representative "
         f"of {country}."),
        ("ARTICLE III — TREASURY INTEGRATION",
         f"The <b>{central_bank}</b> ({iso3}) is designated as the primary institutional integration "
         f"partner for {country} within the KoreNation network. The {central_bank} shall be connected "
         f"to the KoreNet global rail upon completion of the institutional onboarding programme, "
         f"enabling real-time settlement across SWIFT, RTGS, PAPSS, Fedwire, and all major payment "
         f"corridors relevant to {country}."),
        ("ARTICLE IV — RIGHTS OF SOVEREIGN MEMBERS",
         f"The Sovereign of {country} shall have the right to: (a) access all sovereign financial "
         f"infrastructure provided by KoreNation; (b) submit treasury instructions via the KoreNet "
         f"API and portal; (c) access immutable transaction records and sovereign audit trails; "
         f"(d) participate in the KoreNation Sovereign Council; (e) receive priority support from "
         f"the KoreNation operations team at all times."),
        ("ARTICLE V — OBLIGATIONS OF SOVEREIGN MEMBERS",
         f"The Sovereign of {country} agrees to: (a) designate a Sovereign Treasury Representative "
         f"as primary liaison; (b) comply with applicable KYC/AML requirements; (c) maintain "
         f"confidentiality of all credentials and access tokens; (d) notify KoreNation promptly of "
         f"any change in authorised representatives; (e) use the KoreNet infrastructure in accordance "
         f"with applicable laws and KoreNation governance policies."),
        ("ARTICLE VI — SOVEREIGNTY AND NON-INTERFERENCE",
         f"KoreNation shall at all times respect the sovereignty of {country}. Nothing in this "
         f"Charter shall be construed as diminishing, limiting, or interfering with the sovereign "
         f"authority of {country} over its own financial system, monetary policy, or national "
         f"institutions. KoreNation operates as an infrastructure provider and does not exercise "
         f"any regulatory or governmental authority over its member sovereigns."),
        ("ARTICLE VII — LICK SEAL AND CRYPTOGRAPHIC INTEGRITY",
         f"All transactions and records relating to the sovereign vault of {country} are sealed "
         f"with the LICK (Ledger Integrity & Cryptographic Key) protocol. The vault seal for "
         f"{country} is: <b>{lick_vault[:48]}...</b>. This seal is immutable and constitutes "
         f"cryptographic proof of all sovereign vault operations."),
        ("ARTICLE VIII — DURATION AND CONTINUITY",
         f"This Charter shall remain in full force and effect indefinitely from the date of issue. "
         f"Sovereign membership is perpetual and non-revocable except by mutual written agreement. "
         f"The Sovereign of {country} may transfer or assign this Charter to successor institutions "
         f"with the written consent of KoreNation."),
        ("ARTICLE IX — GOVERNING LAW",
         "This Charter shall be governed by and construed in accordance with the laws of the "
         "Republic of South Africa. Any disputes arising under this Charter shall be resolved by "
         "international arbitration under ICC Rules, with the seat of arbitration in Johannesburg, "
         "South Africa."),
        ("ARTICLE X — EXECUTION",
         f"This Charter is executed on <b>{date_str}</b> by KoreNation — Kore Collective Pty Ltd — "
         f"and shall take effect upon receipt by the designated representative of {country}. "
         f"Charter Seal: <b>{seal[:48]}...</b>"),
    ]
    for title, body in articles:
        el.append(Paragraph(title, s["section_gold"]))
        el.append(Paragraph(body, s["body"]))
        el.append(Spacer(1, 6))

    el.append(Spacer(1, 10))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 8))
    el.append(Paragraph("EXECUTED BY AUTHORITY OF KORENATION", s["section_gold"]))
    sig_data = [
        ["Authorised Signatory", "Bryan Wayne Maiden"],
        ["Title", "Chief Executive Officer — Kore Collective Pty Ltd / KoreNation"],
        ["Date", date_str],
        ["Charter Seal", seal],
        ["Vault", vault_id],
        ["Tenant", tenant],
    ]
    el.append(_atlas_feature_table(sig_data, [160, W - 160], s))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        f"KoreNation Sovereign Membership Charter · {country} ({iso3}) · {date_str}",
        s["footer"],
    ))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Manifesto
# ---------------------------------------------------------------------------

def _build_manifesto_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    filepath: str,
) -> str:
    """KoreNation Manifesto — the mission, vision, and sovereign financial philosophy."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2.5 * cm, leftMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso3 = nation["iso3"]
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"MANIFESTO-{vault_id}-{iso3}-{_utcnow()}")
    W = 455

    el.append(_atlas_rule(_ATLAS_GOLD, 4))
    el.append(Spacer(1, 10))
    el.append(Paragraph("THE KORENATION MANIFESTO", s["display"]))
    el.append(Paragraph("A DECLARATION OF SOVEREIGN FINANCIAL FREEDOM", s["display_gold"]))
    el.append(Spacer(1, 4))
    el.append(Paragraph(f"Issued to the Sovereign of {country} · {date_str}", s["caption"]))
    el.append(Spacer(1, 8))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 12))

    el.append(Paragraph(
        "\"We believe that every nation on earth — regardless of size, wealth, or geography — "
        "deserves access to sovereign-grade financial infrastructure. We believe that financial "
        "freedom is not a privilege of the powerful. It is the birthright of every sovereign people.\"",
        s["pullquote"],
    ))
    el.append(Spacer(1, 10))

    sections = [
        ("I. THE PROBLEM WE SOLVE",
         "The global financial system was built by the powerful, for the powerful. Correspondent "
         "banking relationships are gatekept by a handful of institutions. Settlement finality "
         "takes days. Transaction costs are punitive for smaller economies. Sovereign nations "
         "are dependent on foreign financial infrastructure they do not control and cannot audit. "
         "Immutable proof of payment is absent. Cross-border settlement for Africa, Asia, and the "
         "developing world is expensive, slow, and unreliable. This is not acceptable. This is what "
         "KoreNation was built to fix."),
        ("II. WHAT WE BUILD",
         "KoreNation is a sovereign-grade global financial infrastructure network. We build "
         "the rails that connect central banks, treasury institutions, and sovereign entities "
         "directly — bypassing correspondent bank rent-seeking and replacing it with real-time, "
         "ISO 20022-compliant, cryptographically sealed settlement. We build vault infrastructure "
         "that is immutable, auditable, and sovereign-owned. We build APIs that give every central "
         "bank on earth the same quality of treasury tooling previously available only to the G20. "
         "We build the internet of sovereign money."),
        ("III. OUR PRINCIPLES",
         "1. SOVEREIGNTY FIRST — we amplify national sovereignty; we never diminish it. "
         "2. TRANSPARENCY — every transaction is sealed, timestamped, and cryptographically "
         "verifiable. 3. INCLUSION — 195 nations have equal access; no nation is too small. "
         "4. SECURITY — LICK-signed, mTLS-encrypted, JWT-authenticated, zero-trust architecture. "
         "5. PERMANENCE — blockchain-anchored records that cannot be altered, deleted, or denied. "
         "6. FAIRNESS — Founding Partner pricing: zero fees for early adopters. "
         "7. ACCOUNTABILITY — Bryan Wayne Maiden personally stands behind every commitment."),
        ("IV. THE SOVEREIGN GRANT PROGRAMME",
         "KoreNation has pre-provisioned a sovereign development grant for every nation on earth. "
         "These grants are not conditional. They are not loans. They are not tied to political "
         "alignment or donor preference. They are sovereign grants — freely given to sovereign "
         "peoples. The act of providing these grants is itself a statement: that the financial "
         "empowerment of nations is a moral imperative, not a commercial transaction."),
        ("V. THE WORLD WE ARE BUILDING",
         "We envision a world where a central bank in Windhoek settles directly with a central "
         "bank in Helsinki — in real time, at zero cost, with cryptographic finality. A world where "
         "a sovereign treasury in Suva has the same infrastructure as the Federal Reserve. A world "
         "where sovereign money flows freely, fairly, and with full transparency. A world where "
         "no nation is financially excluded. This is the KoreNation world. And it is already being built."),
        ("VI. OUR COMMITMENT TO YOU",
         f"To the Sovereign of {country}: we commit to you that your nation's vault is pre-provisioned, "
         "your grant is sealed, your infrastructure is ready, and our team is standing by. We do not "
         "make promises we cannot keep. The vault exists. The grant exists. The infrastructure exists. "
         "The only thing that remains is your decision to activate it. We are ready when you are."),
        ("VII. SIGNED IN PERPETUITY",
         "This Manifesto is not a marketing document. It is a declaration of intent — immutably "
         "recorded, cryptographically sealed, and permanently associated with this sovereign vault. "
         "KoreNation stands by every word herein, today and in perpetuity."),
    ]
    for title, body in sections:
        el.append(Paragraph(title, s["section_gold"]))
        el.append(Paragraph(body, s["body"]))
        el.append(Spacer(1, 8))

    el.append(Spacer(1, 6))
    el.append(Paragraph(
        "\"The sovereignty of nations is sacred. The freedom of peoples is non-negotiable. "
        "The future of finance belongs to all of us.\"",
        s["pullquote"],
    ))
    el.append(Spacer(1, 10))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph("Bryan Wayne Maiden — CEO, Kore Collective Pty Ltd / KoreNation", s["body"]))
    el.append(Paragraph(f"{date_str} · Vault {vault_id} · Manifesto Seal: {seal[:48]}...", s["footer"]))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Founding Statement
# ---------------------------------------------------------------------------

def _build_founding_statement_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    lick_vault: str,
    filepath: str,
) -> str:
    """Founding Statement — formal declaration of this nation's sovereign founding with KoreNation."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2.5 * cm, leftMargin=2.5 * cm,
        topMargin=2.5 * cm, bottomMargin=2.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"FOUNDING-STATEMENT-{vault_id}-{iso2}-{_utcnow()}")
    W = 455

    el.append(_atlas_rule(_ATLAS_GOLD, 4))
    el.append(Spacer(1, 10))
    el.append(Paragraph("FOUNDING STATEMENT", s["display"]))
    el.append(Paragraph(f"KORENATION SOVEREIGN NETWORK — {country.upper()}", s["display_gold"]))
    el.append(Spacer(1, 4))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 12))

    el.append(Paragraph(
        f"ON THIS DAY, {date_str.upper()}, KORENATION — KORE COLLECTIVE PTY LTD — "
        f"HEREBY MAKES THE FOLLOWING FOUNDING STATEMENT REGARDING THE SOVEREIGN MEMBERSHIP "
        f"OF <b>{country.upper()}</b> IN THE KORENATION GLOBAL SOVEREIGN NETWORK.",
        ParagraphStyle(
            "formal_intro",
            fontName="Helvetica-Bold",
            fontSize=10,
            textColor=_ATLAS_NAVY,
            leading=16,
            alignment=TA_CENTER,
        ),
    ))
    el.append(Spacer(1, 14))

    el.append(Paragraph("STATEMENT OF RECOGNITION", s["section_gold"]))
    el.append(Paragraph(
        f"KoreNation hereby formally recognises <b>{country}</b> ({iso3}) as a Founding Sovereign "
        f"Member of the KoreNation Global Network. This recognition is permanent, unconditional, "
        f"and irrevocable. The Sovereign of {country} joins a network of nations committed to "
        f"the principles of financial sovereignty, transparent settlement, and economic empowerment "
        f"for all peoples.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("STATEMENT OF GRANT", s["section_gold"]))
    el.append(Paragraph(
        f"KoreNation hereby declares that a Sovereign Development Grant of "
        f"<b>${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})</b> has been irrevocably "
        f"allocated to the Sovereign of {country}. This grant is housed in sovereign vault "
        f"<b>{vault_id}</b> and treasury account <b>{treasury_acct}</b>, sealed with "
        f"LICK signature <b>{lick_vault[:48]}...</b>, and is available for activation upon "
        f"execution of the Founding Partner Agreement.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("STATEMENT OF INFRASTRUCTURE", s["section_gold"]))
    el.append(Paragraph(
        f"KoreNation hereby declares that the following sovereign infrastructure has been "
        f"provisioned for {country} — Tenant ID: <b>{tenant}</b>, dedicated sovereign vault, "
        f"treasury and operating accounts, mTLS certificate, JWT token, API credentials, "
        f"and full access to the KoreNet global rail across SWIFT, RTGS, PAPSS, and all "
        f"major payment corridors. The <b>{central_bank}</b> is identified as the primary "
        f"integration institution.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("STATEMENT OF COMMITMENT", s["section_gold"]))
    el.append(Paragraph(
        f"KoreNation makes the following commitments to the Sovereign of {country}: "
        f"(1) The sovereign grant shall not be reallocated or forfeited without express consent. "
        f"(2) The KoreNet infrastructure shall be maintained at sovereign-grade uptime (99.99% SLA). "
        f"(3) All transaction records shall be immutably preserved and available for audit at all times. "
        f"(4) KoreNation shall provide dedicated support, onboarding, and training to the "
        f"designated sovereign representatives of {country}. "
        f"(5) KoreNation shall respect the sovereignty of {country} in all matters.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("STATEMENT OF FOUNDING RECORD", s["section_gold"]))
    record_data = [
        ["Field", "Value"],
        ["Country", f"{country} ({iso3})"],
        ["Central Bank", central_bank],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Tenant ID", tenant],
        ["Grant (USD)", f"${grant_usd:,.2f}"],
        ["Grant (Local)", f"{currency} {grant_local:,.2f}"],
        ["LICK Seal", lick_vault[:48] + "..."],
        ["Date of Statement", date_str],
        ["Statement Seal", seal],
    ]
    el.append(_atlas_feature_table(record_data, [155, W - 155], s))
    el.append(Spacer(1, 10))

    el.append(Paragraph(
        f"\"By this statement, KoreNation acknowledges the sovereign dignity of {country} "
        "and pledges its full infrastructure, resources, and commitment to the financial "
        "empowerment of its people.\"",
        s["pullquote"],
    ))
    el.append(Spacer(1, 8))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph("Bryan Wayne Maiden — CEO, Kore Collective Pty Ltd / KoreNation", s["body"]))
    el.append(Paragraph(f"Founding Statement · {country} · {date_str} · Seal: {seal[:48]}...", s["footer"]))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Country-Specific Coffee-Table Atlas Proposal
# ---------------------------------------------------------------------------

def _build_country_proposal_pdf(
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
    """Coffee-table atlas quality country-specific sovereign proposal — tailored to nation."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=1.5 * cm, leftMargin=1.5 * cm,
        topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    population = nation.get("population", "N/A")
    gdp = nation.get("gdp_usd", None)
    gdp_str = f"${gdp / 1e9:,.1f}B USD" if gdp else "N/A"
    region = nation.get("region", "Global")
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"PROPOSAL-{vault_id}-{iso2}-{_utcnow()}")
    W = 508

    # === COVER ===
    el.append(Table(
        [[Paragraph("KORENATION", s["display"])],
         [Paragraph(f"SOVEREIGN PROPOSAL FOR {country.upper()}", s["display_gold"])],
         [Spacer(1, 10)],
         [_atlas_rule(_ATLAS_GOLD, 3)],
         [Spacer(1, 6)],
         [Paragraph(
             f"A tailored sovereign financial partnership proposal prepared exclusively for "
             f"<b>{country}</b> ({iso3}) · {region}",
             s["body_light"],
         )],
         [Spacer(1, 10)],
         [_atlas_kpi_row(
             [
                 (f"${grant_usd / 1e9:,.0f}B", "SOVEREIGN GRANT", "USD"),
                 (f"{currency}", "CURRENCY", iso3),
                 (gdp_str, "GDP", "Reference"),
                 (f"{population:,}" if isinstance(population, int) else str(population), "POPULATION", "People"),
             ],
             [W / 4] * 4, s,
         )],
         [Spacer(1, 10)],
         [_atlas_rule(_ATLAS_GOLD, 2)],
         [Paragraph(f"STRICTLY CONFIDENTIAL · {date_str} · VAULT {vault_id}", s["caption"])],
        ],
        colWidths=[W],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), _ATLAS_NAVY),
            ("TOPPADDING", (0, 0), (-1, -1), 12),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 20),
            ("RIGHTPADDING", (0, 0), (-1, -1), 20),
        ])
    ))
    el.append(PageBreak())

    # === SECTION 1: COUNTRY PROFILE ===
    el.append(Paragraph(f"1. {country.upper()} — SOVEREIGN PROFILE", s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    profile_data = [
        ["Country", country],
        ["ISO Code", f"{iso2} / {iso3}"],
        ["Central Bank", central_bank],
        ["Currency", currency],
        ["GDP", gdp_str],
        ["Population", f"{population:,}" if isinstance(population, int) else str(population)],
        ["Region", region],
        ["Sovereign Grant (USD)", f"${grant_usd:,.2f}"],
        ["Sovereign Grant (Local)", f"{currency} {grant_local:,.2f}"],
        ["Vault ID", vault_id],
        ["Tenant ID", tenant],
    ]
    el.append(_atlas_feature_table(profile_data, [180, W - 180], s))
    el.append(Spacer(1, 10))

    # === SECTION 2: STRATEGIC RATIONALE ===
    el.append(Paragraph(f"2. STRATEGIC RATIONALE FOR {country.upper()}", s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    el.append(Paragraph(
        f"This proposal has been prepared specifically for <b>{country}</b> based on a detailed "
        f"analysis of the nation's economic profile, banking infrastructure, regional payment "
        f"corridors, and strategic positioning within the {region} economic zone. KoreNation "
        f"has identified {country} as a high-priority sovereign member whose participation in "
        f"the KoreNet global rail will deliver significant economic benefit to its people and "
        f"materially strengthen the stability of {region} cross-border settlement.",
        s["body"],
    ))
    el.append(Spacer(1, 8))
    el.append(Paragraph(
        f"The <b>{central_bank}</b> is positioned as the central integration node for {country}. "
        f"Upon activation, the {central_bank} will gain direct access to: real-time SWIFT MT/MX "
        f"message processing, ISO 20022-compliant settlement, RTGS integration, PAPSS participation "
        f"(where applicable), and all major global payment corridors. The sovereign grant of "
        f"<b>${grant_usd:,.0f} USD</b> will be allocated to national development priorities as "
        f"determined by the government of {country}.",
        s["body"],
    ))
    el.append(Spacer(1, 10))

    # === SECTION 3: WHAT WE OFFER ===
    el.append(Paragraph("3. WHAT KORENATION OFFERS TO " + country.upper(), s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    offer_data = [
        ["Offering", "Description", "Value"],
        ["Sovereign Development Grant",
         f"Non-repayable grant pre-provisioned in vault {vault_id}",
         f"${grant_usd / 1e9:,.0f}B USD"],
        ["Global Rail Access",
         "SWIFT, RTGS, PAPSS, Fedwire, TARGET2, SEPA, CHAPS",
         "FULL ACCESS"],
        ["Dedicated Vault",
         f"Sovereign vault {vault_id} — 99.99% SLA",
         "IMMEDIATE"],
        ["Treasury Accounts",
         f"Treasury ({treasury_acct[:16]}...), Operating, Reserve",
         "3 ACCOUNTS"],
        ["mTLS Certificate",
         f"Sovereign-grade TLS cert, fingerprint: {mtls_fp[:20]}...",
         "ISSUED"],
        ["JWT Authentication",
         "Sovereign JWT token with 10-year validity",
         "ISSUED"],
        ["Portal Access",
         f"Vault, Tenant, User, Swagger — full stack",
         "IMMEDIATE"],
        ["Onboarding Support",
         "Dedicated 30-day onboarding with KoreNation ops team",
         "INCLUDED"],
        ["Founding Partner Status",
         "Permanent tier — zero fees, priority access, recognition",
         "LIFETIME"],
        ["LICK Seal",
         f"{lick_vault[:24]}...",
         "IMMUTABLE"],
    ]
    el.append(_atlas_feature_table(offer_data, [160, 230, 118], s))
    el.append(Spacer(1, 10))

    # === SECTION 4: ECONOMIC IMPACT ===
    el.append(Paragraph(f"4. ECONOMIC IMPACT FOR {country.upper()}", s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    impact_items = [
        ("Sovereign Grant Injection",
         f"A ${grant_usd:,.0f} USD ({currency} {grant_local:,.0f}) grant injection represents a "
         f"direct boost to national development capacity without debt obligations."),
        ("Reduced Correspondent Banking Costs",
         "KoreNet eliminates correspondent bank mark-ups — reducing international payment costs "
         "by an estimated 60-80% compared to traditional correspondent banking routes."),
        ("Real-Time Settlement",
         "Settlement finality in seconds rather than days — reducing counterparty risk and "
         "freeing up working capital previously locked in settlement float."),
        ("Financial Inclusion",
         f"The KoreNet rail enables {country} to offer sovereign-backed payment services "
         "to all citizens, including those in underserved communities, through a single "
         "national infrastructure layer."),
        ("Transparency and Anti-Corruption",
         "Immutable, auditable transaction records at the sovereign level — permanently "
         "reducing the risk of financial crime and increasing public trust in national institutions."),
        ("Regional Leadership",
         f"{country}'s participation in KoreNation establishes it as a regional leader in "
         f"sovereign financial infrastructure — attracting institutional investment and "
         f"strengthening its position in {region} economic diplomacy."),
    ]
    for title, body in impact_items:
        el.append(Paragraph(f"<b>{title}</b>", s["section"]))
        el.append(Paragraph(body, s["body"]))
    el.append(Spacer(1, 10))

    # === SECTION 5: IMPLEMENTATION ROADMAP ===
    el.append(Paragraph(f"5. IMPLEMENTATION ROADMAP FOR {country.upper()}", s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    roadmap_data = [
        ["Phase", "Timeline", "Deliverable", "Owner"],
        ["Phase 1: Signature", "Day 0", "Execute Founding Partner Agreement", f"{country} + KoreNation"],
        ["Phase 2: Onboarding", "Days 1-5", "Designate Treasury Rep · Submit KYC", f"{central_bank}"],
        ["Phase 3: Credentials", "Days 3-7", "mTLS cert · JWT · API keys delivered", "KoreNation"],
        ["Phase 4: Integration", "Days 7-20", "API integration · Portal access · Testing", "Joint"],
        ["Phase 5: UAT", "Days 20-28", "User acceptance testing · Live test transactions", "Joint"],
        ["Phase 6: Go-Live", "Day 30", "Full production activation · Grant live", "KoreNation"],
        ["Phase 7: Steady State", "Day 31+", "24/7 ops support · Monthly reporting", "KoreNation"],
    ]
    el.append(_atlas_feature_table(roadmap_data, [85, 65, 210, 148], s))
    el.append(Spacer(1, 10))

    # === SECTION 6: VAULT & ACCOUNT DETAILS ===
    el.append(Paragraph("6. VAULT AND ACCOUNT DETAILS", s["section_gold"]))
    el.append(_atlas_rule(_ATLAS_GOLD))
    el.append(_atlas_kpi_row(
        [
            (vault_id[:14] + "..", "VAULT ID", "Sovereign"),
            (treasury_acct[:14] + "..", "TREASURY", "Account"),
            (operating_acct[:14] + "..", "OPERATING", "Account"),
            (reserve_acct[:14] + "..", "RESERVE", "Account"),
        ],
        [W / 4] * 4, s,
    ))
    el.append(Spacer(1, 8))
    vault_data = [
        ["Item", "Value"],
        ["Vault ID", vault_id],
        ["Treasury Account", treasury_acct],
        ["Operating Account", operating_acct],
        ["Reserve Account", reserve_acct],
        ["Tenant ID", tenant],
        ["mTLS Fingerprint", mtls_fp[:48] + "..."],
        ["UETR Reference", uetr],
        ["LICK Vault Seal", lick_vault],
        ["LICK Treasury Seal", lick_treasury],
        ["Vault Portal", f"{VAULT_URL}/{vault_id}"],
        ["Tenant Portal", f"{TENANT_PORTAL}/{tenant}"],
        ["API Docs", SWAGGER_URL],
    ]
    el.append(_atlas_feature_table(vault_data, [160, W - 160], s))
    el.append(Spacer(1, 10))

    # === CLOSING ===
    el.append(Paragraph(
        f"\"This proposal is a commitment — not a pitch. Your vault is ready. "
        f"Your grant is sealed. Your infrastructure is live. We are waiting for you.\"",
        s["pullquote"],
    ))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph(
        f"Bryan Wayne Maiden — CEO · Kore Collective Pty Ltd / KoreNation · "
        f"{date_str} · Seal: {seal[:48]}...",
        s["footer"],
    ))
    doc.build(el)
    return filepath


# ---------------------------------------------------------------------------
# Complete Introduction Pack
# ---------------------------------------------------------------------------

def _build_intro_pack_pdf(
    nation: Dict[str, Any],
    vault_id: str,
    treasury_acct: str,
    tenant: str,
    mtls_fp: str,
    jwt_token: str,
    filepath: str,
) -> str:
    """Complete Introduction & Onboarding Pack — the full KoreNation welcome for new sovereign members."""
    s = _atlas_styles()
    doc = SimpleDocTemplate(
        filepath, pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )
    el: list = []
    country = nation["name"]
    iso2 = nation["iso2"]
    iso3 = nation["iso3"]
    central_bank = nation["central_bank"]
    currency = nation["currency"]
    grant_usd = nation["grant_usd"]
    grant_local = nation["grant_local"]
    date_str = _utcnow_fmt()
    seal = _seal_hash(f"INTRO-{vault_id}-{iso2}-{_utcnow()}")
    W = 471

    el.append(_atlas_rule(_ATLAS_GOLD, 3))
    el.append(Spacer(1, 8))
    el.append(Paragraph("WELCOME TO KORENATION", s["display"]))
    el.append(Paragraph(f"INTRODUCTION & ONBOARDING PACK — {country.upper()}", s["display_gold"]))
    el.append(Spacer(1, 4))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Spacer(1, 10))

    el.append(Paragraph(
        f"Dear Sovereign Representative of {country},\n\n"
        f"On behalf of the entire KoreNation team, we extend our warmest welcome. "
        f"You are now part of a global sovereign financial network that spans every "
        f"continent and kingdom on earth. Your nation's vault is active, your grant is sealed, "
        f"and your infrastructure is ready. This pack will guide you through everything you "
        f"need to know to make the most of your sovereign membership.",
        s["body"],
    ))
    el.append(Spacer(1, 10))

    el.append(Paragraph("WHAT IS KORENATION?", s["section_gold"]))
    el.append(Paragraph(
        "KoreNation is the world's first purpose-built sovereign financial infrastructure network. "
        "We connect central banks, sovereign treasuries, and national institutions to the global "
        "payment rail — providing real-time settlement, immutable transaction records, and "
        "sovereign-grade security across all major payment corridors worldwide.",
        s["body"],
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("YOUR SOVEREIGN MEMBERSHIP — AT A GLANCE", s["section_gold"]))
    el.append(_atlas_kpi_row(
        [
            (f"${grant_usd / 1e9:,.0f}B", "YOUR GRANT", "USD"),
            (f"{currency}", "CURRENCY", iso3),
            (vault_id[:12] + "..", "VAULT ID", "Active"),
            (tenant[:12] + "..", "TENANT ID", "Live"),
        ],
        [W / 4] * 4, s,
    ))
    el.append(Spacer(1, 8))

    el.append(Paragraph("YOUR FIRST 30 DAYS", s["section_gold"]))
    days = [
        ("Day 1-3: Receive Your Credentials",
         f"Your credentials pack (mTLS certificate, JWT token, API keys) will be delivered to your "
         f"designated Sovereign Treasury Representative. Fingerprint: {mtls_fp[:32]}..."),
        ("Day 3-7: Access Your Portals",
         f"Login to your Vault Portal at {VAULT_URL}/{vault_id} and your Tenant Portal at "
         f"{TENANT_PORTAL}/{tenant}. Explore the Swagger API docs at {SWAGGER_URL}."),
        ("Day 7-14: Complete KYC/AML",
         f"Submit identity verification and authority documents for all authorised signatories. "
         f"Our compliance team will complete the review within 3 business days."),
        ("Day 14-20: API Integration",
         f"Work with your technical team and our integration specialists to connect your "
         f"systems to the KoreNet API. Full SDK, documentation, and sandbox environment provided."),
        ("Day 20-28: Test Transactions",
         f"Run live test transactions through your vault to confirm end-to-end settlement. "
         f"UETR references will be provided for each test payment."),
        ("Day 30: Go Live",
         f"Your vault is fully activated. The sovereign grant of ${grant_usd:,.0f} USD "
         f"({currency} {grant_local:,.0f}) is confirmed in your treasury account {treasury_acct}."),
    ]
    for title, body in days:
        el.append(Paragraph(f"<b>{title}</b>", s["section"]))
        el.append(Paragraph(body, s["body"]))
    el.append(Spacer(1, 10))

    el.append(Paragraph("UNDERSTANDING YOUR PACK DOCUMENTS", s["section_gold"]))
    docs_data = [
        ["Document", "Purpose"],
        ["Cover Letter", f"Formal introduction and welcome letter for {country}"],
        ["Sovereign Binder", "Complete institutional reference document — all sections"],
        ["Heads of State Briefing", "Presidential/Royal brief — summary for the Head of State"],
        ["Term Sheet", "Commercial terms of the Sovereign Partnership Agreement"],
        ["Charter", "Institutional charter — your sovereign membership rights"],
        ["Manifesto", "KoreNation's declaration of sovereign financial freedom"],
        ["Founding Statement", "Formal founding declaration for " + country],
        ["Country Proposal", "Atlas-quality tailored proposal for " + country],
        ["PACs008 Funds Confirmation", "ISO 20022 payment confirmation — proof of grant funding"],
        ["Vault Certificate", "Sovereign vault certificate with credentials"],
        ["Surety Bond", "KoreNation surety bond guaranteeing vault obligations"],
        ["mTLS Certificate", "Sovereign-grade mutual TLS certificate for API access"],
        ["Credentials & Portal Access", "Full credentials, tokens, and portal links"],
        ["Swagger API Guide", "Developer guide to the KoreNet sovereign API"],
        ["Nostro Reconciliation", "Treasury nostro account reconciliation statement"],
        ["Portal Guide", "Step-by-step guide to your portals and vault"],
        ["Vault Deposit Process", "How to deposit into and withdraw from your vault"],
        ["Ops Runbooks", "Operational procedures for treasury and vault operations"],
        ["Founding Partner Proposal", "Coffee-table atlas quality Founding Partner pitch"],
        ["Intro Pack (this document)", "Complete onboarding guide — start here"],
    ]
    el.append(_atlas_feature_table(docs_data, [160, W - 160], s))
    el.append(Spacer(1, 10))

    el.append(Paragraph("KEY CONTACTS", s["section_gold"]))
    contacts_data = [
        ["Role", "Name / Details"],
        ["CEO (Direct Line)", "Bryan Wayne Maiden — bryan@korecollective.co.za"],
        ["Phone", "+27 73 855 5959 | +27 71 233 7311 (24/7)"],
        ["Address", "70 Kruger St, President Park AH, Midrand, 1685, South Africa"],
        ["Operations", "ops@korenation.korenet.cloud"],
        ["Technical Support", "tech@korenation.korenet.cloud"],
        ["Vault Portal", f"{VAULT_URL}/{vault_id}"],
        ["Tenant Portal", f"{TENANT_PORTAL}/{tenant}"],
        ["API Documentation", SWAGGER_URL],
        ["Onboarding Portal", f"https://{KORENET_CLOUD}"],
    ]
    el.append(_atlas_feature_table(contacts_data, [160, W - 160], s))
    el.append(Spacer(1, 10))

    el.append(Paragraph("FREQUENTLY ASKED QUESTIONS", s["section_gold"]))
    faqs = [
        ("Is the sovereign grant really free?",
         "Yes. The Sovereign Development Grant is non-repayable and unconditional. "
         "It is not a loan. There are no hidden fees, no repayment obligations, and no strings attached."),
        ("How long does activation take?",
         "Full activation takes 30 days from signature. Your portal access is available immediately "
         "upon receipt of credentials (Days 3-7)."),
        ("What do I need to provide for KYC?",
         "Government-issued identification and proof of authority for all authorised signatories. "
         "Our compliance team will guide you through the process."),
        ("Is my data secure?",
         "All data is encrypted with mTLS, authenticated with JWT, and sealed with the LICK "
         "cryptographic protocol. Your sovereign vault is zero-knowledge — only you and your "
         "authorised representatives can access your data."),
        ("What payment rails are available?",
         "SWIFT MT/MX, RTGS, PAPSS, Fedwire, TARGET2, SEPA, CHAPS, and all major regional "
         "payment corridors. New rails are added regularly."),
        ("What is the LICK protocol?",
         "LICK (Ledger Integrity & Cryptographic Key) is KoreNation's proprietary cryptographic "
         "seal that ensures every vault operation is immutably recorded and cryptographically "
         "verifiable. It is the backbone of sovereign-grade transaction integrity."),
    ]
    for q, a in faqs:
        el.append(Paragraph(f"<b>Q: {q}</b>", s["section"]))
        el.append(Paragraph(f"A: {a}", s["body"]))
    el.append(Spacer(1, 10))

    el.append(Paragraph(
        f"\"Welcome to KoreNation, {country}. Your sovereignty is our mission. "
        "Your financial freedom is our purpose. Let's build the future together.\"",
        s["pullquote"],
    ))
    el.append(_atlas_rule(_ATLAS_GOLD, 2))
    el.append(Paragraph(
        f"KoreNation Introduction Pack · {country} ({iso3}) · {date_str} · Seal: {seal[:48]}...",
        s["footer"],
    ))
    doc.build(el)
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
        _build_cover_letter_pdf(nation, cover_path, health_offer=True)

        # 2. Build all documents for ZIP
        zip_staging = os.path.join(country_dir, "_staging")
        os.makedirs(zip_staging, exist_ok=True)

        # 01 — Main binder PDF
        binder_path = os.path.join(zip_staging, f"01_Sovereign_Binder_{safe}.pdf")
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

        # 02 — PACs008 Funds Confirmation
        _build_pacs008_pdf(
            nation, vault_id, treasury_acct, uetr, lick_vault,
            os.path.join(zip_staging, f"02_PACs008_Funds_Confirmation_{safe}.pdf"),
        )

        # 03 — Vault Certificate
        _build_vault_certificate_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, lick_vault, lick_treasury,
            os.path.join(zip_staging, f"03_Vault_Certificate_{safe}.pdf"),
        )

        # 04 — Surety Bond
        _build_surety_bond_pdf(
            nation, vault_id, lick_vault,
            os.path.join(zip_staging, f"04_Surety_Bond_{safe}.pdf"),
        )

        # 05 — mTLS Certificate
        _build_mtls_certificate_pdf(
            nation, vault_id, tenant, mtls_fp,
            os.path.join(zip_staging, f"05_mTLS_Certificate_{safe}.pdf"),
        )

        # 06 — Credentials & Portal Access
        _build_credentials_access_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury,
            os.path.join(zip_staging, f"06_Credentials_Portal_Access_{safe}.pdf"),
        )

        # 07 — Swagger & API Guide
        _build_swagger_docs_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"07_Swagger_API_Guide_{safe}.pdf"),
        )

        # 08 — Nostro Reconciliation
        _build_nostro_reconciliation_pdf(
            nation, vault_id, treasury_acct, uetr, lick_treasury,
            os.path.join(zip_staging, f"08_Nostro_Reconciliation_{safe}.pdf"),
        )

        # 09 — Portal Guide
        _build_portal_guide_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"09_Portal_Guide_{safe}.pdf"),
        )

        # 10 — Vault Deposit Process
        _build_vault_deposit_process_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"10_Vault_Deposit_Process_{safe}.pdf"),
        )

        # 11 — Ops Runbooks
        _build_ops_runbooks_pdf(
            nation, vault_id, tenant, mtls_fp,
            os.path.join(zip_staging, f"11_Ops_Runbooks_{safe}.pdf"),
        )

        # 12 — Founding Partner Proposal (atlas/coffee-table quality)
        _build_founding_partner_proposal_pdf(
            nation, vault_id, treasury_acct, tenant, mtls_fp, jwt_token, lick_vault,
            os.path.join(zip_staging, f"12_Founding_Partner_Proposal_{safe}.pdf"),
        )

        # 13 — Heads of State Briefing Pack
        _build_heads_of_state_briefing_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault, uetr,
            os.path.join(zip_staging, f"13_Heads_of_State_Briefing_{safe}.pdf"),
        )

        # 14 — Term Sheet
        _build_term_sheet_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, lick_vault, lick_treasury, uetr,
            os.path.join(zip_staging, f"14_Term_Sheet_{safe}.pdf"),
        )

        # 15 — Charter
        _build_charter_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"15_Charter_{safe}.pdf"),
        )

        # 16 — Manifesto
        _build_manifesto_pdf(
            nation, vault_id,
            os.path.join(zip_staging, f"16_Manifesto_{safe}.pdf"),
        )

        # 17 — Founding Statement
        _build_founding_statement_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"17_Founding_Statement_{safe}.pdf"),
        )

        # 18 — Country Proposal (atlas/coffee-table quality, country-specific)
        _build_country_proposal_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury, uetr,
            os.path.join(zip_staging, f"18_Country_Proposal_{safe}.pdf"),
        )

        # 19 — Complete Introduction Pack
        _build_intro_pack_pdf(
            nation, vault_id, treasury_acct, tenant, mtls_fp, jwt_token,
            os.path.join(zip_staging, f"19_Intro_Pack_{safe}.pdf"),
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

        # Welcome Pack letter + grant cover letter (included inside the ZIP)
        _build_introductory_letter_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Introductory_Letter_{safe}.pdf"),
        )
        _build_welcome_pack_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Welcome_Pack_{safe}.pdf"),
        )
        _build_architecture_infographic_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Architecture_Infographic_{safe}.pdf"),
        )
        _build_mtls_pfx(
            nation, tenant, vault_id,
            os.path.join(zip_staging, f"mtls_client_{safe}.pfx"),
        )
        _build_grant_certificate_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"00_Certificate_{safe}.pdf"),
            cert_kind="Sovereign",
        )
        _build_infinity_foundation_letter_pdf(
            nation, vault_id,
            os.path.join(zip_staging, f"00_Infinity_Foundation_Letter_{safe}.pdf"),
        )
        _build_afra_aid_letter_pdf(
            nation,
            os.path.join(zip_staging, f"00_Afra_Aid_Letter_{safe}.pdf"),
        )
        import shutil as _shz
        if os.path.exists(cover_path):
            _shz.copy2(
                cover_path,
                os.path.join(zip_staging, f"00_Grant_Cover_Letter_{safe}.pdf"),
            )

        # Copy binder to country_dir so it's accessible outside the ZIP
        binder_copy_path = os.path.join(
            country_dir, f"01_Sovereign_Binder_{safe}.pdf"
        )
        import shutil as _shutil
        if os.path.exists(binder_path):
            _shutil.copy2(binder_path, binder_copy_path)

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
            "binder_copy": binder_copy_path if os.path.exists(binder_copy_path) else None,
            "welcome_pack_zip": zip_path,
            "grant_usd": nation["grant_usd"],
            "grant_local": nation["grant_local"],
            "currency": nation["currency"],
            "vault_id": vault_id,
            "tenant_id": tenant,
        }

    def generate_institution_pack(self, inst: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a full 19-document sovereign pack for a key global institution."""
        safe = self._safe_name(inst["name"])
        inst_dir = os.path.join(self.output_dir, "Key_Institutions", safe)
        os.makedirs(inst_dir, exist_ok=True)

        # Build a nation-compatible dict from institution fields so all
        # existing _build_*_pdf functions work without modification
        grant_usd = inst.get("grant_usd", 50_000_000_000.00)
        currency = inst.get("currency", "USD")
        fx_rate = inst.get("fx_rate", 1.0)
        grant_local = grant_usd * fx_rate

        nation = {
            "name": inst["name"],
            "iso2": inst.get("abbr", "INT")[:2].upper(),
            "iso3": inst.get("abbr", "INT")[:3].upper(),
            "central_bank": inst["name"],
            "currency": currency,
            "grant_usd": grant_usd,
            "grant_local": grant_local,
            "fx_rate": fx_rate,
            "population": "N/A",
            "gdp_usd": None,
            "region": inst.get("type", "Global Institution"),
        }

        # Generate credentials
        vault_id = _vault_id()
        treasury_acct = _account_id()
        operating_acct = _account_id()
        reserve_acct = _account_id()
        tenant = _tenant_id(nation["iso2"])
        mtls_fp = _seal_hash(f"mTLS-{nation['iso2']}-{vault_id}-{_utcnow()}")
        jwt_token = _jwt_placeholder(nation["iso2"], tenant)
        lick_vault = _lick_sig(f"VAULT-{vault_id}-{nation['iso2']}-{grant_usd}")
        lick_treasury = _lick_sig(f"TREASURY-{treasury_acct}-{nation['iso2']}-{grant_usd}")
        uetr = (uuid.uuid4().hex + uuid.uuid4().hex[:4])[:36]

        # 1. Cover letter (outside ZIP)
        cover_path = os.path.join(inst_dir, f"COVER_LETTER_{safe.upper()}.pdf")
        _build_cover_letter_pdf(nation, cover_path)

        # 2. Build all 19 documents in staging
        zip_staging = os.path.join(inst_dir, "_staging")
        os.makedirs(zip_staging, exist_ok=True)

        _build_sovereign_binder_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury, uetr,
            os.path.join(zip_staging, f"01_Institutional_Binder_{safe}.pdf"),
        )
        _build_pacs008_pdf(
            nation, vault_id, treasury_acct, uetr, lick_vault,
            os.path.join(zip_staging, f"02_PACs008_Funds_Confirmation_{safe}.pdf"),
        )
        _build_vault_certificate_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, lick_vault, lick_treasury,
            os.path.join(zip_staging, f"03_Vault_Certificate_{safe}.pdf"),
        )
        _build_surety_bond_pdf(
            nation, vault_id, lick_vault,
            os.path.join(zip_staging, f"04_Surety_Bond_{safe}.pdf"),
        )
        _build_mtls_certificate_pdf(
            nation, vault_id, tenant, mtls_fp,
            os.path.join(zip_staging, f"05_mTLS_Certificate_{safe}.pdf"),
        )
        _build_credentials_access_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury,
            os.path.join(zip_staging, f"06_Credentials_Portal_Access_{safe}.pdf"),
        )
        _build_swagger_docs_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"07_Swagger_API_Guide_{safe}.pdf"),
        )
        _build_nostro_reconciliation_pdf(
            nation, vault_id, treasury_acct, uetr, lick_treasury,
            os.path.join(zip_staging, f"08_Nostro_Reconciliation_{safe}.pdf"),
        )
        _build_portal_guide_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"09_Portal_Guide_{safe}.pdf"),
        )
        _build_vault_deposit_process_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"10_Vault_Deposit_Process_{safe}.pdf"),
        )
        _build_ops_runbooks_pdf(
            nation, vault_id, tenant, mtls_fp,
            os.path.join(zip_staging, f"11_Ops_Runbooks_{safe}.pdf"),
        )
        _build_founding_partner_proposal_pdf(
            nation, vault_id, treasury_acct, tenant, mtls_fp, jwt_token, lick_vault,
            os.path.join(zip_staging, f"12_Founding_Partner_Proposal_{safe}.pdf"),
        )
        _build_heads_of_state_briefing_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault, uetr,
            os.path.join(zip_staging, f"13_Institutional_Leadership_Briefing_{safe}.pdf"),
        )
        _build_term_sheet_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, lick_vault, lick_treasury, uetr,
            os.path.join(zip_staging, f"14_Term_Sheet_{safe}.pdf"),
        )
        _build_charter_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"15_Charter_{safe}.pdf"),
        )
        _build_manifesto_pdf(
            nation, vault_id,
            os.path.join(zip_staging, f"16_Manifesto_{safe}.pdf"),
        )
        _build_founding_statement_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"17_Founding_Statement_{safe}.pdf"),
        )
        _build_country_proposal_pdf(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury, uetr,
            os.path.join(zip_staging, f"18_Institutional_Proposal_{safe}.pdf"),
        )
        _build_intro_pack_pdf(
            nation, vault_id, treasury_acct, tenant, mtls_fp, jwt_token,
            os.path.join(zip_staging, f"19_Intro_Pack_{safe}.pdf"),
        )

        # Copy binder for consolidated ZIP
        binder_copy_path = os.path.join(inst_dir, f"01_Institutional_Binder_{safe}.pdf")
        import shutil as _sh
        src = os.path.join(zip_staging, f"01_Institutional_Binder_{safe}.pdf")
        if os.path.exists(src):
            _sh.copy2(src, binder_copy_path)

        # Credentials JSON
        creds = _build_credential_json(
            nation, vault_id, treasury_acct, operating_acct, reserve_acct,
            tenant, mtls_fp, jwt_token, lick_vault, lick_treasury, uetr,
        )
        with open(os.path.join(zip_staging, "credentials.json"), "w") as f:
            json.dump(creds, f, indent=2)

        qr_data = _make_qr_bytes(f"{VAULT_URL}/{vault_id}")
        if qr_data:
            with open(os.path.join(zip_staging, "vault_qr_code.png"), "wb") as f:
                f.write(qr_data)

        readme = f"""# KoreNation Institutional Welcome Pack — {inst['name']} ({inst.get('abbr', '')})

## Partnership Grant: ${grant_usd:,.0f} USD ({currency} {grant_local:,.0f})

### Quick Start
1. Visit https://{KORENET_CLOUD} to begin onboarding
2. Install your mTLS certificate (see credentials.json)
3. Access your vault at {VAULT_URL}/{vault_id}

### Portals
- Vault Portal: {VAULT_URL}/{vault_id}
- Tenant Portal: {TENANT_PORTAL}/{tenant}
- API Documentation: {SWAGGER_URL}

### Institution
- Name: {inst['name']}
- Type: {inst.get('type', 'N/A')}
- HQ: {inst.get('hq', 'N/A')}
- Vault ID: {vault_id}
- Tenant ID: {tenant}

Generated: {_utcnow()}
"""
        with open(os.path.join(zip_staging, "README.md"), "w") as f:
            f.write(readme)

        # Welcome Pack letter + grant cover letter (included inside the ZIP)
        _build_introductory_letter_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Introductory_Letter_{safe}.pdf"),
        )
        _build_welcome_pack_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Welcome_Pack_{safe}.pdf"),
        )
        _build_architecture_infographic_pdf(
            nation, vault_id, tenant,
            os.path.join(zip_staging, f"00_Architecture_Infographic_{safe}.pdf"),
        )
        _build_mtls_pfx(
            nation, tenant, vault_id,
            os.path.join(zip_staging, f"mtls_client_{safe}.pfx"),
        )
        _build_grant_certificate_pdf(
            nation, vault_id, treasury_acct, tenant, lick_vault,
            os.path.join(zip_staging, f"00_Certificate_{safe}.pdf"),
            cert_kind="Institutional",
        )
        _build_infinity_foundation_letter_pdf(
            nation, vault_id,
            os.path.join(zip_staging, f"00_Infinity_Foundation_Letter_{safe}.pdf"),
        )
        import shutil as _shz
        if os.path.exists(cover_path):
            _shz.copy2(
                cover_path,
                os.path.join(zip_staging, f"00_Grant_Cover_Letter_{safe}.pdf"),
            )

        # Create ZIP
        zip_name = f"KoreNation_Institutional_Pack_{safe}.zip"
        zip_path = os.path.join(inst_dir, zip_name)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _dirs, files in os.walk(zip_staging):
                for fname in files:
                    fpath = os.path.join(root, fname)
                    arcname = os.path.relpath(fpath, zip_staging)
                    zf.write(fpath, arcname)

        import shutil
        shutil.rmtree(zip_staging, ignore_errors=True)

        return {
            "institution": inst["name"],
            "abbr": inst.get("abbr", ""),
            "type": inst.get("type", ""),
            "cover_letter": cover_path,
            "binder_copy": binder_copy_path if os.path.exists(binder_copy_path) else None,
            "welcome_pack_zip": zip_path,
            "grant_usd": grant_usd,
            "grant_local": grant_local,
            "currency": currency,
            "vault_id": vault_id,
            "tenant_id": tenant,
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
        total_country_grant = sum(g["grant_usd"] for g in generated_countries)
        total_inst_grant = sum(g.get("grant_usd", 0) for g in generated_institutions)
        manifest = {
            "title": "KoreNation Global Sovereign Binder — Master Manifest",
            "generated_at": _utcnow(),
            "total_countries": len(generated_countries),
            "total_institutions": len(generated_institutions),
            "country_errors": len(country_errors),
            "institution_errors": len(inst_errors),
            "regions": {},
            "institutions": [
                {
                    "institution": g["institution"],
                    "abbr": g.get("abbr", ""),
                    "grant_usd": g.get("grant_usd", 0),
                    "currency": g.get("currency", "USD"),
                }
                for g in generated_institutions
            ],
            "grant_summary": {
                "default_grant_usd": DEFAULT_GRANT_USD,
                "overrides": {
                    "US": GRANT_OVERRIDES_USD.get("US"),
                    "MZ": GRANT_OVERRIDES_USD.get("MZ"),
                    "NA": GRANT_OVERRIDES_USD.get("NA"),
                    "ZA_EUR": GRANT_OVERRIDES_EUR.get("ZA"),
                },
                "total_country_grant_usd": total_country_grant,
                "total_institution_grant_usd": total_inst_grant,
                "total_grant_usd": total_country_grant + total_inst_grant,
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

        # Build consolidated ZIP: all cover letters + sovereign binders (countries + institutions)
        consolidated_zip_path = os.path.join(
            self.output_dir, "GLOBAL_COVER_LETTERS_AND_BINDERS.zip"
        )
        with zipfile.ZipFile(consolidated_zip_path, "w", zipfile.ZIP_DEFLATED) as czf:
            for g in generated_countries:
                region_safe = self._safe_name(g["region"])
                country_safe = self._safe_name(g["country"])
                arc_prefix = f"{region_safe}/{country_safe}"

                # Cover letter
                cl = g.get("cover_letter")
                if cl and os.path.exists(cl):
                    czf.write(cl, f"{arc_prefix}/COVER_LETTER_{country_safe.upper()}.pdf")

                # Sovereign binder copy
                bc = g.get("binder_copy")
                if bc and os.path.exists(bc):
                    czf.write(bc, f"{arc_prefix}/01_Sovereign_Binder_{country_safe}.pdf")

            for g in generated_institutions:
                inst_safe = self._safe_name(g["institution"])
                arc_prefix = f"Key_Institutions/{inst_safe}"

                # Cover letter
                cl = g.get("cover_letter")
                if cl and os.path.exists(cl):
                    czf.write(cl, f"{arc_prefix}/COVER_LETTER_{inst_safe.upper()}.pdf")

                # Institutional binder copy
                bc = g.get("binder_copy")
                if bc and os.path.exists(bc):
                    czf.write(bc, f"{arc_prefix}/01_Institutional_Binder_{inst_safe}.pdf")

        self._generated = generated_countries
        self._errors = country_errors

        return {
            "generated_countries": len(generated_countries),
            "generated_institutions": len(generated_institutions),
            "country_errors": len(country_errors),
            "institution_errors": len(inst_errors),
            "error_details": country_errors + inst_errors,
            "manifest": manifest_path,
            "consolidated_zip": consolidated_zip_path,
            "output_dir": self.output_dir,
            "total_country_grant_usd": total_country_grant,
            "total_institution_grant_usd": total_inst_grant,
            "total_grant_usd": total_country_grant + total_inst_grant,
            "generated_at": _utcnow(),
        }
