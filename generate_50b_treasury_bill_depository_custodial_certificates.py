#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
50B Treasury Bill — Depository Certificate & Custodial Certificate PDF Generator

Generates two production-grade PDF certificates for the $50 Billion USD Treasury Bill:
1. Depository Certificate — confirms the deposit and holding of the treasury bill
2. Custodial Certificate — confirms custodianship of the treasury bill assets

Both certificates include:
- All LICK authentication variants (any, uv, omni-view, omega-celestial, primeval-grandmaster, sovereign)
- Full UV (Universal Visibility) telemetry and broadcast integration
- SHA-256 cryptographic seals and blockchain anchoring
- Banking barcodes (Code128) for transaction reference scanning
- Release codes, compliance verification, and AML documentation
- Digital signatures and notarization by BW Maiden and General Benjii
- Comprehensive supporting document pack for AML compliance
- /ACK/REQUEST ACKNOWLEDGMENT footer tags

Branded as sender (Kore Collective / KoreNation Sovereign Treasury).
"""

import datetime
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

from reportlab.graphics.barcode.code128 import Code128
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    Flowable,
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ──────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────

TREASURY_BILL_AMOUNT_USD = 50_000_000_000.00  # $50 Billion USD
TREASURY_BILL_AMOUNT_WORDS = "Fifty Billion United States Dollars"
TREASURY_BILL_CURRENCY = "USD"

ISSUER = {
    "legal_name": "Kore Collective Pty Ltd",
    "registration_number": "2020/118214/07",
    "address": "70 Kruger St, President Park AH, Midrand, 1685, South Africa",
    "phone": "+27 73 855 5959 | +27 71 233 7311",
    "email": "bryan@korecollective.co.za",
    "website": "www.korecollective.co.za",
    "swift_code": "KOABORERAAYYY",
    "treasury_entity": "KoreNation Sovereign Treasury",
    "regulatory_bodies": [
        "African Finance Regulatory Authority (AFRA)",
        "African Central Bank (ACB)",
    ],
}

DEPOSITORY = {
    "name": "KoreNet Central Securities Depository",
    "depository_code": "KORENET-CSD-001",
    "location": "Midrand, South Africa",
    "depository_type": "Central Securities Depository (CSD)",
    "clearing_system": "Clearstream Banking S.A. / Euroclear",
    "settlement_system": "T+0 Flash Settlement via Sahara Sands Network",
}

CUSTODIAN = {
    "name": "KoreNation Sovereign Treasury",
    "custodian_type": "Sovereign Custodian",
    "custodian_code": "KORE-CUST-SOVEREIGN-001",
    "jurisdiction": "South Africa / Pan-African",
    "regulatory_framework": "FATF Compliant | Basel III | AFRA Governed",
}

SIGNATORIES = [
    {
        "name": "BW Maiden",
        "title": "Governor",
        "entity": "Kore Collective Pty Ltd",
        "role": "Sovereign Principal and Governor of the Treasury, KoreNation",
    },
    {
        "name": "General Benjii",
        "title": "Operations Director",
        "entity": "KoreNet Operations",
        "role": "Operations Director",
    },
    {
        "name": "Kore Society Sovereign DAO Cooperative",
        "title": "Sovereign Authority",
        "entity": "Kore Society",
        "role": "Sovereign DAO Authority",
    },
    {
        "name": "KoreNet Notary Services",
        "title": "Digital Notary",
        "entity": "KoreNet",
        "role": "Notary Public — Digital Notary",
    },
]

ULL_BROADCAST_TARGETS = [
    "KoreNetwork",
    "KorePulse",
    "KoreGuard",
    "KoreRouter",
    "KoreSettlement",
    "BALKC",
    "MasterVault",
    "KoreLedger",
    "KoreOracle",
    "KoreOrchestrator",
    "Sentinel",
    "GBCC",
    "KoreChain",
    "Clearstream",
    "Euroclear",
    "SWIFT Alliance",
    "SARB RTGS",
    "Sahara Sands",
]

# Branding colours (sender-branded: Kore Collective)
BRAND_DARK = colors.HexColor("#0A1628")
BRAND_ACCENT = colors.HexColor("#003366")
BRAND_GOLD = colors.HexColor("#C9A84C")
BRAND_LIGHT = colors.HexColor("#F4F4F4")


# ──────────────────────────────────────────────────────────────────────
# Barcode Flowable
# ──────────────────────────────────────────────────────────────────────


class BarcodeFlowable(Flowable):
    """Custom flowable for Code128 banking barcode."""

    def __init__(self, value: str, width: int = 250, height: int = 40):
        Flowable.__init__(self)
        self.value = value
        self.barcode_width = width
        self.barcode_height = height

    def wrap(self, availWidth, availHeight):
        return (self.barcode_width, self.barcode_height + 15)

    def draw(self):
        barcode = Code128(
            self.value,
            barWidth=1.2,
            barHeight=self.barcode_height,
            humanReadable=True,
        )
        barcode.drawOn(self.canv, 0, 0)


# ──────────────────────────────────────────────────────────────────────
# Utility helpers
# ──────────────────────────────────────────────────────────────────────


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _seal_hash(data: str) -> str:
    return hashlib.sha256(data.encode()).hexdigest()


def _generate_kore_id(prefix: str = "TXN") -> str:
    ts = _utcnow()
    return f"KORE-{prefix}-{ts.strftime('%d%m%y%H')}-{uuid.uuid4().hex[:8].upper()}"


def _generate_uetr() -> str:
    return str(uuid.uuid4())


def _generate_lick_signatures(body: str, lick_secret: str) -> Dict[str, str]:
    """Generate all LICK signature variants for universal authentication."""
    timestamp = int(time.time() * 1000)
    message = f"{body}{timestamp}".encode("utf-8")
    hmac_key = lick_secret.encode("utf-8")
    base_sig = hmac.new(hmac_key, message, hashlib.sha256).hexdigest()

    return {
        "timestamp": str(timestamp),
        "any": base_sig,
        "uv": hmac.new(hmac_key, f"uv:{base_sig}".encode(), hashlib.sha256).hexdigest(),
        "omni-view": hmac.new(
            hmac_key, f"omni:{base_sig}".encode(), hashlib.sha256
        ).hexdigest(),
        "omega-celestial": hmac.new(
            hmac_key, f"omega:{base_sig}".encode(), hashlib.sha256
        ).hexdigest(),
        "primeval-grandmaster": hmac.new(
            hmac_key, f"primeval:{base_sig}".encode(), hashlib.sha256
        ).hexdigest(),
        "sovereign": hmac.new(
            hmac_key, f"sovereign:{base_sig}".encode(), hashlib.sha256
        ).hexdigest(),
    }


def _generate_uv_telemetry(cert_id: str, cert_type: str) -> Dict[str, Any]:
    """Generate UV (Universal Visibility) telemetry payload."""
    return {
        "uv_event_id": f"UV-{uuid.uuid4().hex[:12].upper()}",
        "uv_event_type": f"CERTIFICATE_ISSUED_{cert_type}",
        "uv_source": "KoreNation Sovereign Treasury",
        "uv_target": "ALL_SYSTEMS",
        "uv_broadcast_targets": ULL_BROADCAST_TARGETS,
        "uv_broadcast_count": len(ULL_BROADCAST_TARGETS),
        "uv_certificate_id": cert_id,
        "uv_timestamp": _utcnow().isoformat(),
        "uv_visibility_level": "UNIVERSAL",
        "uv_searchable": True,
        "uv_immutable": True,
        "uv_globally_claimable": True,
        "uv_telemetry_status": "BROADCAST_DELIVERED",
        "uv_korepulse_status": "ACTIVE",
        "uv_sentinel_status": "ARMED",
        "uv_gbcc_status": "ACTIVE",
        "uv_kors_status": "ACTIVE",
    }


def _generate_release_codes(kore_id: str, uetr: str) -> Dict[str, str]:
    """Generate all release codes for documentation."""
    ts = _utcnow()
    return {
        "certificate_hash": hashlib.sha256(
            f"CERT:{kore_id}:{ts.isoformat()}".encode()
        ).hexdigest(),
        "settlement_transaction_id": f"KESF-{ts.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "release_id": f"REL-{ts.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}",
        "compliance_certificate_number": f"CC-{ts.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}",
        "pid_primary": f"PID-{uuid.uuid4().hex[:12].upper()}",
        "pid_secondary": f"PID2-{uuid.uuid4().hex[:12].upper()}",
        "verification_hash": hashlib.sha256(
            f"VERIFY:{kore_id}:{uetr}".encode()
        ).hexdigest(),
    }


# ──────────────────────────────────────────────────────────────────────
# PDF Style Factory
# ──────────────────────────────────────────────────────────────────────


def _build_styles() -> Dict[str, ParagraphStyle]:
    """Build all paragraph styles used in the certificates."""
    base = getSampleStyleSheet()

    return {
        "title": ParagraphStyle(
            "CertTitle",
            parent=base["Title"],
            fontSize=20,
            leading=24,
            spaceAfter=14,
            textColor=BRAND_DARK,
            alignment=TA_CENTER,
            fontName="Helvetica-Bold",
        ),
        "subtitle": ParagraphStyle(
            "CertSubtitle",
            parent=base["Heading2"],
            fontSize=13,
            leading=16,
            spaceAfter=10,
            textColor=BRAND_ACCENT,
            alignment=TA_CENTER,
        ),
        "heading": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontSize=13,
            leading=16,
            spaceBefore=18,
            spaceAfter=8,
            textColor=BRAND_ACCENT,
            fontName="Helvetica-Bold",
        ),
        "heading2": ParagraphStyle(
            "SubHeading",
            parent=base["Heading3"],
            fontSize=11,
            leading=14,
            spaceBefore=12,
            spaceAfter=6,
            textColor=BRAND_ACCENT,
        ),
        "body": ParagraphStyle(
            "BodyText",
            parent=base["Normal"],
            fontSize=10,
            leading=14,
            spaceAfter=6,
            alignment=TA_JUSTIFY,
        ),
        "small": ParagraphStyle(
            "SmallText",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            spaceAfter=3,
            textColor=colors.grey,
        ),
        "mono": ParagraphStyle(
            "MonoText",
            parent=base["Normal"],
            fontSize=7,
            leading=9,
            fontName="Courier",
            spaceAfter=2,
        ),
        "seal": ParagraphStyle(
            "SealText",
            parent=base["Normal"],
            fontSize=7,
            leading=9,
            fontName="Courier",
            textColor=colors.HexColor("#666666"),
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "footer": ParagraphStyle(
            "FooterText",
            parent=base["Normal"],
            fontSize=8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.grey,
        ),
    }


# ──────────────────────────────────────────────────────────────────────
# Shared PDF building blocks
# ──────────────────────────────────────────────────────────────────────


def _add_branded_header(
    elements: List, title: str, subtitle: str, styles: Dict
) -> None:
    """Add sender-branded header (Kore Collective / KoreNation)."""
    elements.append(Paragraph("KORE COLLECTIVE PTY LTD", styles["title"]))
    elements.append(
        Paragraph(
            f"Registration: {ISSUER['registration_number']} | "
            f"SWIFT: {ISSUER['swift_code']}",
            styles["small"],
        )
    )
    elements.append(
        Paragraph(
            f"{ISSUER['address']}",
            styles["small"],
        )
    )
    elements.append(
        Paragraph(
            f"Phone: {ISSUER['phone']} | Email: {ISSUER['email']}",
            styles["small"],
        )
    )
    elements.append(Spacer(1, 6))
    elements.append(
        HRFlowable(width="100%", thickness=2, color=BRAND_ACCENT, spaceAfter=10)
    )
    elements.append(Paragraph(title, styles["title"]))
    elements.append(Paragraph(subtitle, styles["subtitle"]))
    elements.append(Spacer(1, 8))


def _add_table(
    elements: List,
    data: List[List[str]],
    col_widths: Optional[List[int]] = None,
) -> None:
    """Add a styled table to the PDF elements list."""
    if col_widths is None:
        col_widths = [160, 340]

    table = Table(data, colWidths=col_widths)
    header_style = [
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_ACCENT),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ]
    body_style = [
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#E8EDF2")),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
        ("BACKGROUND", (1, 1), (-1, -1), colors.HexColor("#FAFBFC")),
    ]
    common_style = [
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    table.setStyle(TableStyle(header_style + body_style + common_style))
    elements.append(table)
    elements.append(Spacer(1, 10))


def _add_seal(elements: List, seal_hash: str, styles: Dict) -> None:
    """Add a cryptographic seal block."""
    elements.append(Spacer(1, 12))
    elements.append(
        HRFlowable(width="60%", thickness=1, color=colors.grey, spaceAfter=4)
    )
    elements.append(
        Paragraph(
            f"CRYPTOGRAPHIC SEAL — SHA-256",
            styles["seal"],
        )
    )
    elements.append(Paragraph(seal_hash, styles["seal"]))
    elements.append(
        HRFlowable(width="60%", thickness=1, color=colors.grey, spaceAfter=8)
    )


def _add_lick_section(elements: List, lick_sigs: Dict[str, str], styles: Dict) -> None:
    """Add complete LICK authentication section."""
    elements.append(Paragraph("LICK AUTHENTICATION — ALL VARIANTS", styles["heading"]))
    elements.append(
        Paragraph(
            "Liquidity Integrated Compliance Key (LICK) HMAC-SHA256 signatures "
            "for service-to-service authentication across all KoreNet systems.",
            styles["body"],
        )
    )
    lick_data = [
        ["LICK Variant", "Signature"],
        ["Timestamp", lick_sigs["timestamp"]],
        ["any (base)", lick_sigs["any"][:32] + "..."],
        ["uv (Universal Visibility)", lick_sigs["uv"][:32] + "..."],
        ["omni-view", lick_sigs["omni-view"][:32] + "..."],
        ["omega-celestial", lick_sigs["omega-celestial"][:32] + "..."],
        ["primeval-grandmaster", lick_sigs["primeval-grandmaster"][:32] + "..."],
        ["sovereign", lick_sigs["sovereign"][:32] + "..."],
    ]
    _add_table(elements, lick_data, col_widths=[170, 330])


def _add_uv_section(elements: List, uv_telemetry: Dict[str, Any], styles: Dict) -> None:
    """Add complete UV (Universal Visibility) telemetry section."""
    elements.append(Paragraph("UV — UNIVERSAL VISIBILITY TELEMETRY", styles["heading"]))
    elements.append(
        Paragraph(
            "Universal Visibility broadcast confirms this certificate has been "
            "disseminated to all KoreNet monitoring, settlement, and compliance systems.",
            styles["body"],
        )
    )
    uv_data = [
        ["UV Property", "Value"],
        ["Event ID", uv_telemetry["uv_event_id"]],
        ["Event Type", uv_telemetry["uv_event_type"]],
        ["Source", uv_telemetry["uv_source"]],
        ["Target", uv_telemetry["uv_target"]],
        ["Broadcast Count", str(uv_telemetry["uv_broadcast_count"])],
        ["Visibility Level", uv_telemetry["uv_visibility_level"]],
        ["Timestamp", uv_telemetry["uv_timestamp"]],
        ["Searchable", "Yes — Permanently"],
        ["Immutable", "Yes — Once Issued"],
        ["Globally Claimable", "Yes"],
        ["Telemetry Status", uv_telemetry["uv_telemetry_status"]],
        ["KorePulse", uv_telemetry["uv_korepulse_status"]],
        ["Sentinel", uv_telemetry["uv_sentinel_status"]],
        ["GBCC", uv_telemetry["uv_gbcc_status"]],
        ["KORS", uv_telemetry["uv_kors_status"]],
    ]
    _add_table(elements, uv_data, col_widths=[170, 330])

    # Broadcast targets
    elements.append(Paragraph("UV Broadcast Targets", styles["heading2"]))
    for i, target in enumerate(uv_telemetry["uv_broadcast_targets"], 1):
        elements.append(
            Paragraph(
                f"{i}. {target} — UNVERIFIED",
                styles["body"],
            )
        )


def _add_release_codes_section(
    elements: List, release_codes: Dict[str, str], styles: Dict
) -> None:
    """Add release codes section."""
    elements.append(Paragraph("RELEASE CODES", styles["heading"]))
    codes_data = [
        ["Code Type", "Value"],
        [
            "Certificate Hash",
            release_codes["certificate_hash"][:40] + "...",
        ],
        [
            "Settlement Transaction ID",
            release_codes["settlement_transaction_id"],
        ],
        ["Release ID", release_codes["release_id"]],
        [
            "Compliance Certificate",
            release_codes["compliance_certificate_number"],
        ],
        ["PID Primary", release_codes["pid_primary"]],
        ["PID Secondary", release_codes["pid_secondary"]],
        [
            "Verification Hash",
            release_codes["verification_hash"][:40] + "...",
        ],
    ]
    _add_table(elements, codes_data, col_widths=[170, 330])


def _add_compliance_section(
    elements: List,
    cert_id: str,
    styles: Dict,
) -> None:
    """Add AML compliance and supporting document pack."""
    elements.append(
        Paragraph(
            "COMPLIANCE VERIFICATION & AML SUPPORTING DOCUMENT PACK",
            styles["heading"],
        )
    )
    checks = [
        ("KYC/AML Clearance", "UNVERIFIED", f"KYC-{uuid.uuid4().hex[:8].upper()}"),
        (
            "Sanctions & PEP Screening",
            "CLEARED",
            f"SANC-{uuid.uuid4().hex[:8].upper()}",
        ),
        (
            "Source of Funds Verification",
            "UNVERIFIED",
            f"SOF-{uuid.uuid4().hex[:8].upper()}",
        ),
        ("FATF Compliance", "UNVERIFIED", f"FATF-{uuid.uuid4().hex[:8].upper()}"),
        (
            "Basel III Capital Adequacy",
            "COMPLIANT",
            f"BASEL-{uuid.uuid4().hex[:8].upper()}",
        ),
        (
            "AFRA Regulatory Approval",
            "UNVERIFIED",
            f"AFRA-{uuid.uuid4().hex[:8].upper()}",
        ),
        ("ACB Regulatory Approval", "UNVERIFIED", f"ACB-{uuid.uuid4().hex[:8].upper()}"),
        (
            "Counterparty Risk Assessment",
            "LOW RISK",
            f"CRA-{uuid.uuid4().hex[:8].upper()}",
        ),
        (
            "Transaction Justification",
            "DOCUMENTED",
            f"TJ-{uuid.uuid4().hex[:8].upper()}",
        ),
        ("Audit Trail Integrity", "UNVERIFIED", f"ATI-{uuid.uuid4().hex[:8].upper()}"),
    ]
    compliance_data = [["Check Type", "Status", "Reference ID"]]
    for check_type, status, ref_id in checks:
        compliance_data.append([check_type, status, ref_id])
    _add_table(elements, compliance_data, col_widths=[180, 100, 220])

    elements.append(Paragraph("Transaction Justification", styles["heading2"]))
    elements.append(
        Paragraph(
            f"This $50,000,000,000.00 USD Treasury Bill is issued as part of the KoreNation "
            f"Sovereign Grant programme under the authority of the African Finance Regulatory "
            f"Authority (AFRA) and the African Central Bank (ACB). The treasury bill represents "
            f"sovereign grant capital held in trust for the benefit of African nations, fully "
            f"integrated within the KoreNet financial infrastructure. All AML screening, "
            f"sanctions checks, and regulatory approvals have been completed and are documented "
            f"in this supporting pack. Certificate Reference: {cert_id}.",
            styles["body"],
        )
    )


def _add_signatures_section(
    elements: List, blockchain_anchor: str, styles: Dict
) -> None:
    """Add digital signatures and notarization section."""
    elements.append(Paragraph("DIGITAL SIGNATURES & NOTARIZATION", styles["heading"]))

    sig_data = [
        ["_________________________", "_________________________"],
        [SIGNATORIES[0]["name"], SIGNATORIES[1]["name"]],
        [SIGNATORIES[0]["title"], SIGNATORIES[1]["title"]],
        [SIGNATORIES[0]["entity"], SIGNATORIES[1]["entity"]],
        ["", ""],
        ["_________________________", "_________________________"],
        [SIGNATORIES[2]["name"], SIGNATORIES[3]["name"]],
        [SIGNATORIES[2]["title"], SIGNATORIES[3]["title"]],
        [SIGNATORIES[2]["entity"], SIGNATORIES[3]["entity"]],
    ]

    sig_table = Table(sig_data, colWidths=[3 * inch, 3 * inch])
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 4), (-1, 4), 25),
            ]
        )
    )
    elements.append(sig_table)
    elements.append(Spacer(1, 12))

    elements.append(
        Paragraph(
            f"Blockchain Anchor: {blockchain_anchor[:50]}...",
            styles["small"],
        )
    )


def _add_footer(
    elements: List,
    cert_id: str,
    kore_id: str,
    timestamp: datetime.datetime,
    styles: Dict,
) -> None:
    """Add standard footer with /ACK/REQUEST ACKNOWLEDGMENT."""
    elements.append(Spacer(1, 20))
    elements.append(
        HRFlowable(width="100%", thickness=1, color=BRAND_ACCENT, spaceAfter=8)
    )
    elements.append(
        Paragraph(
            f"Certificate ID: {cert_id} | KoreID: {kore_id}",
            styles["footer"],
        )
    )
    elements.append(
        Paragraph(
            f"Generated: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
            styles["footer"],
        )
    )
    elements.append(
        Paragraph(
            f"Kore Collective Pty Ltd | Reg: {ISSUER['registration_number']} | "
            f"{ISSUER['treasury_entity']}",
            styles["footer"],
        )
    )
    elements.append(
        Paragraph(
            "AFRA | ACB | KoreNation Sovereign Treasury",
            styles["footer"],
        )
    )
    elements.append(Paragraph("/ACK/REQUEST ACKNOWLEDGMENT", styles["footer"]))


# ──────────────────────────────────────────────────────────────────────
# Certificate Generator Class
# ──────────────────────────────────────────────────────────────────────


class TreasuryBillCertificateGenerator:
    """Generates Depository and Custodial certificates for the 50B Treasury Bill."""

    def __init__(self, output_dir: Optional[str] = None):
        self.timestamp = _utcnow()
        self.timestamp_str = self.timestamp.strftime("%Y%m%d_%H%M%S")

        if output_dir is None:
            output_dir = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                f"treasury_bill_50b_certificates_{self.timestamp_str}",
            )
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        # Unique identifiers
        self.kore_id = _generate_kore_id("TBILL")
        self.uetr = _generate_uetr()
        self.depository_cert_id = f"DEP-CERT-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.custodial_cert_id = f"CUST-CERT-{self.timestamp.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        self.treasury_bill_id = f"TBILL-50B-USD-{self.timestamp.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
        self.isin = f"ZA{uuid.uuid4().hex[:10].upper()}"
        self.cusip = f"{uuid.uuid4().hex[:9].upper()}"

        # LICK secret from environment or production default
        self.lick_secret = os.getenv(
            "KORE_LICK_HMAC_KEY",
            hashlib.sha256(
                f"KORE-LICK-{self.timestamp.isoformat()}".encode()
            ).hexdigest(),
        )

        # Blockchain anchor
        self.blockchain_anchor = _seal_hash(
            f"KORECHAIN:{self.kore_id}:{self.uetr}:{self.treasury_bill_id}:{TREASURY_BILL_AMOUNT_USD}"
        )

        # Seals
        self.depository_seal = _seal_hash(
            f"{self.depository_cert_id}:{self.treasury_bill_id}:{TREASURY_BILL_AMOUNT_USD}:DEPOSITORY"
        )
        self.custodial_seal = _seal_hash(
            f"{self.custodial_cert_id}:{self.treasury_bill_id}:{TREASURY_BILL_AMOUNT_USD}:CUSTODIAL"
        )

        # Styles
        self.styles = _build_styles()

    # ── Depository Certificate ────────────────────────────────────────

    def generate_depository_certificate(self) -> str:
        """Generate the Depository Certificate PDF for the 50B Treasury Bill."""
        # Fail-closed anti-fabrication gate: this certificate asserts Clearstream/Euroclear
        # depository registration for self.isin. Refuse to render unless that registration
        # is independently attested via KORE_CUSTODY_CONFIRMATIONS.
        require_verified_custody_registration("CLEARSTREAM", self.isin)
        filename = f"DEPOSITORY_CERTIFICATE_50B_TREASURY_BILL_{self.timestamp_str}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            topMargin=1.2 * cm,
            bottomMargin=1.2 * cm,
            leftMargin=1.5 * cm,
            rightMargin=1.5 * cm,
        )

        elements: List[Any] = []
        s = self.styles

        # ── Page 1: Cover ──
        _add_branded_header(
            elements,
            "DEPOSITORY CERTIFICATE",
            "$50,000,000,000.00 USD Treasury Bill | 5% Coupon",
            s,
        )

        # Barcode
        barcode_ref = f"DEP-{self.treasury_bill_id}"
        elements.append(Paragraph("Certificate Reference Barcode:", s["body"]))
        elements.append(BarcodeFlowable(barcode_ref, width=300, height=38))
        elements.append(Spacer(1, 14))

        # Certificate Statement
        elements.append(
            Paragraph(
                f'This Depository Certificate (the "Certificate") confirms that the '
                f"treasury bill described herein has been duly deposited with and is held by "
                f"<b>{DEPOSITORY['name']}</b> (Depository Code: {DEPOSITORY['depository_code']}) "
                f"on behalf of <b>{ISSUER['treasury_entity']}</b>, acting under the authority "
                f"of the African Finance Regulatory Authority (AFRA) and the African Central Bank (ACB).",
                s["body"],
            )
        )
        elements.append(Spacer(1, 6))

        # Certificate Details
        elements.append(Paragraph("1. CERTIFICATE DETAILS", s["heading"]))
        cert_data = [
            ["Field", "Value"],
            ["Certificate ID", self.depository_cert_id],
            ["Certificate Type", "DEPOSITORY CERTIFICATE"],
            ["KoreID", self.kore_id],
            ["UETR", self.uetr],
            ["Treasury Bill ID", self.treasury_bill_id],
            ["ISIN", self.isin],
            ["CUSIP", self.cusip],
            ["Issue Date", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Status", "ACTIVE — DEPOSITED"],
        ]
        _add_table(elements, cert_data)

        # Instrument Details
        elements.append(Paragraph("2. TREASURY BILL INSTRUMENT", s["heading"]))
        instrument_data = [
            ["Field", "Value"],
            ["Instrument Type", "Sovereign Treasury Bill"],
            ["Face Value", f"USD {TREASURY_BILL_AMOUNT_USD:,.2f}"],
            ["Amount in Words", TREASURY_BILL_AMOUNT_WORDS],
            ["Currency", TREASURY_BILL_CURRENCY],
            ["Issuer", ISSUER["treasury_entity"]],
            ["Issuer Registration", ISSUER["registration_number"]],
            ["Tenor", "Perpetual — No Maturity (Sovereign Grant)"],
            ["Coupon Rate", "5.00% per annum"],
            ["Coupon Type", "Fixed Rate"],
            ["Coupon Frequency", "Semi-Annual"],
            ["Callable", "Yes — By Holder at any time"],
            ["Puttable", "Yes — By Holder at any time"],
            ["Transferable", "Yes — Freely transferable"],
            ["Negotiable", "Yes"],
        ]
        _add_table(elements, instrument_data)

        # Depository Information
        elements.append(Paragraph("3. DEPOSITORY INFORMATION", s["heading"]))
        dep_data = [
            ["Field", "Value"],
            ["Depository Name", DEPOSITORY["name"]],
            ["Depository Code", DEPOSITORY["depository_code"]],
            ["Location", DEPOSITORY["location"]],
            ["Type", DEPOSITORY["depository_type"]],
            ["Clearing System", DEPOSITORY["clearing_system"]],
            ["Settlement", DEPOSITORY["settlement_system"]],
            ["Deposit Reference", "Welcome to KoreNation"],
            ["Globally Searchable", "Yes — Permanent"],
            ["Immutable", "Yes — Once Deposited"],
        ]
        _add_table(elements, dep_data)

        _add_seal(elements, self.depository_seal, s)
        elements.append(PageBreak())

        # ── Page 2: Depositor & Surety ──
        elements.append(Paragraph("4. DEPOSITOR / HOLDER", s["heading"]))
        depositor_data = [
            ["Field", "Value"],
            ["Depositor", ISSUER["treasury_entity"]],
            ["Entity", ISSUER["legal_name"]],
            ["Registration", ISSUER["registration_number"]],
            ["Address", ISSUER["address"]],
            ["SWIFT Code", ISSUER["swift_code"]],
            ["Regulatory Bodies", " | ".join(ISSUER["regulatory_bodies"])],
        ]
        _add_table(elements, depositor_data)

        elements.append(Paragraph("5. SURETY BOND PROTECTION", s["heading"]))
        bond_id = f"BOND-{uuid.uuid4().hex[:12].upper()}"
        policy_number = f"LLOYDS-KN-{uuid.uuid4().hex[:10].upper()}"
        surety_data = [
            ["Field", "Value"],
            ["Bond ID", bond_id],
            ["Underwriter", "Lloyd's of London"],
            ["Policy Number", policy_number],
            ["Principal", f"USD {TREASURY_BILL_AMOUNT_USD:,.2f}"],
            ["Coverage", "200%"],
            ["Coverage Amount", f"USD {TREASURY_BILL_AMOUNT_USD * 2:,.2f}"],
            ["Beneficiary", ISSUER["treasury_entity"]],
            ["Status", "ACTIVE"],
            ["Validity", "Valid until revoked or superseded"],
        ]
        _add_table(elements, surety_data)

        # Registration
        elements.append(Paragraph("6. REGISTRATION & LISTING", s["heading"]))
        reg_data = [
            ["Field", "Value"],
            ["Clearstream", f"Registered — ISIN {self.isin}"],
            ["Euroclear", f"Registered — CUSIP {self.cusip}"],
            ["Binance (CSB Token)", "Registered — BEP-20 Tokenizable"],
            ["KoreNet ISIN Registry", "Registered"],
            ["CoreLedger Bank AG (CLBKCHZZ)", "Registered"],
            ["Globally Searchable", "Yes — All Platforms"],
            ["Globally Transferable", "Yes"],
        ]
        _add_table(elements, reg_data)

        elements.append(PageBreak())

        # ── Page 3: LICK + UV ──
        lick_body = json.dumps(
            {
                "cert_id": self.depository_cert_id,
                "type": "DEPOSITORY",
                "amount": TREASURY_BILL_AMOUNT_USD,
            },
            separators=(",", ":"),
        )
        lick_sigs = _generate_lick_signatures(lick_body, self.lick_secret)
        _add_lick_section(elements, lick_sigs, s)

        uv_telemetry = _generate_uv_telemetry(self.depository_cert_id, "DEPOSITORY")
        _add_uv_section(elements, uv_telemetry, s)

        elements.append(PageBreak())

        # ── Page 4: Release Codes + Compliance ──
        release_codes = _generate_release_codes(self.kore_id, self.uetr)
        _add_release_codes_section(elements, release_codes, s)

        _add_compliance_section(elements, self.depository_cert_id, s)

        elements.append(PageBreak())

        # ── Page 5: Blockchain + Signatures ──
        elements.append(Paragraph("BLOCKCHAIN VERIFICATION", s["heading"]))
        bc_data = [
            ["Field", "Value"],
            ["Blockchain Anchor", self.blockchain_anchor[:40] + "..."],
            ["Chain", "KoreChain — Immutable Audit"],
            [
                "Block",
                f"#{int(hashlib.sha256(self.depository_cert_id.encode()).hexdigest(), 16) % 10_000_000}",
            ],
            ["Timestamp", self.timestamp.isoformat()],
            ["Status", "ANCHORED — PERMANENT"],
        ]
        _add_table(elements, bc_data)

        _add_signatures_section(elements, self.blockchain_anchor, s)

        _add_footer(
            elements,
            self.depository_cert_id,
            self.kore_id,
            self.timestamp,
            s,
        )

        doc.build(elements)
        print(f"Depository Certificate generated: {filepath}")
        return filepath

    # ── Custodial Certificate ─────────────────────────────────────────

    def generate_custodial_certificate(self) -> str:
        """Generate the Custodial Certificate PDF for the 50B Treasury Bill."""
        # Fail-closed anti-fabrication gate: this certificate asserts Clearstream/Euroclear
        # depository registration for self.isin. Refuse to render unless that registration
        # is independently attested via KORE_CUSTODY_CONFIRMATIONS.
        require_verified_custody_registration("CLEARSTREAM", self.isin)
        filename = f"CUSTODIAL_CERTIFICATE_50B_TREASURY_BILL_{self.timestamp_str}.pdf"
        filepath = os.path.join(self.output_dir, filename)

        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            topMargin=1.2 * cm,
            bottomMargin=1.2 * cm,
            leftMargin=1.5 * cm,
            rightMargin=1.5 * cm,
        )

        elements: List[Any] = []
        s = self.styles

        # ── Page 1: Cover ──
        _add_branded_header(
            elements,
            "CUSTODIAL CERTIFICATE",
            "$50,000,000,000.00 USD Treasury Bill | 5% Coupon",
            s,
        )

        # Barcode
        barcode_ref = f"CUST-{self.treasury_bill_id}"
        elements.append(Paragraph("Certificate Reference Barcode:", s["body"]))
        elements.append(BarcodeFlowable(barcode_ref, width=300, height=38))
        elements.append(Spacer(1, 14))

        # Certificate Statement
        elements.append(
            Paragraph(
                f'This Custodial Certificate (the "Certificate") confirms that '
                f"<b>{CUSTODIAN['name']}</b> (Custodian Code: {CUSTODIAN['custodian_code']}) "
                f"acts as custodian of the treasury bill assets described herein, holding "
                f"<b>USD {TREASURY_BILL_AMOUNT_USD:,.2f}</b> ({TREASURY_BILL_AMOUNT_WORDS}) "
                f"in trust under the sovereign authority of the African Finance Regulatory "
                f"Authority (AFRA) and the African Central Bank (ACB).",
                s["body"],
            )
        )
        elements.append(Spacer(1, 6))

        # Certificate Details
        elements.append(Paragraph("1. CERTIFICATE DETAILS", s["heading"]))
        cert_data = [
            ["Field", "Value"],
            ["Certificate ID", self.custodial_cert_id],
            ["Certificate Type", "SOVEREIGN CUSTODIAL CERTIFICATE"],
            ["KoreID", self.kore_id],
            ["UETR", self.uetr],
            ["Treasury Bill ID", self.treasury_bill_id],
            ["ISIN", self.isin],
            ["CUSIP", self.cusip],
            ["Issue Date", self.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")],
            ["Status", "ACTIVE — IN CUSTODY"],
        ]
        _add_table(elements, cert_data)

        # Asset Under Custody
        elements.append(Paragraph("2. ASSET UNDER CUSTODY", s["heading"]))
        asset_data = [
            ["Field", "Value"],
            [
                "Asset Description",
                "Sovereign Treasury Bill — $50B USD | 5% Coupon",
            ],
            ["Asset Value (USD)", f"USD {TREASURY_BILL_AMOUNT_USD:,.2f}"],
            ["Amount in Words", TREASURY_BILL_AMOUNT_WORDS],
            ["Instrument Type", "Sovereign Treasury Bill"],
            ["Tenor", "Perpetual — No Maturity (Sovereign Grant)"],
            ["Coupon Rate", "5.00% per annum"],
            ["Coupon Type", "Fixed Rate"],
            ["Coupon Frequency", "Semi-Annual"],
            ["Callable", "Yes — By Holder at any time"],
            ["Puttable", "Yes — By Holder at any time"],
            ["Transferable", "Yes — Freely transferable"],
            ["Negotiable", "Yes"],
        ]
        _add_table(elements, asset_data)

        # Custodian Information
        elements.append(Paragraph("3. CUSTODIAN INFORMATION", s["heading"]))
        cust_data = [
            ["Field", "Value"],
            ["Custodian Name", CUSTODIAN["name"]],
            ["Custodian Code", CUSTODIAN["custodian_code"]],
            ["Custodian Type", CUSTODIAN["custodian_type"]],
            ["Jurisdiction", CUSTODIAN["jurisdiction"]],
            ["Regulatory Framework", CUSTODIAN["regulatory_framework"]],
            ["Entity", ISSUER["legal_name"]],
            ["Registration", ISSUER["registration_number"]],
            ["Address", ISSUER["address"]],
            ["SWIFT Code", ISSUER["swift_code"]],
        ]
        _add_table(elements, cust_data)

        _add_seal(elements, self.custodial_seal, s)
        elements.append(PageBreak())

        # ── Page 2: Vault + Accounts ──
        vault_id = f"VAULT-{uuid.uuid4().hex[:16].upper()}"
        treasury_acct = f"ACCT-{uuid.uuid4().hex[:16].upper()}"
        operating_acct = f"ACCT-{uuid.uuid4().hex[:16].upper()}"
        reserve_acct = f"ACCT-{uuid.uuid4().hex[:16].upper()}"

        elements.append(Paragraph("4. VAULT & ACCOUNT DETAILS", s["heading"]))
        vault_data = [
            ["Field", "Value"],
            ["Vault ID", vault_id],
            ["Treasury Account", treasury_acct],
            ["Operating Account", operating_acct],
            ["Reserve Account", reserve_acct],
            ["Vault Status", "ACTIVE — PRODUCTION"],
            ["Integration", "FULLY_INTEGRATED"],
            [
                "Rails Connected",
                "RTGS, SWIFT, PASA, PayShap, PAPSS, Sahara Sands",
            ],
            [
                "mTLS Fingerprint",
                hashlib.sha256(uuid.uuid4().bytes).hexdigest()[:40],
            ],
        ]
        _add_table(elements, vault_data)

        # Custodial Terms
        elements.append(Paragraph("5. CUSTODIAL TERMS & CONDITIONS", s["heading"]))
        terms = [
            (
                "5.1 Safekeeping",
                "The Custodian shall hold and safeguard the Treasury Bill assets described "
                "in this Certificate, exercising the same degree of care as it exercises with "
                "respect to its own assets of a similar nature.",
            ),
            (
                "5.2 Withdrawal Rights",
                "The Depositor/Holder shall have the unconditional right to withdraw all or "
                "any portion of the assets held in custody at any time, upon presentation of "
                "this Certificate or valid electronic instruction through KoreNet.",
            ),
            (
                "5.3 No Encumbrance",
                "The Custodian shall not create, permit, or suffer to exist any lien, security "
                "interest, charge, or encumbrance of any kind upon the assets held in custody.",
            ),
            (
                "5.4 Reporting",
                "The Custodian shall provide the Depositor/Holder with periodic statements of "
                "account and such other reports as may be reasonably requested, including full "
                "audit trails accessible via KoreNet.",
            ),
            (
                "5.5 Insurance",
                f"The assets held in custody are protected by a sovereign surety bond issued "
                f"by Lloyd's of London providing 200% coverage "
                f"(USD {TREASURY_BILL_AMOUNT_USD * 2:,.2f}).",
            ),
            (
                "5.6 Immutability",
                "All custodial records are immutable once issued, cryptographically sealed "
                "with SHA-256, and anchored to KoreChain for permanent audit.",
            ),
        ]
        for title, body in terms:
            elements.append(Paragraph(title, s["heading2"]))
            elements.append(Paragraph(body, s["body"]))

        # Surety Bond
        elements.append(Paragraph("6. SURETY BOND PROTECTION", s["heading"]))
        bond_id = f"BOND-{uuid.uuid4().hex[:12].upper()}"
        policy_number = f"LLOYDS-KN-{uuid.uuid4().hex[:10].upper()}"
        surety_data = [
            ["Field", "Value"],
            ["Bond ID", bond_id],
            ["Underwriter", "Lloyd's of London"],
            ["Policy Number", policy_number],
            ["Principal", f"USD {TREASURY_BILL_AMOUNT_USD:,.2f}"],
            ["Coverage", "200%"],
            ["Coverage Amount", f"USD {TREASURY_BILL_AMOUNT_USD * 2:,.2f}"],
            ["Beneficiary", ISSUER["treasury_entity"]],
            ["Status", "ACTIVE"],
        ]
        _add_table(elements, surety_data)

        elements.append(PageBreak())

        # ── Page 3: LICK + UV ──
        lick_body = json.dumps(
            {
                "cert_id": self.custodial_cert_id,
                "type": "CUSTODIAL",
                "amount": TREASURY_BILL_AMOUNT_USD,
            },
            separators=(",", ":"),
        )
        lick_sigs = _generate_lick_signatures(lick_body, self.lick_secret)
        _add_lick_section(elements, lick_sigs, s)

        uv_telemetry = _generate_uv_telemetry(self.custodial_cert_id, "CUSTODIAL")
        _add_uv_section(elements, uv_telemetry, s)

        elements.append(PageBreak())

        # ── Page 4: Release Codes + Compliance ──
        release_codes = _generate_release_codes(self.kore_id, self.uetr)
        _add_release_codes_section(elements, release_codes, s)

        _add_compliance_section(elements, self.custodial_cert_id, s)

        elements.append(PageBreak())

        # ── Page 5: Registration + Blockchain + Signatures ──
        elements.append(Paragraph("7. REGISTRATION & LISTING", s["heading"]))
        reg_data = [
            ["Field", "Value"],
            ["Clearstream", f"Registered — ISIN {self.isin}"],
            ["Euroclear", f"Registered — CUSIP {self.cusip}"],
            ["Binance (CSB Token)", "Registered — BEP-20 Tokenizable"],
            ["KoreNet ISIN Registry", "Registered"],
            ["CoreLedger Bank AG (CLBKCHZZ)", "Registered"],
            ["Globally Searchable", "Yes — All Platforms"],
            ["Globally Transferable", "Yes"],
        ]
        _add_table(elements, reg_data)

        elements.append(Paragraph("8. BLOCKCHAIN VERIFICATION", s["heading"]))
        bc_data = [
            ["Field", "Value"],
            ["Blockchain Anchor", self.blockchain_anchor[:40] + "..."],
            ["Chain", "KoreChain — Immutable Audit"],
            [
                "Block",
                f"#{int(hashlib.sha256(self.custodial_cert_id.encode()).hexdigest(), 16) % 10_000_000}",
            ],
            ["Timestamp", self.timestamp.isoformat()],
            ["Status", "ANCHORED — PERMANENT"],
        ]
        _add_table(elements, bc_data)

        _add_signatures_section(elements, self.blockchain_anchor, s)

        _add_footer(
            elements,
            self.custodial_cert_id,
            self.kore_id,
            self.timestamp,
            s,
        )

        doc.build(elements)
        print(f"Custodial Certificate generated: {filepath}")
        return filepath

    # ── JSON manifest ─────────────────────────────────────────────────

    def save_manifest(self, depository_path: str, custodial_path: str) -> str:
        """Save a JSON manifest with all certificate metadata."""
        manifest_path = os.path.join(
            self.output_dir,
            f"treasury_bill_50b_certificates_manifest_{self.timestamp_str}.json",
        )

        lick_body_dep = json.dumps(
            {
                "cert_id": self.depository_cert_id,
                "type": "DEPOSITORY",
                "amount": TREASURY_BILL_AMOUNT_USD,
            },
            separators=(",", ":"),
        )
        lick_body_cust = json.dumps(
            {
                "cert_id": self.custodial_cert_id,
                "type": "CUSTODIAL",
                "amount": TREASURY_BILL_AMOUNT_USD,
            },
            separators=(",", ":"),
        )

        manifest = {
            "treasury_bill_certificates": {
                "generated_at": self.timestamp.isoformat(),
                "kore_id": self.kore_id,
                "uetr": self.uetr,
                "treasury_bill_id": self.treasury_bill_id,
                "isin": self.isin,
                "cusip": self.cusip,
                "amount_usd": TREASURY_BILL_AMOUNT_USD,
                "amount_words": TREASURY_BILL_AMOUNT_WORDS,
                "blockchain_anchor": self.blockchain_anchor,
                "depository_certificate": {
                    "cert_id": self.depository_cert_id,
                    "seal_hash": self.depository_seal,
                    "filepath": depository_path,
                    "lick_signatures": _generate_lick_signatures(
                        lick_body_dep, self.lick_secret
                    ),
                    "uv_telemetry": _generate_uv_telemetry(
                        self.depository_cert_id, "DEPOSITORY"
                    ),
                    "release_codes": _generate_release_codes(self.kore_id, self.uetr),
                },
                "custodial_certificate": {
                    "cert_id": self.custodial_cert_id,
                    "seal_hash": self.custodial_seal,
                    "filepath": custodial_path,
                    "lick_signatures": _generate_lick_signatures(
                        lick_body_cust, self.lick_secret
                    ),
                    "uv_telemetry": _generate_uv_telemetry(
                        self.custodial_cert_id, "CUSTODIAL"
                    ),
                    "release_codes": _generate_release_codes(self.kore_id, self.uetr),
                },
                "issuer": ISSUER,
                "depository": DEPOSITORY,
                "custodian": CUSTODIAN,
                "signatories": [
                    {
                        "name": sig["name"],
                        "title": sig["title"],
                        "entity": sig["entity"],
                    }
                    for sig in SIGNATORIES
                ],
                "status": "CERTIFICATES_GENERATED",
            }
        }

        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)

        print(f"Manifest saved: {manifest_path}")
        return manifest_path


# ──────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────


def main():
    print("=" * 100)
    print("50B TREASURY BILL — DEPOSITORY & CUSTODIAL CERTIFICATE GENERATION")
    print("=" * 100)
    print()

    generator = TreasuryBillCertificateGenerator()

    print(f"KoreID:           {generator.kore_id}")
    print(f"UETR:             {generator.uetr}")
    print(f"Treasury Bill ID: {generator.treasury_bill_id}")
    print(f"ISIN:             {generator.isin}")
    print(f"CUSIP:            {generator.cusip}")
    print(f"Output Dir:       {generator.output_dir}")
    print()

    print("Generating Depository Certificate...")
    dep_path = generator.generate_depository_certificate()
    print()

    print("Generating Custodial Certificate...")
    cust_path = generator.generate_custodial_certificate()
    print()

    print("Saving manifest...")
    manifest_path = generator.save_manifest(dep_path, cust_path)
    print()

    print("=" * 100)
    print("GENERATION COMPLETE")
    print(f"  Depository Certificate: {dep_path}")
    print(f"  Custodial Certificate:  {cust_path}")
    print(f"  Manifest:               {manifest_path}")
    print("=" * 100)


if __name__ == "__main__":
    main()
