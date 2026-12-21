#!/usr/bin/env python3
"""
NCD Certificate PDF Generator
Generates professional PDF certificates for all NCD types:
- Immediately Callable (0% interest, holder call right)
- Coupon-Bearing (fixed interest rate)
- Zero-Coupon (0% interest, bullet payment at maturity)
"""

import json
import os
from datetime import datetime
from pathlib import Path
from weasyprint import HTML, CSS

# Directories
NCD_CERTIFICATES_DIR = Path("/home/ubuntu/repos/KoreNet/NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates")
TEMPLATES_DIR = Path("/home/ubuntu/repos/KoreNet/NCD_Issuance_Orchestrator_Pack/templates")
OUTPUT_DIR = Path("/home/ubuntu/ncd_certificates_pdf")

# Create output directory
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def get_html_template_immediately_callable(data: dict) -> str:
    """Generate HTML for immediately callable NCD certificate."""
    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin: 2cm;
        }}
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 11pt;
            line-height: 1.5;
            color: #000;
        }}
        .header {{
            text-align: center;
            border-bottom: 3px double #000;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .title {{
            font-size: 18pt;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 2px;
        }}
        .subtitle {{
            font-size: 12pt;
            margin-top: 10px;
        }}
        .certificate-number {{
            font-size: 10pt;
            margin-top: 15px;
        }}
        .isin {{
            font-size: 10pt;
            font-weight: bold;
        }}
        .section {{
            margin-bottom: 20px;
        }}
        .section-title {{
            font-weight: bold;
            font-size: 12pt;
            margin-bottom: 10px;
        }}
        .preamble {{
            font-style: italic;
            margin-bottom: 20px;
            text-align: justify;
        }}
        .details-table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
        }}
        .details-table td {{
            padding: 8px;
            border-bottom: 1px solid #ccc;
        }}
        .details-table td:first-child {{
            font-weight: bold;
            width: 40%;
        }}
        .content {{
            text-align: justify;
            margin-bottom: 15px;
        }}
        .signature-section {{
            margin-top: 50px;
            page-break-inside: avoid;
        }}
        .signature-title {{
            font-weight: bold;
            text-align: center;
            margin-bottom: 30px;
            border-top: 2px solid #000;
            padding-top: 20px;
        }}
        .signature-block {{
            display: inline-block;
            width: 45%;
            text-align: center;
            margin-top: 30px;
        }}
        .signature-line {{
            border-top: 1px solid #000;
            width: 200px;
            margin: 0 auto;
            padding-top: 5px;
        }}
        .footer {{
            margin-top: 40px;
            text-align: center;
            font-size: 9pt;
            color: #666;
            border-top: 1px solid #ccc;
            padding-top: 10px;
        }}
        .amount {{
            font-size: 14pt;
            font-weight: bold;
            color: #000;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="title">Negotiable Certificate of Deposit (NCD)</div>
        <div class="subtitle">Immediately Callable - Bearer Form</div>
        <div class="certificate-number">Certificate No: {data.get('CERTIFICATE_NUMBER', 'N/A')}</div>
        <div class="isin">ISIN: {data.get('COMMON_ISIN', 'N/A')}</div>
    </div>
    
    <div class="preamble">
        For Value Received, we hereby issue our Negotiable Certificate of Deposit Payable to BEARER or Holder under the following terms and conditions:-
    </div>
    
    <div class="section">
        <div class="section-title">1. Certificate Details</div>
        <table class="details-table">
            <tr><td>Issuer:</td><td>{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</td></tr>
            <tr><td>NCD Number:</td><td>{data.get('CERTIFICATE_NUMBER', 'N/A')}</td></tr>
            <tr><td>Holder:</td><td>{data.get('CERTIFICATE_HOLDER_NAME', 'N/A')}</td></tr>
            <tr><td>Principal Amount:</td><td class="amount">{data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}</td></tr>
            <tr><td>Issue Date:</td><td>{data.get('ISSUE_DATE', 'N/A')}</td></tr>
            <tr><td>Maturity Date:</td><td>{data.get('MATURITY_DATE', 'N/A')}</td></tr>
            <tr><td>Interest Rate:</td><td>0%</td></tr>
        </table>
        <div class="content">
            This Certificate of Deposit ("Certificate") is issued in negotiable form and may be transferred by endorsement and delivery, subject to applicable law.
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">2. Holder's Immediate Call Right</div>
        <div class="content">
            The Holder or Bearer may, at any time and at its sole discretion, demand immediate repayment ("Call") of this Certificate. Upon receipt of a valid Call notice, the Issuer shall promptly pay:
            <ul>
                <li>The full principal amount, and</li>
                <li>Accrued but unpaid interest up to, but not including, the Call Date.</li>
            </ul>
            Payment shall be made in immediately available funds to the Holder or its authorised agent without delay.
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">3. Assignment, Transfer, and Drawing Rights</div>
        <div class="content">
            <strong>3.1 Right to Assign and Transfer</strong><br>
            The Holder may assign, transfer, endorse, or otherwise dispose of its entire interest in this Certificate, including all rights to payment, all drawing rights, and the Holder's immediate Call right, without the consent of the Issuer.
        </div>
        <div class="content">
            <strong>3.2 Effect of Transfer</strong><br>
            Upon any valid transfer or assignment, the transferee shall automatically assume all rights of the Holder under this Certificate, including the right to exercise an immediate Call, and the Issuer shall recognise the transferee as the lawful holder upon receipt of reasonable evidence of such transfer.
        </div>
        <div class="content">
            <strong>3.3 No Restrictions by Issuer</strong><br>
            The Issuer shall not impose any restriction, condition, or delay on the Holder's ability to assign or transfer its rights, except as required by applicable law.
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">4. Maturity</div>
        <div class="content">
            If the Holder does not exercise its Call right, this Certificate shall remain outstanding until the Maturity Date, at which time the principal and all accrued interest shall become due and payable.
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">5. Governing Law</div>
        <div class="content">
            This Certificate of Deposit, and any noncontractual obligations arising out of or in connection with it, shall be governed by and construed in accordance with the laws of {data.get('GOVERNING_LAW_JURISDICTION', 'England and Wales')}.
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">6. Notices</div>
        <div class="content">
            A Call notice or any other communication from the Holder shall be effective upon delivery to the Issuer at the address or electronic contact information most recently provided by the Issuer as follows:
            <table class="details-table">
                <tr><td>Bank Name:</td><td>{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</td></tr>
                <tr><td>Address:</td><td>{data.get('ISSUING_BANK_ADDRESS', 'N/A')}</td></tr>
                <tr><td>Department:</td><td>Treasury Operations</td></tr>
            </table>
        </div>
    </div>
    
    <div class="section">
        <div class="section-title">7. No Security Interest</div>
        <div class="content">
            This Certificate is an unsecured obligation of the Issuer and is not protected by any government deposit insurance scheme unless expressly stated by the Issuer.
        </div>
    </div>
    
    <div class="signature-section">
        <div class="signature-title">Signature Page</div>
        <div class="content" style="text-align: center;">
            IN WITNESS WHEREOF, the Issuer has executed this Negotiable Certificate of Deposit as of the Issue Date stated above.
        </div>
        <div style="text-align: center; margin-top: 20px;">
            <strong>For the Issuer: {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</strong>
        </div>
        <div style="display: flex; justify-content: space-around; margin-top: 40px;">
            <div class="signature-block">
                <div class="signature-line">
                    Name: {data.get('ISSUER_SIGNATORIES', [{}])[0].get('NAME', '____________________')}<br>
                    Title: {data.get('ISSUER_SIGNATORIES', [{}])[0].get('TITLE', 'Bank Officer')}<br>
                    Date: {data.get('ISSUE_DATE', '____________________')}
                </div>
            </div>
            <div class="signature-block">
                <div class="signature-line">
                    Name: {data.get('ISSUER_SIGNATORIES', [{}])[1].get('NAME', '____________________') if len(data.get('ISSUER_SIGNATORIES', [])) > 1 else '____________________'}<br>
                    Title: {data.get('ISSUER_SIGNATORIES', [{}])[1].get('TITLE', 'Bank Officer') if len(data.get('ISSUER_SIGNATORIES', [])) > 1 else 'Bank Officer'}<br>
                    Date: {data.get('ISSUE_DATE', '____________________')}
                </div>
            </div>
        </div>
    </div>
    
    <div class="footer">
        Generated by KoreNet NCD Issuance Orchestrator | {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>
</body>
</html>
"""

def get_html_template_coupon_bearing(data: dict) -> str:
    """Generate HTML for coupon-bearing NCD certificate with term sheet."""
    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin: 2cm;
        }}
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 11pt;
            line-height: 1.5;
            color: #000;
        }}
        .header {{
            text-align: center;
            border-bottom: 3px double #000;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .title {{
            font-size: 18pt;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 2px;
        }}
        .subtitle {{
            font-size: 14pt;
            margin-top: 10px;
        }}
        .issuer-name {{
            font-size: 12pt;
            font-weight: bold;
            margin-top: 10px;
        }}
        .term-sheet {{
            margin-bottom: 40px;
        }}
        .term-sheet-title {{
            font-size: 16pt;
            font-weight: bold;
            text-align: center;
            margin-bottom: 20px;
        }}
        .term-item {{
            margin-bottom: 10px;
            display: flex;
        }}
        .term-number {{
            width: 30px;
            font-weight: bold;
        }}
        .term-label {{
            width: 200px;
            font-weight: bold;
        }}
        .term-value {{
            flex: 1;
        }}
        .certificate-section {{
            page-break-before: always;
        }}
        .certificate-header {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .certificate-title {{
            font-size: 16pt;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .certificate-details {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 20px;
            font-size: 10pt;
        }}
        .content {{
            text-align: justify;
            margin-bottom: 15px;
        }}
        .signature-section {{
            margin-top: 50px;
            page-break-inside: avoid;
        }}
        .signature-title {{
            font-weight: bold;
            margin-bottom: 30px;
        }}
        .signature-block {{
            display: inline-block;
            width: 45%;
            text-align: center;
            margin-top: 30px;
        }}
        .signature-line {{
            border-top: 1px solid #000;
            width: 200px;
            margin: 0 auto;
            padding-top: 5px;
        }}
        .footer {{
            margin-top: 40px;
            text-align: center;
            font-size: 9pt;
            color: #666;
            border-top: 1px solid #ccc;
            padding-top: 10px;
        }}
        .amount {{
            font-size: 14pt;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="term-sheet">
        <div class="term-sheet-title">TERM SHEET</div>
        <div style="text-align: center; margin-bottom: 20px;">
            <strong>Negotiable Certificate of Deposit (NCD)</strong><br>
            {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}
        </div>
        
        <div class="term-item"><span class="term-number">1.</span><span class="term-label">Issuer:</span><span class="term-value">{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">2.</span><span class="term-label">Instrument:</span><span class="term-value">Negotiable Certificate of Deposit (NCD)<br>Senior, unsecured, unsubordinated deposit obligation of the Issuer.</span></div>
        <div class="term-item"><span class="term-number">3.</span><span class="term-label">Issue Size:</span><span class="term-value">{data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">4.</span><span class="term-label">Currency:</span><span class="term-value">{data.get('ISSUING_CURRENCY', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">5.</span><span class="term-label">Denominations:</span><span class="term-value">Standard marketable denominations ({data.get('DENOMINATION_MINIMUM', 'EUR 100,000')} and integral multiples thereof)</span></div>
        <div class="term-item"><span class="term-number">6.</span><span class="term-label">Issue Date:</span><span class="term-value">{data.get('ISSUE_DATE', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">7.</span><span class="term-label">Maturity Date:</span><span class="term-value">{data.get('MATURITY_DATE', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">8.</span><span class="term-label">Term:</span><span class="term-value">{data.get('TENOR_DAYS', 1825) // 365} years</span></div>
        <div class="term-item"><span class="term-number">9.</span><span class="term-label">Interest Rate:</span><span class="term-value">{data.get('INTEREST_RATE', 5)}% per annum, fixed.</span></div>
        <div class="term-item"><span class="term-number">10.</span><span class="term-label">Interest Payment:</span><span class="term-value">(a) Interest accrues from and including the Issue Date.<br>(b) {data.get('INTEREST_PAYMENT_FREQUENCY', 'Annually').lower()} in arrears on each Interest Payment Date.</span></div>
        <div class="term-item"><span class="term-number">11.</span><span class="term-label">Interest Calculation:</span><span class="term-value">{data.get('DAY_COUNT_CONVENTION', 365)} days basis.</span></div>
        <div class="term-item"><span class="term-number">12.</span><span class="term-label">Redemption:</span><span class="term-value">(a) Principal: 100% payable on the Maturity Date.<br>(b) No early redemption unless required by law.</span></div>
        <div class="term-item"><span class="term-number">13.</span><span class="term-label">Status:</span><span class="term-value">Senior, unsecured, unsubordinated obligation, ranking pari passu.</span></div>
        <div class="term-item"><span class="term-number">14.</span><span class="term-label">Form:</span><span class="term-value">Negotiable bearer form. Transferable by delivery or endorsement.</span></div>
        <div class="term-item"><span class="term-number">15.</span><span class="term-label">Transferability:</span><span class="term-value">Freely transferable in the secondary market.</span></div>
        <div class="term-item"><span class="term-number">16.</span><span class="term-label">Taxation:</span><span class="term-value">Payments free and clear of withholding taxes, except as required by law.</span></div>
        <div class="term-item"><span class="term-number">17.</span><span class="term-label">Governing Law:</span><span class="term-value">The laws of {data.get('GOVERNING_LAW_JURISDICTION', 'England and Wales')}.</span></div>
        <div class="term-item"><span class="term-number">18.</span><span class="term-label">Documentation:</span><span class="term-value">This Term Sheet forms part of the NCD terms and conditions.</span></div>
    </div>
    
    <div class="certificate-section">
        <div class="certificate-header">
            <div class="certificate-title">NEGOTIABLE CERTIFICATE OF DEPOSIT</div>
            <div style="margin-top: 10px;">{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</div>
        </div>
        
        <div class="certificate-details">
            <div>ISIN: {data.get('COMMON_ISIN', 'N/A')}</div>
            <div>Issue Number: {data.get('CERTIFICATE_NUMBER', 'N/A')}</div>
        </div>
        <div class="certificate-details">
            <div>Issue Date: {data.get('ISSUE_DATE', 'N/A')}</div>
            <div>Maturity Date: {data.get('MATURITY_DATE', 'N/A')}</div>
        </div>
        <div style="text-align: center; margin-bottom: 20px;">
            <span class="amount">Amount: {data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}</span>
        </div>
        
        <div class="content">
            FOR VALUE RECEIVED, {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}, {data.get('ISSUING_BANK_ADDRESS', 'N/A')}, a company duly incorporated and existing under the laws of {data.get('ISSUING_BANK_JURISDICTION', 'N/A')}, with its registered office at such address as may be designated from time to time (the "Issuer"), hereby issues and promises to pay to the Beneficiary or to the Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal Amount of {data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}, in lawful currency, on the Maturity Date, subject to the terms and conditions set forth herein.
        </div>
        
        <div class="content">
            The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount at the fixed rate of {data.get('INTEREST_RATE', 5)}% per annum, such interest to accrue from and including the Issue Date and to be payable {data.get('INTEREST_PAYMENT_FREQUENCY', 'annually').lower()} in arrears on each Interest Payment Date, or, if any such date is not a Business Day, on the next succeeding Business Day, without adjustment for such delay, unless otherwise provided herein.
        </div>
        
        <div class="content">
            This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer and shall at all times rank pari passu with all other present and future unsecured and unsubordinated obligations of the Issuer, save for such obligations as may be preferred by provisions of law that are both mandatory and of general application.
        </div>
        
        <div class="content">
            This Certificate is issued in negotiable form and may be transferred by delivery, or by such other method of transfer as may be recognised under applicable law or market practice. The Issuer shall not be responsible for the validity of any transfer effected by endorsement, delivery, or otherwise, nor shall the Issuer be required to register or record any such transfer unless expressly provided in the terms governing this Certificate.
        </div>
        
        <div class="content">
            Payment of both principal and interest shall be made without set-off or counterclaim, free and clear of any deductions or withholdings, except to the extent that such deductions or withholdings are required by applicable law.
        </div>
        
        <div class="content">
            This Negotiable Certificate of Deposit shall be governed by the laws of {data.get('GOVERNING_LAW_JURISDICTION', 'England and Wales')}.
        </div>
        
        <div class="signature-section">
            <div class="signature-title">Signed on behalf of {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</div>
            <div style="display: flex; justify-content: space-around;">
                <div class="signature-block">
                    <div class="signature-line">
                        Bank Officer<br>
                        {data.get('ISSUER_SIGNATORIES', [{}])[0].get('NAME', '____________________')}
                    </div>
                </div>
                <div class="signature-block">
                    <div class="signature-line">
                        Bank Officer<br>
                        {data.get('ISSUER_SIGNATORIES', [{}])[1].get('NAME', '____________________') if len(data.get('ISSUER_SIGNATORIES', [])) > 1 else '____________________'}
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <div class="footer">
        Generated by KoreNet NCD Issuance Orchestrator | {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>
</body>
</html>
"""

def get_html_template_zero_coupon(data: dict) -> str:
    """Generate HTML for zero-coupon NCD certificate with term sheet."""
    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin: 2cm;
        }}
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 11pt;
            line-height: 1.5;
            color: #000;
        }}
        .header {{
            text-align: center;
            border-bottom: 3px double #000;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .title {{
            font-size: 18pt;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 2px;
        }}
        .subtitle {{
            font-size: 14pt;
            margin-top: 10px;
        }}
        .issuer-name {{
            font-size: 12pt;
            font-weight: bold;
            margin-top: 10px;
        }}
        .term-sheet {{
            margin-bottom: 40px;
        }}
        .term-sheet-title {{
            font-size: 16pt;
            font-weight: bold;
            text-align: center;
            margin-bottom: 20px;
        }}
        .term-item {{
            margin-bottom: 10px;
            display: flex;
        }}
        .term-number {{
            width: 30px;
            font-weight: bold;
        }}
        .term-label {{
            width: 200px;
            font-weight: bold;
        }}
        .term-value {{
            flex: 1;
        }}
        .certificate-section {{
            page-break-before: always;
        }}
        .certificate-header {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .certificate-title {{
            font-size: 16pt;
            font-weight: bold;
            text-transform: uppercase;
        }}
        .certificate-details {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 20px;
            font-size: 10pt;
        }}
        .content {{
            text-align: justify;
            margin-bottom: 15px;
        }}
        .signature-section {{
            margin-top: 50px;
            page-break-inside: avoid;
        }}
        .signature-title {{
            font-weight: bold;
            margin-bottom: 30px;
        }}
        .signature-block {{
            display: inline-block;
            width: 45%;
            text-align: center;
            margin-top: 30px;
        }}
        .signature-line {{
            border-top: 1px solid #000;
            width: 200px;
            margin: 0 auto;
            padding-top: 5px;
        }}
        .footer {{
            margin-top: 40px;
            text-align: center;
            font-size: 9pt;
            color: #666;
            border-top: 1px solid #ccc;
            padding-top: 10px;
        }}
        .amount {{
            font-size: 14pt;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="term-sheet">
        <div class="term-sheet-title">TERM SHEET</div>
        <div style="text-align: center; margin-bottom: 20px;">
            <strong>Negotiable Certificate of Deposit (NCD)</strong><br>
            {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}<br>
            <em>Zero-Coupon</em>
        </div>
        
        <div class="term-item"><span class="term-number">1.</span><span class="term-label">Issuer:</span><span class="term-value">{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}, a company incorporated under the laws of {data.get('ISSUING_BANK_JURISDICTION', 'N/A')}.</span></div>
        <div class="term-item"><span class="term-number">2.</span><span class="term-label">Instrument:</span><span class="term-value">Negotiable Certificate of Deposit (NCD)<br>Senior, unsecured, unsubordinated deposit obligation of the Issuer.</span></div>
        <div class="term-item"><span class="term-number">3.</span><span class="term-label">Issue Size:</span><span class="term-value">{data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">4.</span><span class="term-label">Currency:</span><span class="term-value">{data.get('ISSUING_CURRENCY', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">5.</span><span class="term-label">Denominations:</span><span class="term-value">Standard marketable denominations ({data.get('DENOMINATION_MINIMUM', 'EUR 100,000')} and integral multiples thereof)</span></div>
        <div class="term-item"><span class="term-number">6.</span><span class="term-label">Issue Date:</span><span class="term-value">{data.get('ISSUE_DATE', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">7.</span><span class="term-label">Maturity Date:</span><span class="term-value">{data.get('MATURITY_DATE', 'N/A')}</span></div>
        <div class="term-item"><span class="term-number">8.</span><span class="term-label">Term:</span><span class="term-value">{data.get('TENOR_DAYS', 1825) // 365} years</span></div>
        <div class="term-item"><span class="term-number">9.</span><span class="term-label">Interest Rate:</span><span class="term-value">0% per annum (zero-coupon).</span></div>
        <div class="term-item"><span class="term-number">10.</span><span class="term-label">Interest Payment:</span><span class="term-value">No interest payments will be made.<br>No interest accrues on the Principal Amount.</span></div>
        <div class="term-item"><span class="term-number">11.</span><span class="term-label">Interest Calculation:</span><span class="term-value">Not applicable (0% per annum).</span></div>
        <div class="term-item"><span class="term-number">12.</span><span class="term-label">Redemption:</span><span class="term-value">(a) Principal: 100% payable in a single bullet payment on the Maturity Date.<br>(b) Early Redemption: Not permitted unless required by law.</span></div>
        <div class="term-item"><span class="term-number">13.</span><span class="term-label">Status:</span><span class="term-value">Senior, unsecured, unsubordinated obligation, ranking pari passu.</span></div>
        <div class="term-item"><span class="term-number">14.</span><span class="term-label">Form:</span><span class="term-value">Negotiable bearer form. Transferable by delivery or endorsement.</span></div>
        <div class="term-item"><span class="term-number">15.</span><span class="term-label">Transferability:</span><span class="term-value">Freely transferable in the secondary market.</span></div>
        <div class="term-item"><span class="term-number">16.</span><span class="term-label">Taxation:</span><span class="term-value">Payments free and clear of withholding taxes, except as required by law.</span></div>
        <div class="term-item"><span class="term-number">17.</span><span class="term-label">Governing Law:</span><span class="term-value">The laws of {data.get('GOVERNING_LAW_JURISDICTION', 'the Republic of South Africa')}.</span></div>
        <div class="term-item"><span class="term-number">18.</span><span class="term-label">Documentation:</span><span class="term-value">This Term Sheet forms part of the NCD terms and conditions.</span></div>
    </div>
    
    <div class="certificate-section">
        <div class="certificate-header">
            <div class="certificate-title">NEGOTIABLE CERTIFICATE OF DEPOSIT</div>
            <div style="margin-top: 10px;">{data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}</div>
        </div>
        
        <div class="certificate-details">
            <div>ISIN: {data.get('COMMON_ISIN', 'N/A')}</div>
            <div>Issue Number: {data.get('CERTIFICATE_NUMBER', 'N/A')}</div>
        </div>
        <div class="certificate-details">
            <div>Issue Date: {data.get('ISSUE_DATE', 'N/A')}</div>
            <div>Maturity Date: {data.get('MATURITY_DATE', 'N/A')}</div>
        </div>
        
        <div class="content">
            FOR VALUE RECEIVED, {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')}, {data.get('ISSUING_BANK_ADDRESS', 'N/A')}, a company duly incorporated and existing under the laws of {data.get('ISSUING_BANK_JURISDICTION', 'N/A')}, with its registered office at such address as may be designated from time to time (the "Issuer"), hereby issues and irrevocably promises to pay to the Beneficiary or to the Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal Amount of {data.get('PRINCIPAL_AMOUNT_FORMATTED', 'N/A')}, in lawful currency, on the Maturity Date, subject to the terms and conditions set forth herein and in the applicable Term Sheet.
        </div>
        
        <div class="content">
            The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount at the fixed rate of zero percent (0%) per annum. As the interest rate is 0%, no interest shall accrue and no interest payments shall be due or payable on any Interest Payment Date. If any date referenced herein is not a Business Day, the relevant action shall occur on the next succeeding Business Day, without adjustment unless otherwise provided.
        </div>
        
        <div class="content">
            This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer and shall at all times rank pari passu with all other present and future unsecured and unsubordinated obligations of the Issuer, save for such obligations as may be preferred by provisions of law that are both mandatory and of general application.
        </div>
        
        <div class="content">
            This Certificate is issued in negotiable form and may be transferred by delivery, or by such other method of transfer as may be recognised under applicable law or market practise. The Issuer shall not be responsible for the validity of any transfer effected by endorsement, delivery, or otherwise, nor shall the Issuer be required to register or record any such transfer unless expressly provided in the terms governing this Certificate.
        </div>
        
        <div class="content">
            Payment of the Principal Amount shall be made without set off or counterclaim, free and clear of any deductions or withholdings, except to the extent that such deductions or withholdings are required by applicable law.
        </div>
        
        <div class="content">
            This Negotiable Certificate of Deposit shall be governed by the laws of {data.get('GOVERNING_LAW_JURISDICTION', 'the Republic of South Africa')}.
        </div>
        
        <div class="signature-section">
            <div class="signature-title">Signed on behalf of {data.get('ISSUING_BANK_LEGAL_NAME', 'N/A')},</div>
            <div style="display: flex; justify-content: space-around;">
                <div class="signature-block">
                    <div class="signature-line">
                        Bank Officer<br>
                        {data.get('ISSUER_SIGNATORIES', [{}])[0].get('NAME', '____________________')}
                    </div>
                </div>
                <div class="signature-block">
                    <div class="signature-line">
                        Bank Officer<br>
                        {data.get('ISSUER_SIGNATORIES', [{}])[1].get('NAME', '____________________') if len(data.get('ISSUER_SIGNATORIES', [])) > 1 else '____________________'}
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <div class="footer">
        Generated by KoreNet NCD Issuance Orchestrator | {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>
</body>
</html>
"""

def generate_pdf(html_content: str, output_path: Path) -> bool:
    """Generate PDF from HTML content."""
    try:
        HTML(string=html_content).write_pdf(output_path)
        return True
    except Exception as e:
        print(f"Error generating PDF: {e}")
        return False

def process_ncd_certificate(json_path: Path) -> dict:
    """Process a single NCD certificate JSON file and generate PDF."""
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    cert_type = data.get('CERTIFICATE_TYPE', 'IMMEDIATELY_CALLABLE')
    cert_number = data.get('CERTIFICATE_NUMBER', 'UNKNOWN')
    
    # Select appropriate template
    if cert_type == 'IMMEDIATELY_CALLABLE':
        html_content = get_html_template_immediately_callable(data)
    elif cert_type == 'COUPON_BEARING':
        html_content = get_html_template_coupon_bearing(data)
    elif cert_type == 'ZERO_COUPON':
        html_content = get_html_template_zero_coupon(data)
    else:
        html_content = get_html_template_immediately_callable(data)
    
    # Generate output filename
    output_filename = json_path.stem + ".pdf"
    output_path = OUTPUT_DIR / output_filename
    
    # Generate PDF
    success = generate_pdf(html_content, output_path)
    
    return {
        "json_file": str(json_path),
        "pdf_file": str(output_path) if success else None,
        "certificate_number": cert_number,
        "certificate_type": cert_type,
        "success": success
    }

def main():
    """Main function to generate PDFs for all NCD certificates."""
    print("\n" + "="*80)
    print("NCD CERTIFICATE PDF GENERATOR")
    print("="*80)
    print(f"Generation Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"Output Directory: {OUTPUT_DIR}")
    print("="*80 + "\n")
    
    # Find all JSON certificate files
    json_files = list(NCD_CERTIFICATES_DIR.glob("*.json"))
    json_files = [f for f in json_files if f.name not in ['ncd_summary.json', 'absa_500m_zar_call_confirmation.json']]
    
    print(f"Found {len(json_files)} NCD certificate files\n")
    
    results = []
    for json_path in sorted(json_files):
        print(f"Processing: {json_path.name}")
        result = process_ncd_certificate(json_path)
        results.append(result)
        if result['success']:
            print(f"  -> Generated: {result['pdf_file']}")
        else:
            print(f"  -> FAILED")
    
    # Print summary
    successful = sum(1 for r in results if r['success'])
    print("\n" + "="*80)
    print("GENERATION SUMMARY")
    print("="*80)
    print(f"Total certificates: {len(results)}")
    print(f"Successfully generated: {successful}")
    print(f"Failed: {len(results) - successful}")
    print(f"Output directory: {OUTPUT_DIR}")
    print("="*80 + "\n")
    
    # Save results summary
    summary_path = OUTPUT_DIR / "generation_summary.json"
    with open(summary_path, 'w') as f:
        json.dump({
            "generated_at": datetime.now().isoformat(),
            "total_certificates": len(results),
            "successful": successful,
            "failed": len(results) - successful,
            "results": results
        }, f, indent=2)
    print(f"Summary saved to: {summary_path}")
    
    return results

if __name__ == "__main__":
    main()
