#!/usr/bin/env python3
"""
Generate BSUKI_wise Vault Registration Certificate PDF
"""

import os
import sys
import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT


def generate_bsuki_wise_vault_registration_certificate():
    """Generate BSUKI_wise vault registration certificate PDF"""

    json_file = "/tmp/bsuki_wise_vault_registration_certificate_1757126180.json"
    with open(json_file, "r") as f:
        vault_data = json.load(f)

    cert_data = vault_data["vault_registration_certificate"]

    output_dir = "/tmp/bsuki_wise_proofs"
    os.makedirs(output_dir, exist_ok=True)
    filename = (
        f"{output_dir}/BSUKI_wise_Vault_Registration_Certificate_{int(time.time())}.pdf"
    )

    doc = SimpleDocTemplate(filename, pagesize=A4)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue,
    )

    header_style = ParagraphStyle(
        "CustomHeader",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=colors.darkblue,
    )

    elements.append(
        Paragraph("KORENET SOVEREIGN VAULT REGISTRATION CERTIFICATE", title_style)
    )
    elements.append(
        Paragraph("BSUKI_wise Perpetual Sovereign Vault Registration", header_style)
    )
    elements.append(Spacer(1, 20))

    vault_rows = [
        ["Vault Name", cert_data["vault_identifiers"]["vault_name"]],
        ["Kore ID", cert_data["vault_identifiers"]["kore_id"]],
        ["Vault ID", cert_data["vault_identifiers"]["vault_id"]],
        ["Local Bank ID", cert_data["vault_identifiers"]["local_bank_id"]],
        ["Vault Type", cert_data["registration_details"]["vault_type"]],
        [
            "Registration Date",
            cert_data["registration_details"]["registration_date"][:10],
        ],
        [
            "Registration Authority",
            cert_data["registration_details"]["registration_authority"],
        ],
        ["Jurisdiction", cert_data["registration_details"]["jurisdiction"]],
        ["Production Status", cert_data["registration_details"]["production_status"]],
        [
            "Regulatory Compliance",
            cert_data["registration_details"]["regulatory_compliance"],
        ],
    ]

    vault_table = Table(vault_rows, colWidths=[2.4 * inch, 4.1 * inch])
    vault_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightblue),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]
        )
    )

    elements.append(vault_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("VAULT CONFIGURATION", header_style))

    config_rows = [
        [
            "Primary Funding Source",
            (
                "YES"
                if cert_data["vault_configuration"]["primary_funding_source"]
                else "NO"
            ),
        ],
        ["Funding Scope", cert_data["vault_configuration"]["funding_scope"]],
        [
            "Auto Funding",
            (
                "ENABLED"
                if cert_data["vault_configuration"]["auto_funding_enabled"]
                else "DISABLED"
            ),
        ],
        [
            "Funding Limits",
            (
                "UNLIMITED"
                if cert_data["vault_configuration"]["unlimited_limits"]
                else "LIMITED"
            ),
        ],
        [
            "Supported Currencies",
            ", ".join(cert_data["vault_configuration"]["supported_currencies"]),
        ],
        [
            "Multi-Signature Required",
            (
                "YES"
                if cert_data["vault_configuration"]["multi_signature_required"]
                else "NO"
            ),
        ],
        ["Authorized Signers", ", ".join(cert_data["vault_configuration"]["signers"])],
        ["Linked Accounts", str(cert_data["linked_accounts"]["total_accounts"])],
        ["Linked Cards", str(cert_data["linked_cards"]["total_cards"])],
    ]

    config_table = Table(config_rows, colWidths=[2.4 * inch, 4.1 * inch])
    config_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightgreen),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]
        )
    )

    elements.append(config_table)
    elements.append(Spacer(1, 20))

    elements.append(Paragraph("COMPLIANCE AND SECURITY", header_style))

    compliance_rows = [
        [
            "LICK Authentication",
            cert_data["compliance_and_security"]["lick_authentication"],
        ],
        [
            "Multi-Signature Authorization",
            cert_data["compliance_and_security"]["multi_signature_authorization"],
        ],
        [
            "Production Security",
            cert_data["compliance_and_security"]["production_grade_security"],
        ],
        ["Audit Trail", cert_data["compliance_and_security"]["audit_trail"]],
        [
            "Regulatory Compliance",
            cert_data["compliance_and_security"]["regulatory_compliance"],
        ],
    ]

    compliance_table = Table(compliance_rows, colWidths=[2.4 * inch, 4.1 * inch])
    compliance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.lightyellow),
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]
        )
    )

    elements.append(compliance_table)
    elements.append(Spacer(1, 20))

    footer_text = f"""
    <para align="center">
    <font size="8">
    Certificate issued by: {cert_data["certificate_issued_by"]}<br/>
    Certificate issued at: {cert_data["certificate_issued_at"]}<br/>
    Certificate valid until: {cert_data["certificate_valid_until"]}<br/>
    Certificate status: {cert_data["certificate_status"]}<br/>
    Document ID: {uuid.uuid4()}<br/>
    © 2025 KoreNet - Confidential and Proprietary
    </font>
    </para>
    """

    elements.append(Paragraph(footer_text, styles["Normal"]))

    doc.build(elements)
    print(f"✅ Generated BSUKI_wise vault registration certificate: {filename}")
    return filename


if __name__ == "__main__":
    generate_bsuki_wise_vault_registration_certificate()
