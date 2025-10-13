#!/usr/bin/env python3
"""
Email to HSBC HK for LINGLAN GROUP LIMITED fund release
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from datetime import datetime
import uuid
import sys
import os
import glob

def send_email():
    print("=" * 80)
    print("LINGLAN GROUP LIMITED - HSBC HK FUND RELEASE REQUEST")
    print("=" * 80)
    
    # Email configuration
    from_addr = "jarrett.geldenhuys@investec.com"
    to_addrs = ["corporatebanking@hsbc.com.hk"]
    cc_addrs = ["bryan@korechain.cloud"]
    
    subject = "Attention: LINGLAN GROUP LIMITED LEGAL REPRESENTATIVE"
    
    body_text = """Dear HSBC Hong Kong Corporate Banking,

Please Immediately Release Our 4 Transfer funds to Our Beneficiary LINGLAN GROUP LIMITED.

Please find attached the complete documentation pack for the fund release.

Best regards,
Jarret Geldenhuys
Investec Bank Limited
jarrett.geldenhuys@investec.com
+27 11 286 9481"""
    
    # Create message
    msg = MIMEMultipart()
    msg['From'] = from_addr
    msg['To'] = ', '.join(to_addrs)
    msg['Cc'] = ', '.join(cc_addrs)
    msg['Subject'] = subject
    msg['Message-ID'] = f"<{uuid.uuid4()}@investec.com>"
    msg['Date'] = datetime.utcnow().strftime("%a, %d %b %Y %H:%M:%S +0000")
    
    # Add body
    body_part = MIMEText(body_text, 'plain')
    msg.attach(body_part)
    
    # Find and attach all PDF and JPG files
    attachment_patterns = [
        "~/attachments/*/1.+Letter_HSHC_LSR_001.pdf",
        "~/attachments/*/2.+Letter_HSHC_LSR_002.pdf",
        "~/attachments/*/3.+Bank+officer+name+card.jpg",
        "~/attachments/*/4.+Investec_Account+Statement_20251009.pdf",
        "~/attachments/*/5.+Investec_remittance_advice_20251009.pdf",
        "~/attachments/*/6.+AOP_Form23_99m.pdf",
        "~/attachments/*/7.+AOP_Form23_3B.pdf",
        "~/attachments/*/8.+AOP_Form23_16B.pdf",
        "~/attachments/*/9.+Investec_Account+Statement_20253009.pdf",
        "~/attachments/*/10.+Investec_remittance_advice_20253009.pdf",
        "~/attachments/*/11.+AOP_Form23_15B.pdf",
        "~/attachments/*/12.+MASTER_CONSOLIDATED_PACK_ALL_PAYMENTS_20251001.pdf",
        "~/attachments/*/13.+DOA-TT-HSBC-50B2025-300925.pdf"
    ]
    
    attached_count = 0
    attached_files = []
    for pattern in attachment_patterns:
        expanded = os.path.expanduser(pattern)
        files = glob.glob(expanded)
        
        for filepath in files:
            try:
                filename = os.path.basename(filepath)
                with open(filepath, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
                    msg.attach(part)
                    attached_count += 1
                    attached_files.append(filename)
                    print(f"  ✓ Attached: {filename}")
            except Exception as e:
                print(f"  ✗ Failed to attach {filepath}: {e}")
    
    print(f"\n📧 EMAIL DETAILS:")
    print(f"From: {from_addr}")
    print(f"To: {', '.join(to_addrs)}")
    print(f"Cc: {', '.join(cc_addrs)}")
    print(f"Subject: {subject}")
    print(f"Attachments: {attached_count} files")
    print(f"Message-ID: {msg['Message-ID']}")
    print("=" * 80)
    
    # Save email to file
    eml_file = f"LINGLAN_HSBC_HK_EMAIL_{datetime.now().strftime('%Y%m%d_%H%M%S')}.eml"
    with open(eml_file, 'wb') as f:
        f.write(msg.as_bytes())
    
    print(f"\n✅ Email saved to: {eml_file}")
    print(f"📄 Ready for transmission via authorized SMTP relay")
    print(f"📎 Total attachments: {attached_count}")
    
    return eml_file, attached_files

if __name__ == "__main__":
    try:
        eml_file, attached_files = send_email()
        print("\n" + "=" * 80)
        print("EMAIL PREPARATION COMPLETE ✅")
        print("=" * 80)
        print("\nAttached files:")
        for f in attached_files:
            print(f"  • {f}")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
