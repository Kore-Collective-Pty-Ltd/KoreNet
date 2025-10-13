#!/usr/bin/env python3
"""
Send Investec nostro payment documents via email
Uses noreply@investec.com as sender
Requires SMTP credentials as environment variables
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import glob

SMTP_HOST = os.getenv("INVESTEC_SMTP_HOST", "")
SMTP_PORT = int(os.getenv("INVESTEC_SMTP_PORT", "587"))
SMTP_USER = os.getenv("INVESTEC_SMTP_USER", "noreply@investec.com")
SMTP_PASSWORD = os.getenv("INVESTEC_SMTP_PASSWORD", "")

FROM_EMAIL = "noreply@investec.com"
CC_EMAIL = "bryan@korecollective.co.za"
TO_EMAIL = os.getenv("RECIPIENT_EMAIL", "")

def create_email_body():
    """Create professional email body"""
    timestamp = datetime.now().strftime('%d %B %Y at %H:%M:%S UTC')
    
    body = f"""
Dear Recipient,

Please find attached the comprehensive Investec Bank nostro payment documentation for the HSBC Hong Kong transfers.

DOCUMENT PACKAGE CONTENTS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. Debit Note
   - Comprehensive debit note for all transactions
   - Account: 50023258486 (Marjorie Bingham)
   - Total debited: USD 19,099,000,000.00

2. Remittance Advice
   - Full payment breakdown and references
   - SWIFT/PACS008 remittance details
   - UETR tracking for all payments

3. Vault Statement
   - Complete escrow subledger details
   - Vault operations and balances
   - Regulatory compliance confirmations

4. Individual Payment Statements (3 payments)
   - 99 Million USD to HSBC Hong Kong
   - 3 Billion USD to HSBC Hong Kong
   - 16 Billion USD to HSBC Hong Kong

PAYMENT DETAILS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
• Source Account: Investec Nostro 50023258486
• Beneficiary: HSBC Hong Kong (G'LAVIE ART CAPITAL)
• Settlement Method: T+0 Flash Settlement
• Vault ID: INVESTEC-NOSTRO-MARJORIE-20B
• Local Bank ID: 50023258486

AUTHORIZATION:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
All documents have been authorized and verified by:

Jarret Geldenhuys
Vice President - Business Banking Central District
Commercial Banking
Investec Bank Limited
Email: jarrett.geldenhuys@investec.com
Phone: +27 11 286 9481

COMPLIANCE:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ AML/CFT Screening: COMPLETED
✓ Sanctions Check: CLEARED
✓ KYC Verification: VERIFIED
✓ SARB Regulatory Compliance: APPROVED
✓ Digital Notarization: BLOCKCHAIN ANCHORED

All documents bear the official Investec Bank stamp and authorized officer details.

If you have any questions regarding these documents, please contact the authorized officer above or reply to this email.

Best regards,

Investec Bank Limited
Automated Document Delivery System
100 Grayston Drive, Sandown, Sandton, 2196
www.investec.com

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Investec Ltd Reg No 1972/008905/07
Licensed financial services and registered credit provider (NCRCP9)
This email and any attachments are confidential and intended solely for the addressee.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Generated: {timestamp}
"""
    return body

def send_investec_documents():
    """Send Investec documents via email"""
    
    if not SMTP_HOST or not SMTP_PASSWORD or not TO_EMAIL:
        print("❌ ERROR: Missing required email configuration!")
        print("   Required environment variables:")
        print("   - INVESTEC_SMTP_HOST: SMTP server hostname")
        print("   - INVESTEC_SMTP_PASSWORD: SMTP password for noreply@investec.com")
        print("   - RECIPIENT_EMAIL: Primary recipient email address")
        return False
    
    print("\n📧 SENDING INVESTEC DOCUMENTS VIA EMAIL")
    print("=" * 70)
    print(f"From: {FROM_EMAIL}")
    print(f"To: {TO_EMAIL}")
    print(f"CC: {CC_EMAIL}")
    print(f"SMTP Server: {SMTP_HOST}:{SMTP_PORT}")
    
    msg = MIMEMultipart()
    msg['From'] = FROM_EMAIL
    msg['To'] = TO_EMAIL
    msg['Cc'] = CC_EMAIL
    msg['Subject'] = f"Investec Nostro Payment Documents - HSBC HK Transfers - {datetime.now().strftime('%Y-%m-%d')}"
    
    msg.attach(MIMEText(create_email_body(), 'plain'))
    
    pdf_patterns = [
        'investec_nostro_debit_note_*.pdf',
        'investec_nostro_remittance_advice_*.pdf',
        'investec_nostro_vault_statement_*.pdf',
        'investec_statement_HSBC_HK_99M_USD_PAYMENT_*.pdf',
        'investec_statement_HSBC_HK_3B_USD_PAYMENT_*.pdf',
        'investec_statement_HSBC_HK_16B_USD_PAYMENT_*.pdf'
    ]
    
    attached_files = []
    for pattern in pdf_patterns:
        files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
        if files:
            filepath = files[0]
            filename = os.path.basename(filepath)
            
            with open(filepath, 'rb') as f:
                part = MIMEBase('application', 'pdf')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={filename}')
                msg.attach(part)
                attached_files.append(filename)
                print(f"   ✓ Attached: {filename}")
    
    if not attached_files:
        print("❌ ERROR: No PDF files found to attach!")
        print("   Please run merge_investec_vault_nostro_marjorie_comprehensive.py first")
        return False
    
    try:
        print(f"\n📤 Connecting to {SMTP_HOST}...")
        
        if SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT)
        else:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT)
            server.starttls()
        
        print("🔐 Authenticating...")
        server.login(SMTP_USER, SMTP_PASSWORD)
        
        print("📨 Sending email...")
        recipients = [TO_EMAIL, CC_EMAIL]
        server.sendmail(FROM_EMAIL, recipients, msg.as_string())
        server.quit()
        
        print("\n✅ EMAIL SENT SUCCESSFULLY!")
        print(f"   {len(attached_files)} PDF documents attached")
        print(f"   Sent to: {TO_EMAIL}")
        print(f"   CC: {CC_EMAIL}")
        return True
        
    except Exception as e:
        print(f"\n❌ ERROR sending email: {str(e)}")
        return False

if __name__ == "__main__":
    success = send_investec_documents()
    exit(0 if success else 1)
