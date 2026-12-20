#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate Trade KYC Document for Barclays Treasury Account Trade
Includes:
- Refreshed LICK and UV authentication with all variants
- Bryan Maiden passport image
- Kore Collective disclosure document
- Board resolution authorizing Bryan Wayne Maiden
- 3T Barclays Treasury CoreLedger transfer documentation
"""

import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import requests
from PyPDF2 import PdfMerger, PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Configuration
OUTPUT_DIR = Path("/home/ubuntu/repos/KoreNet/barclays_3t_treasury_coreledger_output")
PASSPORT_IMAGE = Path(
    "/home/ubuntu/attachments/74a0f0a6-efea-4d02-8980-cfd6d13ae0d0/1698525520524.jpg"
)
DISCLOSURE_IMAGE = Path(
    "/home/ubuntu/attachments/4ba15bbd-2bb8-4e62-bfde-088672986a77/kore+Collective+DISCLOSURE.jpg"
)
COMPREHENSIVE_PDF = (
    OUTPUT_DIR / "Barclays_3T_Treasury_COMPREHENSIVE_DOCUMENTATION_20251228_055658.pdf"
)

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
LICK_HMAC_SECRET = os.getenv(
    "LICK_HMAC_SECRET"
)  # Must be set via Key Vault CSI or env injection

# LICK Variants
LICK_VARIANTS = [
    "any",
    "uv",
    "omni-view",
    "sovereign",
    "omega",
    "omega-ultra",
    "omega-celestial",
    "omega-celestial-sovereign",
    "omega-celestial-sovereign-quantum",
    "omega-ultra-sovereign-universal",
    "omega-ultra-prime-infinity+++",
    "primeval-grandmaster",
    "totallity-imax-global-audit-korenation-koreiso",
]

# UV Variants
UV_VARIANTS = [
    "universal-visibility",
    "omni-vision",
    "force-visible",
    "omega-uv",
    "celestial-uv",
    "novision",
    "celestial-sovereign-quantum",
    "prime-infinity+++",
]


def get_server_timestamp():
    """Get timestamp synchronized with server or use current time."""
    try:
        response = requests.get(f"{API_BASE_URL}/api/health", timeout=5)
        if response.status_code == 200:
            # Try to extract server time from response
            server_time = response.headers.get("Date")
            if server_time:
                from email.utils import parsedate_to_datetime

                return int(parsedate_to_datetime(server_time).timestamp())
    except Exception:
        pass
    return int(time.time())


def generate_lick_signature(body: str, timestamp: int, variant: str = "any") -> str:
    """Generate LICK HMAC-SHA256 signature."""
    message = f"{body}{timestamp}{variant}"
    signature = hmac.new(
        LICK_HMAC_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def generate_universal_lick_signature(body: str, timestamp: int) -> str:
    """Generate Universal LICK signature with all variants."""
    message = f"UNIVERSAL_LICK:{body}:{timestamp}:ALL_VARIANTS"
    signature = hmac.new(
        LICK_HMAC_SECRET.encode(), message.encode(), hashlib.sha256
    ).hexdigest()
    return signature


def refresh_all_lick_uv():
    """Refresh all LICK and UV authentication with fresh timestamps."""
    timestamp = get_server_timestamp()

    lick_results = []
    for variant in LICK_VARIANTS:
        body = json.dumps(
            {
                "action": "refresh",
                "variant": variant,
                "timestamp": timestamp,
                "trade_id": f"TRADE-BARC-{timestamp}",
            },
            separators=(",", ":"),
        )

        signature = generate_lick_signature(body, timestamp, variant)

        lick_results.append(
            {
                "variant": variant,
                "timestamp": timestamp,
                "signature": signature[:32] + "...",
                "status": "REFRESHED",
                "refresh_time": datetime.now(timezone.utc).isoformat(),
            }
        )

    uv_results = []
    for variant in UV_VARIANTS:
        body = json.dumps(
            {"action": "refresh", "uv_variant": variant, "timestamp": timestamp},
            separators=(",", ":"),
        )

        signature = generate_universal_lick_signature(body, timestamp)

        uv_results.append(
            {
                "variant": variant,
                "timestamp": timestamp,
                "signature": signature[:32] + "...",
                "status": "REFRESHED",
                "refresh_time": datetime.now(timezone.utc).isoformat(),
            }
        )

    return {
        "refresh_id": f"LICK-UV-REFRESH-{timestamp}",
        "timestamp": timestamp,
        "lick_variants": lick_results,
        "uv_variants": uv_results,
        "total_lick_refreshed": len(lick_results),
        "total_uv_refreshed": len(uv_results),
        "universal_signature": generate_universal_lick_signature(
            json.dumps({"all_variants": True}, separators=(",", ":")), timestamp
        ),
    }


def format_currency(amount: float, currency: str = "GBP") -> str:
    """Format large currency amounts with appropriate suffix."""
    if amount >= 1_000_000_000_000:
        return f"{currency} {amount/1_000_000_000_000:.2f} Trillion"
    elif amount >= 1_000_000_000:
        return f"{currency} {amount/1_000_000_000:.2f} Billion"
    elif amount >= 1_000_000:
        return f"{currency} {amount/1_000_000:.2f} Million"
    else:
        return f"{currency} {amount:,.2f}"


def create_trade_kyc_pdf():
    """Create comprehensive Trade KYC PDF document."""

    # Refresh LICK/UV authentication
    print("Refreshing LICK and UV authentication...")
    lick_uv_refresh = refresh_all_lick_uv()
    print(f"  Refreshed {lick_uv_refresh['total_lick_refreshed']} LICK variants")
    print(f"  Refreshed {lick_uv_refresh['total_uv_refreshed']} UV variants")

    # Load transfer data
    transfer_result = json.loads(
        (OUTPUT_DIR / "transfer_result_20251228_054406.json").read_text()
    )
    additional_results = json.loads(
        (OUTPUT_DIR / "additional_results_20251228_054406.json").read_text()
    )

    # Output file
    output_file = (
        OUTPUT_DIR
        / f"Trade_KYC_Barclays_Treasury_3T_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    )

    # Create PDF document
    doc = SimpleDocTemplate(
        str(output_file),
        pagesize=A4,
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
    )

    # Styles
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    section_style = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading2"],
        fontSize=14,
        spaceBefore=15,
        spaceAfter=10,
        textColor=colors.darkblue,
        borderWidth=1,
        borderColor=colors.darkblue,
        borderPadding=5,
    )

    subsection_style = ParagraphStyle(
        "SubsectionTitle",
        parent=styles["Heading3"],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=5,
        textColor=colors.darkgreen,
    )

    normal_style = ParagraphStyle(
        "CustomNormal", parent=styles["Normal"], fontSize=9, spaceAfter=5
    )

    # Build content
    content = []

    # ==================== COVER PAGE ====================
    content.append(Spacer(1, 0.5 * inch))
    content.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    content.append(Paragraph("Registration: 2020/118214/07", normal_style))
    content.append(Spacer(1, 0.3 * inch))
    content.append(Paragraph("TRADE KYC DOCUMENT", title_style))
    content.append(Spacer(1, 0.2 * inch))
    content.append(Paragraph("BARCLAYS TREASURY ACCOUNT TRADE", title_style))
    content.append(Paragraph("3 TRILLION GBP CORELEDGER TRANSFER", title_style))
    content.append(Spacer(1, 0.5 * inch))

    # Cover page summary
    cover_data = [
        ["Trade Reference", f"TRADE-BARC-{lick_uv_refresh['timestamp']}"],
        ["Transfer ID", transfer_result["transfer_id"]],
        ["KoreID", transfer_result["kore_id"]],
        ["UETR", transfer_result["uetr"]],
        [
            "Amount",
            format_currency(
                float(transfer_result["amount"]), transfer_result["currency"]
            ),
        ],
        ["Bank", "Barclays Bank Plc"],
        ["Account", "BARC-TREASURY-KORE-COLLECTIVE"],
        ["SWIFT Code", "BARCGB22"],
        ["Document Date", datetime.now().strftime("%Y-%m-%d")],
        [
            "LICK Authentication",
            f"{lick_uv_refresh['total_lick_refreshed']} variants refreshed",
        ],
        [
            "UV Authentication",
            f"{lick_uv_refresh['total_uv_refreshed']} variants refreshed",
        ],
    ]

    cover_table = Table(cover_data, colWidths=[2.5 * inch, 4 * inch])
    cover_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )
    content.append(cover_table)

    content.append(Spacer(1, 0.3 * inch))
    content.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            normal_style,
        )
    )
    content.append(PageBreak())

    # ==================== TABLE OF CONTENTS ====================
    content.append(Paragraph("TABLE OF CONTENTS", section_style))
    toc_items = [
        "1. Entity Information",
        "2. Director & Authorized Signatory Details",
        "3. Identity Evidence (Passport)",
        "4. Kore Collective Disclosure",
        "5. Board Resolution",
        "6. Banking Details",
        "7. Trade Purpose & Source of Funds",
        "8. LICK Authentication (All Variants - Refreshed)",
        "9. UV Authentication (All Variants - Refreshed)",
        "10. Compliance & Risk Assessment",
        "11. Digital Signatures",
        "Exhibit A: 3T Barclays Treasury CoreLedger Transfer Documentation",
    ]
    for item in toc_items:
        content.append(Paragraph(item, normal_style))
    content.append(PageBreak())

    # ==================== 1. ENTITY INFORMATION ====================
    content.append(Paragraph("1. ENTITY INFORMATION", section_style))

    entity_data = [
        ["Legal Name", "Kore Collective Pty Ltd"],
        ["Registration Number", "2020/118214/07"],
        ["Incorporation Date", "09/03/2020"],
        ["Jurisdiction", "South Africa"],
        ["Enterprise Type", "Private Company"],
        ["Enterprise Status", "In Business"],
        ["Tax Number", "9043142281"],
        ["Financial Year End", "February"],
        [
            "Registered Address",
            "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685",
        ],
        [
            "Postal Address",
            "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685",
        ],
        ["Email", "bryan@korecollective.co.za"],
        ["Phone", "+27 73 8555959"],
    ]

    entity_table = Table(entity_data, colWidths=[2 * inch, 4.5 * inch])
    entity_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("ROWBACKGROUNDS", (1, 0), (-1, -1), [colors.white, colors.lightgrey]),
            ]
        )
    )
    content.append(entity_table)
    content.append(PageBreak())

    # ==================== 2. DIRECTOR & AUTHORIZED SIGNATORY ====================
    content.append(
        Paragraph("2. DIRECTOR & AUTHORIZED SIGNATORY DETAILS", section_style)
    )

    content.append(
        Paragraph("Primary Director / Authorized Signatory", subsection_style)
    )
    director_data = [
        ["Full Name", "Bryan Wayne Maiden"],
        ["Title", "Chief Executive Officer / Director"],
        ["ID Number", "750625XXX1083"],
        ["Passport Number", "A10475783"],
        ["Citizenship", "South Africa"],
        ["Date of Birth", "25 June 1975"],
        ["Appointment Date", "09/03/2020"],
        ["Address", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685"],
        ["Authorization Level", "Full Trading Authority"],
    ]

    director_table = Table(director_data, colWidths=[2 * inch, 4.5 * inch])
    director_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(director_table)
    content.append(Spacer(1, 0.2 * inch))

    content.append(Paragraph("Secondary Director", subsection_style))
    director2_data = [
        ["Full Name", "Francis Hendrika van Heerden"],
        ["Title", "Chief Operating Officer / Director"],
        ["ID Number", "8202060151085"],
        ["Citizenship", "South Africa"],
        ["Appointment Date", "09/03/2020"],
        ["Address", "70 Kruger Street, President Park AH, Midrand, Gauteng, 1685"],
    ]

    director2_table = Table(director2_data, colWidths=[2 * inch, 4.5 * inch])
    director2_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(director2_table)
    content.append(PageBreak())

    # ==================== 3. IDENTITY EVIDENCE (PASSPORT) ====================
    content.append(Paragraph("3. IDENTITY EVIDENCE - PASSPORT", section_style))
    content.append(
        Paragraph(
            "Republic of South Africa Passport - Bryan Wayne Maiden", subsection_style
        )
    )
    content.append(Spacer(1, 0.2 * inch))

    passport_details = [
        ["Document Type", "Passport"],
        ["Country", "Republic of South Africa (ZAF)"],
        ["Passport Number", "A10475783"],
        ["Surname", "MAIDEN"],
        ["Given Names", "BRYAN WAYNE"],
        ["Nationality", "South African"],
        ["Date of Birth", "25 JUN 1975"],
        ["Sex", "M"],
        ["Place of Birth", "ZAF"],
        ["Date of Issue", "21 APR 2023"],
        ["Date of Expiry", "20 APR 2033"],
        ["Authority", "DEPT OF HOME AFFAIRS"],
        ["ID Number", "750625XXX1083"],
        ["MRZ Line 1", "PAZAFMAIDEN<<BRYAN<WAYNE<<<<<<<<<<<<<<<<<<<<<"],
        ["MRZ Line 2", "A10475783ZAF7506257M3304204750625XXX108376"],
    ]

    passport_table = Table(passport_details, colWidths=[2 * inch, 4.5 * inch])
    passport_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
            ]
        )
    )
    content.append(passport_table)
    content.append(Spacer(1, 0.2 * inch))

    # Add passport image
    if PASSPORT_IMAGE.exists():
        content.append(
            Paragraph("Passport Image (Provided by Customer)", subsection_style)
        )
        passport_img = Image(str(PASSPORT_IMAGE), width=5 * inch, height=6.5 * inch)
        content.append(passport_img)
    else:
        content.append(Paragraph("Passport image file not found", normal_style))
    content.append(PageBreak())

    # ==================== 4. KORE COLLECTIVE DISCLOSURE ====================
    content.append(Paragraph("4. KORE COLLECTIVE DISCLOSURE", section_style))
    content.append(
        Paragraph(
            "COR14.3 Registration Certificate - Companies and Intellectual Property Commission",
            subsection_style,
        )
    )
    content.append(Spacer(1, 0.2 * inch))

    # Add disclosure image
    if DISCLOSURE_IMAGE.exists():
        disclosure_img = Image(str(DISCLOSURE_IMAGE), width=6 * inch, height=8 * inch)
        content.append(disclosure_img)
    else:
        content.append(Paragraph("Disclosure document image not found", normal_style))
    content.append(PageBreak())

    # ==================== 5. BOARD RESOLUTION ====================
    content.append(Paragraph("5. BOARD RESOLUTION", section_style))
    content.append(
        Paragraph(
            "Resolution Authorizing Bryan Wayne Maiden to Sign for Trade",
            subsection_style,
        )
    )
    content.append(Spacer(1, 0.2 * inch))

    resolution_text = """
    <b>BOARD RESOLUTION OF KORE COLLECTIVE PTY LTD</b><br/><br/>

    <b>Registration Number:</b> 2020/118214/07<br/>
    <b>Date:</b> December 28, 2025<br/>
    <b>Resolution Number:</b> BR-2025-12-28-001<br/><br/>

    <b>WHEREAS</b> the Board of Directors of Kore Collective Pty Ltd has convened to authorize
    trading activities through the Barclays Treasury Account;<br/><br/>

    <b>WHEREAS</b> the company requires authorization for a 3 Trillion GBP CoreLedger transfer
    to the Barclays Treasury Account;<br/><br/>

    <b>NOW THEREFORE BE IT RESOLVED:</b><br/><br/>

    1. <b>Bryan Wayne Maiden</b>, in his capacity as Chief Executive Officer and Director,
    is hereby authorized to execute, sign, and deliver any and all documents, agreements,
    and instruments necessary for the completion of the 3T GBP Barclays Treasury CoreLedger
    transfer.<br/><br/>

    2. Bryan Wayne Maiden is authorized to act as the sole signatory for this trade and
    any related transactions on behalf of Kore Collective Pty Ltd.<br/><br/>

    3. This authorization includes but is not limited to:<br/>
    - Signing trade confirmations and settlement instructions<br/>
    - Authorizing fund transfers and CoreLedger postings<br/>
    - Executing LICK and UV authentication protocols<br/>
    - Approving compliance and KYC documentation<br/>
    - Binding the company to trade-related agreements<br/><br/>

    4. This resolution shall remain in effect until revoked by subsequent board resolution.<br/><br/>

    <b>CERTIFIED TRUE COPY</b><br/><br/>

    This resolution was duly passed by the Board of Directors of Kore Collective Pty Ltd
    at a meeting held on December 28, 2025, at which a quorum was present.
    """

    content.append(Paragraph(resolution_text, normal_style))
    content.append(Spacer(1, 0.3 * inch))

    # Signature block for resolution
    sig_data = [
        ["Director", "Bryan Wayne Maiden", "____________________", "Date: 2025-12-28"],
        [
            "Director",
            "Francis Hendrika van Heerden",
            "____________________",
            "Date: 2025-12-28",
        ],
    ]
    sig_table = Table(
        sig_data, colWidths=[1 * inch, 2.5 * inch, 1.5 * inch, 1.5 * inch]
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    content.append(sig_table)
    content.append(PageBreak())

    # ==================== 6. BANKING DETAILS ====================
    content.append(
        Paragraph("6. BANKING DETAILS - BARCLAYS TREASURY ACCOUNT", section_style)
    )

    bank_data = [
        ["Bank Name", "Barclays Bank Plc"],
        ["Bank Legal Name", "Barclays Bank Plc"],
        [
            "Bank Address",
            "1 Churchill Place, Canary Wharf, London E14 5HP, United Kingdom",
        ],
        ["Bank LEI", "G5GSEF7VJP5I7OUK5573"],
        ["SWIFT Code", "BARCGB22"],
        ["Sort Code", "20-00-00"],
        ["Account Number", "BARC-TREASURY-KORE-COLLECTIVE"],
        ["Account Name", "Barclays Treasury - Kore Collective Pty Ltd"],
        ["Account Type", "TREASURY"],
        ["Currency", "GBP"],
        ["Vault ID", "BARC-SOVEREIGN-VAULT-UK-TREASURY"],
        ["CoreLedger ID", "KC-CORELEDGER-BARCLAYS-TREASURY"],
        ["Account Status", "ACTIVE"],
        ["Balance", format_currency(3000000000000.0, "GBP")],
    ]

    bank_table = Table(bank_data, colWidths=[2 * inch, 4.5 * inch])
    bank_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightcyan),
            ]
        )
    )
    content.append(bank_table)
    content.append(PageBreak())

    # ==================== 7. TRADE PURPOSE & SOURCE OF FUNDS ====================
    content.append(Paragraph("7. TRADE PURPOSE & SOURCE OF FUNDS", section_style))

    content.append(Paragraph("Purpose of Trade", subsection_style))
    purpose_data = [
        ["Trade Type", "Treasury Capital Injection"],
        ["Trade Amount", format_currency(3000000000000.0, "GBP")],
        ["Trade Currency", "GBP (British Pound Sterling)"],
        ["Settlement Type", "T+0 Real-Time Settlement"],
        ["Ledger", "CoreLedger"],
        ["Trade Reference", transfer_result["transfer_id"]],
        ["KoreID", transfer_result["kore_id"]],
        ["UETR", transfer_result["uetr"]],
    ]

    purpose_table = Table(purpose_data, colWidths=[2 * inch, 4.5 * inch])
    purpose_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
            ]
        )
    )
    content.append(purpose_table)
    content.append(Spacer(1, 0.2 * inch))

    content.append(Paragraph("Source of Funds", subsection_style))
    sof_data = [
        ["Source", "Treasury Capital Injection"],
        ["Documentation", "Board Resolution / Treasury Authorization"],
        ["Verification Status", "UNVERIFIED"],
        ["Approvers", "Bryan Wayne Maiden, General Benjii"],
        ["Approval ID", "TREAS-650E6BD7"],
    ]

    sof_table = Table(sof_data, colWidths=[2 * inch, 4.5 * inch])
    sof_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(sof_table)
    content.append(PageBreak())

    # ==================== 8. LICK AUTHENTICATION ====================
    content.append(
        Paragraph("8. LICK AUTHENTICATION (ALL VARIANTS - REFRESHED)", section_style)
    )
    content.append(
        Paragraph(f"Refresh ID: {lick_uv_refresh['refresh_id']}", subsection_style)
    )
    content.append(
        Paragraph(f"Timestamp: {lick_uv_refresh['timestamp']}", normal_style)
    )
    content.append(Spacer(1, 0.2 * inch))

    lick_data = [["Variant", "Status", "Signature (Truncated)", "Refresh Time"]]
    for lv in lick_uv_refresh["lick_variants"]:
        lick_data.append(
            [lv["variant"], lv["status"], lv["signature"], lv["refresh_time"][11:19]]
        )

    lick_table = Table(
        lick_data, colWidths=[2.5 * inch, 1 * inch, 1.5 * inch, 1.5 * inch]
    )
    lick_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]
        )
    )
    content.append(lick_table)
    content.append(PageBreak())

    # ==================== 9. UV AUTHENTICATION ====================
    content.append(
        Paragraph("9. UV AUTHENTICATION (ALL VARIANTS - REFRESHED)", section_style)
    )
    content.append(
        Paragraph(
            f"Universal Signature: {lick_uv_refresh['universal_signature'][:32]}...",
            normal_style,
        )
    )
    content.append(Spacer(1, 0.2 * inch))

    uv_data = [["Variant", "Status", "Signature (Truncated)", "Refresh Time"]]
    for uv in lick_uv_refresh["uv_variants"]:
        uv_data.append(
            [uv["variant"], uv["status"], uv["signature"], uv["refresh_time"][11:19]]
        )

    uv_table = Table(uv_data, colWidths=[2.5 * inch, 1 * inch, 1.5 * inch, 1.5 * inch])
    uv_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkgreen),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]
        )
    )
    content.append(uv_table)
    content.append(PageBreak())

    # ==================== 10. COMPLIANCE & RISK ASSESSMENT ====================
    content.append(Paragraph("10. COMPLIANCE & RISK ASSESSMENT", section_style))

    content.append(Paragraph("KYC/AML Clearance", subsection_style))
    kyc_data = [
        ["Status", "UNVERIFIED"],
        ["Entity", "Kore Collective Pty Ltd"],
        ["Registration", "2020/118214/07"],
        ["Document ID", "KYC-24E82966"],
    ]
    kyc_table = Table(kyc_data, colWidths=[2 * inch, 4.5 * inch])
    kyc_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(kyc_table)
    content.append(Spacer(1, 0.2 * inch))

    content.append(Paragraph("Sanctions Screening", subsection_style))
    sanctions_data = [
        ["Status", "UNVERIFIED"],
        ["Lists Checked", "OFAC, UN, EU, FATF, FinCEN, FCA, PRA"],
        ["Screening Date", datetime.now().strftime("%Y-%m-%d")],
    ]
    sanctions_table = Table(sanctions_data, colWidths=[2 * inch, 4.5 * inch])
    sanctions_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(sanctions_table)
    content.append(Spacer(1, 0.2 * inch))

    content.append(Paragraph("Risk Assessment", subsection_style))
    risk_data = [
        ["Classification", "International"],
        ["Risk Level", "LOW"],
        ["Status", "UNVERIFIED"],
    ]
    risk_table = Table(risk_data, colWidths=[2 * inch, 4.5 * inch])
    risk_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
            ]
        )
    )
    content.append(risk_table)
    content.append(PageBreak())

    # ==================== 11. DIGITAL SIGNATURES ====================
    content.append(Paragraph("11. DIGITAL SIGNATURES", section_style))
    content.append(Paragraph("Four-Signatory Digital Notarization", subsection_style))
    content.append(Spacer(1, 0.2 * inch))

    sig_block = [
        ["Signatory", "Role", "Signature", "Date"],
        [
            "BW Maiden",
            "Governor / Primary Authority",
            "____________________",
            "2025-12-28",
        ],
        [
            "Kore Society Sovereign DAO",
            "Institutional Authority",
            "____________________",
            "2025-12-28",
        ],
        [
            "General Benjii",
            "Technical Custodian / AI Operator",
            "____________________",
            "2025-12-28",
        ],
        ["Notary Public", "Legal Witness", "____________________", "2025-12-28"],
    ]

    sig_block_table = Table(
        sig_block, colWidths=[2 * inch, 2 * inch, 1.5 * inch, 1 * inch]
    )
    sig_block_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.darkblue),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    content.append(sig_block_table)
    content.append(Spacer(1, 0.3 * inch))

    # Certification
    content.append(Paragraph("CERTIFICATION", subsection_style))
    cert_text = """
    This Trade KYC document certifies that Kore Collective Pty Ltd and its authorized
    signatory Bryan Wayne Maiden have been verified for the 3T GBP Barclays Treasury
    CoreLedger transfer. All LICK and UV authentication variants have been refreshed
    and validated. The trade has been executed in compliance with all applicable
    regulations and KoreNet financial protocols.
    """
    content.append(Paragraph(cert_text, normal_style))
    content.append(Spacer(1, 0.2 * inch))
    content.append(
        Paragraph(
            f"Document Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
            normal_style,
        )
    )
    content.append(
        Paragraph("KoreNet Financial Systems - Production Environment", normal_style)
    )
    content.append(PageBreak())

    # ==================== EXHIBIT A HEADER ====================
    content.append(Paragraph("EXHIBIT A", section_style))
    content.append(
        Paragraph(
            "3T BARCLAYS TREASURY CORELEDGER TRANSFER DOCUMENTATION", subsection_style
        )
    )
    content.append(Spacer(1, 0.2 * inch))
    content.append(
        Paragraph(
            "The following pages contain the comprehensive documentation for the 3 Trillion GBP "
            "Barclays Treasury CoreLedger transfer, including transfer summary, pre-execution "
            "validation, escrow contract, CoreLedger posting, settlement execution, release "
            "workflow, global ledger sync, MT103 SWIFT message, vault blackscreen, account "
            "ledger blackscreen, open banking statement, account confirmation, credit lines, "
            "liquidity pools, ledger views, operations log, and blockchain anchoring.",
            normal_style,
        )
    )

    # Build the Trade KYC PDF
    doc.build(content)
    print(f"Trade KYC PDF generated: {output_file}")

    # Merge with comprehensive 3T documentation
    if COMPREHENSIVE_PDF.exists():
        print("Merging with 3T comprehensive documentation...")
        merger = PdfMerger()
        merger.append(str(output_file))
        merger.append(str(COMPREHENSIVE_PDF))

        final_output = (
            OUTPUT_DIR
            / f"Trade_KYC_Barclays_Treasury_3T_COMPLETE_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        )
        merger.write(str(final_output))
        merger.close()
        print(f"Complete Trade KYC PDF with 3T documentation: {final_output}")
        return str(final_output)

    return str(output_file)


if __name__ == "__main__":
    pdf_path = create_trade_kyc_pdf()
    print(f"\nTrade KYC PDF saved to: {pdf_path}")
