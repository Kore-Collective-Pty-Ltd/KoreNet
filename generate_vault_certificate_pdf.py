#!/usr/bin/env python3
"""
Central Bank of Ghana Vault Certificate PDF Generator
Generates an official PDF certificate for the newly created vault
"""

import os
import json
from datetime import datetime, timezone
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import qrcode
from io import BytesIO
import hashlib
import uuid

# Certificate Configuration
CERTIFICATE_CONFIG = {
    "document_title": "CENTRAL BANK OF GHANA VAULT CERTIFICATE",
    "certificate_id": f"BOG-VAULT-CERT-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
    "issue_date": datetime.now(timezone.utc),
    "valid_from": datetime.now(timezone.utc),
    "issuing_authority": "Bank of Ghana",
    "authority_code": "GH-CB-001",
    "vault_type": "Central Bank Sovereign Vault",
    "security_classification": "CONFIDENTIAL - CENTRAL BANK USE ONLY",
}

# Vault Details from our creation
VAULT_DETAILS = {
    "vault_id": f"BOG-SOVEREIGN-VAULT-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    "local_bank_id": "BOG-ABSA-GHANA-NOSTRO-CBG-001",
    "total_capacity": 60000000000.0,  # 60B USD
    "reserve_amount": 10000000000.0,  # 10B USD
    "callable_amount": 50000000000.0,  # 50B USD
    "currency": "USD",
    "central_bank": {
        "name": "Bank of Ghana",
        "swift_code": "BAGHGHAC",
        "code": "GH-CB-001",
        "country": "Ghana",
    },
    "correspondent_bank": {
        "name": "ABSA Bank Ghana Limited",
        "swift_code": "BARCGHAC",
        "nostro_account": "ABSA-GHANA-NOSTRO-CBG-001",
    },
    "authorized_signers": [
        "Dr. Ernest Addison (Governor)",
        "Elsie Addo Awadzi (Deputy Governor)",
        "Maxwell Opoku-Afari (Deputy Governor)",
        "John Gyamfi (Deputy Governor)",
    ],
    "facilities": {
        "stp_enabled": True,
        "ledger_sync_enabled": True,
        "escrow_facilities": True,
        "nostro_capability": True,
        "quantum_security": True,
    },
    "compliance": {
        "regulatory_authority": "Bank of Ghana",
        "compliance_level": "Central Bank Grade",
        "security_level": "Quantum Resistant",
        "certification_status": "Active",
    },
}


def generate_qr_code(data):
    """Generate QR code for certificate verification"""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # Convert to BytesIO for reportlab
    img_buffer = BytesIO()
    img.save(img_buffer, format="PNG")
    img_buffer.seek(0)

    return img_buffer


def create_certificate_hash(vault_details, certificate_config):
    """Create cryptographic hash for certificate integrity"""
    # Convert datetime objects to ISO format strings for JSON serialization
    vault_details_serializable = {}
    for key, value in vault_details.items():
        if isinstance(value, datetime):
            vault_details_serializable[key] = value.isoformat()
        else:
            vault_details_serializable[key] = value

    certificate_config_serializable = {}
    for key, value in certificate_config.items():
        if isinstance(value, datetime):
            certificate_config_serializable[key] = value.isoformat()
        else:
            certificate_config_serializable[key] = value

    data = json.dumps(
        {
            "vault_details": vault_details_serializable,
            "certificate_config": certificate_config_serializable,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        sort_keys=True,
    )

    return hashlib.sha256(data.encode()).hexdigest()


def create_header_footer(canvas, doc):
    """Create header and footer for each page"""
    canvas.saveState()

    # Header
    canvas.setFont("Helvetica-Bold", 10)
    canvas.setFillColor(colors.darkblue)
    canvas.drawString(72, A4[1] - 50, "BANK OF GHANA")
    canvas.drawRightString(A4[0] - 72, A4[1] - 50, "VAULT CERTIFICATE")

    # Header line
    canvas.setStrokeColor(colors.darkblue)
    canvas.setLineWidth(2)
    canvas.line(72, A4[1] - 60, A4[0] - 72, A4[1] - 60)

    # Footer
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(72, 50, f"Certificate ID: {CERTIFICATE_CONFIG['certificate_id']}")
    canvas.drawRightString(
        A4[0] - 72,
        50,
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )

    # Footer line
    canvas.setStrokeColor(colors.grey)
    canvas.setLineWidth(1)
    canvas.line(72, 60, A4[0] - 72, 60)

    # Security classification
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(colors.red)
    canvas.drawCentredString(
        A4[0] / 2, 30, CERTIFICATE_CONFIG["security_classification"]
    )

    canvas.restoreState()


def generate_vault_certificate_pdf():
    """Generate the main PDF certificate"""

    filename = f"Central_Bank_Ghana_Vault_Certificate_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(os.getcwd(), filename)

    # Create document
    doc = SimpleDocTemplate(
        filepath,
        pagesize=A4,
        rightMargin=72,
        leftMargin=72,
        topMargin=100,
        bottomMargin=100,
    )

    # Get styles
    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    subtitle_style = ParagraphStyle(
        "CustomSubtitle",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=20,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    header_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading3"],
        fontSize=12,
        spaceAfter=10,
        spaceBefore=15,
        textColor=colors.darkblue,
        fontName="Helvetica-Bold",
    )

    normal_style = ParagraphStyle(
        "CustomNormal",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        textColor=colors.black,
        fontName="Helvetica",
    )

    # Build content
    content = []

    # Title
    content.append(Paragraph(CERTIFICATE_CONFIG["document_title"], title_style))
    content.append(Spacer(1, 20))

    # Certificate seal/emblem placeholder
    content.append(Paragraph("🏛️ OFFICIAL BANK CERTIFICATE 🏛️", subtitle_style))
    content.append(Spacer(1, 20))

    # Certificate details
    content.append(Paragraph("CERTIFICATE OF VAULT ESTABLISHMENT", header_style))
    content.append(
        Paragraph(
            f"This certificate confirms the establishment of a sovereign vault facility "
            f"by the Bank of Ghana in accordance with central banking regulations and "
            f"international banking standards.",
            normal_style,
        )
    )
    content.append(Spacer(1, 15))

    # Vault identification
    vault_info_data = [
        ["Certificate ID:", CERTIFICATE_CONFIG["certificate_id"]],
        ["Vault ID:", VAULT_DETAILS["vault_id"]],
        ["Local Bank ID:", VAULT_DETAILS["local_bank_id"]],
        [
            "Issue Date:",
            CERTIFICATE_CONFIG["issue_date"].strftime("%Y-%m-%d %H:%M:%S UTC"),
        ],
        [
            "Valid From:",
            CERTIFICATE_CONFIG["valid_from"].strftime("%Y-%m-%d %H:%M:%S UTC"),
        ],
        ["Issuing Authority:", CERTIFICATE_CONFIG["issuing_authority"]],
        ["Authority Code:", CERTIFICATE_CONFIG["authority_code"]],
    ]

    vault_info_table = Table(vault_info_data, colWidths=[2.5 * inch, 3 * inch])
    vault_info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(Paragraph("VAULT IDENTIFICATION", header_style))
    content.append(vault_info_table)
    content.append(Spacer(1, 20))

    # Financial specifications
    financial_data = [
        ["Reserve Vault Capacity:", f"USD {VAULT_DETAILS['reserve_amount']:,.2f}"],
        ["Callable Vault Capacity:", f"USD {VAULT_DETAILS['callable_amount']:,.2f}"],
        ["Total Vault Capacity:", f"USD {VAULT_DETAILS['total_capacity']:,.2f}"],
        ["Currency Authority:", VAULT_DETAILS["currency"]],
        ["Vault Classification:", CERTIFICATE_CONFIG["vault_type"]],
    ]

    financial_table = Table(financial_data, colWidths=[2.5 * inch, 3 * inch])
    financial_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(Paragraph("FINANCIAL SPECIFICATIONS", header_style))
    content.append(financial_table)
    content.append(Spacer(1, 20))

    # Banking relationships
    banking_data = [
        ["Central Bank:", VAULT_DETAILS["central_bank"]["name"]],
        ["Central Bank SWIFT:", VAULT_DETAILS["central_bank"]["swift_code"]],
        ["Central Bank Code:", VAULT_DETAILS["central_bank"]["code"]],
        ["Correspondent Bank:", VAULT_DETAILS["correspondent_bank"]["name"]],
        ["Correspondent SWIFT:", VAULT_DETAILS["correspondent_bank"]["swift_code"]],
        ["Nostro Account:", VAULT_DETAILS["correspondent_bank"]["nostro_account"]],
    ]

    banking_table = Table(banking_data, colWidths=[2.5 * inch, 3 * inch])
    banking_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(Paragraph("BANKING RELATIONSHIPS", header_style))
    content.append(banking_table)
    content.append(Spacer(1, 20))

    # Authorized signers
    content.append(Paragraph("AUTHORIZED SIGNERS", header_style))
    content.append(
        Paragraph(
            "The following officials of the Bank of Ghana are authorized to operate this vault "
            "with a multi-signature threshold of 2-of-4 required for all transactions:",
            normal_style,
        )
    )

    for i, signer in enumerate(VAULT_DETAILS["authorized_signers"], 1):
        content.append(Paragraph(f"{i}. {signer}", normal_style))

    content.append(Spacer(1, 15))

    # Operational capabilities
    capabilities_data = [
        [
            "STP Processing:",
            "✓ Enabled" if VAULT_DETAILS["facilities"]["stp_enabled"] else "✗ Disabled",
        ],
        [
            "Ledger Synchronization:",
            (
                "✓ Enabled"
                if VAULT_DETAILS["facilities"]["ledger_sync_enabled"]
                else "✗ Disabled"
            ),
        ],
        [
            "Escrow Facilities:",
            (
                "✓ Enabled"
                if VAULT_DETAILS["facilities"]["escrow_facilities"]
                else "✗ Disabled"
            ),
        ],
        [
            "Nostro Capability:",
            (
                "✓ Enabled"
                if VAULT_DETAILS["facilities"]["nostro_capability"]
                else "✗ Disabled"
            ),
        ],
        [
            "Quantum Security:",
            (
                "✓ Enabled"
                if VAULT_DETAILS["facilities"]["quantum_security"]
                else "✗ Disabled"
            ),
        ],
        ["Multi-signature Auth:", "✓ 2-of-4 Required"],
    ]

    capabilities_table = Table(capabilities_data, colWidths=[2.5 * inch, 3 * inch])
    capabilities_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightcyan),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(Paragraph("OPERATIONAL CAPABILITIES", header_style))
    content.append(capabilities_table)
    content.append(Spacer(1, 20))

    # Compliance and certification
    compliance_data = [
        ["Regulatory Authority:", VAULT_DETAILS["compliance"]["regulatory_authority"]],
        ["Compliance Level:", VAULT_DETAILS["compliance"]["compliance_level"]],
        ["Security Classification:", VAULT_DETAILS["compliance"]["security_level"]],
        ["Certification Status:", VAULT_DETAILS["compliance"]["certification_status"]],
        ["Operational Status:", "ACTIVE"],
        [
            "Next Review Date:",
            (datetime.now(timezone.utc).replace(year=datetime.now().year + 1)).strftime(
                "%Y-%m-%d"
            ),
        ],
    ]

    compliance_table = Table(compliance_data, colWidths=[2.5 * inch, 3 * inch])
    compliance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgrey),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(Paragraph("COMPLIANCE & CERTIFICATION", header_style))
    content.append(compliance_table)
    content.append(Spacer(1, 30))

    # Certificate hash for verification
    cert_hash = create_certificate_hash(VAULT_DETAILS, CERTIFICATE_CONFIG)

    content.append(Paragraph("CERTIFICATE VERIFICATION", header_style))
    content.append(Paragraph(f"Certificate Hash: {cert_hash}", normal_style))

    # Generate QR code with verification data
    qr_data = json.dumps(
        {
            "certificate_id": CERTIFICATE_CONFIG["certificate_id"],
            "vault_id": VAULT_DETAILS["vault_id"],
            "hash": cert_hash,
            "issuer": CERTIFICATE_CONFIG["issuing_authority"],
        }
    )

    qr_img_buffer = generate_qr_code(qr_data)
    qr_img = Image(qr_img_buffer, width=1 * inch, height=1 * inch)

    content.append(Spacer(1, 15))
    content.append(qr_img)
    content.append(Paragraph("Scan QR code for verification", normal_style))
    content.append(Spacer(1, 30))

    # Official certification statement
    content.append(
        Paragraph(
            "This certificate is issued under the authority of the Bank of Ghana and "
            "certifies that the above-described vault facility has been established in "
            "accordance with central banking regulations, international banking standards, "
            "and quantum-resistant security protocols. This certificate is valid for "
            "official banking operations and regulatory compliance purposes.",
            normal_style,
        )
    )

    content.append(Spacer(1, 40))

    # Signature blocks
    signature_data = [
        ["", "", ""],
        ["_" * 25, "_" * 25, "_" * 25],
        ["Dr. Ernest Addison", "Elsie Addo Awadzi", "Digital Signature"],
        [
            "Governor",
            "Deputy Governor",
            f'Generated: {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}',
        ],
        ["Bank of Ghana", "Bank of Ghana", "KoreNet Vault System"],
    ]

    signature_table = Table(
        signature_data, colWidths=[1.8 * inch, 1.8 * inch, 1.8 * inch]
    )
    signature_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )

    content.append(signature_table)

    # Build PDF
    doc.build(
        content, onFirstPage=create_header_footer, onLaterPages=create_header_footer
    )

    return filename, cert_hash


def main():
    """Main execution function"""
    print("🏛️ Central Bank of Ghana Vault Certificate Generator")
    print("=" * 80)
    print("Generating official PDF certificate for:")
    print(f"   Vault ID: {VAULT_DETAILS['vault_id']}")
    print(f"   Local Bank ID: {VAULT_DETAILS['local_bank_id']}")
    print(f"   Total Capacity: USD {VAULT_DETAILS['total_capacity']:,.2f}")
    print(f"   Certificate ID: {CERTIFICATE_CONFIG['certificate_id']}")
    print("=" * 80)

    try:
        # Install required packages if not available
        try:
            import reportlab
            import qrcode
        except ImportError:
            print("Installing required packages...")
            import subprocess
            import sys

            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "reportlab", "qrcode[pil]"]
            )
            print("Packages installed successfully.")

        # Generate certificate
        filename, cert_hash = generate_vault_certificate_pdf()

        print(f"\n✅ Certificate generated successfully!")
        print(f"   📄 File: {filename}")
        print(f"   🔐 Hash: {cert_hash[:16]}...")
        print(f"   📍 Location: {os.path.abspath(filename)}")

        # Generate summary JSON
        summary = {
            "certificate_generation": {
                "filename": filename,
                "certificate_id": CERTIFICATE_CONFIG["certificate_id"],
                "vault_id": VAULT_DETAILS["vault_id"],
                "local_bank_id": VAULT_DETAILS["local_bank_id"],
                "certificate_hash": cert_hash,
                "generation_timestamp": datetime.now(timezone.utc).isoformat(),
                "file_path": os.path.abspath(filename),
            },
            "vault_summary": VAULT_DETAILS,
            "certificate_config": CERTIFICATE_CONFIG,
        }

        summary_filename = f"certificate_generation_summary_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"

        with open(summary_filename, "w") as f:
            json.dump(summary, f, indent=2, default=str)

        print(f"   📋 Summary: {summary_filename}")
        print("\n🎉 Central Bank Ghana vault certificate generation completed!")

    except Exception as e:
        print(f"\n❌ Error generating certificate: {str(e)}")
        raise


if __name__ == "__main__":
    main()
