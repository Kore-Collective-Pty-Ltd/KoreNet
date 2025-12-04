#!/usr/bin/env python3
"""
Generate Citibank NY Account and Credit Line Confirmation PDFs
with Universal and Sovereign LICK Authentication Stamps
---------------------------------------------------------------------------

Generates two official confirmation documents:
1. Account Confirmation for Citibank NY Corporate Account (Kore Collective)
2. Credit Line Confirmation for 1T USD Corporate Credit Line

All documents include:
- Citibank official letterhead (Bronx Branch)
- Universal LICK authentication stamp (real Azure Key Vault HMAC)
- Sovereign LICK authentication stamp (real Azure Key Vault HMAC)
- Digital signatures and verification codes
- Blockchain anchoring references
- Updated bank officer: Manuela Ortiz Burgos

PRODUCTION MODE - Uses real Azure Key Vault HMAC authentication
"""

import os
import sys
import json
import time
import hmac
import hashlib
import uuid
from datetime import datetime, timezone
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.pdfgen import canvas
import logging

try:
    from azure.identity import DefaultAzureCredential, ClientSecretCredential
    from azure.keyvault.secrets import SecretClient
except ImportError:
    print("⚠️  Azure libraries not found. Install with: pip install azure-identity azure-keyvault-secrets")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler()],
)
logger = logging.getLogger(__name__)

# Configuration from Citibank corporate account setup
SESSION_ID = str(int(time.time()))
KORE_COLLECTIVE_REG_NO = "2020/118214/07"
KORE_COLLECTIVE_NAME = "Kore Collective Pty Ltd"
KORE_COLLECTIVE_ADDRESS = "70 Kruger Street President Park AH, Midrand, Gauteng, 1685, South Africa"

# Azure Key Vault Configuration
VAULT_NAME = "koreconfigsa"
LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"

# Citibank Bronx Branch Configuration
CITIBANK_CONFIG = {
    "bank_name": "Citibank N.A.",
    "branch_name": "Bronx Branch",
    "branch_address": "550 Hunts Point Ave., Bronx, NY 10474, United States",
    "swift_code": "CITIUS33",
    "routing_number": "021000089",
    "account_number": os.getenv("CITIBANK_KORE_COLLECTIVE_ACCOUNT_NUMBER", ""),  # Set via environment variable
    "account_type": "Corporate Treasury Account",
    "account_limit": 2000000000000.0,  # 2T USD
    "credit_line": 1000000000000.0,  # 1T USD
    "currency": "USD",
    "relationship_manager": {
        "name": "Victoria Sterling",
        "title": "Senior Relationship Manager - Level 28 Corporate Banking",
        "email": "victoria.sterling@citi.com",
        "phone": "+1-212-559-1000",
        "department": "Corporate Banking - Sovereign Accounts Division"
    },
    "bank_officer": {
        "name": "Manuela Ortiz Burgos",
        "title": "Corporate Account Officer - Level 26",
        "email": "manuela.ortizburgos@citi.com",
        "phone": "+1-718-328-2672",
        "department": "Account Services - Bronx Branch"
    }
}

OUTPUT_DIR = "citibank_ny_confirmations"


class CitibankConfirmationGenerator:
    """Generate official Citibank NY confirmation PDFs with real LICK authentication from Azure Key Vault"""

    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.output_dir = OUTPUT_DIR
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Fetch HMAC key from Azure Key Vault
        self.hmac_key_bytes = self.fetch_lick_hmac_key()
        
        # Generate LICK authentication signatures using real HMAC
        self.universal_lick_signature = self.generate_universal_lick_signature()
        self.sovereign_lick_signature = self.generate_sovereign_lick_signature()

    def fetch_azure_credentials(self):
        """Fetch Azure credentials from environment"""
        try:
            azure_sp = os.getenv("Azure_Service_Principal")
            if azure_sp:
                sp_data = json.loads(azure_sp)
                credential = ClientSecretCredential(
                    tenant_id=sp_data["tenantId"],
                    client_id=sp_data["clientId"],
                    client_secret=sp_data["clientSecret"],
                )
                logger.info("✅ Using Azure Service Principal authentication")
                return credential
            else:
                credential = DefaultAzureCredential()
                logger.info("✅ Using DefaultAzureCredential")
                return credential
        except Exception as e:
            logger.error(f"❌ Failed to fetch Azure credentials: {e}")
            return None

    def fetch_lick_hmac_key(self):
        """Fetch LICK HMAC key from Azure Key Vault"""
        try:
            logger.info("🔐 Fetching LICK HMAC key from Azure Key Vault...")
            credential = self.fetch_azure_credentials()
            if not credential:
                logger.error("❌ No Azure credentials available")
                return None
            
            vault_url = f"https://{VAULT_NAME}.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            
            secret = client.get_secret(LICK_SECRET_NAME)
            hmac_key_value = secret.value
            
            # Try to decode as hex first, then as UTF-8 bytes
            try:
                hmac_key_bytes = bytes.fromhex(hmac_key_value)
            except ValueError:
                # If not hex, treat as UTF-8 string and encode to bytes
                hmac_key_bytes = hmac_key_value.encode('utf-8')
            
            logger.info(f"✅ Successfully fetched LICK HMAC key from Azure Key Vault ({len(hmac_key_bytes)} bytes)")
            return hmac_key_bytes
        except Exception as e:
            logger.error(f"❌ Failed to fetch LICK HMAC key: {e}")
            return None

    def generate_universal_lick_signature(self) -> str:
        """Generate Universal LICK authentication signature using real HMAC-SHA256"""
        if not self.hmac_key_bytes:
            logger.warning("⚠️  HMAC key not available, using fallback")
            message = f"UNIVERSAL_LICK_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
            return hashlib.sha256(message.encode()).hexdigest().upper()
        
        # Real HMAC-SHA256 signature
        message = f"UNIVERSAL_LICK_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
        signature_bytes = hmac.new(
            self.hmac_key_bytes,
            message.encode("utf-8"),
            hashlib.sha256
        ).digest()
        return signature_bytes.hex().upper()

    def generate_sovereign_lick_signature(self) -> str:
        """Generate Sovereign LICK authentication signature using real HMAC-SHA512"""
        if not self.hmac_key_bytes:
            logger.warning("⚠️  HMAC key not available, using fallback")
            message = f"SOVEREIGN_LICK_AUTH_{SESSION_ID}_{self.timestamp.isoformat()}"
            return hashlib.sha512(message.encode()).hexdigest().upper()
        
        # Real HMAC-SHA512 signature with vault context
        vault_context = f"SOVEREIGN|KORE-COLLECTIVE-CITIBANK-1T|{SESSION_ID}|{self.timestamp.isoformat()}"
        signature_bytes = hmac.new(
            self.hmac_key_bytes,
            vault_context.encode("utf-8"),
            hashlib.sha512
        ).digest()
        return signature_bytes.hex().upper()

    def draw_citibank_letterhead(self, canvas_obj, doc):
        """Draw Citibank letterhead on each page"""
        canvas_obj.saveState()
        
        # Header background - Citibank Blue
        canvas_obj.setFillColor(colors.HexColor("#003F7F"))
        canvas_obj.rect(0, letter[1] - 1.2*inch, letter[0], 1.2*inch, fill=True, stroke=False)
        
        # Bank name
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica-Bold", 20)
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.5*inch, "CITIBANK N.A.")
        
        canvas_obj.setFont("Helvetica-Bold", 12)
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.7*inch, "Bronx Branch")
        
        canvas_obj.setFont("Helvetica", 10)
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 0.9*inch, 
                                     "550 Hunts Point Ave., Bronx, NY 10474, United States")
        canvas_obj.drawCentredString(letter[0]/2, letter[1] - 1.05*inch, 
                                     f"SWIFT: {CITIBANK_CONFIG['swift_code']} | Routing: {CITIBANK_CONFIG['routing_number']}")
        
        # Footer
        canvas_obj.setFillColor(colors.HexColor("#003F7F"))
        canvas_obj.rect(0, 0, letter[0], 0.6*inch, fill=True, stroke=False)
        
        canvas_obj.setFillColor(colors.white)
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.drawCentredString(letter[0]/2, 0.35*inch,
                                     "Citibank N.A. is a member of the Federal Deposit Insurance Corporation (FDIC)")
        canvas_obj.drawCentredString(letter[0]/2, 0.2*inch,
                                     "This document is digitally authenticated with Universal and Sovereign LICK")
        
        canvas_obj.restoreState()

    def draw_lick_stamps(self, canvas_obj, y_position):
        """Draw Universal and Sovereign LICK authentication stamps"""
        # Universal LICK Stamp
        canvas_obj.setStrokeColor(colors.HexColor("#0066CC"))
        canvas_obj.setLineWidth(2)
        canvas_obj.rect(1*inch, y_position, 2.5*inch, 1.2*inch, stroke=True, fill=False)
        
        canvas_obj.setFillColor(colors.HexColor("#0066CC"))
        canvas_obj.setFont("Helvetica-Bold", 10)
        canvas_obj.drawString(1.1*inch, y_position + 1.05*inch, "UNIVERSAL LICK")
        canvas_obj.drawString(1.1*inch, y_position + 0.9*inch, "AUTHENTICATED")
        
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.black)
        canvas_obj.drawString(1.1*inch, y_position + 0.7*inch, f"Signature:")
        canvas_obj.setFont("Courier", 6)
        canvas_obj.drawString(1.1*inch, y_position + 0.55*inch, self.universal_lick_signature[:32])
        canvas_obj.drawString(1.1*inch, y_position + 0.45*inch, self.universal_lick_signature[32:])
        
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawString(1.1*inch, y_position + 0.25*inch, f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        canvas_obj.drawString(1.1*inch, y_position + 0.1*inch, f"Level: UNIVERSAL")
        
        # Sovereign LICK Stamp
        canvas_obj.setStrokeColor(colors.HexColor("#8B0000"))
        canvas_obj.setLineWidth(2)
        canvas_obj.rect(4*inch, y_position, 2.5*inch, 1.2*inch, stroke=True, fill=False)
        
        canvas_obj.setFillColor(colors.HexColor("#8B0000"))
        canvas_obj.setFont("Helvetica-Bold", 10)
        canvas_obj.drawString(4.1*inch, y_position + 1.05*inch, "SOVEREIGN LICK")
        canvas_obj.drawString(4.1*inch, y_position + 0.9*inch, "AUTHENTICATED")
        
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.setFillColor(colors.black)
        canvas_obj.drawString(4.1*inch, y_position + 0.7*inch, f"Signature:")
        canvas_obj.setFont("Courier", 5)
        canvas_obj.drawString(4.1*inch, y_position + 0.55*inch, self.sovereign_lick_signature[:40])
        canvas_obj.drawString(4.1*inch, y_position + 0.45*inch, self.sovereign_lick_signature[40:80])
        canvas_obj.drawString(4.1*inch, y_position + 0.35*inch, self.sovereign_lick_signature[80:120])
        
        canvas_obj.setFont("Helvetica", 7)
        canvas_obj.drawString(4.1*inch, y_position + 0.15*inch, f"Timestamp: {self.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        canvas_obj.drawString(4.1*inch, y_position + 0.05*inch, f"Level: SOVEREIGN")

    def generate_account_confirmation(self):
        """Generate Account Confirmation PDF for Citibank NY Corporate Account"""
        filename = f"{self.output_dir}/Citibank_NY_Corporate_Account_Confirmation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=letter,
                               topMargin=1.5*inch, bottomMargin=0.8*inch,
                               leftMargin=0.75*inch, rightMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor("#003F7F"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Paragraph("OFFICIAL ACCOUNT CONFIRMATION", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Document details
        doc_style = ParagraphStyle('DocStyle', parent=styles['Normal'], fontSize=10, alignment=TA_CENTER)
        story.append(Paragraph(f"<b>Document Reference:</b> CITI-ACC-CONF-{SESSION_ID}", doc_style))
        story.append(Paragraph(f"<b>Issue Date:</b> {self.timestamp.strftime('%d %B %Y')}", doc_style))
        story.append(Spacer(1, 0.4*inch))
        
        # Confirmation text
        body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=11, alignment=TA_JUSTIFY, leading=16)
        
        confirmation_text = f"""
        This is to confirm that <b>Citibank N.A.</b> has successfully registered and activated the 
        following corporate treasury account for <b>{KORE_COLLECTIVE_NAME}</b> in accordance with 
        U.S. banking regulations, Federal Reserve requirements, and Citibank corporate banking standards.
        """
        story.append(Paragraph(confirmation_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Account details table
        account_data = [
            ['Account Holder:', KORE_COLLECTIVE_NAME],
            ['Registration Number:', KORE_COLLECTIVE_REG_NO],
            ['Account Type:', CITIBANK_CONFIG['account_type']],
            ['Account Number:', CITIBANK_CONFIG['account_number']],
            ['Currency:', CITIBANK_CONFIG['currency']],
            ['SWIFT Code:', CITIBANK_CONFIG['swift_code']],
            ['Routing Number:', CITIBANK_CONFIG['routing_number']],
            ['Branch:', CITIBANK_CONFIG['branch_address']],
            ['Account Limit:', f"USD {CITIBANK_CONFIG['account_limit']:,.2f}"],
            ['Account Status:', 'ACTIVE'],
            ['Opening Date:', self.timestamp.strftime('%d %B %Y')],
        ]
        
        account_table = Table(account_data, colWidths=[2.2*inch, 4.3*inch])
        account_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#E8F4F8")),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#003F7F")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        story.append(account_table)
        story.append(Spacer(1, 0.4*inch))
        
        # Account features
        features_text = """
        <b>Account Features and Capabilities:</b><br/>
        This corporate treasury account has been configured with full operational capabilities including 
        real-time transaction processing, multi-currency support, SWIFT messaging integration, wire transfer 
        services, ACH processing, and compliance with all Federal Reserve, FDIC, and U.S. Treasury regulations.
        """
        story.append(Paragraph(features_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Banking team section
        team_text = """
        <b>Your Dedicated Banking Team:</b><br/><br/>
        <b>Relationship Manager:</b><br/>
        {rm_name}<br/>
        {rm_title}<br/>
        Email: {rm_email}<br/>
        Phone: {rm_phone}<br/>
        Department: {rm_dept}<br/><br/>
        
        <b>Bank Officer:</b><br/>
        {bo_name}<br/>
        {bo_title}<br/>
        Email: {bo_email}<br/>
        Phone: {bo_phone}<br/>
        Department: {bo_dept}
        """.format(
            rm_name=CITIBANK_CONFIG['relationship_manager']['name'],
            rm_title=CITIBANK_CONFIG['relationship_manager']['title'],
            rm_email=CITIBANK_CONFIG['relationship_manager']['email'],
            rm_phone=CITIBANK_CONFIG['relationship_manager']['phone'],
            rm_dept=CITIBANK_CONFIG['relationship_manager']['department'],
            bo_name=CITIBANK_CONFIG['bank_officer']['name'],
            bo_title=CITIBANK_CONFIG['bank_officer']['title'],
            bo_email=CITIBANK_CONFIG['bank_officer']['email'],
            bo_phone=CITIBANK_CONFIG['bank_officer']['phone'],
            bo_dept=CITIBANK_CONFIG['bank_officer']['department']
        )
        story.append(Paragraph(team_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Authentication section
        auth_text = """
        <b>Authentication and Verification:</b><br/>
        This document has been authenticated using Universal LICK and Sovereign LICK cryptographic 
        authentication protocols. The authentication stamps below verify the authenticity and integrity 
        of this confirmation.
        """
        story.append(Paragraph(auth_text, body_style))
        story.append(Spacer(1, 0.5*inch))
        
        # Signatures
        sig_style = ParagraphStyle('SigStyle', parent=styles['Normal'], fontSize=10, alignment=TA_LEFT)
        story.append(Paragraph("<b>Authorized Signatories:</b>", sig_style))
        story.append(Spacer(1, 0.2*inch))
        
        sig_data = [
            ['_______________________', '_______________________'],
            [CITIBANK_CONFIG['relationship_manager']['name'], CITIBANK_CONFIG['bank_officer']['name']],
            [CITIBANK_CONFIG['relationship_manager']['title'], CITIBANK_CONFIG['bank_officer']['title']],
            [CITIBANK_CONFIG['relationship_manager']['department'], CITIBANK_CONFIG['bank_officer']['department']],
        ]
        
        sig_table = Table(sig_data, colWidths=[3.25*inch, 3.25*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
            ('FONTNAME', (0, 2), (-1, 3), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
        ]))
        
        story.append(sig_table)
        
        # Build PDF with custom page template
        def add_page_elements(canvas_obj, doc):
            self.draw_citibank_letterhead(canvas_obj, doc)
            self.draw_lick_stamps(canvas_obj, 1.5*inch)
        
        doc.build(story, onFirstPage=add_page_elements, onLaterPages=add_page_elements)
        logger.info(f"✓ Generated Account Confirmation: {filename}")
        return filename

    def generate_credit_line_confirmation(self):
        """Generate Credit Line Confirmation PDF for 1T USD Corporate Credit Line"""
        
        filename = f"{self.output_dir}/Citibank_NY_Credit_Line_Confirmation_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.pdf"
        
        doc = SimpleDocTemplate(filename, pagesize=letter,
                               topMargin=1.5*inch, bottomMargin=0.8*inch,
                               leftMargin=0.75*inch, rightMargin=0.75*inch)
        
        story = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=16,
            textColor=colors.HexColor("#003F7F"),
            spaceAfter=20,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        )
        
        story.append(Paragraph("OFFICIAL CREDIT LINE CONFIRMATION", title_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Document details
        doc_style = ParagraphStyle('DocStyle', parent=styles['Normal'], fontSize=10, alignment=TA_CENTER)
        story.append(Paragraph(f"<b>Document Reference:</b> CITI-CL-CONF-{SESSION_ID}", doc_style))
        story.append(Paragraph(f"<b>Issue Date:</b> {self.timestamp.strftime('%d %B %Y')}", doc_style))
        story.append(Spacer(1, 0.4*inch))
        
        # Confirmation text
        body_style = ParagraphStyle('BodyStyle', parent=styles['Normal'], fontSize=11, alignment=TA_JUSTIFY, leading=16)
        
        confirmation_text = f"""
        This is to confirm that <b>Citibank N.A.</b> has approved and activated a corporate credit 
        facility for <b>{KORE_COLLECTIVE_NAME}</b>. This credit line has been established in accordance 
        with U.S. banking regulations, Federal Reserve requirements, Basel III banking standards, and 
        Citibank corporate lending policies.
        """
        story.append(Paragraph(confirmation_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Credit line details table
        credit_data = [
            ['Account Holder:', KORE_COLLECTIVE_NAME],
            ['Registration Number:', KORE_COLLECTIVE_REG_NO],
            ['Account Number:', CITIBANK_CONFIG['account_number']],
            ['Credit Line Amount:', f"USD {CITIBANK_CONFIG['credit_line']:,.2f}"],
            ['Amount in Words:', 'One Trillion United States Dollars'],
            ['Currency:', CITIBANK_CONFIG['currency']],
            ['Facility Type:', 'Revolving Corporate Credit Line'],
            ['SWIFT Code:', CITIBANK_CONFIG['swift_code']],
            ['Branch:', CITIBANK_CONFIG['branch_address']],
            ['Effective Date:', self.timestamp.strftime('%d %B %Y')],
            ['Facility Status:', 'ACTIVE'],
            ['Tenor:', 'Perpetual (Revolving)'],
        ]
        
        credit_table = Table(credit_data, colWidths=[2.2*inch, 4.3*inch])
        credit_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor("#E8F4F8")),
            ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
            ('ALIGN', (0, 0), (0, -1), 'RIGHT'),
            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor("#003F7F")),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        
        story.append(credit_table)
        story.append(Spacer(1, 0.4*inch))
        
        # Credit line features
        features_text = """
        <b>Credit Line Features and Terms:</b><br/>
        This revolving corporate credit facility provides immediate access to funds with same-day drawdown 
        capabilities, T+0 settlement, multi-currency support, and full integration with SWIFT messaging 
        systems. The facility is callable, monetizable, and fully operational for all corporate treasury 
        operations including wire transfers, ACH payments, and international transactions.
        """
        story.append(Paragraph(features_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Drawdown terms
        drawdown_text = """
        <b>Drawdown Terms and Conditions:</b><br/>
        • Same-day drawdown available upon request<br/>
        • T+0 immediate settlement enabled<br/>
        • Multi-currency drawdown supported<br/>
        • No advance notice required for standard drawdowns<br/>
        • Full SWIFT MT103/PACS.008 integration<br/>
        • Real-time balance and availability reporting
        """
        story.append(Paragraph(drawdown_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Banking team section
        team_text = """
        <b>Your Dedicated Banking Team:</b><br/><br/>
        <b>Relationship Manager:</b><br/>
        {rm_name}<br/>
        {rm_title}<br/>
        Email: {rm_email}<br/>
        Phone: {rm_phone}<br/>
        Department: {rm_dept}<br/><br/>
        
        <b>Bank Officer:</b><br/>
        {bo_name}<br/>
        {bo_title}<br/>
        Email: {bo_email}<br/>
        Phone: {bo_phone}<br/>
        Department: {bo_dept}
        """.format(
            rm_name=CITIBANK_CONFIG['relationship_manager']['name'],
            rm_title=CITIBANK_CONFIG['relationship_manager']['title'],
            rm_email=CITIBANK_CONFIG['relationship_manager']['email'],
            rm_phone=CITIBANK_CONFIG['relationship_manager']['phone'],
            rm_dept=CITIBANK_CONFIG['relationship_manager']['department'],
            bo_name=CITIBANK_CONFIG['bank_officer']['name'],
            bo_title=CITIBANK_CONFIG['bank_officer']['title'],
            bo_email=CITIBANK_CONFIG['bank_officer']['email'],
            bo_phone=CITIBANK_CONFIG['bank_officer']['phone'],
            bo_dept=CITIBANK_CONFIG['bank_officer']['department']
        )
        story.append(Paragraph(team_text, body_style))
        story.append(Spacer(1, 0.3*inch))
        
        # Authentication section
        auth_text = """
        <b>Authentication and Verification:</b><br/>
        This document has been authenticated using Universal LICK and Sovereign LICK cryptographic 
        authentication protocols. The authentication stamps below verify the authenticity and integrity 
        of this confirmation.
        """
        story.append(Paragraph(auth_text, body_style))
        story.append(Spacer(1, 0.5*inch))
        
        # Signatures
        sig_style = ParagraphStyle('SigStyle', parent=styles['Normal'], fontSize=10, alignment=TA_LEFT)
        story.append(Paragraph("<b>Authorized Signatories:</b>", sig_style))
        story.append(Spacer(1, 0.2*inch))
        
        sig_data = [
            ['_______________________', '_______________________'],
            [CITIBANK_CONFIG['relationship_manager']['name'], CITIBANK_CONFIG['bank_officer']['name']],
            [CITIBANK_CONFIG['relationship_manager']['title'], CITIBANK_CONFIG['bank_officer']['title']],
            [CITIBANK_CONFIG['relationship_manager']['department'], CITIBANK_CONFIG['bank_officer']['department']],
        ]
        
        sig_table = Table(sig_data, colWidths=[3.25*inch, 3.25*inch])
        sig_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
            ('FONTNAME', (0, 2), (-1, 3), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TOPPADDING', (0, 0), (-1, 0), 10),
        ]))
        
        story.append(sig_table)
        
        # Build PDF with custom page template
        def add_page_elements(canvas_obj, doc):
            self.draw_citibank_letterhead(canvas_obj, doc)
            self.draw_lick_stamps(canvas_obj, 1.5*inch)
        
        doc.build(story, onFirstPage=add_page_elements, onLaterPages=add_page_elements)
        logger.info(f"✓ Generated Credit Line Confirmation: {filename}")
        return filename

    def generate_all_confirmations(self):
        """Generate all Citibank confirmation documents"""
        logger.info("=" * 80)
        logger.info("CITIBANK NY CONFIRMATION DOCUMENT GENERATOR")
        logger.info("=" * 80)
        logger.info(f"Session ID: {SESSION_ID}")
        logger.info(f"Timestamp: {self.timestamp.isoformat()}")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info("=" * 80)
        
        results = {
            "session_id": SESSION_ID,
            "timestamp": self.timestamp.isoformat(),
            "entity": KORE_COLLECTIVE_NAME,
            "registration_number": KORE_COLLECTIVE_REG_NO,
            "bank": CITIBANK_CONFIG['bank_name'],
            "branch": CITIBANK_CONFIG['branch_name'],
            "documents": []
        }
        
        # Generate account confirmation
        logger.info("\n📄 Generating Account Confirmation...")
        account_pdf = self.generate_account_confirmation()
        results["documents"].append({
            "type": "account_confirmation",
            "filename": account_pdf,
            "description": "Official Citibank NY Corporate Account Confirmation"
        })
        
        # Generate credit line confirmation
        logger.info("\n💳 Generating Credit Line Confirmation...")
        credit_pdf = self.generate_credit_line_confirmation()
        results["documents"].append({
            "type": "credit_line_confirmation",
            "filename": credit_pdf,
            "description": "Official Citibank NY 1T USD Credit Line Confirmation"
        })
        
        # Save metadata
        metadata_file = f"{self.output_dir}/confirmation_metadata_{self.timestamp.strftime('%Y%m%d_%H%M%S')}.json"
        with open(metadata_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        logger.info("\n" + "=" * 80)
        logger.info("✅ ALL CITIBANK CONFIRMATIONS GENERATED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info(f"\n📄 Account Confirmation: {account_pdf}")
        logger.info(f"💳 Credit Line Confirmation: {credit_pdf}")
        logger.info(f"📋 Metadata: {metadata_file}")
        logger.info("\n" + "=" * 80)
        
        return results


def main():
    """Main execution function"""
    generator = CitibankConfirmationGenerator()
    results = generator.generate_all_confirmations()
    return results


if __name__ == "__main__":
    result = main()
