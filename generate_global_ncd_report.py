#!/usr/bin/env python3
"""
Global NCD Report Generator
Compiles all NCDs from KoreNet repository and generates a PDF report
grouped by type and location.
"""

import json
import os
from datetime import datetime
from collections import defaultdict
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# NCD data storage
all_ncds = []

def format_amount(amount, currency):
    """Format amount with currency symbol and thousands separator"""
    if amount >= 1_000_000_000_000:
        return f"{currency} {amount/1_000_000_000_000:,.2f}T"
    elif amount >= 1_000_000_000:
        return f"{currency} {amount/1_000_000_000:,.2f}B"
    elif amount >= 1_000_000:
        return f"{currency} {amount/1_000_000:,.2f}M"
    else:
        return f"{currency} {amount:,.2f}"

def get_region(country_code):
    """Map country code to region"""
    regions = {
        # Africa
        'ZA': 'Africa', 'UG': 'Africa', 'KE': 'Africa', 'GH': 'Africa', 'NG': 'Africa',
        # Europe
        'GB': 'Europe', 'DE': 'Europe', 'FR': 'Europe', 'NL': 'Europe', 'CH': 'Europe',
        'LU': 'Europe', 'IE': 'Europe', 'IT': 'Europe', 'ES': 'Europe', 'BE': 'Europe',
        # North America
        'US': 'North America', 'CA': 'North America',
        # Middle East
        'AE': 'Middle East', 'SA': 'Middle East', 'QA': 'Middle East', 'BH': 'Middle East',
        # Asia Pacific
        'SG': 'Asia Pacific', 'HK': 'Asia Pacific', 'JP': 'Asia Pacific', 'KR': 'Asia Pacific',
        'AU': 'Asia Pacific', 'NZ': 'Asia Pacific', 'MY': 'Asia Pacific', 'TH': 'Asia Pacific',
        'ID': 'Asia Pacific', 'PH': 'Asia Pacific', 'IN': 'Asia Pacific', 'CN': 'Asia Pacific',
        # Latin America
        'DO': 'Latin America', 'BR': 'Latin America', 'MX': 'Latin America',
    }
    return regions.get(country_code, 'Other')

def extract_country_from_isin(isin):
    """Extract country code from ISIN"""
    if isin and len(isin) >= 2:
        return isin[:2]
    return 'XX'

def load_corporate_ncds():
    """Load corporate NCDs from manifest"""
    manifest_path = '/home/ubuntu/repos/KoreNet/corporate_ncds/manifest.json'
    if os.path.exists(manifest_path):
        with open(manifest_path, 'r') as f:
            data = json.load(f)
            for ncd in data.get('ncds', []):
                all_ncds.append({
                    'name': ncd.get('issuer', 'Unknown'),
                    'isin': ncd.get('isin', 'N/A'),
                    'amount': ncd.get('amount', 0),
                    'currency': ncd.get('currency', 'USD'),
                    'coupon': '5.0%',  # Default coupon for corporate NCDs
                    'duration': '5 Years',
                    'type': 'Corporate NCD',
                    'country': ncd.get('country', 'XX'),
                    'sector': ncd.get('sector', 'Corporate')
                })

def load_ncd_summary():
    """Load NCDs from NCD summary file"""
    summary_path = '/home/ubuntu/repos/KoreNet/NCD_Issuance_Orchestrator_Pack/examples/ncd_certificates/ncd_summary.json'
    if os.path.exists(summary_path):
        with open(summary_path, 'r') as f:
            data = json.load(f)
            for ncd in data.get('ncds', []):
                ncd_type = ncd.get('type', 'COUPON_BEARING')
                if ncd_type == 'IMMEDIATELY_CALLABLE':
                    type_label = 'Immediately Callable NCD'
                    coupon = '0%'
                elif ncd_type == 'ZERO_COUPON':
                    type_label = 'Zero Coupon NCD'
                    coupon = '0%'
                else:
                    type_label = 'Coupon Bearing NCD'
                    coupon = '5.0%'
                
                all_ncds.append({
                    'name': ncd.get('issuer', 'Unknown'),
                    'isin': ncd.get('isin', 'N/A'),
                    'amount': ncd.get('amount', 0),
                    'currency': ncd.get('currency', 'USD'),
                    'coupon': coupon,
                    'duration': '5 Years',
                    'type': type_label,
                    'country': extract_country_from_isin(ncd.get('isin', '')),
                    'holder': ncd.get('holder', 'N/A')
                })

def load_bank_ncds():
    """Load bank NCDs from various JSON files"""
    # Bank of America NCD
    bofa_path = '/home/ubuntu/repos/KoreNet/Bank_of_America_1.3T_EUR_NCD_Metadata_20251227_233410.json'
    if os.path.exists(bofa_path):
        with open(bofa_path, 'r') as f:
            data = json.load(f)
            ncd_config = data.get('ncdConfig', {})
            ncd_details = data.get('ncdDetails', {})
            all_ncds.append({
                'name': 'Bank of America, N.A.',
                'isin': ncd_details.get('isin', 'N/A'),
                'amount': ncd_config.get('principal_amount', 0),
                'currency': ncd_config.get('currency', 'EUR'),
                'coupon': f"{ncd_config.get('interest_rate', 5.0)}%",
                'duration': f"{ncd_config.get('term_years', 5)} Years",
                'type': 'Treasury NCD',
                'country': 'US'
            })
    
    # Deutsche Bank NCD
    db_path = '/home/ubuntu/repos/KoreNet/Deutsche_Bank_1.1T_EUR_NCD_Metadata_20251224_151114.json'
    if os.path.exists(db_path):
        with open(db_path, 'r') as f:
            data = json.load(f)
            ncd_details = data.get('ncdDetails', {})
            all_ncds.append({
                'name': 'Deutsche Bank AG',
                'isin': ncd_details.get('isin', 'N/A'),
                'amount': ncd_details.get('principalAmount', 0),
                'currency': ncd_details.get('currency', 'EUR'),
                'coupon': '5.0%',
                'duration': '5 Years',
                'type': 'Treasury NCD',
                'country': 'DE'
            })
    
    # ABN AMRO NCD
    abn_path = '/home/ubuntu/repos/KoreNet/ABN_AMRO_1.15T_EUR_NCD_Metadata_20251226_203918.json'
    if os.path.exists(abn_path):
        with open(abn_path, 'r') as f:
            data = json.load(f)
            ncd_config = data.get('ncdConfig', {})
            ncd_details = data.get('ncdDetails', {})
            all_ncds.append({
                'name': 'ABN AMRO Bank N.V.',
                'isin': ncd_details.get('isin', 'N/A'),
                'amount': ncd_config.get('principal_amount', 0),
                'currency': ncd_config.get('currency', 'EUR'),
                'coupon': f"{ncd_config.get('interest_rate', 5.0)}%",
                'duration': f"{ncd_config.get('term_years', 5)} Years",
                'type': 'Treasury NCD',
                'country': 'NL'
            })
    
    # Barclays NCD
    barc_path = '/home/ubuntu/repos/KoreNet/barclays_ncd_10b_gbp_5y_instrument_20251217_214611.json'
    if os.path.exists(barc_path):
        with open(barc_path, 'r') as f:
            data = json.load(f)
            terms = data.get('terms_summary', {})
            all_ncds.append({
                'name': 'Barclays Bank Plc',
                'isin': data.get('isin', 'N/A'),
                'amount': terms.get('principal', 0),
                'currency': terms.get('currency', 'GBP'),
                'coupon': terms.get('interest_rate', '5.0% per annum'),
                'duration': terms.get('term', '5 years'),
                'type': 'Coupon Bearing NCD',
                'country': 'GB'
            })
    
    # HSBC UK NCD
    hsbc_path = '/home/ubuntu/repos/KoreNet/hsbc_uk_500m_eur_ncd_manifest_20251217_214631.json'
    if os.path.exists(hsbc_path):
        with open(hsbc_path, 'r') as f:
            data = json.load(f)
            all_ncds.append({
                'name': 'HSBC UK Bank plc',
                'isin': data.get('isin', 'N/A'),
                'amount': float(data.get('principal', 0)),
                'currency': data.get('currency', 'EUR'),
                'coupon': f"{data.get('interest_rate', 0)}%",
                'duration': '1 Month',
                'type': 'Immediately Callable NCD',
                'country': 'GB'
            })
    
    # Standard Bank NCD
    sb_path = '/home/ubuntu/repos/KoreNet/standard_bank_ncd_5b_usd_5y_certificate_20251220_131746.json'
    if os.path.exists(sb_path):
        with open(sb_path, 'r') as f:
            data = json.load(f)
            details = data.get('instrument_details', {})
            all_ncds.append({
                'name': 'Standard Bank of South Africa Limited',
                'isin': data.get('isin', 'N/A'),
                'amount': details.get('principal_amount', 0),
                'currency': details.get('currency', 'USD'),
                'coupon': f"{details.get('interest_rate', 0)}%",
                'duration': f"{details.get('term_years', 5)} Years",
                'type': 'Zero Coupon NCD',
                'country': 'ZA'
            })
    
    # Rand Water NCD
    rw_path = '/home/ubuntu/repos/KoreNet/rand_water_ncd_5b_zar_certificate_20251230.json'
    if os.path.exists(rw_path):
        with open(rw_path, 'r') as f:
            data = json.load(f)
            principal = data.get('principal', {})
            interest = data.get('interest', {})
            all_ncds.append({
                'name': 'Rand Water',
                'isin': data.get('isin', 'N/A'),
                'amount': principal.get('amount', 0),
                'currency': principal.get('currency', 'ZAR'),
                'coupon': f"{interest.get('rate', 0)}%",
                'duration': '1 Year',
                'type': 'Immediately Callable NCD',
                'country': 'ZA'
            })
    
    # ABC NCD
    abc_path = '/home/ubuntu/repos/KoreNet/abc_ncd_1b_usd_5y_certificate_20251206_134246.json'
    if os.path.exists(abc_path):
        with open(abc_path, 'r') as f:
            data = json.load(f)
            terms = data.get('terms', {})
            all_ncds.append({
                'name': 'African Banking Corporation',
                'isin': data.get('internal_isin', 'N/A'),
                'amount': terms.get('principal', 0),
                'currency': terms.get('currency', 'USD'),
                'coupon': f"{terms.get('interest_rate_percent', 5.25)}%",
                'duration': f"{terms.get('term_years', 5)} Years",
                'type': 'Coupon Bearing NCD',
                'country': 'KE'
            })
    
    # JPM NCD
    jpm_path = '/home/ubuntu/repos/KoreNet/JPM_200M_USD_NCD_Custodial_Receipt_20251229.json'
    if os.path.exists(jpm_path):
        with open(jpm_path, 'r') as f:
            data = json.load(f)
            ncd_details = data.get('ncd_details', {})
            all_ncds.append({
                'name': 'JPMorgan Chase Bank, N.A.',
                'isin': ncd_details.get('isin', 'N/A'),
                'amount': ncd_details.get('principal', 0),
                'currency': ncd_details.get('currency', 'USD'),
                'coupon': f"{ncd_details.get('interest_rate', 0)}%",
                'duration': '1 Month',
                'type': 'Immediately Callable NCD',
                'country': 'US'
            })

def load_multi_bank_ncds():
    """Load multi-bank treasury NCDs"""
    ncd_files = [
        '/home/ubuntu/repos/KoreNet/docs/multi_bank_treasury_ncd/all_ncds_20251228_000021.json',
        '/home/ubuntu/repos/KoreNet/docs/multi_bank_treasury_ncd/all_ncds_20251229_023521.json',
        '/home/ubuntu/repos/KoreNet/docs/multi_bank_treasury_ncd/all_ncds_20251229_023549.json'
    ]
    
    seen_isins = set()
    
    for file_path in ncd_files:
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    for ncd in data:
                        isin = ncd.get('isin', '')
                        if isin and isin not in seen_isins:
                            seen_isins.add(isin)
                            bank = ncd.get('bank', {})
                            terms = ncd.get('terms', {})
                            all_ncds.append({
                                'name': bank.get('bank_name', 'Unknown Bank'),
                                'isin': isin,
                                'amount': terms.get('principal', 0),
                                'currency': terms.get('currency', 'USD'),
                                'coupon': f"{terms.get('interest_rate_percent', 5.0)}%",
                                'duration': f"{terms.get('term_years', 5)} Years",
                                'type': 'Treasury NCD',
                                'country': bank.get('country_code', 'XX')
                            })
            except Exception as e:
                print(f"Error loading {file_path}: {e}")

def load_uganda_ncds():
    """Load Uganda banks NCDs"""
    uganda_path = '/home/ubuntu/repos/KoreNet/Uganda_Banks_26B_EUR_NCD_Metadata_20251228_063007.json'
    if os.path.exists(uganda_path):
        try:
            with open(uganda_path, 'r') as f:
                data = json.load(f)
                bank_results = data.get('bank_results', {})
                for bank_key, bank_data in bank_results.items():
                    ncd_data = bank_data.get('ncd_data', {})
                    ncd_config = bank_data.get('ncd_config', {})
                    all_ncds.append({
                        'name': bank_data.get('bank_name', 'Unknown Bank'),
                        'isin': ncd_data.get('isin', 'N/A'),
                        'amount': ncd_config.get('principal_amount', 0),
                        'currency': ncd_config.get('currency', 'EUR'),
                        'coupon': f"{ncd_config.get('interest_rate', 5.0)}%",
                        'duration': f"{ncd_config.get('term_years', 5)} Years",
                        'type': 'Treasury NCD',
                        'country': 'UG'
                    })
        except Exception as e:
            print(f"Error loading Uganda NCDs: {e}")

def generate_pdf_report():
    """Generate the PDF report"""
    # Load all NCDs
    print("Loading corporate NCDs...")
    load_corporate_ncds()
    print("Loading NCD summary...")
    load_ncd_summary()
    print("Loading bank NCDs...")
    load_bank_ncds()
    print("Loading multi-bank NCDs...")
    load_multi_bank_ncds()
    print("Loading Uganda NCDs...")
    load_uganda_ncds()
    
    print(f"\nTotal NCDs loaded: {len(all_ncds)}")
    
    # Remove duplicates based on ISIN
    seen_isins = set()
    unique_ncds = []
    for ncd in all_ncds:
        isin = ncd.get('isin', '')
        if isin and isin != 'N/A' and isin not in seen_isins:
            seen_isins.add(isin)
            unique_ncds.append(ncd)
        elif not isin or isin == 'N/A':
            unique_ncds.append(ncd)
    
    print(f"Unique NCDs after deduplication: {len(unique_ncds)}")
    
    # Group by type and location
    by_type = defaultdict(list)
    by_region = defaultdict(list)
    
    for ncd in unique_ncds:
        ncd_type = ncd.get('type', 'Other')
        country = ncd.get('country', 'XX')
        region = get_region(country)
        ncd['region'] = region
        by_type[ncd_type].append(ncd)
        by_region[region].append(ncd)
    
    # Create PDF
    output_path = '/home/ubuntu/repos/KoreNet/Global_NCD_Report_20260101.pdf'
    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        rightMargin=0.5*inch,
        leftMargin=0.5*inch,
        topMargin=0.5*inch,
        bottomMargin=0.5*inch
    )
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        alignment=TA_CENTER,
        spaceAfter=20
    )
    subtitle_style = ParagraphStyle(
        'CustomSubtitle',
        parent=styles['Heading2'],
        fontSize=14,
        alignment=TA_CENTER,
        spaceAfter=10
    )
    section_style = ParagraphStyle(
        'SectionTitle',
        parent=styles['Heading2'],
        fontSize=16,
        alignment=TA_LEFT,
        spaceAfter=10,
        spaceBefore=20
    )
    
    elements = []
    
    # Title page
    elements.append(Spacer(1, 2*inch))
    elements.append(Paragraph("GLOBAL NCD REGISTRY REPORT", title_style))
    elements.append(Paragraph("KoreNet Financial Infrastructure", subtitle_style))
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", subtitle_style))
    elements.append(Spacer(1, 0.5*inch))
    
    # Summary statistics
    total_value = sum(ncd.get('amount', 0) for ncd in unique_ncds)
    summary_data = [
        ['Total NCDs', str(len(unique_ncds))],
        ['Total Value', format_amount(total_value, 'USD')],
        ['NCD Types', str(len(by_type))],
        ['Regions Covered', str(len(by_region))]
    ]
    summary_table = Table(summary_data, colWidths=[3*inch, 3*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    elements.append(summary_table)
    elements.append(PageBreak())
    
    # Section 1: NCDs Grouped by Type
    elements.append(Paragraph("SECTION 1: NCDs GROUPED BY TYPE", section_style))
    
    for ncd_type in sorted(by_type.keys()):
        ncds = by_type[ncd_type]
        type_total = sum(ncd.get('amount', 0) for ncd in ncds)
        
        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph(f"{ncd_type} ({len(ncds)} NCDs - Total: {format_amount(type_total, 'USD')})", 
                                  ParagraphStyle('TypeHeader', parent=styles['Heading3'], fontSize=12)))
        
        # Table header
        table_data = [['Name', 'ISIN', 'Amount', 'Coupon', 'Duration', 'Country']]
        
        for ncd in sorted(ncds, key=lambda x: x.get('amount', 0), reverse=True):
            table_data.append([
                ncd.get('name', 'Unknown')[:40],
                ncd.get('isin', 'N/A'),
                format_amount(ncd.get('amount', 0), ncd.get('currency', 'USD')),
                ncd.get('coupon', 'N/A'),
                ncd.get('duration', 'N/A'),
                ncd.get('country', 'XX')
            ])
        
        table = Table(table_data, colWidths=[2.5*inch, 1.5*inch, 1.8*inch, 0.8*inch, 1*inch, 0.6*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a365d')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f4f8')])
        ]))
        elements.append(table)
    
    elements.append(PageBreak())
    
    # Section 2: NCDs Grouped by Region/Location
    elements.append(Paragraph("SECTION 2: NCDs GROUPED BY REGION/LOCATION", section_style))
    
    for region in sorted(by_region.keys()):
        ncds = by_region[region]
        region_total = sum(ncd.get('amount', 0) for ncd in ncds)
        
        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph(f"{region} ({len(ncds)} NCDs - Total: {format_amount(region_total, 'USD')})", 
                                  ParagraphStyle('RegionHeader', parent=styles['Heading3'], fontSize=12)))
        
        # Table header
        table_data = [['Name', 'ISIN', 'Amount', 'Coupon', 'Duration', 'Type']]
        
        for ncd in sorted(ncds, key=lambda x: x.get('amount', 0), reverse=True):
            table_data.append([
                ncd.get('name', 'Unknown')[:40],
                ncd.get('isin', 'N/A'),
                format_amount(ncd.get('amount', 0), ncd.get('currency', 'USD')),
                ncd.get('coupon', 'N/A'),
                ncd.get('duration', 'N/A'),
                ncd.get('type', 'N/A')[:20]
            ])
        
        table = Table(table_data, colWidths=[2.5*inch, 1.5*inch, 1.8*inch, 0.8*inch, 1*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2d5016')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (2, 0), (2, -1), 'RIGHT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f0f8f0')])
        ]))
        elements.append(table)
    
    # Footer
    elements.append(PageBreak())
    elements.append(Spacer(1, 2*inch))
    elements.append(Paragraph("CERTIFICATION", title_style))
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph(
        "This report has been generated from the KoreNet ISIN Registry and represents "
        "a comprehensive listing of all Negotiable Certificates of Deposit (NCDs) "
        "registered within the KoreNet financial infrastructure.",
        styles['Normal']
    ))
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph(
        f"Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}",
        styles['Normal']
    ))
    elements.append(Paragraph(
        "Registry: KoreNet ISIN Registry / CoreLedger Bank AG",
        styles['Normal']
    ))
    elements.append(Spacer(1, 1*inch))
    
    # Signatures
    sig_data = [
        ['_________________________', '_________________________'],
        ['BW Maiden', 'General Benjii'],
        ['Governor', 'Operations Director'],
        ['Kore Collective Pty Ltd', 'KoreNet Operations']
    ]
    sig_table = Table(sig_data, colWidths=[3*inch, 3*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 1), (-1, 1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    elements.append(sig_table)
    
    # Build PDF
    doc.build(elements)
    print(f"\nPDF report generated: {output_path}")
    return output_path

if __name__ == '__main__':
    generate_pdf_report()
