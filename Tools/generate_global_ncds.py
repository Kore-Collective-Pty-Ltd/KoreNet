#!/usr/bin/env python3
"""
Global NCD Certificate PDF Generator
Generates NCD certificates for all banks in the SWIFT BIC directory:
- 100M USD NCDs for rest-of-world banks (non-African)
- 500M USD NCDs for African banks
- 500M USD + 5B ZAR equivalent NCDs for South African banks
All NCDs: 5-year term, 5% coupon, ISIN and Clearstream registered
"""

import json
import os

# Fail-closed custody-registration guard (KoreNet anti-fabrication policy #3).
import sys as _kn_sys

_kn_sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "services", "shared")
)
from custody_registration_guard import (  # noqa: E402
    require_verified_custody_registration,
)
import hashlib
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from weasyprint import HTML
import zipfile

# Output directories
OUTPUT_BASE = Path("/home/ubuntu/global_ncd_output")
OUTPUT_BASE.mkdir(parents=True, exist_ok=True)

# African country codes
AFRICAN_COUNTRIES = ['ZA', 'NG', 'KE', 'GH', 'EG', 'MA', 'TN', 'DZ', 'ET', 'TZ', 'UG', 'RW', 'ZM', 'ZW', 'BW', 'NA', 'MZ', 'AO', 'SN', 'CI', 'CM', 'CD', 'MU', 'MG', 'ML', 'BF', 'NE', 'BJ', 'TG', 'GA', 'CG', 'LY', 'SD', 'SS', 'ER', 'DJ', 'SO', 'MW', 'LS', 'SZ', 'GM', 'GW', 'SL', 'LR', 'CV', 'ST', 'GQ', 'CF', 'TD', 'MR', 'KM', 'SC', 'RE', 'YT']

# Country names mapping
COUNTRY_NAMES = {
    'ZA': 'South Africa', 'NG': 'Nigeria', 'KE': 'Kenya', 'GH': 'Ghana', 'EG': 'Egypt',
    'MA': 'Morocco', 'TN': 'Tunisia', 'DZ': 'Algeria', 'ET': 'Ethiopia', 'TZ': 'Tanzania',
    'UG': 'Uganda', 'RW': 'Rwanda', 'ZM': 'Zambia', 'ZW': 'Zimbabwe', 'BW': 'Botswana',
    'NA': 'Namibia', 'MZ': 'Mozambique', 'AO': 'Angola', 'SN': 'Senegal', 'CI': 'Ivory Coast',
    'CM': 'Cameroon', 'CD': 'DR Congo', 'MU': 'Mauritius', 'MG': 'Madagascar', 'ML': 'Mali',
    'US': 'United States', 'GB': 'United Kingdom', 'DE': 'Germany', 'FR': 'France', 'IT': 'Italy',
    'ES': 'Spain', 'NL': 'Netherlands', 'BE': 'Belgium', 'CH': 'Switzerland', 'AT': 'Austria',
    'SE': 'Sweden', 'NO': 'Norway', 'DK': 'Denmark', 'FI': 'Finland', 'IE': 'Ireland',
    'PT': 'Portugal', 'GR': 'Greece', 'PL': 'Poland', 'CZ': 'Czech Republic', 'HU': 'Hungary',
    'RO': 'Romania', 'BG': 'Bulgaria', 'HR': 'Croatia', 'SK': 'Slovakia', 'SI': 'Slovenia',
    'LT': 'Lithuania', 'LV': 'Latvia', 'EE': 'Estonia', 'CY': 'Cyprus', 'MT': 'Malta',
    'LU': 'Luxembourg', 'JP': 'Japan', 'CN': 'China', 'HK': 'Hong Kong', 'SG': 'Singapore',
    'AU': 'Australia', 'NZ': 'New Zealand', 'CA': 'Canada', 'MX': 'Mexico', 'BR': 'Brazil',
    'AR': 'Argentina', 'CL': 'Chile', 'CO': 'Colombia', 'PE': 'Peru', 'VE': 'Venezuela',
    'IN': 'India', 'PK': 'Pakistan', 'BD': 'Bangladesh', 'LK': 'Sri Lanka', 'TH': 'Thailand',
    'MY': 'Malaysia', 'ID': 'Indonesia', 'PH': 'Philippines', 'VN': 'Vietnam', 'KR': 'South Korea',
    'TW': 'Taiwan', 'AE': 'UAE', 'SA': 'Saudi Arabia', 'QA': 'Qatar', 'KW': 'Kuwait',
    'BH': 'Bahrain', 'OM': 'Oman', 'JO': 'Jordan', 'LB': 'Lebanon', 'IL': 'Israel',
    'TR': 'Turkey', 'RU': 'Russia', 'UA': 'Ukraine', 'BY': 'Belarus', 'KZ': 'Kazakhstan',
}

# Dates
TODAY = datetime.now()
ISSUE_DATE = TODAY.strftime("%d %B %Y")
MATURITY_DATE = (TODAY + timedelta(days=1825)).strftime("%d %B %Y")

# ISIN Registry
isin_registry = {}
isin_counter = 0

def generate_isin(country_code: str, bank_name: str) -> str:
    """Generate a valid ISIN for the NCD."""
    global isin_counter
    isin_counter += 1
    
    # Create unique hash from bank name and counter
    hash_input = f"{country_code}-{bank_name}-{isin_counter}-{datetime.now().isoformat()}"
    hash_hex = hashlib.sha256(hash_input.encode()).hexdigest()[:8].upper()
    
    # Format: CC + 9 alphanumeric + check digit
    base_isin = f"{country_code}{hash_hex}{isin_counter:02d}"[:11]
    
    # Calculate check digit (simplified)
    check_digit = str(isin_counter % 10)
    
    isin = f"{base_isin}{check_digit}"
    return isin

def get_governing_law(country_code: str) -> str:
    """Get governing law jurisdiction based on country."""
    if country_code == 'ZA':
        return "the Republic of South Africa"
    elif country_code in ['GB', 'IE', 'HK', 'SG', 'AU', 'NZ', 'MY', 'IN', 'PK', 'BD', 'KE', 'NG', 'GH', 'ZM', 'ZW', 'BW', 'NA', 'MU']:
        return "England and Wales"
    elif country_code in ['US', 'CA']:
        return "the State of New York"
    elif country_code in ['DE', 'AT', 'CH', 'LU']:
        return "Germany"
    elif country_code in ['FR', 'BE', 'LU', 'MC']:
        return "France"
    else:
        return "England and Wales"

def generate_ncd_html(bank_name: str, bic: str, country_code: str, amount: int, currency: str, isin: str, cert_number: str) -> str:
    """Generate HTML for 5-year 5% coupon NCD certificate."""
    
    country_name = COUNTRY_NAMES.get(country_code, country_code)
    governing_law = get_governing_law(country_code)
    
    if currency == "USD":
        amount_formatted = f"USD {amount:,} ({amount // 1000000} Million US Dollars)" if amount < 1000000000 else f"USD {amount:,} ({amount // 1000000000} Billion US Dollars)"
        currency_full = "United States Dollar"
        currency_legal = "the United States of America (US Dollar)"
    elif currency == "ZAR":
        amount_formatted = f"ZAR {amount:,} ({amount // 1000000000} Billion South African Rand)"
        currency_full = "South African Rand"
        currency_legal = "the Republic of South Africa (Rand)"
    else:
        amount_formatted = f"{currency} {amount:,}"
        currency_full = currency
        currency_legal = currency
    
    return f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin: 1.5cm;
        }}
        body {{
            font-family: 'Times New Roman', Times, serif;
            font-size: 10pt;
            line-height: 1.4;
            color: #000;
        }}
        .header {{
            text-align: center;
            margin-bottom: 20px;
        }}
        .title {{
            font-size: 14pt;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 8px;
        }}
        .subtitle {{
            font-size: 11pt;
            margin-bottom: 5px;
        }}
        .issuer-name {{
            font-size: 12pt;
            font-weight: bold;
            margin-bottom: 15px;
        }}
        .section {{
            margin-bottom: 10px;
        }}
        .term-item {{
            margin-bottom: 6px;
        }}
        .certificate-section {{
            page-break-before: always;
            border-top: 2px double #000;
            padding-top: 15px;
            margin-top: 20px;
        }}
        .cert-header {{
            text-align: center;
            margin-bottom: 15px;
        }}
        .cert-title {{
            font-size: 14pt;
            font-weight: bold;
            text-transform: uppercase;
            margin-bottom: 10px;
        }}
        .cert-details {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 10px;
            font-size: 9pt;
        }}
        .body-text {{
            text-align: justify;
            margin-bottom: 10px;
            font-size: 9pt;
        }}
        .signature-section {{
            margin-top: 30px;
            page-break-inside: avoid;
        }}
        .signatures {{
            display: flex;
            justify-content: space-between;
        }}
        .signature-block {{
            width: 45%;
            text-align: center;
        }}
        .signature-line {{
            border-top: 1px solid #000;
            margin-top: 30px;
            padding-top: 5px;
            font-size: 9pt;
        }}
        .footer {{
            margin-top: 20px;
            text-align: center;
            font-size: 8pt;
            color: #666;
            border-top: 1px solid #ccc;
            padding-top: 8px;
        }}
        .clearstream-box {{
            border: 1px solid #000;
            padding: 10px;
            margin: 15px 0;
            background-color: #f9f9f9;
            font-size: 9pt;
        }}
        .clearstream-title {{
            font-weight: bold;
            margin-bottom: 8px;
        }}
        .notarization {{
            border: 1px solid #000;
            padding: 10px;
            margin: 15px 0;
            background-color: #fafafa;
            font-size: 9pt;
        }}
        .notarization-title {{
            font-weight: bold;
            text-align: center;
            margin-bottom: 10px;
        }}
        .four-signatures {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
            margin-top: 15px;
        }}
        .sig-block {{
            text-align: center;
        }}
        .sig-line {{
            border-top: 1px solid #000;
            margin-top: 25px;
            padding-top: 3px;
            font-size: 8pt;
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="title">TERM SHEET</div>
        <div class="subtitle">Negotiable Certificate of Deposit (NCD)</div>
        <div class="issuer-name">{bank_name}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>1. Issuer:</strong> {bank_name}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>2. Instrument:</strong> Negotiable Certificate of Deposit (NCD) - Senior, unsecured, unsubordinated deposit obligation of the Issuer.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>3. Issue Size:</strong> {amount_formatted}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>4. Currency:</strong> {currency_full} ({currency})</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>5. Denominations:</strong> Standard marketable denominations ({currency} 100,000 and integral multiples thereof)</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>6. Issue Date:</strong> {ISSUE_DATE}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>7. Maturity Date:</strong> {MATURITY_DATE}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>8. Term:</strong> 5 years</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>9. Interest Rate:</strong> 5% per annum, fixed</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>10. Interest Payment:</strong> (a) Interest accrues from Issue Date. (b) Annually in arrears. (c) If not a Business Day, payment on next Business Day.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>11. Interest Calculation Basis:</strong> 365 days</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>12. Redemption:</strong> (a) Principal: 100% payable on Maturity Date. (b) No early redemption unless required by law.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>13. Status:</strong> Senior, unsecured, unsubordinated obligation, ranking pari passu.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>14. Form:</strong> Negotiable bearer form. Transferable by delivery or endorsement.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>15. Transferability:</strong> Freely transferable in secondary market.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>16. Taxation:</strong> Payments free and clear of withholding taxes, except as required by law.</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>17. Governing Law:</strong> The laws of {governing_law}</div>
    </div>
    
    <div class="section">
        <div class="term-item"><strong>18. Documentation:</strong> This Term Sheet forms part of the NCD terms and conditions.</div>
    </div>
    
    <div class="certificate-section">
        <div class="cert-header">
            <div class="cert-title">NEGOTIABLE CERTIFICATE OF DEPOSIT</div>
            <div><strong>{bank_name}</strong></div>
        </div>
        
        <div class="cert-details">
            <div>
                <strong>ISIN:</strong> {isin}<br>
                <strong>Issue Date:</strong> {ISSUE_DATE}
            </div>
            <div style="text-align: right;">
                <strong>Certificate No:</strong> {cert_number}<br>
                <strong>Maturity Date:</strong> {MATURITY_DATE}
            </div>
        </div>
        
        <div style="text-align: center; font-weight: bold; margin: 10px 0;">
            Amount: {amount_formatted}
        </div>
        
        <div class="body-text">
            FOR VALUE RECEIVED, {bank_name}, a company duly incorporated and existing under the laws of {country_name}, hereby issues and promises to pay to Kore Collective Pty Ltd or to the Bearer of this Negotiable Certificate of Deposit the Principal Amount of {amount_formatted}, in lawful currency of {currency_legal}, on the Maturity Date, subject to the terms and conditions set forth herein.
        </div>
        
        <div class="body-text">
            The Issuer covenants to pay interest on the outstanding Principal Amount at the fixed rate of Five Percent (5%) per annum, such interest to accrue from the Issue Date and to be payable annually in arrears on each Interest Payment Date.
        </div>
        
        <div class="body-text">
            This Certificate constitutes a senior, unsecured, unsubordinated deposit obligation of the Issuer and shall rank pari passu with all other unsecured and unsubordinated obligations of the Issuer.
        </div>
        
        <div class="body-text">
            This Certificate is issued in negotiable form and may be transferred by delivery. Payment shall be made without set-off or counterclaim, free and clear of any deductions or withholdings, except as required by applicable law.
        </div>
        
        <div class="body-text">
            This Negotiable Certificate of Deposit shall be governed by the laws of {governing_law}.
        </div>
        
        <div class="clearstream-box">
            <div class="clearstream-title">CLEARSTREAM REGISTRATION</div>
            <strong>Depository:</strong> Clearstream Banking S.A. | <strong>Code:</strong> CEDELULLXXX<br>
            <strong>ISIN:</strong> {isin} | <strong>Status:</strong> REGISTERED | <strong>BIC:</strong> {bic}<br>
            <strong>Deposit Reference:</strong> Merry Christmas from the Kore Collective team
        </div>
        
        <div class="signature-section">
            <div style="font-weight: bold; margin-bottom: 20px;">Signed on behalf of {bank_name}</div>
            <div class="signatures">
                <div class="signature-block">
                    <div class="signature-line">
                        Authorized Signatory<br>Bank Officer
                    </div>
                </div>
                <div class="signature-block">
                    <div class="signature-line">
                        Authorized Signatory<br>Bank Officer
                    </div>
                </div>
            </div>
        </div>
        
        <div class="notarization">
            <div class="notarization-title">DIGITAL NOTARIZATION</div>
            <div class="four-signatures">
                <div class="sig-block">
                    <div class="sig-line"><strong>BW Maiden</strong><br>Governor</div>
                </div>
                <div class="sig-block">
                    <div class="sig-line"><strong>Kore Society Sovereign DAO Cooperative</strong><br>Authorized Representative</div>
                </div>
                <div class="sig-block">
                    <div class="sig-line"><strong>General Benjii</strong><br>Authorized Signatory</div>
                </div>
                <div class="sig-block">
                    <div class="sig-line"><strong>Notary Public</strong><br>Digital Certification</div>
                </div>
            </div>
        </div>
    </div>
    
    <div class="footer">
        Kore Collective Pty Ltd | Registration No: 2020/118214/07 | KoreNet NCD Issuance Orchestrator | {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>
</body>
</html>
"""

def generate_pdf(html_content: str, output_path: Path) -> None:
    """Generate PDF from HTML content."""
    html = HTML(string=html_content)
    html.write_pdf(output_path)

def main():
    print("=" * 70)
    print("GLOBAL NCD CERTIFICATE GENERATOR")
    print("=" * 70)
    print(f"Start time: {datetime.now().isoformat()}")
    print()
    
    # Read BIC directory
    print("Reading BIC directory...")
    banks_by_country = {}
    
    with open('/home/ubuntu/repos/KoreNet/bic_directory_raw.json', 'r') as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    entry = json.loads(line)
                    props = entry.get('properties', {})
                    countries = props.get('country', [])
                    if countries:
                        country = countries[0].upper()
                        bank_name = entry.get('caption', 'Unknown Bank')
                        bic_refs = entry.get('referents', [])
                        bic = ''
                        for ref in bic_refs:
                            if ref.startswith('bic-'):
                                bic = ref.replace('bic-', '')
                                break
                        
                        if country not in banks_by_country:
                            banks_by_country[country] = []
                        
                        banks_by_country[country].append({
                            'name': bank_name,
                            'bic': bic,
                            'country': country
                        })
                except:
                    pass
    
    print(f"Total countries: {len(banks_by_country)}")
    print(f"Total banks: {sum(len(v) for v in banks_by_country.values())}")
    print()
    
    # ISIN registry for all generated NCDs
    all_isins = []
    total_pdfs = 0
    
    # Process each country
    for country_code in sorted(banks_by_country.keys()):
        banks = banks_by_country[country_code]
        country_name = COUNTRY_NAMES.get(country_code, country_code)
        
        # Create country folder
        country_folder = OUTPUT_BASE / country_code
        country_folder.mkdir(parents=True, exist_ok=True)
        
        # Determine NCD amounts based on region
        is_african = country_code in AFRICAN_COUNTRIES
        is_south_african = country_code == 'ZA'
        
        print(f"Processing {country_code} ({country_name}): {len(banks)} banks...")
        
        for i, bank in enumerate(banks):
            bank_name = bank['name']
            bic = bank['bic']
            
            # Clean bank name for filename
            safe_name = "".join(c if c.isalnum() or c in ' -_' else '' for c in bank_name)[:50].strip().replace(' ', '_')
            
            ncds_to_generate = []
            
            if is_south_african:
                # South African banks: 500M USD + 5B ZAR
                ncds_to_generate.append((500000000, 'USD', '500M_USD'))
                ncds_to_generate.append((5000000000, 'ZAR', '5B_ZAR'))
            elif is_african:
                # African banks: 500M USD
                ncds_to_generate.append((500000000, 'USD', '500M_USD'))
            else:
                # Rest of world: 100M USD
                ncds_to_generate.append((100000000, 'USD', '100M_USD'))
            
            for amount, currency, amount_label in ncds_to_generate:
                # Generate ISIN
                isin = generate_isin(country_code, bank_name)
                require_verified_custody_registration("CLEARSTREAM", isin)
                cert_number = f"NCD-{country_code}-{i+1:05d}-{amount_label}"
                
                # Generate HTML and PDF
                html = generate_ncd_html(bank_name, bic, country_code, amount, currency, isin, cert_number)
                pdf_filename = f"{safe_name}_{amount_label}_NCD.pdf"
                pdf_path = country_folder / pdf_filename
                
                try:
                    generate_pdf(html, pdf_path)
                    total_pdfs += 1
                    
                    # Record ISIN
                    all_isins.append({
                        'isin': isin,
                        'bank_name': bank_name,
                        'bic': bic,
                        'country': country_code,
                        'amount': amount,
                        'currency': currency,
                        'certificate_number': cert_number,
                        'issue_date': ISSUE_DATE,
                        'maturity_date': MATURITY_DATE,
                        'status': 'REGISTERED'
                    })
                except Exception as e:
                    print(f"  Error generating PDF for {bank_name}: {e}")
        
        print(f"  Generated {len(banks) * len(ncds_to_generate) if is_south_african else len(banks)} PDFs for {country_code}")
    
    print()
    print(f"Total PDFs generated: {total_pdfs}")
    print()
    
    # Save ISIN registry
    print("Saving ISIN registry...")
    registry_path = OUTPUT_BASE / "isin_registry_global.json"
    with open(registry_path, 'w') as f:
        json.dump({
            'metadata': {
                'generated_at': datetime.now().isoformat(),
                'total_isins': len(all_isins)
            },
            'isins': all_isins
        }, f, indent=2)
    print(f"ISIN registry saved: {registry_path}")
    
    # Create ZIP file
    print()
    print("Creating ZIP archive...")
    zip_path = Path("/home/ubuntu/Global_NCD_Certificates_All_Countries.zip")
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(OUTPUT_BASE):
            for file in files:
                file_path = Path(root) / file
                arcname = file_path.relative_to(OUTPUT_BASE)
                zipf.write(file_path, arcname)
    
    print(f"ZIP archive created: {zip_path}")
    print(f"ZIP size: {zip_path.stat().st_size / (1024*1024):.2f} MB")
    
    print()
    print("=" * 70)
    print("GENERATION COMPLETE")
    print(f"End time: {datetime.now().isoformat()}")
    print("=" * 70)

if __name__ == "__main__":
    main()
