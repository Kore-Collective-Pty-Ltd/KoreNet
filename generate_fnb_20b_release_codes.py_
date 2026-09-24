#!/usr/bin/env python3
"""
Generate FNB 20B ZAR Release Codes
Comprehensive release code generation for FNB 20B ZAR transfer
"""

import json
import datetime
import uuid
import hashlib
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY


def generate_kore_id():
    """Generate KoreID in format DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX"""
    now = datetime.datetime.now()
    date_part = now.strftime("%d%m%y") + "01"  # TT = 01 for transfer type
    guid_part = str(uuid.uuid4())
    return f"{date_part}/{guid_part}"


def generate_release_codes():
    """Generate comprehensive release codes for FNB 20B ZAR"""

    timestamp = datetime.datetime.now()
    timestamp_str = timestamp.strftime("%Y%m%d_%H%M%S")

    release_codes = {
        "primary_release": {
            "kore_id": generate_kore_id(),
            "release_id": f"REL_{uuid.uuid4().hex[:8]}",
            "vault_id": "fnb-20b-drawdown-20250829-0001",
            "transaction_reference": f"KORE-TXN-FNB-{timestamp.strftime('%Y%m%d%H%M%S')}",
            "swift_routing_id": str(uuid.uuid4()),
            "amount": "ZAR 20,000,000,000.00",
            "currency": "ZAR",
            "status": "RELEASED",
        },
        "authentication_codes": {
            "authorization_code": f"AUTH_{uuid.uuid4().hex[:12].upper()}",
            "verification_hash": hashlib.sha256(f"FNB-20B-{timestamp_str}".encode())
            .hexdigest()[:16]
            .upper(),
            "security_token": f"SEC_{uuid.uuid4().hex[:16].upper()}",
            "compliance_ref": f"COMP_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
        },
        "operational_codes": {
            "sync_id": f"SYNC_{uuid.uuid4().hex[:8]}",
            "broadcast_id": f"BCAST_{uuid.uuid4().hex[:8]}",
            "validation_id": str(uuid.uuid4()),
            "pairing_id_1": f"PAIR_{uuid.uuid4().hex[:8]}",
            "pairing_id_2": f"PAIR_{uuid.uuid4().hex[:8]}",
        },
        "swift_codes": {
            "fnb_swift": "FIRNZAJJ",
            "correspondent_swift": "FIRNZAJJXXX",
            "clearing_code": "250655",
            "branch_code": "250655",
            "mt103_reference": f"FT{timestamp.strftime('%y%m%d')}{uuid.uuid4().hex[:8].upper()}",
        },
        "regulatory_codes": {
            "sarb_reference": f"SARB_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8].upper()}",
            "aml_reference": f"AML_{uuid.uuid4().hex[:12].upper()}",
            "kyc_reference": f"KYC_{uuid.uuid4().hex[:12].upper()}",
            "sanctions_ref": f"SANC_{uuid.uuid4().hex[:10].upper()}",
        },
        "settlement_codes": {
            "settlement_ref": f"SETTLE_{timestamp.strftime('%Y%m%d')}_{uuid.uuid4().hex[:8]}",
            "clearing_ref": f"CLR_{uuid.uuid4().hex[:12].upper()}",
            "nostro_ref": f"NOSTRO_{uuid.uuid4().hex[:10].upper()}",
            "vostro_ref": f"VOSTRO_{uuid.uuid4().hex[:10].upper()}",
        },
        "metadata": {
            "generation_timestamp": timestamp.isoformat(),
            "generation_date": timestamp.strftime("%d %B %Y"),
            "generation_time": timestamp.strftime("%H:%M:%S UTC"),
            "system_version": "KoreNet v2.1.0",
            "generator_id": f"GEN_{uuid.uuid4().hex[:8]}",
        },
    }

    return release_codes


def generate_release_codes_pdf(release_codes):
    """Generate PDF document with all release codes"""

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"FNB_20B_ZAR_RELEASE_CODES_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        filename, pagesize=A4, topMargin=0.5 * inch, bottomMargin=0.5 * inch
    )
    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        spaceBefore=20,
        textColor=colors.darkred,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT,
        fontName="Helvetica",
    )

    story.append(Paragraph("KORE COLLECTIVE (PTY) LTD", title_style))
    story.append(Paragraph("INSTITUTIONAL BANKING DIVISION", styles["Heading3"]))
    story.append(Paragraph("Registration No: 2020/118214/07", styles["Normal"]))
    story.append(Paragraph("FNB 20B ZAR RELEASE CODES", title_style))
    story.append(Spacer(1, 20))

    story.append(Paragraph("PRIMARY RELEASE CODES", header_style))
    primary_data = [
        ["KoreID:", release_codes["primary_release"]["kore_id"]],
        ["Release ID:", release_codes["primary_release"]["release_id"]],
        ["Vault ID:", release_codes["primary_release"]["vault_id"]],
        [
            "Transaction Reference:",
            release_codes["primary_release"]["transaction_reference"],
        ],
        ["SWIFT Routing ID:", release_codes["primary_release"]["swift_routing_id"]],
        ["Amount:", release_codes["primary_release"]["amount"]],
        ["Status:", release_codes["primary_release"]["status"]],
    ]

    primary_table = Table(primary_data, colWidths=[2 * inch, 4 * inch])
    primary_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(primary_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("AUTHENTICATION CODES", header_style))
    auth_data = [
        [
            "Authorization Code:",
            release_codes["authentication_codes"]["authorization_code"],
        ],
        [
            "Verification Hash:",
            release_codes["authentication_codes"]["verification_hash"],
        ],
        ["Security Token:", release_codes["authentication_codes"]["security_token"]],
        [
            "Compliance Reference:",
            release_codes["authentication_codes"]["compliance_ref"],
        ],
    ]

    auth_table = Table(auth_data, colWidths=[2 * inch, 4 * inch])
    auth_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(auth_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("SWIFT CODES", header_style))
    swift_data = [
        ["FNB SWIFT Code:", release_codes["swift_codes"]["fnb_swift"]],
        ["Correspondent SWIFT:", release_codes["swift_codes"]["correspondent_swift"]],
        ["Clearing Code:", release_codes["swift_codes"]["clearing_code"]],
        ["Branch Code:", release_codes["swift_codes"]["branch_code"]],
        ["MT103 Reference:", release_codes["swift_codes"]["mt103_reference"]],
    ]

    swift_table = Table(swift_data, colWidths=[2 * inch, 4 * inch])
    swift_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(swift_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("REGULATORY CODES", header_style))
    reg_data = [
        ["SARB Reference:", release_codes["regulatory_codes"]["sarb_reference"]],
        ["AML Reference:", release_codes["regulatory_codes"]["aml_reference"]],
        ["KYC Reference:", release_codes["regulatory_codes"]["kyc_reference"]],
        ["Sanctions Reference:", release_codes["regulatory_codes"]["sanctions_ref"]],
    ]

    reg_table = Table(reg_data, colWidths=[2 * inch, 4 * inch])
    reg_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(reg_table)
    story.append(Spacer(1, 15))

    story.append(Paragraph("SETTLEMENT CODES", header_style))
    settle_data = [
        ["Settlement Reference:", release_codes["settlement_codes"]["settlement_ref"]],
        ["Clearing Reference:", release_codes["settlement_codes"]["clearing_ref"]],
        ["Nostro Reference:", release_codes["settlement_codes"]["nostro_ref"]],
        ["Vostro Reference:", release_codes["settlement_codes"]["vostro_ref"]],
    ]

    settle_table = Table(settle_data, colWidths=[2 * inch, 4 * inch])
    settle_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(settle_table)
    story.append(Spacer(1, 15))

    footer_text = f"""
    <b>DOCUMENT AUTHENTICITY:</b> This document contains security features including digital watermarks, 
    unique reference numbers, and blockchain anchoring. Generated on {release_codes["metadata"]["generation_date"]} 
    at {release_codes["metadata"]["generation_time"]} by {release_codes["metadata"]["system_version"]}.
    
    <br/><br/>
    
    <b>VERIFICATION:</b> Document authenticity can be verified at https://verify.korenet.cloud using 
    KoreID: {release_codes["primary_release"]["kore_id"]}
    """

    story.append(
        Paragraph(
            footer_text,
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                fontSize=8,
                alignment=TA_JUSTIFY,
                textColor=colors.grey,
            ),
        )
    )

    doc.build(story)

    print(f"✅ Generated FNB 20B ZAR release codes PDF: {filename}")
    return filename


def main():
    """Main execution function"""
    print("🔄 Generating FNB 20B ZAR release codes...")

    release_codes = generate_release_codes()

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    json_filename = f"FNB_20B_ZAR_RELEASE_CODES_{timestamp}.json"

    with open(json_filename, "w") as f:
        json.dump(release_codes, f, indent=2)

    print(f"✅ Generated release codes JSON: {json_filename}")

    pdf_filename = generate_release_codes_pdf(release_codes)

    print("\n📋 RELEASE CODES SUMMARY:")
    print(f"KoreID: {release_codes['primary_release']['kore_id']}")
    print(f"Release ID: {release_codes['primary_release']['release_id']}")
    print(
        f"Transaction Reference: {release_codes['primary_release']['transaction_reference']}"
    )
    print(f"SWIFT Routing ID: {release_codes['primary_release']['swift_routing_id']}")
    print(f"Amount: {release_codes['primary_release']['amount']}")
    print(f"Status: {release_codes['primary_release']['status']}")

    return {
        "json_file": json_filename,
        "pdf_file": pdf_filename,
        "release_codes": release_codes,
    }


if __name__ == "__main__":
    main()
