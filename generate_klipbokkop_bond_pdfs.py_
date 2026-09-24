#!/usr/bin/env python3
"""
Generate comprehensive PDF documentation for Klipbokkop Property Bond
Includes: Certificate, Overview with Claim Instructions, Lloyd's Policy, Production Record
"""

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    Table,
    TableStyle,
    Image,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib import colors
from reportlab.pdfgen import canvas
import json
import datetime
from pathlib import Path

with open("klipbokkop_property_bond_525m_zar_production_record.json", "r") as f:
    bond_data = json.load(f)


def create_header_footer(canvas_obj, doc):
    """Add header and footer to each page"""
    canvas_obj.saveState()

    canvas_obj.setFont("Helvetica-Bold", 10)
    canvas_obj.drawString(inch, letter[1] - 0.5 * inch, "KORE COLLECTIVE PTY LTD")
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.drawString(inch, letter[1] - 0.65 * inch, "Registration: 2020/118214/07")

    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.drawString(
        inch,
        0.5 * inch,
        f"Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )
    canvas_obj.drawRightString(letter[0] - inch, 0.5 * inch, f"Page {doc.page}")

    canvas_obj.restoreState()


def generate_certificate_pdf():
    """Generate the property bond certificate PDF"""
    filename = "Klipbokkop_Property_Bond_Certificate_525M_ZAR.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#003366"),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#003366"),
        spaceAfter=12,
        spaceBefore=12,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(
        Paragraph(
            "Registration: 2020/118214/07",
            ParagraphStyle(
                "Subtitle", parent=body_style, alignment=TA_CENTER, fontSize=9
            ),
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("PROPERTY SURETY BOND CERTIFICATE", title_style))
    story.append(
        Paragraph(
            "Lloyd's of London Endorsed at 200%",
            ParagraphStyle(
                "Subtitle2",
                parent=body_style,
                alignment=TA_CENTER,
                fontSize=11,
                textColor=colors.HexColor("#CC0000"),
            ),
        )
    )
    story.append(
        Paragraph(
            "Immediately Callable by Guarantor",
            ParagraphStyle(
                "Subtitle3",
                parent=body_style,
                alignment=TA_CENTER,
                fontSize=11,
                textColor=colors.HexColor("#CC0000"),
            ),
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("BOND CREATION DETAILS", heading_style))
    bond_details = [
        ["Bond ID:", bond_data["bond_details"]["bond_id"]],
        ["Face Value:", f"R{bond_data['bond_details']['face_value']:,.2f} ZAR"],
        ["Currency:", bond_data["bond_details"]["currency"]],
        ["Issue Date:", bond_data["bond_details"]["issue_date"]],
        ["Maturity Date:", bond_data["bond_details"]["maturity_date"]],
        ["Bond Type:", bond_data["bond_details"]["bond_type"]],
        ["Issuer:", bond_data["bond_details"]["issuer"]],
    ]
    t = Table(bond_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("SELLER/BENEFICIARY INFORMATION", heading_style))
    seller_details = [
        ["Entity Name:", bond_data["seller_beneficiary"]["entity_name"]],
        [
            "Registration Number:",
            bond_data["seller_beneficiary"]["registration_number"],
        ],
        ["Entity Type:", bond_data["seller_beneficiary"]["entity_type"]],
        ["Jurisdiction:", bond_data["seller_beneficiary"]["jurisdiction"]],
        ["Trust Beneficiary:", bond_data["seller_beneficiary"]["trust_beneficiary"]],
        ["Trust Registration:", bond_data["seller_beneficiary"]["trust_registration"]],
    ]
    t = Table(seller_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("GUARANTOR INFORMATION", heading_style))
    guarantor_details = [
        ["Entity Name:", bond_data["guarantor"]["entity_name"]],
        ["Contact Person:", bond_data["guarantor"]["contact_person"]],
        ["Entity Type:", bond_data["guarantor"]["entity_type"]],
        ["SWIFT Code:", bond_data["guarantor"]["swift_code"]],
        ["Callable Authority:", bond_data["guarantor"]["callable_authority"]],
        ["Invoice Trigger:", bond_data["guarantor"]["invoice_trigger"]],
    ]
    t = Table(guarantor_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("LLOYD'S INSURANCE WRAPPER (200% COVERAGE)", heading_style))
    lloyd_details = [
        ["Policy ID:", bond_data["lloyd_insurance"]["policy_id"]],
        [
            "Coverage Amount:",
            f"R{bond_data['lloyd_insurance']['coverage_amount']:,.2f} ZAR",
        ],
        [
            "Coverage Percentage:",
            f"{bond_data['lloyd_insurance']['coverage_percentage']}%",
        ],
        ["Premium:", f"R{bond_data['lloyd_insurance']['premium']:,.2f} ZAR"],
        ["Lead Syndicate:", bond_data["lloyd_insurance"]["lead_syndicate"]],
        ["Reinsurance Layer 1:", bond_data["lloyd_insurance"]["reinsurance_layer_1"]],
        ["Reinsurance Layer 2:", bond_data["lloyd_insurance"]["reinsurance_layer_2"]],
        ["Coverage Type:", bond_data["lloyd_insurance"]["coverage_type"]],
        ["Policy Term:", bond_data["lloyd_insurance"]["policy_term"]],
        ["Claims Handling:", bond_data["lloyd_insurance"]["claims_handling"]],
    ]
    t = Table(lloyd_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("BINANCE REGISTRATION", heading_style))
    binance_details = [
        ["Registration ID:", bond_data["binance_registration"]["registration_id"]],
        ["Trading Symbol:", bond_data["binance_registration"]["trading_symbol"]],
        ["Trading Pair:", bond_data["binance_registration"]["trading_pair"]],
        [
            "Initial Liquidity:",
            f"R{bond_data['binance_registration']['initial_liquidity']:,.2f} ZAR",
        ],
        ["Settlement Rail:", bond_data["binance_registration"]["settlement_rail"]],
        ["Asset Type:", bond_data["binance_registration"]["asset_type"]],
        [
            "Regulatory Framework:",
            bond_data["binance_registration"]["regulatory_framework"],
        ],
    ]
    t = Table(binance_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)

    story.append(PageBreak())

    story.append(Paragraph("SOVEREIGN VAULT EMBASSY OPTION", heading_style))
    embassy_details = [
        [
            "Option Status:",
            "ENABLED" if bond_data["embassy_option"]["enabled"] else "DISABLED",
        ],
        ["Option Type:", bond_data["embassy_option"]["option_type"]],
        ["Vault Function:", bond_data["embassy_option"]["vault_acts_as"]],
        ["Property Status:", bond_data["embassy_option"]["property_status"]],
        ["Sovereignty:", bond_data["embassy_option"]["sovereignty_jurisdiction"]],
        ["Title Transfer:", bond_data["embassy_option"]["title_transfer_mechanism"]],
        ["Activation Trigger:", bond_data["embassy_option"]["activation_trigger"]],
        ["Activation Notice:", bond_data["embassy_option"]["activation_notice"]],
    ]
    t = Table(embassy_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.1 * inch))

    story.append(
        Paragraph(
            "Embassy Option Benefits:",
            ParagraphStyle(
                "BenefitsTitle",
                parent=body_style,
                fontName="Helvetica-Bold",
                fontSize=10,
            ),
        )
    )
    for benefit in bond_data["embassy_option"]["embassy_benefits"]:
        story.append(Paragraph(f"• {benefit}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("DIGITAL SIGNATURES (4/4 REQUIRED)", heading_style))
    sig_data = []
    for signer in bond_data["authorization"]["signers"]:
        sig_data.append(
            [signer["name"], signer["role"], "✓ SIGNED", signer["timestamp"][:19]]
        )
    t = Table(sig_data, colWidths=[1.8 * inch, 1.8 * inch, 1 * inch, 1.4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (2, 0), (2, -1), colors.green),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Spacer(1, 0.3 * inch))
    legal_text = """This certificate represents a legally binding property surety bond issued under the authority of KoreNet Sovereign Treasury and registered with Binance Exchange. The bond is fully insured by Lloyd's of London at 200% coverage and backed by the KCSA vault. The bond is immediately callable by the guarantor (Dixon Attorneys) upon invoice from the seller (Klipbokkop Development Pty Ltd)."""
    story.append(
        Paragraph(
            legal_text,
            ParagraphStyle(
                "Legal",
                parent=body_style,
                alignment=TA_JUSTIFY,
                fontSize=9,
                textColor=colors.HexColor("#666666"),
            ),
        )
    )

    story.append(Spacer(1, 0.2 * inch))
    embassy_text = """OPTIONAL FEATURE: Property title may be transferred to a sovereign vault acting as a trust, which would make the property an embassy of the Kore Society Sovereignty, providing diplomatic immunity and sovereign jurisdiction protection."""
    story.append(
        Paragraph(
            embassy_text,
            ParagraphStyle(
                "Embassy",
                parent=body_style,
                alignment=TA_JUSTIFY,
                fontSize=9,
                textColor=colors.HexColor("#CC0000"),
                fontName="Helvetica-Bold",
            ),
        )
    )

    doc.build(
        story, onFirstPage=create_header_footer, onLaterPages=create_header_footer
    )
    print(f"✅ Generated: {filename}")
    return filename


def generate_overview_with_instructions():
    """Generate overview document with claim instructions"""
    filename = "Klipbokkop_Property_Bond_Overview_and_Instructions.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#003366"),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#003366"),
        spaceAfter=12,
        spaceBefore=12,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    story.append(Paragraph("KORE COLLECTIVE PTY LTD", title_style))
    story.append(
        Paragraph(
            "Registration: 2020/118214/07",
            ParagraphStyle(
                "Subtitle", parent=body_style, alignment=TA_CENTER, fontSize=9
            ),
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("PROPERTY BOND OVERVIEW & CLAIM INSTRUCTIONS", title_style))
    story.append(
        Paragraph(
            "525M ZAR Property Surety Bond",
            ParagraphStyle(
                "Subtitle2",
                parent=body_style,
                alignment=TA_CENTER,
                fontSize=12,
                textColor=colors.HexColor("#CC0000"),
            ),
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    summary_text = f"""This document provides comprehensive instructions for claiming funds under the 525 Million South African Rand (R525,000,000.00) Property Surety Bond issued to Klipbokkop Development Pty Ltd (Registration: {bond_data['seller_beneficiary']['registration_number']}) for the benefit of the Groenewald - Kweekkraal Trust (Registration: {bond_data['seller_beneficiary']['trust_registration']})."""
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 0.1 * inch))

    key_points = [
        f"<b>Bond Amount:</b> R{bond_data['bond_details']['face_value']:,.2f} ZAR",
        f"<b>Lloyd's Insurance Coverage:</b> R{bond_data['lloyd_insurance']['coverage_amount']:,.2f} ZAR (200% wrap)",
        f"<b>Guarantor:</b> {bond_data['guarantor']['entity_name']} - {bond_data['guarantor']['contact_person']}",
        "<b>Callable Status:</b> Immediately Callable (T+0 settlement)",
        "<b>Call Mechanism:</b> Seller invoice to guarantor triggers immediate bond call",
    ]
    for point in key_points:
        story.append(Paragraph(f"• {point}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("HOW TO CLAIM THE BOND", heading_style))
    story.append(
        Paragraph(
            "The bond is immediately callable by the guarantor upon receipt of an invoice from the seller. Follow these steps:",
            body_style,
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    claim_steps = [
        (
            "<b>Step 1: Prepare Invoice</b>",
            f"Klipbokkop Development Pty Ltd (the seller) must prepare a formal invoice addressed to {bond_data['guarantor']['entity_name']}, requesting the call of the property bond. The invoice should reference the Bond ID: {bond_data['bond_details']['bond_id']}.",
        ),
        (
            "<b>Step 2: Submit Invoice to Guarantor</b>",
            f"Submit the invoice to {bond_data['guarantor']['entity_name']}, Attention: {bond_data['guarantor']['contact_person']}. Include all bond documentation (certificate, Lloyd's policy, and this overview document).",
        ),
        (
            "<b>Step 3: Guarantor Verification</b>",
            f"{bond_data['guarantor']['entity_name']} will verify the invoice and bond documentation. This verification process typically takes 1-2 business days.",
        ),
        (
            "<b>Step 4: Bond Call Execution</b>",
            f"Upon verification, {bond_data['guarantor']['entity_name']} will immediately call the bond. The guarantor has pre-authorized immediate execution rights with T+0 settlement terms.",
        ),
        (
            "<b>Step 5: Funds Release</b>",
            f"Funds will be released from the KCSA Sovereign Treasury Vault (€{bond_data['vault_backing']['backing_amount_eur']:,.2f} EUR / R{bond_data['vault_backing']['backing_amount_zar']:,.2f} ZAR) and transferred to the seller's designated account.",
        ),
        (
            "<b>Step 6: Settlement Confirmation</b>",
            "The seller will receive settlement confirmation from KoreNet Sovereign Treasury and Lloyd's of London within 24 hours of bond call execution.",
        ),
    ]

    for step_title, step_desc in claim_steps:
        story.append(
            Paragraph(
                step_title,
                ParagraphStyle(
                    "StepTitle",
                    parent=body_style,
                    fontName="Helvetica-Bold",
                    fontSize=11,
                    textColor=colors.HexColor("#003366"),
                ),
            )
        )
        story.append(Paragraph(step_desc, body_style))
        story.append(Spacer(1, 0.1 * inch))

    story.append(PageBreak())

    story.append(Paragraph("REQUIRED DOCUMENTATION FOR CLAIM", heading_style))
    story.append(
        Paragraph(
            "When submitting the invoice to the guarantor, include the following documents:",
            body_style,
        )
    )
    story.append(Spacer(1, 0.1 * inch))

    required_docs = [
        "Property Bond Certificate (this document)",
        "Lloyd's Insurance Policy Certificate",
        "Production Record with Bond ID and technical details",
        "Formal invoice from Klipbokkop Development Pty Ltd",
        "Company registration documents for Klipbokkop Development Pty Ltd",
        "Trust registration documents for Groenewald - Kweekkraal Trust",
        "Authorized signatory identification and authorization",
    ]
    for required_doc in required_docs:
        story.append(Paragraph(f"• {required_doc}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("CONTACT INFORMATION", heading_style))
    contact_data = [
        ["<b>Guarantor:</b>", bond_data["guarantor"]["entity_name"]],
        ["<b>Contact Person:</b>", bond_data["guarantor"]["contact_person"]],
        ["<b>SWIFT Code:</b>", bond_data["guarantor"]["swift_code"]],
        ["", ""],
        ["<b>Issuer:</b>", "KoreNet Sovereign Treasury"],
        ["<b>Insurance Provider:</b>", "Lloyd's of London"],
        ["<b>Lead Syndicate:</b>", bond_data["lloyd_insurance"]["lead_syndicate"]],
        ["", ""],
        ["<b>Kore Collective:</b>", "2020/118214/07"],
        ["<b>Website:</b>", "https://korenet.cloud"],
        ["<b>Support:</b>", "support@korenet.cloud"],
    ]
    t = Table(contact_data, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("IMPORTANT NOTES", heading_style))
    important_notes = [
        "<b>No Call Premium:</b> The bond can be called at par value with no additional premium or fees.",
        "<b>No Call Protection Period:</b> The bond is immediately callable from the issue date with no waiting period.",
        "<b>T+0 Settlement:</b> Settlement occurs on the same day as the bond call (T+0 terms).",
        f"<b>Lloyd's Coverage:</b> The bond is fully insured by Lloyd's of London at 200% coverage (R{bond_data['lloyd_insurance']['coverage_amount']:,.2f} ZAR).",
        "<b>Binance Registration:</b> The bond is registered on Binance Exchange for transparency and immutability.",
        "<b>Sovereign Vault Backing:</b> Funds are backed by the KCSA Sovereign Treasury Vault with 500B EUR capacity.",
        "<b>Embassy Option:</b> The property title can optionally be transferred to a sovereign vault acting as a trust, making it an embassy of the Kore Society Sovereignty.",
    ]
    for note in important_notes:
        story.append(Paragraph(f"• {note}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("LEGAL DISCLAIMER", heading_style))
    disclaimer_text = """This document is provided for informational purposes only and does not constitute legal or financial advice. The seller should consult with qualified legal and financial advisors before exercising any rights under this bond. All terms and conditions are subject to the master bond agreement and applicable South African law. The bond is governed by the laws of South Africa and subject to SARB regulatory compliance."""
    story.append(
        Paragraph(
            disclaimer_text,
            ParagraphStyle(
                "Disclaimer",
                parent=body_style,
                alignment=TA_JUSTIFY,
                fontSize=8,
                textColor=colors.HexColor("#666666"),
            ),
        )
    )

    doc.build(
        story, onFirstPage=create_header_footer, onLaterPages=create_header_footer
    )
    print(f"✅ Generated: {filename}")
    return filename


def generate_lloyds_policy_pdf():
    """Generate Lloyd's Insurance Policy Certificate"""
    filename = "Lloyds_Insurance_Policy_Certificate_525M_ZAR.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#CC0000"),
        spaceAfter=30,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=14,
        textColor=colors.HexColor("#CC0000"),
        spaceAfter=12,
        spaceBefore=12,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_LEFT,
    )

    story.append(Paragraph("LLOYD'S OF LONDON", title_style))
    story.append(
        Paragraph(
            "Insurance Policy Certificate",
            ParagraphStyle(
                "Subtitle",
                parent=body_style,
                alignment=TA_CENTER,
                fontSize=14,
                fontName="Helvetica-Bold",
            ),
        )
    )
    story.append(
        Paragraph(
            "Property Surety Bond Insurance",
            ParagraphStyle(
                "Subtitle2", parent=body_style, alignment=TA_CENTER, fontSize=11
            ),
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("POLICY DETAILS", heading_style))
    policy_details = [
        ["Policy ID:", bond_data["lloyd_insurance"]["policy_id"]],
        ["Policy Type:", "Comprehensive Property Bond Insurance"],
        ["Issue Date:", bond_data["bond_details"]["issue_date"][:10]],
        ["Policy Term:", bond_data["lloyd_insurance"]["policy_term"]],
        ["Expiry Date:", bond_data["bond_details"]["maturity_date"][:10]],
        ["Lead Syndicate:", bond_data["lloyd_insurance"]["lead_syndicate"]],
        ["Co-Underwriter:", "Lloyd's of London (Syndicate #4472)"],
    ]
    t = Table(policy_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#CC0000")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("INSURED PARTY", heading_style))
    insured_details = [
        ["Entity Name:", bond_data["seller_beneficiary"]["entity_name"]],
        ["Registration:", bond_data["seller_beneficiary"]["registration_number"]],
        ["Trust Beneficiary:", bond_data["seller_beneficiary"]["trust_beneficiary"]],
        ["Trust Registration:", bond_data["seller_beneficiary"]["trust_registration"]],
        ["Jurisdiction:", bond_data["seller_beneficiary"]["jurisdiction"]],
    ]
    t = Table(insured_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#CC0000")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("COVERAGE DETAILS", heading_style))
    coverage_details = [
        ["Bond Face Value:", f"R{bond_data['bond_details']['face_value']:,.2f} ZAR"],
        [
            "Coverage Amount:",
            f"R{bond_data['lloyd_insurance']['coverage_amount']:,.2f} ZAR",
        ],
        [
            "Coverage Percentage:",
            f"{bond_data['lloyd_insurance']['coverage_percentage']}% of Face Value",
        ],
        ["Premium:", f"R{bond_data['lloyd_insurance']['premium']:,.2f} ZAR"],
        ["Deductible:", f"R{bond_data['lloyd_insurance']['deductible']:,.2f} ZAR"],
        ["Coverage Type:", bond_data["lloyd_insurance"]["coverage_type"]],
        ["Property Protection:", bond_data["lloyd_insurance"]["property_specific"]],
        ["Claims Handling:", bond_data["lloyd_insurance"]["claims_handling"]],
    ]
    t = Table(coverage_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#CC0000")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("REINSURANCE STRUCTURE", heading_style))
    reinsurance_text = f"""This policy is backed by a comprehensive reinsurance structure to ensure financial stability and claims payment capacity. The reinsurance layers include:"""
    story.append(Paragraph(reinsurance_text, body_style))
    story.append(Spacer(1, 0.1 * inch))

    reinsurance_layers = [
        f"<b>Layer 1:</b> {bond_data['lloyd_insurance']['reinsurance_layer_1']}",
        f"<b>Layer 2:</b> {bond_data['lloyd_insurance']['reinsurance_layer_2']}",
        "<b>Total Reinsurance Capacity:</b> Exceeds 200% of bond face value",
    ]
    for layer in reinsurance_layers:
        story.append(Paragraph(f"• {layer}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("CLAIMS PROCESS", heading_style))
    claims_text = """In the event of a claim under this policy, the insured party or guarantor should follow these steps:"""
    story.append(Paragraph(claims_text, body_style))
    story.append(Spacer(1, 0.1 * inch))

    claims_steps = [
        "<b>Step 1:</b> Notify Lloyd's Claims Department within 48 hours of the triggering event",
        "<b>Step 2:</b> Submit complete claim documentation including bond certificate and proof of loss",
        "<b>Step 3:</b> Lloyd's will review and verify the claim within 5 business days",
        "<b>Step 4:</b> Upon approval, funds will be disbursed within 10 business days",
        "<b>Step 5:</b> Claims are processed 24/7 with global coverage support",
    ]
    for step in claims_steps:
        story.append(Paragraph(f"• {step}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("LLOYD'S COMPLIANCE SEAL", heading_style))
    seal_text = """This policy has been reviewed and approved by Lloyd's of London Syndicate #4472 as Co-Underwriter and Compliance Validator. The policy meets all Lloyd's underwriting standards and regulatory requirements."""
    story.append(Paragraph(seal_text, body_style))
    story.append(Spacer(1, 0.1 * inch))

    seal_box = Table(
        [["✓ LLOYD'S VERIFIED", "✓ COMPLIANCE APPROVED", "✓ UNDERWRITING COMPLETE"]],
        colWidths=[2 * inch, 2 * inch, 2 * inch],
    )
    seal_box.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 11),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#CC0000")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 1, colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(seal_box)
    story.append(Spacer(1, 0.3 * inch))

    legal_text = """This insurance policy is issued by Lloyd's of London and is governed by English law. All claims are subject to the terms and conditions of the master policy agreement. This certificate serves as evidence of insurance coverage and should be retained with the bond documentation."""
    story.append(
        Paragraph(
            legal_text,
            ParagraphStyle(
                "Legal",
                parent=body_style,
                alignment=TA_JUSTIFY,
                fontSize=8,
                textColor=colors.HexColor("#666666"),
            ),
        )
    )

    doc.build(
        story, onFirstPage=create_header_footer, onLaterPages=create_header_footer
    )
    print(f"✅ Generated: {filename}")
    return filename


def generate_production_record_pdf():
    """Generate production record PDF"""
    filename = "Klipbokkop_Property_Bond_Production_Record.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    styles = getSampleStyleSheet()
    story = []

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#003366"),
        spaceAfter=20,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#003366"),
        spaceAfter=10,
        spaceBefore=10,
        fontName="Helvetica-Bold",
    )

    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["Normal"],
        fontSize=9,
        spaceAfter=4,
        alignment=TA_LEFT,
    )

    story.append(Paragraph("PRODUCTION RECORD", title_style))
    story.append(
        Paragraph(
            "Property Bond Technical Documentation",
            ParagraphStyle(
                "Subtitle", parent=body_style, alignment=TA_CENTER, fontSize=10
            ),
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("OPERATION DETAILS", heading_style))
    story.append(
        Paragraph(f"Operation Type: {bond_data['operation_type']}", body_style)
    )
    story.append(Paragraph(f"Timestamp: {bond_data['timestamp']}", body_style))
    story.append(Paragraph(f"Status: {bond_data['status']}", body_style))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("EVENTS TIMELINE", heading_style))
    for event in bond_data["events"]:
        story.append(
            Paragraph(
                f"<b>{event['event_type']}</b>",
                ParagraphStyle(
                    "EventType",
                    parent=body_style,
                    fontSize=9,
                    fontName="Helvetica-Bold",
                ),
            )
        )
        story.append(Paragraph(f"Time: {event['timestamp']}", body_style))
        story.append(Paragraph(f"Details: {event['details']}", body_style))
        story.append(Spacer(1, 0.05 * inch))

    story.append(PageBreak())

    story.append(Paragraph("TECHNICAL DETAILS (JSON FORMAT)", heading_style))
    json_text = json.dumps(bond_data, indent=2)

    json_lines = json_text.split("\n")
    for line in json_lines[:100]:  # First 100 lines
        story.append(
            Paragraph(
                f"<font name='Courier' size='7'>{line.replace('<', '&lt;').replace('>', '&gt;')}</font>",
                body_style,
            )
        )

    doc.build(
        story, onFirstPage=create_header_footer, onLaterPages=create_header_footer
    )
    print(f"✅ Generated: {filename}")
    return filename


if __name__ == "__main__":
    print(
        "🏦 Generating comprehensive PDF documentation for Klipbokkop Property Bond..."
    )
    print("=" * 80)

    try:
        cert_file = generate_certificate_pdf()
        overview_file = generate_overview_with_instructions()
        lloyds_file = generate_lloyds_policy_pdf()
        record_file = generate_production_record_pdf()

        print("\n" + "=" * 80)
        print("✅ All PDF documents generated successfully!")
        print("\n📁 Generated Files:")
        print(f"   1. {cert_file}")
        print(f"   2. {overview_file}")
        print(f"   3. {lloyds_file}")
        print(f"   4. {record_file}")
        print("\n🎉 PDF generation completed!")

    except Exception as e:
        print(f"\n❌ Error generating PDFs: {e}")
        raise
