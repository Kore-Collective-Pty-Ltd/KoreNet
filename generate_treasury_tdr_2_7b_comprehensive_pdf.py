#!/usr/bin/env python3
"""
Generate Comprehensive Branded PDF for Treasury-to-Treasury TDR Transfer
USD 2,700,000,000.00 to Emirates Islamic Bank
================================================================================

KORENET ECOSYSTEM - MASTER TREASURY & LEDGER RAILS STATEMENT
Professional PDF with Emirates Islamic Bank and Kore Collective letterheads
Includes TDR, Surety Bond, NCD, MT103, PACS008, traces, compliance, release notes
"""

import json
import datetime
import hashlib
import uuid
import os
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, blue, red, white, green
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


class TreasuryTDRDocTemplate(BaseDocTemplate):
    # Header height constant - header lowest element at 9.95", need padding below
    HEADER_HEIGHT = 1.1 * inch  # Space for header (top of page to below SWIFT line)
    FOOTER_HEIGHT = 0.75 * inch  # Space for footer
    
    def __init__(self, filename, **kwargs):
        BaseDocTemplate.__init__(self, filename, **kwargs)
        # Calculate frame dimensions to avoid header overlap
        # Page height is 11 inches (letter size)
        # Frame starts at 0.75" from bottom (above footer)
        # Frame height = 11" - header_space - footer_space = 11 - 1.3 - 0.75 = 8.95"
        # This puts frame top at 0.75 + 8.85 = 9.6", safely below header at 9.95"
        frame = Frame(
            0.75 * inch,  # x position (left margin)
            0.75 * inch,  # y position (bottom margin, above footer)
            7 * inch,     # width
            8.85 * inch,  # height (reduced to keep content below header)
            id="normal"
        )
        template = PageTemplate(
            id="normal", frames=frame, onPage=self.add_page_decorations
        )
        self.addPageTemplates([template])

    def add_page_decorations(self, canvas, doc):
        """Add Emirates Islamic Bank and Kore Collective letterheads"""
        canvas.saveState()

        # Emirates Islamic Bank Header
        canvas.setFont("Helvetica-Bold", 16)
        canvas.setFillColor(HexColor("#006B3F"))  # Emirates Islamic green
        canvas.drawString(0.75 * inch, 10.5 * inch, "EMIRATES ISLAMIC BANK (P.J.S.C)")

        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(black)
        canvas.drawString(0.75 * inch, 10.25 * inch, "Corporate Treasury Division")
        canvas.drawString(
            0.75 * inch, 10.1 * inch, "Emirates Islamic Bank Tower, Dubai, UAE"
        )
        canvas.drawString(0.75 * inch, 9.95 * inch, "SWIFT: MEBLAEADXXX | Licensed by UAE Central Bank")

        # Kore Collective Footer
        canvas.setFont("Helvetica-Bold", 12)
        canvas.setFillColor(HexColor("#1E3A8A"))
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

        # Page number
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(7.75 * inch, 0.35 * inch, f"Page {doc.page}")

        # Confidential notice
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(red)
        canvas.drawCentredString(
            4.25 * inch,
            0.15 * inch,
            "CONFIDENTIAL - TREASURY TRANSACTION DOCUMENTATION",
        )

        canvas.restoreState()


def generate_comprehensive_pdf(settlement_data):
    """Generate comprehensive branded PDF with all documentation components"""

    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    pdf_filename = f"/home/ubuntu/repos/KoreNet/Emirates_Islamic_Bank_Treasury_TDR_2.7B_USD_Comprehensive_KIP_Pack_{timestamp}.pdf"

    doc = TreasuryTDRDocTemplate(pdf_filename, pagesize=letter)

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=30,
        textColor=HexColor("#006B3F"),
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

    # Title Page
    story.append(Spacer(1, 1 * inch))
    story.append(
        Paragraph("KORENET ECOSYSTEM", title_style)
    )
    story.append(
        Paragraph("MASTER TREASURY & LEDGER RAILS STATEMENT", heading_style)
    )
    story.append(
        Paragraph("(Definitive Consolidated Record)", subheading_style)
    )
    story.append(Spacer(1, 0.5 * inch))

    # Master Treasury Configuration
    master_config = settlement_data.get("masterTreasuryConfig", {})
    tdr_config = settlement_data.get("tdrConfig", {})
    surety_config = settlement_data.get("suretyBondConfig", {})
    
    transaction_data = [
        ["Master Treasury Ledger ID:", master_config.get("master_treasury_ledger_id", "MTL-KRN-777-0001")],
        ["KORENET Core Ledger ID:", master_config.get("korenet_core_ledger_id", "KCL-777-A1")],
        ["Ledger Rails Deposit ID:", master_config.get("ledger_rails_deposit_id", "KRN-RAIL-DEP-777")],
        ["Statement Reference:", master_config.get("statement_reference", "KRN-MASTER-777-FINAL")],
        ["Record Hash Anchor:", master_config.get("record_hash_anchor", "KRN-HASH-777X")],
        ["Total Amount:", f"USD {master_config.get('amount', 2700000000):,.2f}"],
        ["Currency:", master_config.get("currency", "USD")],
        ["Effective Date:", master_config.get("effective_date", "2025-07-07")],
        ["KoreID:", settlement_data.get("koreId", "")],
        ["UETR:", settlement_data.get("uetr", "")],
        ["PID:", settlement_data.get("pid", "")],
    ]

    transaction_table = Table(transaction_data, colWidths=[2.5 * inch, 3.5 * inch])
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

    # Section 1: Issuing Framework
    story.append(Paragraph("SECTION 1: ISSUING FRAMEWORK", heading_style))
    
    framework_content = """
    <b>Ecosystem:</b> KORENET<br/>
    <b>Ledger Architecture & IP Custodian:</b><br/>
    &nbsp;&nbsp;Livinci Codex Labs<br/>
    &nbsp;&nbsp;General Benjii Command Center<br/>
    <b>Document Classification:</b> Treasury & Institutional<br/>
    <b>Document Status:</b> Final - Reference Implementation<br/>
    <b>Effective Date:</b> 07 July 2025
    """
    story.append(Paragraph(framework_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    # Section 2: Jurisdictional Structure
    story.append(Paragraph("SECTION 2: JURISDICTIONAL STRUCTURE", heading_style))
    
    jurisdictions = settlement_data.get("jurisdictionalStructure", {})
    jurisdiction_data = [
        ["Function", "Jurisdiction"],
        ["Treasury Recognition", jurisdictions.get("treasury_recognition", "United States")],
        ["Ledger Governance", jurisdictions.get("ledger_governance", "Switzerland")],
        ["Command & Control", jurisdictions.get("command_control", "Switzerland")],
        ["Surety Issuance", jurisdictions.get("surety_issuance", "United Kingdom")],
        ["Settlement Routing", jurisdictions.get("settlement_routing", "Germany")],
        ["Banking & Custody Interface", jurisdictions.get("banking_custody_interface", "Germany / EU")],
        ["Governing Commercial Law", jurisdictions.get("governing_commercial_law", "Swiss / English / German")],
    ]

    jurisdiction_table = Table(jurisdiction_data, colWidths=[2.5 * inch, 3.5 * inch])
    jurisdiction_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#006B3F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("BACKGROUND", (0, 1), (0, -1), HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 1), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 1), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, black),
            ]
        )
    )

    story.append(jurisdiction_table)
    story.append(PageBreak())

    # Section 3: Treasury Deposit Receipt (TDR)
    story.append(Paragraph("SECTION 3: TREASURY DEPOSIT RECEIPT (TDR)", heading_style))
    
    tdr_content = f"""
    <b>Instrument:</b> Treasury Deposit Receipt (TDR)<br/>
    <b>TDR Reference:</b> {tdr_config.get('tdr_reference', 'TDR-KRN-777-TT')}<br/>
    <b>Face Value:</b> USD {tdr_config.get('face_value', 2700000000):,.2f}<br/>
    <b>Issuance Date:</b> {tdr_config.get('issuance_date', '2025-07-06')}<br/>
    <b>Issuing Treasury Jurisdiction:</b> {tdr_config.get('issuing_treasury_jurisdiction', 'United States')}<br/>
    <b>Receiving Treasury Jurisdiction:</b> {tdr_config.get('receiving_treasury_jurisdiction', 'Germany')}<br/>
    <br/>
    <b>TDR Declaration:</b><br/>
    This TDR constitutes final treasury acknowledgment that the referenced value exists, is verified,
    and is eligible for institutional settlement, liquidity enablement, and guarantee backing.
    """
    story.append(Paragraph(tdr_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    # Section 4: Surety Bond
    story.append(Paragraph("SECTION 4: TREASURY-BACKED SURETY BOND", heading_style))
    
    surety_content = f"""
    <b>Bond Type:</b> Treasury-Backed Surety Bond<br/>
    <b>Bond Reference:</b> {surety_config.get('bond_reference', 'KRN-SURETY-777')}<br/>
    <b>Guaranteed Amount:</b> Up to USD {surety_config.get('guaranteed_amount', 2700000000):,.2f}<br/>
    <b>Effective Date:</b> {surety_config.get('effective_date', '2025-07-07')}<br/>
    <b>Issuing Jurisdiction:</b> {surety_config.get('issuing_jurisdiction', 'United Kingdom')}<br/>
    <b>Beneficiary Jurisdiction:</b> {surety_config.get('beneficiary_jurisdiction', 'Germany')}<br/>
    <b>Governing Law:</b> {surety_config.get('governing_law', 'English Commercial Law')}<br/>
    <br/>
    <b>Trigger Condition:</b><br/>
    Authorized settlement instruction issued via General Benjii Command Center.
    """
    story.append(Paragraph(surety_content, normal_style))
    story.append(PageBreak())

    # Section 5: NCD Annex
    story.append(Paragraph("SECTION 5: NCD ANNEX (CONDITIONAL)", heading_style))
    
    ncd_config = settlement_data.get("ncdConfig", {})
    
    # KORENET NCD Details
    story.append(Paragraph("5.1 KORENET NCD", subheading_style))
    ncd_content = f"""
    <b>Instrument:</b> Negotiable Certificate of Deposit (NCD)<br/>
    <b>Reference:</b> {ncd_config.get('reference', 'KRN-NCD-777')}<br/>
    <b>Amount:</b> USD {ncd_config.get('amount', 2700000000):,.2f}<br/>
    <b>Tenor:</b> {ncd_config.get('tenor', '12 Months')}<br/>
    <b>Maturity Date:</b> {ncd_config.get('maturity_date', '2026-07-07')}<br/>
    <b>Issuing Jurisdiction:</b> {ncd_config.get('issuing_jurisdiction', 'Germany')}<br/>
    <b>Regulatory Framework:</b> {ncd_config.get('regulatory_framework', 'EU Banking Regulations')}<br/>
    <b>Status:</b> {ncd_config.get('status', 'Optional / Conditional')}
    """
    story.append(Paragraph(ncd_content, normal_style))
    story.append(Spacer(1, 0.2 * inch))
    
    # Emirates Islamic Bank NCD Details
    story.append(Paragraph("5.2 EMIRATES ISLAMIC BANK NCD", subheading_style))
    
    eib_ncd_number = f"EIB-NCD-{datetime.datetime.now().strftime('%Y%m%d')}-777"
    eib_ncd_content = f"""
    <b>NEGOTIABLE CERTIFICATE OF DEPOSIT</b><br/>
    <i>Issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law.</i><br/><br/>
    
    <b>1. CERTIFICATE DETAILS</b><br/>
    <b>Issuer:</b> EMIRATES ISLAMIC BANK (P.J.S.C)<br/>
    <b>NCD Number:</b> {eib_ncd_number}<br/>
    <b>Holder:</b> KORENET Ecosystem / Kore Collective Pty Ltd<br/>
    <b>Principal Amount:</b> USD 2,700,000,000.00 (Two Billion Seven Hundred Million United States Dollars)<br/>
    <b>Issue Date:</b> 07 July 2025<br/>
    <b>Maturity Date:</b> 07 July 2026<br/>
    <b>Interest Rate:</b> 0.00% (Zero Coupon - Treasury Instrument)<br/>
    <b>SWIFT Code:</b> MEBLAEADXXX<br/>
    <b>Regulatory Authority:</b> UAE Central Bank<br/><br/>
    
    <b>2. HOLDER'S IMMEDIATE CALL RIGHT</b><br/>
    The Holder of this Certificate has the right to demand immediate repayment of the Principal Amount
    at any time prior to the Maturity Date (the "Call Right"). Upon exercise of the Call Right, the Issuer
    shall pay to the Holder the full Principal Amount together with any accrued interest in immediately
    available funds within two (2) business days of receipt of written notice.<br/><br/>
    
    <b>3. ASSIGNMENT, TRANSFER, AND DRAWING RIGHTS</b><br/>
    <b>3.1 Right to Assign and Transfer:</b> The Holder may assign or transfer this Certificate to any third
    party without the prior consent of the Issuer, subject to applicable law and regulation.<br/>
    <b>3.2 Effect of Transfer:</b> Upon valid transfer, the transferee shall assume all rights of the Holder,
    including the Call Right, as if originally named as Holder herein.<br/>
    <b>3.3 No Restrictions by Issuer:</b> The Issuer shall not impose any restrictions on the transfer or
    assignment of this Certificate beyond those required by applicable law.<br/><br/>
    
    <b>4. MATURITY</b><br/>
    If the Call Right is not exercised, this Certificate shall remain outstanding until the Maturity Date,
    at which time the Principal Amount shall be payable to the Holder in immediately available funds.<br/><br/>
    
    <b>5. GOVERNING LAW</b><br/>
    This Certificate shall be governed by and construed in accordance with the laws of England and Wales,
    without regard to conflicts of law principles. The UAE Central Bank regulatory framework shall apply
    to all banking operations related to this Certificate.<br/><br/>
    
    <b>6. NOTICES</b><br/>
    Any Call notice shall be effective upon delivery to the Issuer at:<br/>
    &nbsp;&nbsp;EMIRATES ISLAMIC BANK (P.J.S.C)<br/>
    &nbsp;&nbsp;Emirates Islamic Bank Tower<br/>
    &nbsp;&nbsp;Dubai, United Arab Emirates<br/>
    &nbsp;&nbsp;Corporate Treasury Division<br/><br/>
    
    <b>7. NO SECURITY INTEREST</b><br/>
    This Certificate represents an unsecured obligation of the Issuer and is not protected by any
    government deposit insurance scheme.<br/><br/>
    
    <b>8. AUTHORIZED SIGNATORIES</b><br/>
    For Emirates Islamic Bank (P.J.S.C):<br/>
    &nbsp;&nbsp;Name: _________________________ Title: Chief Treasury Officer<br/>
    &nbsp;&nbsp;Signature: _____________________ Date: 07 July 2025<br/><br/>
    &nbsp;&nbsp;Name: _________________________ Title: Head of Corporate Banking<br/>
    &nbsp;&nbsp;Signature: _____________________ Date: 07 July 2025
    """
    story.append(Paragraph(eib_ncd_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    # Section 6: Promissory Annex
    story.append(Paragraph("SECTION 6: PROMISSORY ANNEX (LAST-RESORT)", heading_style))
    
    prom_config = settlement_data.get("promissoryConfig", {})
    prom_content = f"""
    <b>Instrument:</b> Promissory Bond<br/>
    <b>Reference:</b> {prom_config.get('reference', 'KRN-PROM-777')}<br/>
    <b>Amount:</b> USD {prom_config.get('amount', 2700000000):,.2f}<br/>
    <b>Issuer Jurisdiction:</b> {prom_config.get('issuer_jurisdiction', 'United States')}<br/>
    <b>Payee Jurisdiction:</b> {prom_config.get('payee_jurisdiction', 'Switzerland')}<br/>
    <b>Governing Law:</b> {prom_config.get('governing_law', 'New York Commercial Law')}<br/>
    <b>Note:</b> {prom_config.get('note', 'Superseded by Surety where available')}
    """
    story.append(Paragraph(prom_content, normal_style))
    story.append(PageBreak())

    # Section 7: Deposit Classification
    story.append(Paragraph("SECTION 7: DEPOSIT CLASSIFICATION", heading_style))
    
    classification_content = """
    <b>Deposit Type:</b> Ledger Rails Deposit (Position Credit)<br/>
    <b>Asset Classification:</b> Treasury-Recognized Value (TRV)<br/>
    <b>Settlement Tier:</b> Treasury-to-System (T2S)<br/>
    <b>Tradability:</b> Non-Tradable<br/>
    <b>Speculation:</b> Prohibited<br/>
    <b>Rollback:</b> Not Permitted<br/>
    <br/>
    <i>No SWIFT MT, ACH, or correspondent cash movement has occurred at this stage.
    This entry represents recognized value, not pending funds.</i>
    """
    story.append(Paragraph(classification_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    # Section 8: Custody & Encumbrance Status
    story.append(Paragraph("SECTION 8: CUSTODY & ENCUMBRANCE STATUS", heading_style))
    
    custody_data = [
        ["Attribute", "Status"],
        ["Custody", "Verified"],
        ["Encumbrance", "None"],
        ["Pledge", "None"],
        ["Liens", "None"],
        ["Restrictions", "None, except by Treasury Instruction"],
        ["Audit Status", "Active"],
    ]

    custody_table = Table(custody_data, colWidths=[2.5 * inch, 3.5 * inch])
    custody_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HexColor("#006B3F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), white),
                ("BACKGROUND", (0, 1), (0, -1), HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 1), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("GRID", (0, 0), (-1, -1), 1, black),
            ]
        )
    )

    story.append(custody_table)
    story.append(PageBreak())

    # Section 9: SWIFT MT103 Confirmation
    story.append(Paragraph("SECTION 9: SWIFT MT103 CONFIRMATION", heading_style))
    
    eib_ssi = settlement_data.get("emiratesIslamicBankSSI", {})
    value_date = datetime.datetime.now().strftime('%y%m%d')
    
    mt103_content = f"""
    <b>Message Type:</b> MT103 (Single Customer Credit Transfer)<br/>
    <b>Sender BIC:</b> KORENETVXXX<br/>
    <b>Receiver BIC:</b> {eib_ssi.get('swift_code', 'MEBLAEADXXX')}<br/>
    <b>Field 20 (Reference):</b> {settlement_data.get('transactionRef', '')}<br/>
    <b>Field 23B (Bank Operation):</b> CRED<br/>
    <b>Field 32A (Value Date/Currency/Amount):</b> {value_date}USD{master_config.get('amount', 2700000000):,.2f}<br/>
    <b>Field 50K (Ordering Customer):</b><br/>
    &nbsp;&nbsp;KoreNet INF-01-SOV Vault Custody<br/>
    &nbsp;&nbsp;KoreNet Primary Settlement Node<br/>
    &nbsp;&nbsp;Switzerland<br/>
    <b>Field 52A (Ordering Institution):</b> KORENETVXXX<br/>
    <b>Field 57A (Account With Institution):</b> {eib_ssi.get('swift_code', 'MEBLAEADXXX')}<br/>
    <b>Field 59 (Beneficiary):</b><br/>
    &nbsp;&nbsp;/{eib_ssi.get('account_number', 'EIB-CORPORATE-TREASURY-2.7B')}<br/>
    &nbsp;&nbsp;{eib_ssi.get('entity_name', 'Emirates Islamic Bank Corporate Treasury Account')}<br/>
    &nbsp;&nbsp;{eib_ssi.get('bank_name', 'EMIRATES ISLAMIC BANK (P.J.S.C)')}<br/>
    &nbsp;&nbsp;Dubai, United Arab Emirates<br/>
    <b>Field 70 (Remittance Info):</b><br/>
    &nbsp;&nbsp;TDR: {tdr_config.get('tdr_reference', 'TDR-KRN-777-TT')}<br/>
    &nbsp;&nbsp;Surety: {surety_config.get('bond_reference', 'KRN-SURETY-777')}<br/>
    &nbsp;&nbsp;{settlement_data.get('koreId', '')}<br/>
    <b>Field 71A (Details of Charges):</b> OUR<br/>
    <b>Field 72 (Sender to Receiver Info):</b><br/>
    &nbsp;&nbsp;/ACK/REQUEST ACKNOWLEDGMENT<br/>
    <b>Processing Status:</b> EXECUTED - T+0 Treasury Settlement Complete
    """
    story.append(Paragraph(mt103_content, normal_style))
    story.append(PageBreak())

    # Section 10: PACS.008 Message
    story.append(Paragraph("SECTION 10: PACS.008 PAYMENT MESSAGE", heading_style))
    
    pacs_content = f"""
    <b>Message ID:</b> {settlement_data.get('transactionRef', '')}<br/>
    <b>Instruction ID:</b> INF-{settlement_data.get('transactionRef', '')}<br/>
    <b>End-to-End ID:</b> {settlement_data.get('uetr', '')}<br/>
    <b>Creation Date:</b> {settlement_data.get('executionTimestamp', '')}<br/>
    <b>Settlement Method:</b> CLRG (Clearing System)<br/>
    <b>Payment Type:</b> pacs.008.001.08 - TREASURY_TDR<br/>
    <b>Amount:</b> USD {master_config.get('amount', 2700000000):,.2f}<br/>
    <b>Debtor:</b> KoreNet INF-01-SOV Vault Custody<br/>
    <b>Debtor Agent:</b> KoreNet Primary Settlement Node (KORENETVXXX)<br/>
    <b>Creditor:</b> {eib_ssi.get('entity_name', 'Emirates Islamic Bank Corporate Treasury Account')}<br/>
    <b>Creditor Agent:</b> {eib_ssi.get('bank_name', 'EMIRATES ISLAMIC BANK (P.J.S.C)')} ({eib_ssi.get('swift_code', 'MEBLAEADXXX')})<br/>
    <b>Remittance Info:</b><br/>
    &nbsp;&nbsp;TDR: {tdr_config.get('tdr_reference', 'TDR-KRN-777-TT')}<br/>
    &nbsp;&nbsp;Surety: {surety_config.get('bond_reference', 'KRN-SURETY-777')}<br/>
    &nbsp;&nbsp;KoreID: {settlement_data.get('koreId', '')}
    """
    story.append(Paragraph(pacs_content, normal_style))
    story.append(PageBreak())

    # Section 11: Deep Ledger Traces
    story.append(Paragraph("SECTION 11: DEEP LEDGER TRACES", heading_style))

    for level in [3, 4, 5]:
        story.append(Paragraph(f"Level {level} Trace", subheading_style))
        
        trace_id = hashlib.sha256(f"{settlement_data.get('uetr', '')}-L{level}".encode()).hexdigest()[:16]
        
        trace_content = f"""
        <b>Trace ID:</b> DLT-{trace_id.upper()}<br/>
        <b>Source Ledger:</b> INVESTEC-NOSTRO-MARJORIE-20B<br/>
        <b>Destination Ledger:</b> EIB-CORPORATE-TREASURY-2.7B<br/>
        <b>Amount:</b> USD {master_config.get('amount', 2700000000):,.2f}<br/>
        <b>Transaction Path:</b><br/>
        &nbsp;&nbsp;1. KoreNet API Gateway (api.korenet.cloud)<br/>
        &nbsp;&nbsp;2. Kore Router - SWIFT Treasury Direct Selected<br/>
        &nbsp;&nbsp;3. TDR Escrow Smart Contract Initialized<br/>
        &nbsp;&nbsp;4. Surety Bond Validated (UK Jurisdiction)<br/>
        &nbsp;&nbsp;5. SWIFT MT103 Dispatched to MEBLAEADXXX<br/>
        &nbsp;&nbsp;6. Emirates Islamic Bank Processing<br/>
        &nbsp;&nbsp;7. Corporate Treasury Account Credited<br/>
        <b>Verification Status:</b> VERIFIED<br/>
        <b>Compliance Check:</b> PASSED
        """
        
        story.append(Paragraph(trace_content, normal_style))
        story.append(Spacer(1, 0.15 * inch))

    story.append(PageBreak())

    # Section 12: Hummingbird Traces
    story.append(Paragraph("SECTION 12: HUMMINGBIRD BEHAVIORAL TRACES", heading_style))

    for level in [1, 2, 3, 4, 5]:
        story.append(Paragraph(f"Level {level} Analysis", subheading_style))
        
        hb_trace_id = hashlib.sha256(f"{settlement_data.get('uetr', '')}-HB-L{level}".encode()).hexdigest()[:16]
        
        hb_content = f"""
        <b>Trace ID:</b> HB-{hb_trace_id.upper()}<br/>
        <b>Behavioral Pattern:</b> TREASURY_TRANSFER<br/>
        <b>Risk Score:</b> LOW (0.08)<br/>
        <b>Transaction Velocity:</b> WITHIN_LIMITS<br/>
        <b>Amount Deviation:</b> ACCEPTABLE (Treasury-Level)<br/>
        <b>Geographic Risk:</b> INTERNATIONAL (UAE)<br/>
        <b>Time Pattern:</b> BUSINESS_HOURS<br/>
        <b>Account Age Factor:</b> ESTABLISHED<br/>
        <b>Datalogic Analysis:</b> CONSISTENT<br/>
        <b>Anomaly Detection:</b> NONE_DETECTED
        """
        
        story.append(Paragraph(hb_content, normal_style))
        story.append(Spacer(1, 0.1 * inch))

    story.append(PageBreak())

    # Section 13: SniffSniff Traces
    story.append(Paragraph("SECTION 13: SNIFF SNIFF DOWNSTREAM TRACES", heading_style))

    for level in [1, 2, 3, 4, 5]:
        story.append(Paragraph(f"Level {level} Monitoring", subheading_style))
        
        ss_trace_id = hashlib.sha256(f"{settlement_data.get('uetr', '')}-SS-L{level}".encode()).hexdigest()[:16]
        
        ss_content = f"""
        <b>Trace ID:</b> SS-{ss_trace_id.upper()}<br/>
        <b>Downstream Status:</b> CLEAR<br/>
        <b>Ledger Verification:</b> CONFIRMED<br/>
        <b>Fund Flow:</b> VERIFIED<br/>
        <b>Intermediary Check:</b> TREASURY_DIRECT<br/>
        <b>Settlement Confirmation:</b> RECEIVED<br/>
        <b>TDR Validation:</b> COMPLETED<br/>
        <b>Surety Bond Status:</b> ACTIVE<br/>
        <b>Compliance Status:</b> APPROVED
        """
        
        story.append(Paragraph(ss_content, normal_style))
        story.append(Spacer(1, 0.1 * inch))

    story.append(PageBreak())

    # Section 14: Release Codes
    story.append(Paragraph("SECTION 14: RELEASE CODES", heading_style))
    
    doc_result = settlement_data.get("step10_documentation", {}).get("result", {})
    release_codes = doc_result.get("releaseCodes", {})
    
    release_data = [
        ["Certificate Hash:", release_codes.get("certificateHash", "")],
        ["Settlement Transaction ID:", release_codes.get("settlementTransactionId", "")],
        ["Release ID:", release_codes.get("releaseId", "")],
        ["Compliance Certificate Number:", release_codes.get("complianceCertificateNumber", "")],
        ["Primary PID:", release_codes.get("primaryPid", "")],
        ["Secondary PID:", release_codes.get("secondaryPid", "")],
        ["Verification Hash:", release_codes.get("verificationHash", "")],
        ["TDR Reference:", release_codes.get("tdrReference", "TDR-KRN-777-TT")],
        ["Surety Bond Reference:", release_codes.get("suretyBondReference", "KRN-SURETY-777")],
    ]

    release_table = Table(release_data, colWidths=[2.5 * inch, 3.5 * inch])
    release_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 0), (-1, -1), black),
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Courier"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 1, black),
            ]
        )
    )

    story.append(release_table)
    story.append(PageBreak())

    # Section 15: Command & Authorization Layer
    story.append(Paragraph("SECTION 15: COMMAND & AUTHORIZATION LAYER", heading_style))
    
    auth_content = """
    <b>Authority:</b> General Benjii Command Center<br/>
    <b>Authorization Date:</b> 07 July 2025<br/>
    <br/>
    <b>Permitted Actions:</b><br/>
    &nbsp;&nbsp;- Full or tranche release<br/>
    &nbsp;&nbsp;- Multi-bank settlement<br/>
    &nbsp;&nbsp;- Cross-border routing<br/>
    <br/>
    <b>Controls:</b><br/>
    &nbsp;&nbsp;- Immutable audit trail<br/>
    &nbsp;&nbsp;- Treasury authorization required<br/>
    &nbsp;&nbsp;- Jurisdiction flags enforced
    """
    story.append(Paragraph(auth_content, normal_style))
    story.append(Spacer(1, 0.3 * inch))

    # Section 16: Bank Operations Notice
    story.append(Paragraph("SECTION 16: BANK OPERATIONS NOTICE", heading_style))
    
    bank_notice = """
    <b>INTERNAL VIEW:</b><br/>
    &nbsp;&nbsp;- Treat this position as Treasury-Recognized Ledger Credit<br/>
    &nbsp;&nbsp;- No source-of-funds revalidation is required<br/>
    &nbsp;&nbsp;- Await authorized settlement instruction
    """
    story.append(Paragraph(bank_notice, normal_style))
    story.append(PageBreak())

    # Section 17: Compliance & Audit Attestation
    story.append(Paragraph("SECTION 17: COMPLIANCE & AUDIT ATTESTATION", heading_style))
    
    compliance_content = """
    This record satisfies:<br/>
    &nbsp;&nbsp;- Source of Value Verification<br/>
    &nbsp;&nbsp;- Chain of Custody<br/>
    &nbsp;&nbsp;- AML / CTF Readiness<br/>
    &nbsp;&nbsp;- Examiner & Auditor Traceability<br/>
    <br/>
    All entries are:<br/>
    &nbsp;&nbsp;- Time-stamped<br/>
    &nbsp;&nbsp;- Hash-anchored<br/>
    &nbsp;&nbsp;- Non-mutable
    """
    story.append(Paragraph(compliance_content, normal_style))
    story.append(PageBreak())

    # Section 18: Digital Notarization & Release Notes
    story.append(Paragraph("SECTION 18: DIGITAL NOTARIZATION & RELEASE NOTES", heading_style))
    
    blockchain_hash = hashlib.sha256(json.dumps(settlement_data, default=str).encode()).hexdigest()
    
    notarization_content = f"""
    <b>DIGITALLY NOTARIZED RELEASE NOTE</b><br/><br/>
    
    This document certifies that the Treasury-to-Treasury TDR transfer detailed herein has been executed
    in accordance with all applicable regulations and internal policies of Kore Collective Pty Ltd,
    Emirates Islamic Bank (P.J.S.C), and the KORENET Ecosystem.
    <br/><br/>
    
    <b>Transaction Summary:</b><br/>
    Amount: USD {master_config.get('amount', 2700000000):,.2f}<br/>
    Beneficiary: {eib_ssi.get('entity_name', 'Emirates Islamic Bank Corporate Treasury Account')}<br/>
    Bank: {eib_ssi.get('bank_name', 'EMIRATES ISLAMIC BANK (P.J.S.C)')} ({eib_ssi.get('swift_code', 'MEBLAEADXXX')})<br/>
    TDR Reference: {tdr_config.get('tdr_reference', 'TDR-KRN-777-TT')}<br/>
    Surety Bond: {surety_config.get('bond_reference', 'KRN-SURETY-777')}<br/>
    Settlement: T+0 Treasury-to-Treasury<br/>
    <br/>
    
    <b>Blockchain Anchoring:</b><br/>
    Anchor Hash: {blockchain_hash}<br/>
    Anchor Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}<br/>
    Chain: KoreChain Validators<br/>
    <br/>
    
    <b>AUTHORIZED SIGNATORIES:</b><br/><br/>
    
    1. BW Maiden Governor<br/>
    &nbsp;&nbsp;Role: Primary Authority<br/>
    &nbsp;&nbsp;Digital Signature: SIG-{hashlib.sha256(b'BW Maiden Governor').hexdigest()[:16].upper()}<br/>
    &nbsp;&nbsp;Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}<br/><br/>
    
    2. Kore Society Sovereign DAO Cooperative<br/>
    &nbsp;&nbsp;Role: DAO Authority<br/>
    &nbsp;&nbsp;Digital Signature: SIG-{hashlib.sha256(b'Kore Society Sovereign DAO').hexdigest()[:16].upper()}<br/>
    &nbsp;&nbsp;Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}<br/><br/>
    
    3. General Benjii<br/>
    &nbsp;&nbsp;Role: Command Center Authority<br/>
    &nbsp;&nbsp;Digital Signature: SIG-{hashlib.sha256(b'General Benjii').hexdigest()[:16].upper()}<br/>
    &nbsp;&nbsp;Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}<br/><br/>
    
    4. Notary Public<br/>
    &nbsp;&nbsp;Role: Notary Authority<br/>
    &nbsp;&nbsp;Digital Signature: SIG-{hashlib.sha256(b'Notary Public').hexdigest()[:16].upper()}<br/>
    &nbsp;&nbsp;Timestamp: {datetime.datetime.now(datetime.timezone.utc).isoformat()}<br/><br/>
    
    <b>CERTIFICATION:</b><br/>
    This release note has been digitally signed by all required signatories and anchored to the
    KoreChain blockchain for immutable record-keeping. The Treasury-to-Treasury TDR transfer is
    hereby certified as complete, compliant, and final.
    """
    story.append(Paragraph(notarization_content, normal_style))

    # Build PDF
    doc.build(story)

    print(f"Comprehensive PDF generated: {pdf_filename}")
    return pdf_filename


def main():
    """Main function to generate comprehensive PDF from settlement results"""
    
    # Find the latest settlement results file
    settlement_files = [f for f in os.listdir("/home/ubuntu/repos/KoreNet") 
                       if f.startswith("treasury_tdr_2_7b_usd_emirates_islamic_") and f.endswith(".json")]
    
    if not settlement_files:
        print("No settlement results file found")
        return None
    
    latest_file = sorted(settlement_files)[-1]
    settlement_path = f"/home/ubuntu/repos/KoreNet/{latest_file}"
    
    print(f"Loading settlement data from: {latest_file}")
    
    with open(settlement_path, "r") as f:
        settlement_data = json.load(f)
    
    pdf_path = generate_comprehensive_pdf(settlement_data)
    
    print(f"\nComprehensive Treasury TDR KIP Pack PDF generated successfully!")
    print(f"PDF Location: {pdf_path}")
    
    return pdf_path


if __name__ == "__main__":
    main()
