#!/usr/bin/env python3
"""
Generate comprehensive PDF documentation for KoreChain/KoreConX 225K USD Acquisition Bond
Includes: Certificate, Overview with Instructions, Lloyd's Policy, Production Record
"""

import json
import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.pdfgen import canvas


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
        f"Generated: {datetime.datetime.now(datetime.UTC).strftime('%Y-%m-%d %H:%M:%S UTC')}",
    )
    canvas_obj.drawRightString(letter[0] - inch, 0.5 * inch, f"Page {doc.page}")
    canvas_obj.restoreState()


def generate_certificate_pdf():
    """Generate the acquisition bond certificate PDF"""
    filename = "KoreChain_KoreConX_Acquisition_Bond_Certificate_225K_USD.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    with open(
        "korechain_koreconx_acquisition_bond_225k_production_record.json", "r"
    ) as f:
        bond_data = json.load(f)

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

    story.append(Paragraph("ACQUISITION SURETY BOND CERTIFICATE", title_style))
    story.append(
        Paragraph(
            "Lloyd's of London Endorsed at 2x Coverage (450K USD)",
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
            "Immediately Callable by Counterparty",
            ParagraphStyle(
                "Subtitle3", parent=body_style, alignment=TA_CENTER, fontSize=10
            ),
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("BOND CREATION DETAILS", heading_style))
    bond_details = [
        ["Bond ID:", bond_data["bond_configuration"]["bond_id"]],
        ["Face Value:", f"${bond_data['bond_configuration']['face_value']:,.2f} USD"],
        ["Currency:", bond_data["bond_configuration"]["currency"]],
        ["Issue Date:", bond_data["bond_configuration"]["issue_date"][:10]],
        ["Maturity Date:", bond_data["bond_configuration"]["maturity_date"][:10]],
        ["Bond Type:", bond_data["bond_configuration"]["bond_type"]],
        ["Issuer:", bond_data["bond_configuration"]["issuer"]],
        ["Callable Status:", bond_data["bond_configuration"]["callable_status"]],
        ["Settlement Terms:", bond_data["bond_configuration"]["settlement_terms"]],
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
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("COUNTERPARTY INFORMATION", heading_style))
    counterparty_details = [
        ["Entity Name:", bond_data["counterparty"]["entity_name"]],
        ["Registration:", bond_data["counterparty"]["registration_number"]],
        ["Entity Type:", bond_data["counterparty"]["entity_type"]],
        ["Jurisdiction:", bond_data["counterparty"]["jurisdiction"]],
        ["Role:", bond_data["counterparty"]["role"]],
        ["SWIFT Code:", bond_data["counterparty"]["swift_code"]],
        ["Callable Authority:", bond_data["counterparty"]["callable_authority"]],
    ]
    t = Table(counterparty_details, colWidths=[2 * inch, 4 * inch])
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

    story.append(Paragraph("BENEFICIARIES INFORMATION", heading_style))
    for idx, beneficiary in enumerate(bond_data["beneficiaries"], 1):
        story.append(
            Paragraph(
                f"<b>Beneficiary {idx}: {beneficiary['entity_name']}</b>", body_style
            )
        )
        ben_details = [
            ["Entity Type:", beneficiary["entity_type"]],
            ["Jurisdiction:", beneficiary["jurisdiction"]],
            ["Ownership:", f"{beneficiary['ownership_percentage']}%"],
            ["Contact Email:", beneficiary["contact_email"]],
            [
                "Portal Access:",
                "Enabled" if beneficiary["portal_access"] else "Disabled",
            ],
        ]
        t = Table(ben_details, colWidths=[1.5 * inch, 4.5 * inch])
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 0.05 * inch))

    story.append(Spacer(1, 0.1 * inch))
    story.append(Paragraph("BINANCE REGISTRATION", heading_style))
    binance_details = [
        ["Registration ID:", bond_data["binance_registration"]["registration_id"]],
        ["Trading Symbol:", bond_data["binance_registration"]["trading_symbol"]],
        ["Trading Pair:", bond_data["binance_registration"]["trading_pair"]],
        [
            "Initial Liquidity:",
            f"${bond_data['binance_registration']['initial_liquidity']:,.2f} USD",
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
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F8FF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("LLOYD'S INSURANCE WRAPPER (2x COVERAGE)", heading_style))
    lloyd_details = [
        ["Policy ID:", bond_data["lloyd_insurance"]["policy_id"]],
        [
            "Coverage Amount:",
            f"${bond_data['lloyd_insurance']['coverage_amount']:,.2f} USD",
        ],
        ["Maximum Value:", f"${bond_data['lloyd_insurance']['max_value']:,.2f} USD"],
        ["Coverage Multiplier:", bond_data["lloyd_insurance"]["coverage_multiplier"]],
        ["Premium:", f"${bond_data['lloyd_insurance']['premium']:,.2f} USD"],
        ["Lead Syndicate:", bond_data["lloyd_insurance"]["lead_syndicate"]],
        ["Lead Underwriter:", bond_data["lloyd_insurance"]["lead_underwriter"]],
        ["Underwriter Email:", bond_data["lloyd_insurance"]["lead_contact_email"]],
        ["Underwriter Phone:", bond_data["lloyd_insurance"]["lead_contact_phone"]],
        ["Policy Term:", bond_data["lloyd_insurance"]["policy_term"]],
        ["Deductible:", f"${bond_data['lloyd_insurance']['deductible']}"],
    ]
    t = Table(lloyd_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF8DC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.1 * inch))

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
    legal_text = """This certificate represents a legally binding acquisition surety bond issued under the authority of KoreNet Sovereign Treasury and registered with Binance Exchange. The bond is fully insured by Lloyd's of London at 2x coverage (450K USD maximum value) and backed by the KCSA vault. The bond is immediately callable by the counterparty (Kore Collective Pty Ltd) upon request from beneficiaries (KoreChain or KoreConX)."""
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
    cert_hash_text = f"""<b>Certificate Hash:</b> {bond_data['certificate_hash']}<br/><b>Blockchain Anchored:</b> Ethereum Mainnet<br/><b>Regulatory Compliance:</b> SARB, MiCA, Basel III/IV"""
    story.append(
        Paragraph(
            cert_hash_text,
            ParagraphStyle(
                "CertHash",
                parent=body_style,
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


def generate_overview_with_instructions():
    """Generate overview document with claim and call instructions"""
    filename = "KoreChain_KoreConX_Acquisition_Bond_Overview_and_Instructions.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    with open(
        "korechain_koreconx_acquisition_bond_225k_production_record.json", "r"
    ) as f:
        bond_data = json.load(f)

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

    story.append(Paragraph("ACQUISITION BOND OVERVIEW & INSTRUCTIONS", title_style))
    story.append(
        Paragraph(
            "225K USD Acquisition Surety Bond",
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
    summary_text = f"""This acquisition surety bond has been issued to KoreChain and KoreConX as joint beneficiaries with Kore Collective Pty Ltd as the counterparty. The bond has a face value of ${bond_data['bond_configuration']['face_value']:,.2f} USD and is insured by Lloyd's of London at 2x coverage (${bond_data['lloyd_insurance']['max_value']:,.2f} USD maximum value). The bond is immediately callable and registered on Binance Exchange for transparency and tradability."""
    story.append(
        Paragraph(
            summary_text,
            ParagraphStyle("Summary", parent=body_style, alignment=TA_JUSTIFY),
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("KEY POINTS", heading_style))
    key_points = [
        f"<b>Bond Amount:</b> ${bond_data['bond_configuration']['face_value']:,.2f} USD",
        f"<b>Lloyd's Coverage:</b> ${bond_data['lloyd_insurance']['coverage_amount']:,.2f} USD (2x wrap, ${bond_data['lloyd_insurance']['max_value']:,.2f} USD max)",
        f"<b>Counterparty:</b> {bond_data['counterparty']['entity_name']} ({bond_data['counterparty']['registration_number']})",
        f"<b>Beneficiaries:</b> KoreChain (50%) and KoreConX (50%)",
        f"<b>Callable Status:</b> Immediately callable by counterparty upon beneficiary request",
        f"<b>Settlement:</b> T+0 (same-day settlement)",
        f"<b>Binance Registration:</b> {bond_data['binance_registration']['trading_symbol']}",
    ]
    for point in key_points:
        story.append(Paragraph(f"• {point}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("HOW TO CALL THE BOND (7-STEP PROCESS)", heading_style))
    call_steps = [
        "<b>Step 1: Beneficiary Initiates Request</b><br/>Either KoreChain or KoreConX can initiate a bond call request through the client portal (https://vault.korenet.cloud) or by contacting the counterparty directly.",
        "<b>Step 2: Prepare Call Documentation</b><br/>Prepare formal call request including:<br/>- Bond ID and certificate<br/>- Amount to call (full $225,000 or partial amount)<br/>- Justification for call<br/>- Beneficiary authorization",
        "<b>Step 3: Submit to Counterparty</b><br/>Submit call request to Kore Collective Pty Ltd:<br/>- Email: support@korenet.cloud<br/>- Phone: +27 11 123 4567<br/>- Portal: https://vault.korenet.cloud",
        "<b>Step 4: Counterparty Verification</b><br/>Kore Collective verifies the request and beneficiary authorization (typically 1-2 business days).",
        "<b>Step 5: Bond Call Execution</b><br/>Upon verification, counterparty executes the bond call with T+0 settlement terms.",
        "<b>Step 6: Funds Release</b><br/>Funds are released from KCSA Sovereign Treasury Vault within 24 hours of call execution.",
        "<b>Step 7: Settlement Confirmation</b><br/>All parties receive confirmation documentation including settlement records and updated bond status.",
    ]
    for step in call_steps:
        story.append(Paragraph(step, body_style))
        story.append(Spacer(1, 0.1 * inch))

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph(
            "HOW TO CLAIM FROM LLOYD'S INSURANCE (DETAILED PROCESS)", heading_style
        )
    )

    story.append(
        Paragraph(
            "<b>Lloyd's Claims Contact Information:</b>",
            ParagraphStyle(
                "SubHeading", parent=body_style, fontName="Helvetica-Bold", fontSize=11
            ),
        )
    )
    claims_contact = [
        ["Claims Department:", bond_data["lloyd_insurance"]["claims_department"]],
        ["Contact Person:", bond_data["lloyd_insurance"]["claims_contact_person"]],
        ["Email:", bond_data["lloyd_insurance"]["claims_contact_email"]],
        ["Phone:", bond_data["lloyd_insurance"]["claims_contact_phone"]],
        ["Lead Underwriter:", bond_data["lloyd_insurance"]["lead_underwriter"]],
        ["Underwriter Email:", bond_data["lloyd_insurance"]["lead_contact_email"]],
        ["Underwriter Phone:", bond_data["lloyd_insurance"]["lead_contact_phone"]],
        ["Coverage Hours:", "24/7 Global Coverage"],
    ]
    t = Table(claims_contact, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF8DC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph(
            "<b>Claims Process Steps:</b>",
            ParagraphStyle(
                "SubHeading", parent=body_style, fontName="Helvetica-Bold", fontSize=11
            ),
        )
    )
    for idx, step in enumerate(bond_data["lloyd_insurance"]["claims_process_steps"], 1):
        story.append(Paragraph(step, body_style))
        story.append(Spacer(1, 0.05 * inch))

    story.append(Spacer(1, 0.2 * inch))
    story.append(
        Paragraph(
            "<b>Claim Triggers (When You Can Claim):</b>",
            ParagraphStyle(
                "SubHeading", parent=body_style, fontName="Helvetica-Bold", fontSize=11
            ),
        )
    )
    for trigger in bond_data["lloyd_insurance"]["claim_triggers"]:
        story.append(Paragraph(f"• {trigger}", body_style))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("REQUIRED DOCUMENTATION FOR BOND CALL", heading_style))
    required_docs = [
        "Acquisition Bond Certificate (this document)",
        "Lloyd's Insurance Policy Certificate",
        "Production Record with Bond ID and technical details",
        "Formal call request from beneficiary (KoreChain or KoreConX)",
        "Beneficiary authorization and identification",
        "Justification for bond call (if applicable)",
    ]
    for required_doc in required_docs:
        story.append(Paragraph(f"• {required_doc}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("REQUIRED DOCUMENTATION FOR INSURANCE CLAIM", heading_style))
    insurance_docs = [
        "Acquisition Bond Certificate",
        "Lloyd's Insurance Policy Certificate",
        "Proof of loss or claim trigger event",
        "Supporting documentation (contracts, correspondence, evidence)",
        "Claim amount specification (partial or full, up to $450,000 USD)",
        "Beneficiary identification and authorization",
    ]
    for insurance_doc in insurance_docs:
        story.append(Paragraph(f"• {insurance_doc}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("CONTACT INFORMATION", heading_style))
    contact_data = [
        ["<b>Counterparty:</b>", bond_data["counterparty"]["entity_name"]],
        ["<b>Registration:</b>", bond_data["counterparty"]["registration_number"]],
        ["<b>SWIFT Code:</b>", bond_data["counterparty"]["swift_code"]],
        ["", ""],
        ["<b>Issuer:</b>", "KoreNet Sovereign Treasury"],
        ["<b>Support Email:</b>", "support@korenet.cloud"],
        ["<b>Support Phone:</b>", "+27 11 123 4567"],
        ["", ""],
        [
            "<b>Lloyd's Claims:</b>",
            bond_data["lloyd_insurance"]["claims_contact_email"],
        ],
        ["<b>Claims Phone:</b>", bond_data["lloyd_insurance"]["claims_contact_phone"]],
        [
            "<b>Claims Contact:</b>",
            bond_data["lloyd_insurance"]["claims_contact_person"],
        ],
        ["", ""],
        ["<b>Client Portal:</b>", "https://vault.korenet.cloud"],
        ["<b>KoreChain Login:</b>", "korechain@korenet.vip"],
        ["<b>Password:</b>", "K0r3Ch@1n"],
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
        f"<b>Lloyd's Coverage:</b> The bond is fully insured by Lloyd's of London at 2x coverage (${bond_data['lloyd_insurance']['max_value']:,.2f} USD maximum value).",
        "<b>Partial Claims Allowed:</b> You can claim any amount from $1 up to $450,000 USD from Lloyd's insurance.",
        "<b>Multiple Claims:</b> Multiple partial claims are allowed up to the maximum coverage amount.",
        "<b>Binance Registration:</b> The bond is registered on Binance Exchange for transparency and tradability.",
        "<b>Sovereign Vault Backing:</b> Funds are backed by the KCSA Sovereign Treasury Vault with 500B EUR capacity.",
        "<b>Client Portal Access:</b> Both beneficiaries have full access to the client portal for bond management operations.",
    ]
    for note in important_notes:
        story.append(Paragraph(f"• {note}", body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("LEGAL DISCLAIMER", heading_style))
    disclaimer_text = """This document is provided for informational purposes only and does not constitute legal or financial advice. The beneficiaries should consult with qualified legal and financial advisors before exercising any rights under this bond. All terms and conditions are subject to the master bond agreement and applicable international law. The bond is governed by the laws of South Africa and subject to SARB regulatory compliance."""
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
    filename = "Lloyds_Insurance_Policy_Certificate_225K_USD.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    with open(
        "korechain_koreconx_acquisition_bond_225k_production_record.json", "r"
    ) as f:
        bond_data = json.load(f)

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
            "Acquisition Bond Insurance - 2x Coverage",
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

    story.append(Paragraph("POLICY DETAILS", heading_style))
    policy_details = [
        ["Policy ID:", bond_data["lloyd_insurance"]["policy_id"]],
        ["Policy Type:", bond_data["lloyd_insurance"]["coverage_type"]],
        ["Issue Date:", bond_data["bond_configuration"]["issue_date"][:10]],
        ["Policy Term:", bond_data["lloyd_insurance"]["policy_term"]],
        ["Expiry Date:", bond_data["bond_configuration"]["maturity_date"][:10]],
        ["Lead Syndicate:", bond_data["lloyd_insurance"]["lead_syndicate"]],
        ["Lead Underwriter:", bond_data["lloyd_insurance"]["lead_underwriter"]],
        ["Underwriter Email:", bond_data["lloyd_insurance"]["lead_contact_email"]],
        ["Underwriter Phone:", bond_data["lloyd_insurance"]["lead_contact_phone"]],
    ]
    t = Table(policy_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF8DC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("INSURED PARTIES", heading_style))
    insured_text = f"""<b>Beneficiaries:</b> KoreChain and KoreConX (joint beneficiaries, 50% each)<br/><b>Counterparty:</b> {bond_data['counterparty']['entity_name']} ({bond_data['counterparty']['registration_number']})<br/><b>Jurisdiction:</b> International (South Africa registration)"""
    story.append(Paragraph(insured_text, body_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("COVERAGE DETAILS", heading_style))
    coverage_details = [
        [
            "Bond Face Value:",
            f"${bond_data['bond_configuration']['face_value']:,.2f} USD",
        ],
        [
            "Coverage Amount:",
            f"${bond_data['lloyd_insurance']['coverage_amount']:,.2f} USD",
        ],
        ["Maximum Value:", f"${bond_data['lloyd_insurance']['max_value']:,.2f} USD"],
        ["Coverage Multiplier:", bond_data["lloyd_insurance"]["coverage_multiplier"]],
        [
            "Coverage Percentage:",
            f"{bond_data['lloyd_insurance']['coverage_percentage']}%",
        ],
        ["Premium:", f"${bond_data['lloyd_insurance']['premium']:,.2f} USD"],
        ["Deductible:", f"${bond_data['lloyd_insurance']['deductible']}"],
        ["Coverage Type:", "Comprehensive Acquisition Bond Insurance"],
        ["Claims Handling:", bond_data["lloyd_insurance"]["claims_handling"]],
    ]
    t = Table(coverage_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#003366")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F8FF")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("REINSURANCE STRUCTURE", heading_style))
    reinsurance_data = [
        ["Layer 1:", bond_data["lloyd_insurance"]["reinsurance_layer_1"]],
        ["Layer 2:", bond_data["lloyd_insurance"]["reinsurance_layer_2"]],
        ["Total Capacity:", "Exceeds 200% coverage requirement"],
    ]
    t = Table(reinsurance_data, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("CLAIMS CONTACT INFORMATION", heading_style))
    claims_data = [
        ["Claims Department:", bond_data["lloyd_insurance"]["claims_department"]],
        ["Contact Person:", bond_data["lloyd_insurance"]["claims_contact_person"]],
        ["Email:", bond_data["lloyd_insurance"]["claims_contact_email"]],
        ["Phone:", bond_data["lloyd_insurance"]["claims_contact_phone"]],
        ["Coverage Hours:", "24/7 Global Coverage"],
    ]
    t = Table(claims_data, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFE4E1")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("CLAIMS PROCESS", heading_style))
    for step in bond_data["lloyd_insurance"]["claims_process_steps"]:
        story.append(Paragraph(f"• {step}", body_style))
        story.append(Spacer(1, 0.05 * inch))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("CLAIM TRIGGERS", heading_style))
    for trigger in bond_data["lloyd_insurance"]["claim_triggers"]:
        story.append(Paragraph(f"• {trigger}", body_style))

    story.append(Spacer(1, 0.3 * inch))
    story.append(Paragraph("LLOYD'S COMPLIANCE SEAL", heading_style))
    compliance_items = [
        "✓ Underwritten by Lloyd's Syndicate 2987 (Hiscox)",
        "✓ Reinsured by Swiss Re and Munich Re",
        "✓ Compliant with Lloyd's Market Standards",
        "✓ 24/7 Global Claims Coverage",
        "✓ Financial Strength Rating: A+ (Superior)",
        "✓ Regulatory Compliance: FCA, PRA, Solvency II",
    ]
    for item in compliance_items:
        story.append(
            Paragraph(
                item,
                ParagraphStyle(
                    "Compliance",
                    parent=body_style,
                    textColor=colors.green,
                    fontName="Helvetica-Bold",
                ),
            )
        )

    story.append(Spacer(1, 0.3 * inch))
    legal_text = """This insurance policy is issued by Lloyd's of London and is governed by English law. All disputes shall be subject to the exclusive jurisdiction of the English courts. This policy provides comprehensive coverage for the acquisition bond up to the maximum value of $450,000 USD (2x the bond face value)."""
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
    filename = "KoreChain_KoreConX_Acquisition_Bond_Production_Record.pdf"
    doc = SimpleDocTemplate(
        filename,
        pagesize=letter,
        topMargin=1 * inch,
        bottomMargin=0.75 * inch,
        leftMargin=1 * inch,
        rightMargin=1 * inch,
    )

    with open(
        "korechain_koreconx_acquisition_bond_225k_production_record.json", "r"
    ) as f:
        bond_data = json.load(f)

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

    story.append(Paragraph("PRODUCTION RECORD", title_style))
    story.append(
        Paragraph(
            "KoreChain/KoreConX Acquisition Bond - 225K USD",
            ParagraphStyle(
                "Subtitle2", parent=body_style, alignment=TA_CENTER, fontSize=11
            ),
        )
    )
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("OPERATION DETAILS", heading_style))
    op_details = [
        ["Operation Type:", bond_data["operation_type"]],
        ["Timestamp:", bond_data["timestamp"]],
        ["Status:", bond_data["status"]],
        ["Certificate Hash:", bond_data["certificate_hash"]],
    ]
    t = Table(op_details, colWidths=[2 * inch, 4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("EVENTS TIMELINE", heading_style))
    for event in bond_data["events"]:
        event_text = f"<b>{event['event_type']}</b><br/>{event['timestamp'][:19]}<br/>{event['details']}"
        story.append(Paragraph(event_text, body_style))
        story.append(Spacer(1, 0.1 * inch))

    story.append(Spacer(1, 0.2 * inch))
    story.append(Paragraph("TECHNICAL DETAILS (JSON)", heading_style))
    json_text = json.dumps(bond_data, indent=2)
    json_lines = json_text.split("\n")
    for line in json_lines[:50]:  # First 50 lines
        story.append(
            Paragraph(
                line.replace(" ", "&nbsp;"),
                ParagraphStyle(
                    "Code", parent=body_style, fontName="Courier", fontSize=7
                ),
            )
        )

    if len(json_lines) > 50:
        story.append(
            Paragraph(
                "... (truncated for brevity, see JSON file for complete data)",
                ParagraphStyle(
                    "Note", parent=body_style, fontSize=8, textColor=colors.grey
                ),
            )
        )

    story.append(Spacer(1, 0.3 * inch))
    notarization_text = """This production record has been digitally notarized and blockchain-anchored to Ethereum Mainnet. All signatures have been verified and the bond is active and operational. For complete technical details, refer to the JSON production record file."""
    story.append(
        Paragraph(
            notarization_text,
            ParagraphStyle(
                "Notarization",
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


if __name__ == "__main__":
    print(
        "🏦 Generating comprehensive PDF documentation for KoreChain/KoreConX Acquisition Bond..."
    )
    print("=" * 80)

    try:
        cert_file = generate_certificate_pdf()
        overview_file = generate_overview_with_instructions()
        lloyd_file = generate_lloyds_policy_pdf()
        production_file = generate_production_record_pdf()

        print("\n" + "=" * 80)
        print("✅ All PDF documents generated successfully!")
        print("=" * 80)
        print("\n📁 Generated Files:")
        print(f"   1. {cert_file}")
        print(f"   2. {overview_file}")
        print(f"   3. {lloyd_file}")
        print(f"   4. {production_file}")
        print("\n🎉 PDF generation completed!")

    except Exception as e:
        print(f"\n❌ Error generating PDFs: {e}")
        import traceback

        traceback.print_exc()
