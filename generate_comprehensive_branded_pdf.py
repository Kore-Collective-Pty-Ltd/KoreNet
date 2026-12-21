#!/usr/bin/env python3
"""
Generate Comprehensive Branded PDF for Chase Business $980,070 USD Flash Settlement
Professional PDF with Wells Fargo and Kore Collective letterheads
"""

import json
import datetime
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, blue, red
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)
from reportlab.platypus.frames import Frame
from reportlab.platypus.doctemplate import PageTemplate, BaseDocTemplate
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import uuid


class BrandedDocTemplate(BaseDocTemplate):
    def __init__(self, filename, **kwargs):
        BaseDocTemplate.__init__(self, filename, **kwargs)

        frame = Frame(0.75 * inch, 0.75 * inch, 7 * inch, 9.5 * inch, id="normal")
        template = PageTemplate(
            id="normal", frames=frame, onPage=self.add_page_decorations
        )
        self.addPageTemplates([template])

    def add_page_decorations(self, canvas, doc):
        """Add letterheads and footers to each page"""
        canvas.saveState()

        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColor(HexColor("#D4002A"))  # Wells Fargo red
        canvas.drawString(0.75 * inch, 10.5 * inch, "WELLS FARGO BANK, N.A.")

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(black)
        canvas.drawString(0.75 * inch, 10.25 * inch, "Corporate & Investment Banking")
        canvas.drawString(
            0.75 * inch, 10.1 * inch, "420 Montgomery Street, San Francisco, CA 94104"
        )
        canvas.drawString(0.75 * inch, 9.95 * inch, "SWIFT: WFBIUS6S | Member FDIC")

        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(HexColor("#1E3A8A"))  # Kore blue
        canvas.drawString(0.75 * inch, 0.5 * inch, "KORE COLLECTIVE PTY LTD")

        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(black)
        canvas.drawString(
            0.75 * inch,
            0.35 * inch,
            "Registration Number: 2020/118214/07 | Financial District, Johannesburg, South Africa",
        )
        canvas.drawString(
            0.75 * inch,
            0.25 * inch,
            "Email: settlements@kore.collective | Phone: +27 11 XXX XXXX",
        )

        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(7.75 * inch, 0.35 * inch, f"Page {doc.page}")

        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(red)
        canvas.drawCentredString(
            4.25 * inch,
            0.15 * inch,
            "CONFIDENTIAL - FINANCIAL TRANSACTION DOCUMENTATION",
        )

        canvas.restoreState()


def generate_comprehensive_branded_pdf():
    """Generate comprehensive branded PDF with all documentation components"""

    with open(
        "chase_business_980070_usd_comprehensive_pdf_documentation_20250912_213418.json",
        "r",
    ) as f:
        doc_data = json.load(f)

    pdf_filename = f"Chase_Business_980070_USD_Comprehensive_Flash_Settlement_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

    doc = BrandedDocTemplate(pdf_filename, pagesize=letter)

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        textColor=HexColor("#D4002A"),
        alignment=TA_CENTER,
    )

    heading_style = ParagraphStyle(
        "CustomHeading",
        parent=styles["Heading2"],
        fontSize=14,
        spaceAfter=12,
        textColor=HexColor("#1E3A8A"),
        alignment=TA_LEFT,
    )

    subheading_style = ParagraphStyle(
        "CustomSubHeading",
        parent=styles["Heading3"],
        fontSize=12,
        spaceAfter=8,
        textColor=HexColor("#374151"),
        alignment=TA_LEFT,
    )

    normal_style = ParagraphStyle(
        "CustomNormal",
        parent=styles["Normal"],
        fontSize=10,
        spaceAfter=6,
        alignment=TA_JUSTIFY,
    )

    story = []

    story.append(Spacer(1, 1 * inch))
    story.append(
        Paragraph("COMPREHENSIVE FINANCIAL TRANSFER DOCUMENTATION", title_style)
    )
    story.append(Spacer(1, 0.5 * inch))

    transaction_data = [
        ["Transaction Amount:", f"${doc_data['transaction_summary']['amount']}"],
        ["Beneficiary:", doc_data["transaction_summary"]["beneficiary_name"]],
        ["Account Number:", doc_data["transaction_summary"]["beneficiary_account"]],
        ["Bank:", doc_data["transaction_summary"]["beneficiary_bank"]],
        ["SWIFT Code:", doc_data["transaction_summary"]["beneficiary_swift"]],
        ["Settlement Type:", doc_data["transaction_summary"]["settlement_type"]],
        ["Execution Date:", doc_data["transaction_summary"]["execution_date"]],
        ["KoreID:", doc_data["document_metadata"]["kore_id"]],
    ]

    transaction_table = Table(transaction_data, colWidths=[2 * inch, 4 * inch])
    transaction_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )

    story.append(transaction_table)
    story.append(PageBreak())

    story.append(Paragraph("PACS.008 PAYMENT MESSAGE", heading_style))
    pacs_data = doc_data["pacs008_message"]

    pacs_content = f"""
    <b>Message ID:</b> {pacs_data['message_id']}<br/>
    <b>Instruction ID:</b> {pacs_data['instruction_id']}<br/>
    <b>Creation Date:</b> {pacs_data['creation_date_time']}<br/>
    <b>Settlement Method:</b> {pacs_data['settlement_method']}<br/>
    <b>Payment Type:</b> {pacs_data['payment_type']}<br/>
    <b>Amount:</b> {pacs_data['instructed_amount']['currency']} {pacs_data['instructed_amount']['amount']}<br/>
    <b>Debtor:</b> {pacs_data['debtor']['name']}<br/>
    <b>Debtor Agent:</b> {pacs_data['debtor_agent']['name']} ({pacs_data['debtor_agent']['bic']})<br/>
    <b>Creditor:</b> {pacs_data['creditor']['name']}<br/>
    <b>Creditor Agent:</b> {pacs_data['creditor_agent']['name']} ({pacs_data['creditor_agent']['bic']})<br/>
    <b>Remittance Info:</b> {' | '.join(pacs_data['remittance_information'])}
    """

    story.append(Paragraph(pacs_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("SWIFT MT103 CONFIRMATION", heading_style))
    mt103_data = doc_data["mt103_confirmation"]

    mt103_content = f"""
    <b>Message Type:</b> {mt103_data['message_type']}<br/>
    <b>Sender BIC:</b> {mt103_data['sender_bic']}<br/>
    <b>Receiver BIC:</b> {mt103_data['receiver_bic']}<br/>
    <b>Field 20 (Reference):</b> {mt103_data['field_20']}<br/>
    <b>Field 23B (Bank Operation):</b> {mt103_data['field_23b']}<br/>
    <b>Field 32A (Value Date/Currency/Amount):</b> {mt103_data['field_32a']}<br/>
    <b>Field 50K (Ordering Customer):</b> {mt103_data['field_50k'].replace(chr(10), '<br/>')}<br/>
    <b>Field 52A (Ordering Institution):</b> {mt103_data['field_52a']}<br/>
    <b>Field 59 (Beneficiary):</b> {mt103_data['field_59'].replace(chr(10), '<br/>')}<br/>
    <b>Field 70 (Remittance Info):</b> {mt103_data['field_70'].replace(chr(10), '<br/>')}<br/>
    <b>Field 71A (Details of Charges):</b> {mt103_data['field_71a']}<br/>
    <b>Processing Status:</b> {mt103_data['processing_status']['settlement_status']}
    """

    story.append(Paragraph(mt103_content, normal_style))
    story.append(PageBreak())

    story.append(Paragraph("PAYMENT SLIP", heading_style))
    slip_data = doc_data["payment_slip"]

    slip_table_data = [
        ["Slip ID:", slip_data["slip_id"]],
        ["Transaction Date:", slip_data["transaction_date"]],
        ["Transaction Time:", slip_data["transaction_time"]],
        ["Amount:", slip_data["amount"]],
        ["From Account:", slip_data["from_account"]],
        ["To Account:", slip_data["to_account"]],
        ["Reference:", slip_data["reference"]],
        ["Authorization:", slip_data["authorization"]],
        ["Status:", slip_data["status"]],
        ["Processing Time:", slip_data["processing_time"]],
    ]

    slip_table = Table(slip_table_data, colWidths=[2 * inch, 4 * inch])
    slip_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, black),
            ]
        )
    )

    story.append(slip_table)
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("DEEP LEDGER TRACES", heading_style))

    story.append(Paragraph("Level 3 Trace", subheading_style))
    level3_data = doc_data["deep_ledger_traces"]["level_3"]

    level3_content = f"""
    <b>Trace ID:</b> {level3_data['trace_id']}<br/>
    <b>Source Ledger:</b> {level3_data['source_ledger']}<br/>
    <b>Destination Ledger:</b> {level3_data['destination_ledger']}<br/>
    <b>Amount:</b> {level3_data['amount']}<br/>
    <b>Transaction Path:</b><br/>
    """

    for i, path in enumerate(level3_data["transaction_path"], 1):
        level3_content += f"&nbsp;&nbsp;{i}. {path}<br/>"

    story.append(Paragraph(level3_content, normal_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(Paragraph("Level 4 Trace", subheading_style))
    level4_data = doc_data["deep_ledger_traces"]["level_4"]

    level4_content = f"""
    <b>Trace ID:</b> {level4_data['trace_id']}<br/>
    <b>Detailed Routing:</b><br/>
    &nbsp;&nbsp;Originator: {level4_data['detailed_routing']['originator']}<br/>
    &nbsp;&nbsp;Originator FI: {level4_data['detailed_routing']['originator_fi']}<br/>
    &nbsp;&nbsp;Intermediary: {level4_data['detailed_routing']['intermediary_1']}<br/>
    &nbsp;&nbsp;Beneficiary FI: {level4_data['detailed_routing']['beneficiary_fi']}<br/>
    &nbsp;&nbsp;Beneficiary: {level4_data['detailed_routing']['beneficiary']}<br/>
    <b>Transaction Flow:</b><br/>
    &nbsp;&nbsp;Vault Debit: {level4_data['transaction_flow']['vault_debit']['status']}<br/>
    &nbsp;&nbsp;Wire Initiation: {level4_data['transaction_flow']['wire_initiation']['status']}<br/>
    &nbsp;&nbsp;Clearing: {level4_data['transaction_flow']['clearing_settlement']['status']}<br/>
    &nbsp;&nbsp;Final Credit: {level4_data['transaction_flow']['final_credit']['status']}
    """

    story.append(Paragraph(level4_content, normal_style))
    story.append(PageBreak())

    story.append(Paragraph("HUMMINGBIRD BEHAVIORAL TRACES", heading_style))

    for level in ["level_2", "level_3", "level_4", "level_5"]:
        level_num = level.split("_")[1]
        story.append(Paragraph(f"Level {level_num} Analysis", subheading_style))

        hbird_data = doc_data["hummingbird_traces"][level]
        hbird_content = f"<b>Trace ID:</b> {hbird_data['trace_id']}<br/>"

        for key, value in hbird_data.items():
            if key != "trace_id":
                formatted_key = key.replace("_", " ").title()
                hbird_content += f"<b>{formatted_key}:</b> {value}<br/>"

        story.append(Paragraph(hbird_content, normal_style))
        story.append(Spacer(1, 0.15 * inch))

    story.append(PageBreak())

    story.append(Paragraph("SNIFF SNIFF DOWNSTREAM TRACES", heading_style))

    for level in ["level_2", "level_3", "level_4", "level_5"]:
        level_num = level.split("_")[1]
        story.append(Paragraph(f"Level {level_num} Monitoring", subheading_style))

        sniff_data = doc_data["sniff_sniff_traces"][level]
        sniff_content = f"<b>Trace ID:</b> {sniff_data['trace_id']}<br/>"

        for key, value in sniff_data.items():
            if key != "trace_id":
                formatted_key = key.replace("_", " ").title()
                sniff_content += f"<b>{formatted_key}:</b> {value}<br/>"

        story.append(Paragraph(sniff_content, normal_style))
        story.append(Spacer(1, 0.15 * inch))

    story.append(PageBreak())

    story.append(Paragraph("LEDGER VERIFICATION", heading_style))

    story.append(Paragraph("Sender Ledger (Wells Fargo Vault)", subheading_style))
    sender_data = doc_data["sender_ledger"]
    sender_content = f"""
    <b>Ledger Name:</b> {sender_data['ledger_name']}<br/>
    <b>Server Location:</b> {sender_data['server_location']}<br/>
    <b>Account ID:</b> {sender_data['account_id']}<br/>
    <b>Pre-Transaction Balance:</b> {sender_data['pre_transaction_balance']}<br/>
    <b>Debit Amount:</b> {sender_data['debit_amount']}<br/>
    <b>Post-Transaction Balance:</b> {sender_data['post_transaction_balance']}<br/>
    <b>Status:</b> {sender_data['status']}<br/>
    <b>Verification Hash:</b> {sender_data['verification_hash']}
    """
    story.append(Paragraph(sender_content, normal_style))
    story.append(Spacer(1, 0.2 * inch))

    story.append(
        Paragraph("Receiver Ledger (Chase Business Account)", subheading_style)
    )
    receiver_data = doc_data["receiver_ledger"]
    receiver_content = f"""
    <b>Ledger Name:</b> {receiver_data['ledger_name']}<br/>
    <b>Server Location:</b> {receiver_data['server_location']}<br/>
    <b>Account ID:</b> {receiver_data['account_id']}<br/>
    <b>Pre-Transaction Balance:</b> {receiver_data['pre_transaction_balance']}<br/>
    <b>Credit Amount:</b> {receiver_data['credit_amount']}<br/>
    <b>Post-Transaction Balance:</b> {receiver_data['post_transaction_balance']}<br/>
    <b>Status:</b> {receiver_data['status']}<br/>
    <b>Verification Hash:</b> {receiver_data['verification_hash']}
    """
    story.append(Paragraph(receiver_content, normal_style))
    story.append(PageBreak())

    story.append(Paragraph("AML COMPLIANCE DOCUMENTATION", heading_style))
    aml_data = doc_data["aml_compliance"]

    aml_content = f"""
    <b>Screening ID:</b> {aml_data['screening_id']}<br/>
    <b>Screening Timestamp:</b> {aml_data['screening_timestamp']}<br/>
    <b>Beneficiary Screening:</b><br/>
    &nbsp;&nbsp;Name Check: {aml_data['beneficiary_screening']['name_check']}<br/>
    &nbsp;&nbsp;Sanctions Screening: {aml_data['beneficiary_screening']['sanctions_screening']}<br/>
    &nbsp;&nbsp;PEP Screening: {aml_data['beneficiary_screening']['pep_screening']}<br/>
    &nbsp;&nbsp;Adverse Media: {aml_data['beneficiary_screening']['adverse_media']}<br/>
    &nbsp;&nbsp;Risk Rating: {aml_data['beneficiary_screening']['risk_rating']}<br/>
    <b>Transaction Monitoring:</b><br/>
    &nbsp;&nbsp;Amount Threshold: {aml_data['transaction_monitoring']['amount_threshold']}<br/>
    &nbsp;&nbsp;Velocity Check: {aml_data['transaction_monitoring']['velocity_check']}<br/>
    &nbsp;&nbsp;Pattern Analysis: {aml_data['transaction_monitoring']['pattern_analysis']}<br/>
    &nbsp;&nbsp;Geographic Risk: {aml_data['transaction_monitoring']['geographic_risk']}<br/>
    <b>Compliance Certifications:</b><br/>
    """

    for cert in aml_data["compliance_certifications"]:
        aml_content += f"&nbsp;&nbsp;✓ {cert}<br/>"

    story.append(Paragraph(aml_content, normal_style))
    story.append(PageBreak())

    story.append(Paragraph("COMPLIANCE CERTIFICATE", heading_style))
    cert_data = doc_data["compliance_certificate"]

    cert_content = f"""
    <b>Certificate ID:</b> {cert_data['certificate_id']}<br/>
    <b>Issued By:</b> {cert_data['issued_by']}<br/>
    <b>Issue Date:</b> {cert_data['issue_date']}<br/>
    <b>Validity Period:</b> {cert_data['validity_period']}<br/>
    <b>Compliance Standards:</b><br/>
    """

    for standard in cert_data["compliance_standards"]:
        cert_content += f"&nbsp;&nbsp;✓ {standard}<br/>"

    cert_content += f"""
    <b>Digital Signature:</b> {cert_data['digital_signature']}<br/>
    <b>Blockchain Anchor:</b> {cert_data['blockchain_anchor']}
    """

    story.append(Paragraph(cert_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    story.append(Paragraph("VAULT RELEASE NOTES", heading_style))
    release_data = doc_data["release_notes"]

    release_content = f"""
    <b>Release ID:</b> {release_data['release_id']}<br/>
    <b>Release Timestamp:</b> {release_data['release_timestamp']}<br/>
    <b>Operation:</b> {release_data['release_summary']['operation']}<br/>
    <b>Amount:</b> {release_data['release_summary']['amount']}<br/>
    <b>Beneficiary:</b> {release_data['release_summary']['beneficiary']}<br/>
    <b>Status:</b> {release_data['release_summary']['status']}<br/>
    <b>Workflow Steps:</b><br/>
    """

    for step in release_data["release_summary"]["workflow_steps"]:
        release_content += f"&nbsp;&nbsp;{step}<br/>"

    story.append(Paragraph(release_content, normal_style))
    story.append(PageBreak())

    story.append(Paragraph("DIGITAL NOTARIZATION & SIGNATURES", heading_style))
    notary_data = doc_data["digital_notarization"]

    notary_content = f"""
    <b>Notarization ID:</b> {notary_data['notarization_id']}<br/>
    <b>Notarization Timestamp:</b> {notary_data['notarization_timestamp']}<br/>
    <b>Authorized Signatories:</b><br/>
    """

    for authority in notary_data["notary_authorities"]:
        notary_content += f"""
        &nbsp;&nbsp;<b>{authority['name']}</b> - {authority['role']}<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;Signature: {authority['signature']}<br/>
        &nbsp;&nbsp;&nbsp;&nbsp;Timestamp: {authority['timestamp']}<br/>
        """
        if "notary_seal" in authority:
            notary_content += (
                f"&nbsp;&nbsp;&nbsp;&nbsp;Notary Seal: {authority['notary_seal']}<br/>"
            )
        notary_content += "<br/>"

    notary_content += f"""
    <b>Blockchain Verification:</b><br/>
    &nbsp;&nbsp;Network: {notary_data['blockchain_verification']['blockchain_network']}<br/>
    &nbsp;&nbsp;Block Hash: {notary_data['blockchain_verification']['block_hash']}<br/>
    &nbsp;&nbsp;Transaction Hash: {notary_data['blockchain_verification']['transaction_hash']}<br/>
    &nbsp;&nbsp;Confirmations: {notary_data['blockchain_verification']['confirmation_count']}<br/>
    &nbsp;&nbsp;Immutable Record: {notary_data['blockchain_verification']['immutable_record']}<br/>
    <b>Legal Attestation:</b><br/>
    &nbsp;&nbsp;Document Authenticity: {notary_data['legal_attestation']['document_authenticity']}<br/>
    &nbsp;&nbsp;Signature Validity: {notary_data['legal_attestation']['signature_validity']}<br/>
    &nbsp;&nbsp;Legal Standing: {notary_data['legal_attestation']['legal_standing']}
    """

    story.append(Paragraph(notary_content, normal_style))

    doc.build(story)

    print(f"✅ Comprehensive branded PDF generated: {pdf_filename}")
    print(f"📄 Document includes:")
    print(f"   • Wells Fargo Bank letterhead with corporate branding")
    print(f"   • Kore Collective Pty Ltd letterhead (Reg: 2020/118214/07)")
    print(f"   • Complete PACS008 and MT103 documentation")
    print(f"   • Payment slip with processing details")
    print(f"   • Deep ledger traces (Levels 3-4)")
    print(f"   • Hummingbird behavioral traces (Levels 2-5)")
    print(f"   • Sniff sniff downstream traces (Levels 2-5)")
    print(f"   • Sender and receiver ledger verification")
    print(f"   • Complete AML compliance documentation")
    print(f"   • Compliance certificate with standards")
    print(f"   • Vault release notes and workflow")
    print(f"   • Five-authority digital notarization")
    print(f"   • Blockchain verification and legal attestation")
    print(f"   • Professional formatting with confidentiality notices")

    return pdf_filename


if __name__ == "__main__":
    generate_comprehensive_branded_pdf()
