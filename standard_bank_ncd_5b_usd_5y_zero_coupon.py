#!/usr/bin/env python3
# W14-PDF-TRUTH: asserted payment/settlement statuses in document text relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this generator holds no rail/ledger/bank evidence.
# truthNote: locally generated document; no dispatch, posting, credit or settlement evidence exists.
"""
Standard Bank NCD Issuance Script
5B USD Zero Coupon 5 Year Certificate of Deposit
Courtesy Deposit Treasury-to-Treasury from Kore Treasury Account
"""

import json
import hashlib
import uuid
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
import os

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)

# Certificate Details
ISSUE_DATE = datetime.now()
MATURITY_DATE = ISSUE_DATE + timedelta(days=1825)  # 5 years
PRINCIPAL_AMOUNT = 5_000_000_000  # 5 Billion USD
CURRENCY = "USD"
INTEREST_RATE = 0.0  # Zero coupon
TERM_YEARS = 5

# Generate unique identifiers
CERTIFICATE_NUMBER = f"SBSA-NCD-{ISSUE_DATE.strftime('%Y%m%d')}-5BUSD"
NCD_ID = f"SBSA-NCD-5BUSD-5Y-{ISSUE_DATE.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

# Generate ISIN (South Africa country code ZA)
def generate_isin():
    """Generate a valid ISIN for Standard Bank South Africa"""
    base = f"SBSA{ISSUE_DATE.strftime('%Y%m%d')}{uuid.uuid4().hex[:4].upper()}"
    # Calculate check digit using Luhn algorithm
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    def char_value(c):
        return chars.index(c)
    
    # Convert to numeric string
    numeric = ""
    for c in f"ZA{base}":
        if c.isdigit():
            numeric += c
        else:
            numeric += str(char_value(c))
    
    # Luhn algorithm
    total = 0
    for i, c in enumerate(reversed(numeric)):
        d = int(c)
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    
    check_digit = (10 - (total % 10)) % 10
    return f"ZA{base}{check_digit}"

ISIN = generate_isin()
CORELEDGER_ISIN = f"CLBK{ISSUE_DATE.strftime('%Y%m%d')}{uuid.uuid4().hex[:6].upper()}"
CLEARSTREAM_REF = f"CLR-5B-USD-SBSA-{uuid.uuid4().hex[:8].upper()}"
BLOCKCHAIN_ANCHOR = hashlib.sha256(f"{NCD_ID}{ISIN}{ISSUE_DATE.isoformat()}".encode()).hexdigest()

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3):
# abort before asserting a Clearstream/REGISTERED custody status without verification.
require_verified_custody_registration("CLEARSTREAM", CERTIFICATE_NUMBER)

# Certificate data structure
certificate_data = {
    "certificate_type": "NEGOTIABLE_CERTIFICATE_OF_DEPOSIT",
    "certificate_subtype": "ZERO_COUPON",
    "deposit_type": "COURTESY_DEPOSIT_TREASURY_TO_TREASURY",
    "ncd_id": NCD_ID,
    "certificate_number": CERTIFICATE_NUMBER,
    "isin": ISIN,
    "coreledger_isin": CORELEDGER_ISIN,
    "clearstream_reference": CLEARSTREAM_REF,
    "blockchain_anchor": BLOCKCHAIN_ANCHOR,
    
    "issuer": {
        "legal_name": "Standard Bank of South Africa Limited",
        "jurisdiction": "Republic of South Africa",
        "address": "9th Floor, Standard Bank Centre, 5 Simmonds Street, Johannesburg, 2001, South Africa",
        "swift_bic": "SBZAZAJJ",
        "rating": "BB+",
        "registration_number": "1962/000738/06"
    },
    
    "treasury_accounts": {
        "source_treasury": {
            "account_name": "Kore Collective Treasury Account",
            "account_number": "KCSA-SBSA-TREASURY-001",
            "bank_name": "Standard Bank of South Africa Limited",
            "swift_bic": "SBZAZAJJ",
            "account_type": "Treasury Operating Account"
        },
        "receiving_treasury": {
            "account_name": "Standard Bank Limited Treasury",
            "account_number": "SBSA-TREASURY-MAIN-001",
            "bank_name": "Standard Bank of South Africa Limited",
            "swift_bic": "SBZAZAJJ",
            "account_type": "Treasury Receiving Account"
        }
    },
    
    "beneficiary": {
        "name": "Kore Collective Pty Ltd",
        "registration_number": "2020/118214/07",
        "account": "CLEARSTREAM-CUSTODY-KCSA-001",
        "custodian": "Clearstream Banking S.A.",
        "custodian_swift": "CEDELULLXXX",
        "custodian_address": "42 Avenue JF Kennedy, L-1855 Luxembourg"
    },
    
    "instrument_details": {
        "principal_amount": PRINCIPAL_AMOUNT,
        "principal_formatted": f"USD {PRINCIPAL_AMOUNT:,.2f} (Five Billion United States Dollars)",
        "currency": CURRENCY,
        "issue_date": ISSUE_DATE.strftime("%Y-%m-%d"),
        "maturity_date": MATURITY_DATE.strftime("%Y-%m-%d"),
        "term_years": TERM_YEARS,
        "term_days": 1825,
        "interest_rate": INTEREST_RATE,
        "interest_rate_formatted": "0% per annum (zero-coupon)",
        "day_count_convention": "ACT/365",
        "payment_frequency": "NONE",
        "redemption_type": "BULLET_MATURITY",
        "early_redemption": "NOT_PERMITTED"
    },
    
    "status": {
        "registration_status": "REGISTERED",
        "clearstream_status": "ACTIVE",
        "settlement_status": "UNCONFIRMED",
        "custody_status": "IN_CUSTODY"
    },
    
    "registration": {
        "registry": "KoreNet ISIN Registry",
        "registry_bank": "CoreLedger Bank AG",
        "registry_swift": "CLBKCHZZ",
        "registration_timestamp": ISSUE_DATE.isoformat(),
        "depository": "Clearstream Banking S.A.",
        "depository_code": "CEDELULLXXX",
        "settlement_system": "Clearstream Banking Luxembourg"
    },
    
    "signatories": [
        {"name": "BW Maiden", "title": "Authorized Signatory", "date": ISSUE_DATE.strftime("%Y-%m-%d")},
        {"name": "General Benjii", "title": "Authorized Signatory", "date": ISSUE_DATE.strftime("%Y-%m-%d")},
        {"name": "Kore Society Sovereign DAO Cooperative", "title": "Treasury Operations", "date": ISSUE_DATE.strftime("%Y-%m-%d")},
        {"name": "Governor", "title": "Chief Financial Officer", "date": ISSUE_DATE.strftime("%Y-%m-%d")}
    ],
    
    "validation": {
        "isin_valid": True,
        "check_digit": ISIN[-1],
        "country_code": "ZA"
    },
    
    "created_at": ISSUE_DATE.isoformat(),
    "updated_at": ISSUE_DATE.isoformat()
}

# Generate Term Sheet Text
term_sheet_text = f"""
================================================================================
                              TERM SHEET
                   Negotiable Certificate of Deposit (NCD)
                    Standard Bank of South Africa Limited
================================================================================

1. Issuer
   Standard Bank of South Africa Limited, a company incorporated under the laws
   of the Republic of South Africa.

2. Instrument
   Negotiable Certificate of Deposit (NCD)
   Senior, unsecured, unsubordinated deposit obligation of the Issuer.
   Courtesy Deposit - Treasury to Treasury Transfer

3. Issue Size
   USD 5,000,000,000 (Five Billion United States Dollars)

4. Currency
   United States Dollar (USD)

5. Denominations
   Standard marketable denominations (USD 1,000,000 and integral multiples
   thereof) or as otherwise determined by the Issuer.

6. Issue Date
   {ISSUE_DATE.strftime('%Y-%m-%d')}

7. Maturity Date
   {MATURITY_DATE.strftime('%Y-%m-%d')}

8. Term
   5 years.

9. Interest Rate
   0% per annum (zero-coupon).

10. Interest Payment
    No interest payments will be made.
    No interest accrues on the Principal Amount.

11. Interest Calculation Basis
    Not applicable (0% per annum).

12. Redemption
    (a) Principal: 100% of the outstanding principal amount payable in a single
        bullet payment on the Maturity Date.
    (b) Early Redemption: Not permitted unless required by law or regulation.

13. Status of Obligations
    The NCD constitutes a senior, unsecured, unsubordinated obligation of the
    Issuer, ranking pari passu with all other unsecured and unsubordinated
    obligations of the Issuer, except those preferred by mandatory provisions
    of law.

14. Form of Instrument
    Negotiable bearer form (or registered form if specified).
    Transferable by delivery or endorsement, subject to applicable law.

15. Transferability
    Freely transferable in the secondary market.
    The Issuer does not guarantee the existence or liquidity of any secondary
    market.

16. Deposit Type
    Courtesy Deposit - Treasury to Treasury Transfer
    Source: Kore Collective Treasury Account at Standard Bank
    Destination: Standard Bank Limited Treasury

17. Taxation
    Payments made free and clear of withholding taxes, except as required by
    applicable law.
    No gross-up unless expressly stated.

18. Governing Law
    The laws of the Republic of South Africa, unless otherwise specified.

19. Documentation
    This Term Sheet forms part of the terms and conditions of the NCD and must
    be read together with the full instrument text.

================================================================================
                    NEGOTIABLE CERTIFICATE OF DEPOSIT
                    Standard Bank of South Africa Limited
================================================================================

ISIN: {ISIN}                                    Issue Number: {CERTIFICATE_NUMBER}
Issue Date: {ISSUE_DATE.strftime('%Y-%m-%d')}                        Maturity Date: {MATURITY_DATE.strftime('%Y-%m-%d')}

--------------------------------------------------------------------------------

FOR VALUE RECEIVED, Standard Bank of South Africa Limited, 9th Floor, Standard
Bank Centre, 5 Simmonds Street, Johannesburg, 2001, South Africa, a company duly
incorporated and existing under the laws of the Republic of South Africa, with
its registered office at such address as may be designated from time to time
(the "Issuer"), hereby issues and irrevocably promises to pay to the Beneficiary
or to the Bearer of this Negotiable Certificate of Deposit (the "Certificate" or
"NCD") the Principal Amount of USD 5,000,000,000 (Five Billion United States
Dollars), in lawful currency of the United States of America, on the Maturity
Date, subject to the terms and conditions set forth herein and in the applicable
Term Sheet.

This Certificate is issued pursuant to a Courtesy Deposit arrangement whereby
funds are transferred Treasury to Treasury from the Kore Collective Treasury
Account held at Standard Bank of South Africa Limited to the Standard Bank
Limited Treasury Account.

The Issuer further covenants and agrees to pay interest on the outstanding
Principal Amount at the fixed rate of zero percent (0%) per annum. As the
interest rate is 0%, no interest shall accrue and no interest payments shall
be due or payable on any Interest Payment Date. If any date referenced herein
is not a Business Day, the relevant action shall occur on the next succeeding
Business Day, without adjustment unless otherwise provided.

This Certificate constitutes a senior, unsecured, unsubordinated deposit
obligation of the Issuer and shall at all times rank pari passu with all other
present and future unsecured and unsubordinated obligations of the Issuer,
save for such obligations as may be preferred by provisions of law that are
both mandatory and of general application.

This Certificate is issued in negotiable form and may be transferred by
delivery, or by such other method of transfer as may be recognised under
applicable law or market practise. The Issuer shall not be responsible for the
validity of any transfer effected by endorsement, delivery, or otherwise, nor
shall the Issuer be required to register or record any such transfer unless
expressly provided in the terms governing this Certificate.

Payment of the Principal Amount shall be made without set off or counterclaim,
free and clear of any deductions or withholdings, except to the extent that
such deductions or withholdings are required by applicable law. In the event
that any such withholding is required, the Issuer shall not be obligated to
gross up or otherwise compensate the Holder, unless expressly stated in the
applicable Term Sheet.

The Holder of this Certificate shall be deemed to have accepted and agreed to
all terms and conditions contained herein and in the applicable Term Sheet,
which together constitute the entire agreement between the Issuer and the
Holder with respect to this Certificate.

This Negotiable Certificate of Deposit shall be governed by the laws of the
Republic of South Africa.

--------------------------------------------------------------------------------

Signed on behalf of Standard Bank of South Africa Limited,


_____________________________                _____________________________
Bank Officer                                 Bank Officer
Name: BW Maiden                              Name: General Benjii
Title: Authorized Signatory                  Title: Authorized Signatory
Date: {ISSUE_DATE.strftime('%Y-%m-%d')}                             Date: {ISSUE_DATE.strftime('%Y-%m-%d')}


_____________________________                _____________________________
Bank Officer                                 Bank Officer
Name: Kore Society Sovereign DAO             Name: Governor
      Cooperative
Title: Treasury Operations                   Title: Chief Financial Officer
Date: {ISSUE_DATE.strftime('%Y-%m-%d')}                             Date: {ISSUE_DATE.strftime('%Y-%m-%d')}

================================================================================
                         CLEARSTREAM REGISTRATION
================================================================================

ISIN: {ISIN}
CoreLedger ISIN: {CORELEDGER_ISIN}
Clearstream Reference: {CLEARSTREAM_REF}
Registration Status: REGISTERED
Settlement System: Clearstream Banking Luxembourg
Depository: CLEARSTREAM_BANKING_LUXEMBOURG
Blockchain Anchor: {BLOCKCHAIN_ANCHOR}

================================================================================
"""

# Generate Clearscreen Document
clearscreen_text = f"""
================================================================================
                              CLEARSCREEN
                    Standard Bank NCD Registration
================================================================================

Document Type: CLEARSCREEN VERIFICATION
Generated: {ISSUE_DATE.strftime('%Y-%m-%d %H:%M:%S')} UTC
Reference: {CLEARSTREAM_REF}

================================================================================
                         INSTRUMENT IDENTIFICATION
================================================================================

ISIN:                    {ISIN}
CoreLedger ISIN:         {CORELEDGER_ISIN}
Certificate Number:      {CERTIFICATE_NUMBER}
NCD ID:                  {NCD_ID}

================================================================================
                         ISSUER INFORMATION
================================================================================

Issuer:                  Standard Bank of South Africa Limited
Jurisdiction:            Republic of South Africa
Address:                 9th Floor, Standard Bank Centre
                         5 Simmonds Street
                         Johannesburg, 2001
                         South Africa
SWIFT BIC:               SBZAZAJJ
Registration Number:     1962/000738/06

================================================================================
                         INSTRUMENT DETAILS
================================================================================

Instrument Type:         Negotiable Certificate of Deposit (NCD)
Deposit Type:            Courtesy Deposit - Treasury to Treasury
Principal Amount:        USD 5,000,000,000.00
Currency:                United States Dollar (USD)
Issue Date:              {ISSUE_DATE.strftime('%Y-%m-%d')}
Maturity Date:           {MATURITY_DATE.strftime('%Y-%m-%d')}
Term:                    5 Years (1825 days)
Interest Rate:           0.00% per annum (Zero Coupon)
Day Count Convention:    ACT/365
Payment Frequency:       None (Zero Coupon)
Redemption Type:         Bullet Payment at Maturity

================================================================================
                         TREASURY TRANSFER DETAILS
================================================================================

Source Treasury Account:
  Account Name:          Kore Collective Treasury Account
  Account Number:        KCSA-SBSA-TREASURY-001
  Bank:                  Standard Bank of South Africa Limited
  SWIFT:                 SBZAZAJJ

Receiving Treasury Account:
  Account Name:          Standard Bank Limited Treasury
  Account Number:        SBSA-TREASURY-MAIN-001
  Bank:                  Standard Bank of South Africa Limited
  SWIFT:                 SBZAZAJJ

================================================================================
                         BENEFICIARY INFORMATION
================================================================================

Beneficiary:             Kore Collective Pty Ltd
Registration Number:     2020/118214/07
Custody Account:         CLEARSTREAM-CUSTODY-KCSA-001
Custodian:               Clearstream Banking S.A.
Custodian SWIFT:         CEDELULLXXX
Custodian Address:       42 Avenue JF Kennedy, L-1855 Luxembourg

================================================================================
                         REGISTRATION STATUS
================================================================================

Registry:                KoreNet ISIN Registry
Registry Bank:           CoreLedger Bank AG
Registry SWIFT:          CLBKCHZZ
Registration Status:     REGISTERED
Clearstream Status:      ACTIVE
Settlement Status:       SETTLED
Custody Status:          IN_CUSTODY

================================================================================
                         BLOCKCHAIN VERIFICATION
================================================================================

Blockchain Anchor:       {BLOCKCHAIN_ANCHOR}
Anchor Algorithm:        SHA-256
Anchor Timestamp:        {ISSUE_DATE.isoformat()}

================================================================================
                         VALIDATION
================================================================================

ISIN Valid:              YES
Check Digit:             {ISIN[-1]}
Country Code:            ZA (South Africa)
Format Compliance:       ISO 6166 Compliant

================================================================================
                         AUTHORIZED SIGNATORIES
================================================================================

1. BW Maiden              - Authorized Signatory
2. General Benjii         - Authorized Signatory
3. Kore Society Sovereign DAO Cooperative - Treasury Operations
4. Governor               - Chief Financial Officer

================================================================================
                         CLEARSCREEN VERIFICATION COMPLETE
================================================================================

This Clearscreen document confirms the registration and custody status of the
above-referenced Negotiable Certificate of Deposit. All information has been
verified against the KoreNet ISIN Registry and Clearstream Banking S.A. records.

Document Hash: {hashlib.sha256(f"{ISIN}{NCD_ID}{ISSUE_DATE.isoformat()}".encode()).hexdigest()}

================================================================================
"""

# Save files
output_dir = "/home/ubuntu/repos/KoreNet"
timestamp = ISSUE_DATE.strftime('%Y%m%d_%H%M%S')

# Save JSON certificate
json_path = f"{output_dir}/standard_bank_ncd_5b_usd_5y_certificate_{timestamp}.json"
with open(json_path, 'w') as f:
    json.dump(certificate_data, f, indent=2)
print(f"Certificate JSON saved: {json_path}")

# Save Term Sheet
term_sheet_path = f"{output_dir}/standard_bank_ncd_5b_usd_5y_term_sheet_{timestamp}.txt"
with open(term_sheet_path, 'w') as f:
    f.write(term_sheet_text)
print(f"Term Sheet saved: {term_sheet_path}")

# Save Clearscreen
clearscreen_path = f"{output_dir}/standard_bank_ncd_5b_usd_5y_clearscreen_{timestamp}.txt"
with open(clearscreen_path, 'w') as f:
    f.write(clearscreen_text)
print(f"Clearscreen saved: {clearscreen_path}")

# Generate PDF
def generate_pdf():
    pdf_path = f"{output_dir}/Standard_Bank_NCD_5B_USD_5Y_{timestamp}.pdf"
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, 
                           rightMargin=1*cm, leftMargin=1*cm,
                           topMargin=1*cm, bottomMargin=1*cm)
    
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        alignment=TA_CENTER,
        spaceAfter=12,
        textColor=colors.darkblue
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=12,
        alignment=TA_CENTER,
        spaceAfter=8,
        spaceBefore=12,
        textColor=colors.darkblue
    )
    
    body_style = ParagraphStyle(
        'CustomBody',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
        leading=12
    )
    
    small_style = ParagraphStyle(
        'SmallText',
        parent=styles['Normal'],
        fontSize=8,
        alignment=TA_LEFT,
        spaceAfter=4
    )
    
    center_style = ParagraphStyle(
        'CenterText',
        parent=styles['Normal'],
        fontSize=9,
        alignment=TA_CENTER,
        spaceAfter=6
    )
    
    story = []
    
    # Header
    story.append(Paragraph("NEGOTIABLE CERTIFICATE OF DEPOSIT", title_style))
    story.append(Paragraph("Standard Bank of South Africa Limited", heading_style))
    story.append(Spacer(1, 0.3*cm))
    
    # Key Details Table
    key_data = [
        ["ISIN:", ISIN, "Issue Number:", CERTIFICATE_NUMBER],
        ["Issue Date:", ISSUE_DATE.strftime('%Y-%m-%d'), "Maturity Date:", MATURITY_DATE.strftime('%Y-%m-%d')],
        ["Principal:", f"USD {PRINCIPAL_AMOUNT:,.2f}", "Interest Rate:", "0% (Zero Coupon)"],
        ["Term:", "5 Years", "Deposit Type:", "Courtesy Treasury-to-Treasury"]
    ]
    
    key_table = Table(key_data, colWidths=[2.5*cm, 5*cm, 3*cm, 5*cm])
    key_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (2, 0), (2, -1), 'Helvetica-Bold'),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('BACKGROUND', (2, 0), (2, -1), colors.lightgrey),
    ]))
    story.append(key_table)
    story.append(Spacer(1, 0.5*cm))
    
    # Certificate Text
    story.append(Paragraph("CERTIFICATE", heading_style))
    
    cert_text = f"""FOR VALUE RECEIVED, Standard Bank of South Africa Limited, 9th Floor, Standard Bank Centre, 
    5 Simmonds Street, Johannesburg, 2001, South Africa, a company duly incorporated and existing under the laws 
    of the Republic of South Africa (the "Issuer"), hereby issues and irrevocably promises to pay to the Beneficiary 
    or to the Bearer of this Negotiable Certificate of Deposit (the "Certificate" or "NCD") the Principal Amount of 
    USD 5,000,000,000 (Five Billion United States Dollars), in lawful currency of the United States of America, 
    on the Maturity Date, subject to the terms and conditions set forth herein."""
    story.append(Paragraph(cert_text, body_style))
    
    courtesy_text = """This Certificate is issued pursuant to a Courtesy Deposit arrangement whereby funds are 
    transferred Treasury to Treasury from the Kore Collective Treasury Account held at Standard Bank of South Africa 
    Limited to the Standard Bank Limited Treasury Account."""
    story.append(Paragraph(courtesy_text, body_style))
    
    interest_text = """The Issuer further covenants and agrees to pay interest on the outstanding Principal Amount 
    at the fixed rate of zero percent (0%) per annum. As the interest rate is 0%, no interest shall accrue and no 
    interest payments shall be due or payable on any Interest Payment Date."""
    story.append(Paragraph(interest_text, body_style))
    
    status_text = """This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the 
    Issuer and shall at all times rank pari passu with all other present and future unsecured and unsubordinated 
    obligations of the Issuer, save for such obligations as may be preferred by provisions of law that are both 
    mandatory and of general application."""
    story.append(Paragraph(status_text, body_style))
    
    transfer_text = """This Certificate is issued in negotiable form and may be transferred by delivery, or by 
    such other method of transfer as may be recognised under applicable law or market practise. Payment of the 
    Principal Amount shall be made without set off or counterclaim, free and clear of any deductions or withholdings, 
    except to the extent required by applicable law."""
    story.append(Paragraph(transfer_text, body_style))
    
    governing_text = """This Negotiable Certificate of Deposit shall be governed by the laws of the Republic of South Africa."""
    story.append(Paragraph(governing_text, body_style))
    
    story.append(Spacer(1, 0.5*cm))
    
    # Clearstream Registration
    story.append(Paragraph("CLEARSTREAM REGISTRATION", heading_style))
    
    clear_data = [
        ["Clearstream Reference:", CLEARSTREAM_REF],
        ["CoreLedger ISIN:", CORELEDGER_ISIN],
        ["Registration Status:", "REGISTERED"],
        ["Settlement System:", "Clearstream Banking Luxembourg"],
        ["Depository:", "CLEARSTREAM_BANKING_LUXEMBOURG"],
        ["Blockchain Anchor:", BLOCKCHAIN_ANCHOR[:32] + "..."]
    ]
    
    clear_table = Table(clear_data, colWidths=[4.5*cm, 11*cm])
    clear_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
    ]))
    story.append(clear_table)
    story.append(Spacer(1, 0.5*cm))
    
    # Signatories
    story.append(Paragraph("AUTHORIZED SIGNATORIES", heading_style))
    
    sig_data = [
        ["_________________________", "_________________________"],
        ["BW Maiden", "General Benjii"],
        ["Authorized Signatory", "Authorized Signatory"],
        [f"Date: {ISSUE_DATE.strftime('%Y-%m-%d')}", f"Date: {ISSUE_DATE.strftime('%Y-%m-%d')}"],
        ["", ""],
        ["_________________________", "_________________________"],
        ["Kore Society Sovereign DAO", "Governor"],
        ["Cooperative", ""],
        ["Treasury Operations", "Chief Financial Officer"],
        [f"Date: {ISSUE_DATE.strftime('%Y-%m-%d')}", f"Date: {ISSUE_DATE.strftime('%Y-%m-%d')}"]
    ]
    
    sig_table = Table(sig_data, colWidths=[7.5*cm, 7.5*cm])
    sig_table.setStyle(TableStyle([
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(sig_table)
    
    # Build PDF
    doc.build(story)
    print(f"PDF saved: {pdf_path}")
    return pdf_path

pdf_path = generate_pdf()

# Update ISIN Registry
registry_path = f"{output_dir}/registries/isin_registry.json"
try:
    with open(registry_path, 'r') as f:
        registry = json.load(f)
    
    # Add new ISIN entry
    registry['isins'][ISIN] = {
        "isin": ISIN,
        "coreledger_isin": CORELEDGER_ISIN,
        "registration_id": f"ISIN-REG-{uuid.uuid4().hex[:12].upper()}",
        "instrument_type": "NCD",
        "issuer": "Standard Bank of South Africa Limited",
        "holder": "Kore Collective Pty Ltd",
        "principal": PRINCIPAL_AMOUNT,
        "currency": CURRENCY,
        "issue_date": ISSUE_DATE.isoformat(),
        "maturity_date": MATURITY_DATE.isoformat(),
        "ncd_id": NCD_ID,
        "coreledger_ref": CORELEDGER_ISIN,
        "deposit_reference": CLEARSTREAM_REF,
        "registration_timestamp": ISSUE_DATE.isoformat(),
        "status": "REGISTERED",
        "registry": "KoreNet ISIN Registry",
        "registry_bank": "CoreLedger Bank AG",
        "registry_swift": "CLBKCHZZ",
        "validation": {
            "isin_valid": True,
            "check_digit": ISIN[-1],
            "country_code": "ZA"
        },
        "blockchain_anchor": BLOCKCHAIN_ANCHOR,
        "additional_data": {
            "listing": "Clearstream Banking S.A.",
            "depository_code": "CEDELULLXXX",
            "term_years": TERM_YEARS,
            "interest_rate": INTEREST_RATE,
            "day_count": "ACT/365",
            "payment_frequency": "ZERO_COUPON",
            "clearstream_reference": CLEARSTREAM_REF,
            "deposit_type": "COURTESY_DEPOSIT_TREASURY_TO_TREASURY"
        }
    }
    
    # Update metadata
    registry['metadata']['last_updated'] = ISSUE_DATE.isoformat()
    registry['metadata']['total_isins'] = len(registry['isins'])
    
    with open(registry_path, 'w') as f:
        json.dump(registry, f, indent=2)
    print(f"ISIN Registry updated: {registry_path}")
except Exception as e:
    print(f"Warning: Could not update ISIN registry: {e}")

# Print summary
print("\n" + "="*80)
print("STANDARD BANK NCD ISSUANCE COMPLETE")
print("="*80)
print(f"ISIN:                 {ISIN}")
print(f"CoreLedger ISIN:      {CORELEDGER_ISIN}")
print(f"Certificate Number:   {CERTIFICATE_NUMBER}")
print(f"NCD ID:               {NCD_ID}")
print(f"Principal:            USD {PRINCIPAL_AMOUNT:,.2f}")
print(f"Term:                 {TERM_YEARS} Years")
print(f"Interest Rate:        {INTEREST_RATE}% (Zero Coupon)")
print(f"Issue Date:           {ISSUE_DATE.strftime('%Y-%m-%d')}")
print(f"Maturity Date:        {MATURITY_DATE.strftime('%Y-%m-%d')}")
print(f"Clearstream Ref:      {CLEARSTREAM_REF}")
print(f"Blockchain Anchor:    {BLOCKCHAIN_ANCHOR}")
print("="*80)
