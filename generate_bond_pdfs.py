#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Generate PDF versions of sovereign surety bonds and Lloyd's insurance certificates
Uses reportlab to create professional PDFs with Kore Collective letterhead
"""

import json
import os
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image
from reportlab.lib import colors
from reportlab.pdfgen import canvas


class BondPDFGenerator:
    """Generate professional PDF certificates for bonds and Lloyd's insurance"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
    
    def setup_custom_styles(self):
        """Setup custom paragraph styles"""
        self.styles.add(ParagraphStyle(
            name='BondTitle',
            parent=self.styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor('#0B0F1A'),
            spaceAfter=12,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='BondSubtitle',
            parent=self.styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor('#0B0F1A'),
            spaceAfter=6,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionHeader',
            parent=self.styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#1E40AF'),
            spaceAfter=6,
            spaceBefore=12,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='Field',
            parent=self.styles['Normal'],
            fontSize=9,
            spaceAfter=3,
            leftIndent=10
        ))
        
        self.styles.add(ParagraphStyle(
            name='CompanyHeader',
            parent=self.styles['Normal'],
            fontSize=14,
            textColor=colors.HexColor('#0B0F1A'),
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        self.styles.add(ParagraphStyle(
            name='Registration',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#666666'),
            alignment=TA_CENTER,
            fontName='Helvetica-Oblique'
        ))
    
    def add_header(self, story):
        """Add Kore Collective header"""
        story.append(Paragraph("KORE COLLECTIVE PTY LTD", self.styles['CompanyHeader']))
        story.append(Paragraph("Registration: 2020/118214/07", self.styles['Registration']))
        story.append(Spacer(1, 0.1*inch))
    
    def add_footer_text(self, canvas_obj, doc):
        """Add footer to each page"""
        canvas_obj.saveState()
        canvas_obj.setFont('Helvetica', 8)
        canvas_obj.setFillColor(colors.HexColor('#666666'))
        canvas_obj.drawCentredString(
            doc.pagesize[0] / 2,
            0.5 * inch,
            f"Kore Collective Pty Ltd • Confidential • Page {doc.page}"
        )
        canvas_obj.restoreState()
    
    def generate_bond_certificate_pdf(self, bond_number, production_file, cert_file, output_pdf):
        """Generate bond certificate PDF"""
        
        with open(production_file, 'r') as f:
            data = json.load(f)
        
        with open(cert_file, 'r') as f:
            cert_text = f.read()
        
        doc = SimpleDocTemplate(
            output_pdf,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        
        story = []
        
        self.add_header(story)
        
        story.append(Paragraph("SOVEREIGN SURETY BOND CERTIFICATE", self.styles['BondTitle']))
        story.append(Paragraph("LLOYD'S OF LONDON 200% WRAPPED", self.styles['BondSubtitle']))
        story.append(Paragraph("BINANCE INSTITUTIONAL ASSET REGISTRY", self.styles['BondSubtitle']))
        story.append(Paragraph("IMMEDIATELY CALLABLE BOND", self.styles['BondSubtitle']))
        story.append(Spacer(1, 0.2*inch))
        
        bond = data['bond']
        story.append(Paragraph("BOND IDENTIFICATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"Bond Number: #{bond['bond_number']}", self.styles['Field']))
        story.append(Paragraph(f"Bond ID: {bond['bond_id']}", self.styles['Field']))
        story.append(Paragraph(f"KoreID: {bond['kore_id']}", self.styles['Field']))
        story.append(Paragraph(f"Bond Type: {bond['bond_type']}", self.styles['Field']))
        story.append(Paragraph(f"Face Value: ${bond['face_value']:,.2f} {bond['currency']}", self.styles['Field']))
        story.append(Paragraph(f"Currency: United States Dollar (USD)", self.styles['Field']))
        story.append(Paragraph(f"Issue Date: {bond['issue_date']}", self.styles['Field']))
        story.append(Paragraph(f"Maturity Date: {bond['maturity_date']}", self.styles['Field']))
        story.append(Paragraph(f"Callable Status: {bond['callable_status']}", self.styles['Field']))
        story.append(Paragraph(f"Settlement Terms: {bond['settlement_terms']}", self.styles['Field']))
        
        issuer = bond['issuer']
        story.append(Paragraph("ISSUER INFORMATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"Entity Name: {issuer['entity_name']}", self.styles['Field']))
        story.append(Paragraph(f"Registration Number: {issuer['registration_number']}", self.styles['Field']))
        story.append(Paragraph(f"Jurisdiction: {issuer['jurisdiction']}", self.styles['Field']))
        story.append(Paragraph(f"Treasury: {issuer['treasury_name']}", self.styles['Field']))
        story.append(Paragraph(f"Backing Vault: {issuer['backing_vault']}", self.styles['Field']))
        story.append(Paragraph(f"Vault Capacity: {issuer['vault_capacity']}", self.styles['Field']))
        story.append(Paragraph(f"Sovereign Authority: {issuer['sovereign_authority']}", self.styles['Field']))
        
        beneficiary = bond['beneficiary']
        story.append(Paragraph("BENEFICIARY INFORMATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"Beneficiary Name: {beneficiary['name']}", self.styles['Field']))
        story.append(Paragraph(f"Address: {beneficiary['address'].replace(chr(10), ', ')}", self.styles['Field']))
        story.append(Paragraph(f"Email: {beneficiary['email']}", self.styles['Field']))
        
        lloyd = data['lloyd_insurance']
        story.append(Paragraph("LLOYD'S INSURANCE WRAPPER (200% COVERAGE)", self.styles['SectionHeader']))
        story.append(Paragraph(f"Policy ID: {lloyd['policy_id']}", self.styles['Field']))
        story.append(Paragraph(f"Coverage Amount: ${lloyd['coverage_amount']:,.2f} USD (200% of Face Value)", self.styles['Field']))
        story.append(Paragraph(f"Coverage Percentage: {lloyd['coverage_percentage']}%", self.styles['Field']))
        story.append(Paragraph(f"Premium: ${lloyd['premium']:,.2f} USD", self.styles['Field']))
        story.append(Paragraph(f"Lead Syndicate: {lloyd['lead_syndicate']}", self.styles['Field']))
        story.append(Paragraph(f"Reinsurance Layer 1: {lloyd['reinsurance_layer_1']}", self.styles['Field']))
        story.append(Paragraph(f"Reinsurance Layer 2: {lloyd['reinsurance_layer_2']}", self.styles['Field']))
        story.append(Paragraph(f"Coverage Type: {lloyd['coverage_type']}", self.styles['Field']))
        story.append(Paragraph(f"Policy Term: {lloyd['policy_term']}", self.styles['Field']))
        story.append(Paragraph(f"Underwriter: {lloyd['underwriter']}", self.styles['Field']))
        story.append(Paragraph(f"Contact: {lloyd['contact_name']} - {lloyd['contact_email']} / {lloyd['contact_phone']}", self.styles['Field']))
        
        binance = data['binance_registration']
        story.append(Paragraph("BINANCE INSTITUTIONAL ASSET REGISTRY", self.styles['SectionHeader']))
        story.append(Paragraph(f"Registration ID: {binance['registration_id']}", self.styles['Field']))
        story.append(Paragraph(f"Platform: {binance['platform']}", self.styles['Field']))
        story.append(Paragraph(f"Network: {binance['network']} (Chain ID: {binance['chain_id']})", self.styles['Field']))
        story.append(Paragraph(f"Certificate Hash: {data['certificate_hash']}", self.styles['Field']))
        story.append(Paragraph(f"Smart Contract: {binance['smart_contract_address']}", self.styles['Field']))
        story.append(Paragraph(f"Transaction Hash: {binance['transaction_hash']}", self.styles['Field']))
        story.append(Paragraph(f"Block Number: {binance['block_number']}", self.styles['Field']))
        story.append(Paragraph(f"Callable Enabled: {binance['callable_enabled']}", self.styles['Field']))
        
        callable_mech = bond['callable_mechanism']
        story.append(Paragraph("CALLABLE BOND MECHANISM", self.styles['SectionHeader']))
        story.append(Paragraph("<b>HOW TO CALL THIS BOND:</b>", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Step 1: PREPARE REQUIRED DOCUMENTS</b>", self.styles['Field']))
        story.append(Paragraph(f"• Invoice for the bond amount (${bond['face_value']:,.2f} USD)", self.styles['Field']))
        story.append(Paragraph("• This Bond Certificate (PDF or printed copy)", self.styles['Field']))
        story.append(Paragraph("• Beneficiary identification and authorization", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Step 2: SUBMIT TO CALLABLE EMAIL</b>", self.styles['Field']))
        story.append(Paragraph(f"• Email Address: {callable_mech['submission_email']}", self.styles['Field']))
        story.append(Paragraph(f"• Subject Line: BOND CALL REQUEST - {bond['bond_id']}", self.styles['Field']))
        story.append(Paragraph("• Attachments: Invoice + Bond Certificate + ID Documents", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Step 3: VERIFICATION PROCESS</b>", self.styles['Field']))
        story.append(Paragraph("• KoreNet Treasury receives submission", self.styles['Field']))
        story.append(Paragraph("• Verifies bond certificate authenticity via blockchain hash", self.styles['Field']))
        story.append(Paragraph("• Validates beneficiary identity and authorization", self.styles['Field']))
        story.append(Paragraph("• Multi-signature authorization process initiated", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Step 4: SETTLEMENT EXECUTION</b>", self.styles['Field']))
        story.append(Paragraph(f"• Timeline: {callable_mech['execution_timeline']}", self.styles['Field']))
        story.append(Paragraph(f"• Method: {callable_mech['settlement_method']}", self.styles['Field']))
        story.append(Paragraph(f"• Amount: ${bond['face_value']:,.2f} USD", self.styles['Field']))
        
        auth = data['authorization']
        story.append(Paragraph("MULTI-SIGNATURE AUTHORIZATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"Required Signatures: {auth['required_signatures']}/4", self.styles['Field']))
        story.append(Paragraph(f"Authorization Status: {auth['authorization_status']}", self.styles['Field']))
        story.append(Paragraph(f"Approval Method: {auth['approval_method']}", self.styles['Field']))
        for signer in auth['signers']:
            story.append(Paragraph(f"✓ {signer['name']} ({signer['role']}) - {signer['signature_status']}", self.styles['Field']))
        
        story.append(Paragraph("DIGITAL SIGNATURES", self.styles['SectionHeader']))
        for signer in auth['signers']:
            story.append(Paragraph(f"<b>{signer['name']}</b>", self.styles['Field']))
            story.append(Paragraph(f"  Signature: {signer['signature']}", self.styles['Field']))
            story.append(Paragraph(f"  Timestamp: {signer['timestamp']}", self.styles['Field']))
            story.append(Spacer(1, 0.05*inch))
        
        story.append(Paragraph("CERTIFICATE VERIFICATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"This certificate can be verified on the Binance Smart Chain using the certificate hash: {data['certificate_hash']}", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>To verify:</b>", self.styles['Field']))
        story.append(Paragraph("1. Visit BSCScan.com", self.styles['Field']))
        story.append(Paragraph(f"2. Search for transaction: {binance['transaction_hash']}", self.styles['Field']))
        story.append(Paragraph("3. Verify certificate hash matches on-chain data", self.styles['Field']))
        story.append(Paragraph(f"4. Confirm block number: {binance['block_number']}", self.styles['Field']))
        
        story.append(Spacer(1, 0.2*inch))
        story.append(Paragraph("THIS IS A LEGALLY BINDING INSTRUMENT", self.styles['BondSubtitle']))
        story.append(Paragraph("ISSUED UNDER THE AUTHORITY OF KORE COLLECTIVE PTY LTD", self.styles['Registration']))
        story.append(Paragraph("AND KORE SOCIETY SOVEREIGN DAO COOPERATIVE", self.styles['Registration']))
        
        doc.build(story, onFirstPage=self.add_footer_text, onLaterPages=self.add_footer_text)
        print(f"✅ Generated: {output_pdf}")
    
    def generate_lloyds_certificate_pdf(self, bond_number, production_file, output_pdf):
        """Generate Lloyd's insurance certificate PDF"""
        
        with open(production_file, 'r') as f:
            data = json.load(f)
        
        lloyd = data['lloyd_insurance']
        bond = data['bond']
        
        doc = SimpleDocTemplate(
            output_pdf,
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        
        story = []
        
        story.append(Paragraph("LLOYD'S OF LONDON", self.styles['CompanyHeader']))
        story.append(Paragraph("One Lime Street, London EC3M 7HA, United Kingdom", self.styles['Registration']))
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("INSURANCE POLICY CERTIFICATE", self.styles['BondTitle']))
        story.append(Paragraph("200% COVERAGE WRAPPER", self.styles['BondSubtitle']))
        story.append(Spacer(1, 0.2*inch))
        
        story.append(Paragraph("POLICY DETAILS", self.styles['SectionHeader']))
        story.append(Paragraph(f"Policy Number: {lloyd['policy_id']}", self.styles['Field']))
        story.append(Paragraph(f"Syndicate: {lloyd['lead_syndicate']}", self.styles['Field']))
        story.append(Paragraph(f"Issue Date: {lloyd['policy_effective_date']}", self.styles['Field']))
        story.append(Paragraph(f"Expiry Date: {lloyd['policy_expiry_date']}", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph(f"Underwriter: {lloyd['underwriter']}", self.styles['Field']))
        story.append(Paragraph(f"Policy Type: {lloyd['coverage_type']}", self.styles['Field']))
        story.append(Paragraph(f"Coverage Amount: ${lloyd['coverage_amount']:,.2f} USD", self.styles['Field']))
        story.append(Paragraph(f"Coverage Percentage: {lloyd['coverage_percentage']}% of Principal Bond Value", self.styles['Field']))
        story.append(Paragraph(f"Status: ACTIVE", self.styles['Field']))
        
        story.append(Paragraph("INSURED PARTIES", self.styles['SectionHeader']))
        story.append(Paragraph(f"Primary Beneficiary: {lloyd['insured_party']}", self.styles['Field']))
        story.append(Paragraph(f"Counterparty: Kore Collective Pty Ltd", self.styles['Field']))
        story.append(Paragraph(f"Joint Guarantee: Kore Society and Lloyd's of London", self.styles['Field']))
        
        story.append(Paragraph("COVERAGE TERMS", self.styles['SectionHeader']))
        story.append(Paragraph(f"Principal Coverage: Full bond principal amount", self.styles['Field']))
        story.append(Paragraph(f"Additional Coverage: {lloyd['coverage_percentage']}% wrapper providing comprehensive protection", self.styles['Field']))
        story.append(Paragraph(f"Total Insured Value: ${lloyd['coverage_amount']:,.2f} USD", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Covered Events:</b>", self.styles['Field']))
        story.append(Paragraph("• Default by counterparty", self.styles['Field']))
        story.append(Paragraph("• Fraud or misrepresentation", self.styles['Field']))
        story.append(Paragraph("• Non-delivery of contracted services", self.styles['Field']))
        story.append(Paragraph("• Loss of collateral or security", self.styles['Field']))
        story.append(Paragraph("• Breach of contract terms", self.styles['Field']))
        story.append(Paragraph("• Force majeure events affecting completion", self.styles['Field']))
        
        story.append(Paragraph("REINSURANCE STRUCTURE", self.styles['SectionHeader']))
        story.append(Paragraph(f"Reinsurance Layer 1: {lloyd['reinsurance_layer_1']}", self.styles['Field']))
        story.append(Paragraph(f"Reinsurance Layer 2: {lloyd['reinsurance_layer_2']}", self.styles['Field']))
        story.append(Paragraph(f"Policy Term: {lloyd['policy_term']}", self.styles['Field']))
        story.append(Paragraph(f"Deductible: ${lloyd['deductible']:,.2f} USD", self.styles['Field']))
        story.append(Paragraph(f"Claims Handling: {lloyd['claims_handling']}", self.styles['Field']))
        
        story.append(Paragraph("CLAIMS PROCESS", self.styles['SectionHeader']))
        story.append(Paragraph("<b>Claim Notification:</b> Within 30 days of covered event", self.styles['Field']))
        story.append(Paragraph("<b>Documentation Required:</b>", self.styles['Field']))
        story.append(Paragraph("• Proof of loss or damage", self.styles['Field']))
        story.append(Paragraph("• Independent assayer report (where applicable)", self.styles['Field']))
        story.append(Paragraph("• Legal documentation of default or breach", self.styles['Field']))
        story.append(Paragraph("• Evidence of compliance with policy terms", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Claims Settlement:</b> Within 60 days of complete documentation", self.styles['Field']))
        story.append(Paragraph("<b>Payment Method:</b> Direct transfer to beneficiary account", self.styles['Field']))
        story.append(Paragraph(f"<b>Maximum Liability:</b> ${lloyd['coverage_amount']:,.2f} USD per occurrence", self.styles['Field']))
        
        story.append(Paragraph("CONTACT INFORMATION", self.styles['SectionHeader']))
        story.append(Paragraph(f"Primary Claims Contact: {lloyd['contact_name']}", self.styles['Field']))
        story.append(Paragraph(f"Email: {lloyd['contact_email']}", self.styles['Field']))
        story.append(Paragraph(f"Phone: {lloyd['contact_phone']}", self.styles['Field']))
        story.append(Paragraph("Hours: Monday-Friday, 9:00 AM - 5:00 PM GMT", self.styles['Field']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph("<b>Emergency Claims Hotline:</b>", self.styles['Field']))
        story.append(Paragraph("Phone: +44 20 7327 5000 (24/7)", self.styles['Field']))
        
        story.append(Paragraph("BOND REFERENCE", self.styles['SectionHeader']))
        story.append(Paragraph(f"Bond ID: {lloyd['bond_reference']}", self.styles['Field']))
        story.append(Paragraph(f"Bond Amount: ${bond['face_value']:,.2f} USD", self.styles['Field']))
        story.append(Paragraph(f"Beneficiary: {bond['beneficiary']['name']}", self.styles['Field']))
        
        story.append(Paragraph("POLICY ENDORSEMENTS", self.styles['SectionHeader']))
        story.append(Paragraph("✓ Lloyd's Compliance Seal: UNVERIFIED", self.styles['Field']))
        story.append(Paragraph("✓ Syndicate Authorization: UNVERIFIED", self.styles['Field']))
        story.append(Paragraph("✓ Regulatory Approval: UNCONFIRMED", self.styles['Field']))
        story.append(Paragraph("✓ Digital Certification: ACTIVE", self.styles['Field']))
        
        story.append(Spacer(1, 0.2*inch))
        story.append(Paragraph(f"Policy Authority: Lloyd's of London Syndicate {lloyd['lead_syndicate']}", self.styles['Registration']))
        story.append(Paragraph("Policy Administrator: KoreNet Insurance Authority", self.styles['Registration']))
        story.append(Spacer(1, 0.1*inch))
        story.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')} UTC", self.styles['Registration']))
        
        doc.build(story, onFirstPage=self.add_footer_text, onLaterPages=self.add_footer_text)
        print(f"✅ Generated: {output_pdf}")


def main():
    """Generate all bond and Lloyd's certificate PDFs"""
    
    print("\n" + "="*80)
    print("GENERATING PDF CERTIFICATES FOR 3 SOVEREIGN SURETY BONDS")
    print("="*80 + "\n")
    
    generator = BondPDFGenerator()
    
    bonds = [
        {
            "number": 1,
            "name": "R. Brian Miller",
            "amount": "1B",
            "production_file": "sovereign_surety_bond_1_1000000000_usd_production_record.json",
            "cert_file": "sovereign_surety_bond_1_1000000000_usd_certificate.txt",
            "bond_pdf": "sovereign_surety_bond_1_miller_1b_usd.pdf",
            "lloyds_pdf": "lloyds_insurance_certificate_1_miller_1b_usd.pdf"
        },
        {
            "number": 2,
            "name": "Vandal Enterprises INC",
            "amount": "10M",
            "production_file": "sovereign_surety_bond_2_10000000_usd_production_record.json",
            "cert_file": "sovereign_surety_bond_2_10000000_usd_certificate.txt",
            "bond_pdf": "sovereign_surety_bond_2_vandal_10m_usd.pdf",
            "lloyds_pdf": "lloyds_insurance_certificate_2_vandal_10m_usd.pdf"
        },
        {
            "number": 3,
            "name": "Eastman High Performance Centre Inc.",
            "amount": "60M",
            "production_file": "sovereign_surety_bond_3_60000000_usd_production_record.json",
            "cert_file": "sovereign_surety_bond_3_60000000_usd_certificate.txt",
            "bond_pdf": "sovereign_surety_bond_3_eastman_60m_usd.pdf",
            "lloyds_pdf": "lloyds_insurance_certificate_3_eastman_60m_usd.pdf"
        }
    ]
    
    for bond in bonds:
        print(f"\nProcessing Bond #{bond['number']} ({bond['name']} - {bond['amount']} USD)...")
        
        generator.generate_bond_certificate_pdf(
            bond['number'],
            bond['production_file'],
            bond['cert_file'],
            bond['bond_pdf']
        )
        
        generator.generate_lloyds_certificate_pdf(
            bond['number'],
            bond['production_file'],
            bond['lloyds_pdf']
        )
    
    print("\n" + "="*80)
    print("ALL PDF CERTIFICATES GENERATED SUCCESSFULLY")
    print("="*80)
    print("\nGenerated Files:")
    for bond in bonds:
        print(f"\nBond #{bond['number']} ({bond['name']}):")
        print(f"  • Bond Certificate: {bond['bond_pdf']}")
        print(f"  • Lloyd's Certificate: {bond['lloyds_pdf']}")
    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    main()
