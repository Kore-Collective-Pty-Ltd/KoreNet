#!/usr/bin/env python3
"""
KoreNet Bank Overdraft Facility Documents Generator
Generates individual overdraft facility letters from each bank and comprehensive LP list
"""

import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_JUSTIFY

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
date_formatted = datetime.now().strftime("%d %B %Y")

OVERDRAFTS = [
    {"account_holder": "Z Botha", "bank": "ABSA", "account": "4121267084", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R250,000,000", "amount_words": "Two Hundred and Fifty Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "SUPERPOSITION CONSULTING", "bank": "ABSA", "account": "4104081883", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R100,000,000", "amount_words": "One Hundred Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Dawn Ford", "bank": "ABSA", "account": "38034561114", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R250,000,000", "amount_words": "Two Hundred and Fifty Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Dr LI Strydom", "bank": "ABSA", "account": "4051895797", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R5,000,000", "amount_words": "Five Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "BW Maiden", "bank": "First National Bank", "account": "63143136273", "branch": "250655", "swift": "FIRNZAJJ", "amount": "R200,000,000", "amount_words": "Two Hundred Million Rand", "pool": "FNB-20B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Kore Collective Capitec Business", "bank": "Capitec Bank", "account": "TBD", "branch": "470010", "swift": "CABLZAJJ", "amount": "R200,000,000", "amount_words": "Two Hundred Million Rand", "pool": "CAPITEC-5B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Strategic Five Pty Ltd", "bank": "ABSA", "account": "4025102221", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R100,000,000", "amount_words": "One Hundred Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Lukhalomso (PTY) LTD", "bank": "Nedbank", "account": "1317356128", "branch": "198765", "swift": "NEDSZAJJ", "amount": "R250,000,000", "amount_words": "Two Hundred and Fifty Million Rand", "pool": "NEDBANK-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Ambient Morrison Connect", "bank": "First National Bank", "account": "63137403232", "branch": "250655", "swift": "FIRNZAJJ", "amount": "R250,000,000", "amount_words": "Two Hundred and Fifty Million Rand", "pool": "FNB-20B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Bouwer Malherbe Attorneys", "bank": "Capitec Bank", "account": "1050711262", "branch": "450141", "swift": "CABLZAJJ", "amount": "R50,000,000", "amount_words": "Fifty Million Rand", "pool": "CAPITEC-5B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "Marjorie Bingham Trust", "bank": "ABSA", "account": "4073903162", "branch": "632005", "swift": "ABSAZAJJ", "amount": "R500,000,000", "amount_words": "Five Hundred Million Rand", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE", "currency": "ZAR"},
    {"account_holder": "E Joubert", "bank": "First National Bank", "account": "62424051332", "branch": "250655", "swift": "FIRNZAJJ", "amount": "R100,000,000", "amount_words": "One Hundred Million Rand", "pool": "FNB-20B-ZAR-POOL", "status": "PENDING", "currency": "ZAR"},
    {"account_holder": "Infinite Power Systems", "bank": "Bank of America", "account": "TBD", "branch": "026009593", "swift": "BOFAUS3N", "amount": "USD200,000,000", "amount_words": "Two Hundred Million US Dollars", "pool": "BOFA-75B-USD-POOL", "status": "PENDING", "currency": "USD"},
    {"account_holder": "Infinite Power Systems", "bank": "Fidelity Investments", "account": "TBD", "branch": "N/A", "swift": "FIDEUS33", "amount": "USD200,000,000", "amount_words": "Two Hundred Million US Dollars", "pool": "FIDELITY-25B-USD-POOL", "status": "PENDING", "currency": "USD"},
    {"account_holder": "Lara Lavi", "bank": "JPMorgan Chase", "account": "TBD", "branch": "N/A", "swift": "CHASUS33", "amount": "USD200,000,000", "amount_words": "Two Hundred Million US Dollars", "pool": "JPM-100B-USD-POOL", "status": "PENDING", "currency": "USD"},
    {"account_holder": "Mkhaliphi Alpheus Mdhluli", "bank": "Discovery Bank", "account": "10784107213", "branch": "679000", "swift": "DISCZAJJXXX", "amount": "R40,000,000", "amount_words": "Forty Million Rand", "pool": "DISCOVERY-BANK-5B-ZAR-POOL", "status": "PENDING", "currency": "ZAR"},
    {"account_holder": "Moyo", "bank": "Nedbank", "account": "TBD", "branch": "198765", "swift": "NEDSZAJJ", "amount": "R150,000,000", "amount_words": "One Hundred and Fifty Million Rand", "pool": "NEDBANK-10B-ZAR-POOL", "status": "PENDING", "currency": "ZAR"},
    {"account_holder": "Royal Sikhomo Group (PTY) Ltd", "bank": "Standard Bank", "account": "101-866-707-35", "branch": "025309", "swift": "SBZAZAJJ", "amount": "R500,000,000", "amount_words": "Five Hundred Million Rand", "pool": "STANDARD-BANK-15B-ZAR-POOL", "status": "PENDING", "currency": "ZAR"},
    {"account_holder": "EMT AFRI VISION UNITED (PTY) LTD", "bank": "First National Bank", "account": "62938541564", "branch": "251255", "swift": "FIRNZAJJ", "amount": "R250,000,000", "amount_words": "Two Hundred and Fifty Million Rand", "pool": "FNB-20B-ZAR-POOL", "status": "PENDING", "currency": "ZAR"},
    {"account_holder": "Yeota Christie", "bank": "Bank of America", "account": "325187123637", "branch": "026009593", "swift": "BOFAUS3N", "amount": "USD49,000,000", "amount_words": "Forty Nine Million US Dollars", "pool": "BOFA-75B-USD-POOL", "status": "PENDING", "currency": "USD"},
    {"account_holder": "Guy R Vandal", "bank": "Wise Payments", "account": "81475767", "branch": "23-14-70", "swift": "TRWIGB2LXXX", "amount": "TBD", "amount_words": "To Be Determined", "pool": "WISE-5B-MULTI-POOL", "status": "PENDING", "currency": "MULTI"},
]

LIQUIDITY_POOLS = [
    {"pool_id": "FNB-20B-ZAR-POOL", "bank": "First National Bank", "capacity": "R20,000,000,000", "currency": "ZAR", "swift": "FIRNZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "ABSA-10B-ZAR-POOL", "bank": "ABSA Bank Limited", "capacity": "R10,000,000,000", "currency": "ZAR", "swift": "ABSAZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "CAPITEC-5B-ZAR-POOL", "bank": "Capitec Bank", "capacity": "R5,000,000,000", "currency": "ZAR", "swift": "CABLZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "NEDBANK-10B-ZAR-POOL", "bank": "Nedbank Limited", "capacity": "R10,000,000,000", "currency": "ZAR", "swift": "NEDSZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "STANDARD-BANK-15B-ZAR-POOL", "bank": "Standard Bank SA", "capacity": "R15,000,000,000", "currency": "ZAR", "swift": "SBZAZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "INVESTEC-EUR-39.5T-POOL", "bank": "Investec Bank", "capacity": "EUR39,500,000,000,000", "currency": "EUR", "swift": "IVESZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "AFRICAN-BANK-5B-ZAR-POOL", "bank": "African Bank", "capacity": "R5,000,000,000", "currency": "ZAR", "swift": "AFRCZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "ACCESS-BANK-SA-5B-ZAR-POOL", "bank": "Access Bank SA", "capacity": "R5,000,000,000", "currency": "ZAR", "swift": "ABNGZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "DISCOVERY-BANK-5B-ZAR-POOL", "bank": "Discovery Bank", "capacity": "R5,000,000,000", "currency": "ZAR", "swift": "DISCZAJJXXX", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "STANCHART-SA-10B-ZAR-POOL", "bank": "Standard Chartered SA", "capacity": "R10,000,000,000", "currency": "ZAR", "swift": "SCBLZAJJ", "region": "South Africa", "status": "ACTIVE"},
    {"pool_id": "ABN-AMRO-10B-EUR-POOL", "bank": "ABN AMRO Bank", "capacity": "EUR10,000,000,000", "currency": "EUR", "swift": "ABNANL2A", "region": "Netherlands", "status": "ACTIVE"},
    {"pool_id": "DEUTSCHE-40B-EUR-POOL", "bank": "Deutsche Bank", "capacity": "EUR40,000,000,000", "currency": "EUR", "swift": "DEUTDEFF", "region": "Germany", "status": "ACTIVE"},
    {"pool_id": "LLOYDS-25B-GBP-POOL", "bank": "Lloyds Bank", "capacity": "GBP25,000,000,000", "currency": "GBP", "swift": "LOYDGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "BARCLAYS-30B-GBP-POOL", "bank": "Barclays Bank", "capacity": "GBP30,000,000,000", "currency": "GBP", "swift": "BARCGB22", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "HSBC-UK-40B-GBP-POOL", "bank": "HSBC UK Bank", "capacity": "GBP40,000,000,000", "currency": "GBP", "swift": "HBUKGB4B", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "UBS-50B-CHF-POOL", "bank": "UBS AG", "capacity": "CHF50,000,000,000", "currency": "CHF", "swift": "UBSWCHZH", "region": "Switzerland", "status": "ACTIVE"},
    {"pool_id": "ING-BANK-30B-EUR-POOL", "bank": "ING Bank", "capacity": "EUR30,000,000,000", "currency": "EUR", "swift": "INGBNL2A", "region": "Netherlands", "status": "ACTIVE"},
    {"pool_id": "LLOYDS-OF-LONDON-50B-GBP-POOL", "bank": "Lloyd's of London", "capacity": "GBP50,000,000,000", "currency": "GBP", "swift": "LLOYGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "STANCHART-LONDON-40B-GBP-POOL", "bank": "Standard Chartered London", "capacity": "GBP40,000,000,000", "currency": "GBP", "swift": "SCBLGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "STANCHART-HK-30B-HKD-POOL", "bank": "Standard Chartered HK", "capacity": "HKD30,000,000,000", "currency": "HKD", "swift": "SCBLHKHH", "region": "Hong Kong", "status": "ACTIVE"},
    {"pool_id": "STANCHART-SINGAPORE-50B-SGD-POOL", "bank": "Standard Chartered SG", "capacity": "SGD50,000,000,000", "currency": "SGD", "swift": "SCBLSGSG", "region": "Singapore", "status": "ACTIVE"},
    {"pool_id": "STANCHART-BOTSWANA-5B-BWP-POOL", "bank": "Standard Chartered BW", "capacity": "BWP5,000,000,000", "currency": "BWP", "swift": "SCBLBWGX", "region": "Botswana", "status": "ACTIVE"},
    {"pool_id": "WISE-5B-MULTI-POOL", "bank": "Wise Payments", "capacity": "5,000,000,000", "currency": "MULTI", "swift": "TRWIGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "REVOLUT-5B-MULTI-POOL", "bank": "Revolut Ltd", "capacity": "5,000,000,000", "currency": "MULTI", "swift": "REVOGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "PAYONEER-10B-USD-POOL", "bank": "Payoneer Global", "capacity": "USD10,000,000,000", "currency": "USD", "swift": "PAYOUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "CURRENCY-CLOUD-10B-MULTI-POOL", "bank": "Currency Cloud", "capacity": "10,000,000,000", "currency": "MULTI", "swift": "CCLDGB2L", "region": "UK", "status": "ACTIVE"},
    {"pool_id": "CITIBANK-50B-USD-POOL", "bank": "Citibank N.A.", "capacity": "USD50,000,000,000", "currency": "USD", "swift": "CITIUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "JPM-100B-USD-POOL", "bank": "JPMorgan Chase", "capacity": "USD100,000,000,000", "currency": "USD", "swift": "CHASUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "FIDELITY-25B-USD-POOL", "bank": "Fidelity Investments", "capacity": "USD25,000,000,000", "currency": "USD", "swift": "FIDEUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "BOFA-75B-USD-POOL", "bank": "Bank of America", "capacity": "USD75,000,000,000", "currency": "USD", "swift": "BOFAUS3N", "region": "US", "status": "ACTIVE"},
    {"pool_id": "WELLS-FARGO-60B-USD-POOL", "bank": "Wells Fargo Bank", "capacity": "USD60,000,000,000", "currency": "USD", "swift": "WFBIUS6S", "region": "US", "status": "ACTIVE"},
    {"pool_id": "COMMONWEALTH-RESERVE-100B-USD-POOL", "bank": "Commonwealth Reserve", "capacity": "USD100,000,000,000", "currency": "USD", "swift": "CWRBUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "BOC-HK-50B-HKD-POOL", "bank": "Bank of China HK", "capacity": "HKD50,000,000,000", "currency": "HKD", "swift": "BKCHHKHH", "region": "Hong Kong", "status": "ACTIVE"},
    {"pool_id": "HSBC-HK-30B-HKD-POOL", "bank": "HSBC Hong Kong", "capacity": "HKD30,000,000,000", "currency": "HKD", "swift": "HSBCHKHH", "region": "Hong Kong", "status": "ACTIVE"},
    {"pool_id": "KASIKORN-20B-THB-POOL", "bank": "Kasikorn Bank", "capacity": "THB20,000,000,000", "currency": "THB", "swift": "KASITHBK", "region": "Thailand", "status": "ACTIVE"},
    {"pool_id": "KB-BANK-30B-KRW-POOL", "bank": "KB Kookmin Bank", "capacity": "KRW30,000,000,000,000", "currency": "KRW", "swift": "CZNBKRSE", "region": "South Korea", "status": "ACTIVE"},
    {"pool_id": "MANDIRI-50B-IDR-POOL", "bank": "Bank Mandiri", "capacity": "IDR50,000,000,000,000", "currency": "IDR", "swift": "BMRIIDJA", "region": "Indonesia", "status": "ACTIVE"},
    {"pool_id": "MACQUARIE-20B-AUD-POOL", "bank": "Macquarie Bank", "capacity": "AUD20,000,000,000", "currency": "AUD", "swift": "MACQAU2S", "region": "Australia", "status": "ACTIVE"},
    {"pool_id": "UBA-20B-NGN-POOL", "bank": "United Bank for Africa", "capacity": "NGN20,000,000,000,000", "currency": "NGN", "swift": "UNABORAJJ", "region": "Nigeria", "status": "ACTIVE"},
    {"pool_id": "ECOBANK-15B-XOF-POOL", "bank": "Ecobank Transnational", "capacity": "XOF15,000,000,000,000", "currency": "XOF", "swift": "EBILAEAD", "region": "West Africa", "status": "ACTIVE"},
    {"pool_id": "BINANCE-50B-USDT-POOL", "bank": "Binance", "capacity": "USDT50,000,000,000", "currency": "USDT", "swift": "BINAUS33", "region": "Global", "status": "ACTIVE"},
    {"pool_id": "COINBASE-40B-USD-POOL", "bank": "Coinbase", "capacity": "USD40,000,000,000", "currency": "USD", "swift": "COINUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "KRAKEN-20B-USD-POOL", "bank": "Kraken", "capacity": "USD20,000,000,000", "currency": "USD", "swift": "KRKNUS33", "region": "US", "status": "ACTIVE"},
    {"pool_id": "OKX-30B-USDT-POOL", "bank": "OKX", "capacity": "USDT30,000,000,000", "currency": "USDT", "swift": "OKXUS33", "region": "Global", "status": "ACTIVE"},
    {"pool_id": "MASTERCARD-100B-USD-POOL", "bank": "Mastercard International", "capacity": "USD100,000,000,000", "currency": "USD", "swift": "MASTUS33", "region": "Global", "status": "ACTIVE"},
    {"pool_id": "VISA-150B-USD-POOL", "bank": "Visa Inc.", "capacity": "USD150,000,000,000", "currency": "USD", "swift": "VISAUS33", "region": "Global", "status": "ACTIVE"},
    {"pool_id": "AMEX-80B-USD-POOL", "bank": "American Express", "capacity": "USD80,000,000,000", "currency": "USD", "swift": "AEXUS33", "region": "Global", "status": "ACTIVE"},
    {"pool_id": "UNIONPAY-200B-CNY-POOL", "bank": "China UnionPay", "capacity": "CNY200,000,000,000", "currency": "CNY", "swift": "CUPCCNSH", "region": "China", "status": "ACTIVE"},
]

def generate_overdraft_letter(overdraft, index):
    """Generate individual overdraft facility letter"""
    safe_name = overdraft['account_holder'].replace(' ', '_').replace('(', '').replace(')', '').replace('/', '_')
    pdf_path = os.path.join(OUTPUT_DIR, f"Overdraft_Facility_{safe_name}_{overdraft['bank'].replace(' ', '_')}_{timestamp}.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch, leftMargin=0.75*inch, rightMargin=0.75*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=16, alignment=TA_CENTER, spaceAfter=20)
    header_style = ParagraphStyle('Header', parent=styles['Normal'], fontSize=10, alignment=TA_RIGHT)
    body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=11, alignment=TA_JUSTIFY, spaceAfter=12, leading=14)
    bold_style = ParagraphStyle('Bold', parent=styles['Normal'], fontSize=11, fontName='Helvetica-Bold')
    
    story = []
    
    # Bank Header
    story.append(Paragraph(f"<b>{overdraft['bank'].upper()}</b>", title_style))
    story.append(Paragraph("Corporate Banking Division", styles['Normal']))
    story.append(Paragraph(f"SWIFT: {overdraft['swift']}", styles['Normal']))
    story.append(Spacer(1, 0.3*inch))
    
    # Date and Reference
    story.append(Paragraph(f"Date: {date_formatted}", header_style))
    story.append(Paragraph(f"Reference: OD-{timestamp}-{index+1:03d}", header_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Title
    story.append(Paragraph("<b>OVERDRAFT FACILITY CONFIRMATION</b>", title_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Addressee
    story.append(Paragraph(f"<b>To: {overdraft['account_holder']}</b>", bold_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Body
    story.append(Paragraph(f"We are pleased to confirm that {overdraft['bank']} has approved an overdraft facility for your account as detailed below:", body_style))
    story.append(Spacer(1, 0.2*inch))
    
    # Account Details Table
    details = [
        ["Account Holder:", overdraft['account_holder']],
        ["Account Number:", overdraft['account']],
        ["Branch Code:", overdraft['branch']],
        ["SWIFT/BIC:", overdraft['swift']],
        ["Facility Type:", "Overdraft Facility"],
        ["Facility Amount:", overdraft['amount']],
        ["Amount in Words:", overdraft['amount_words']],
        ["Currency:", overdraft['currency']],
        ["Liquidity Pool:", overdraft['pool']],
        ["Facility Status:", overdraft['status']],
        ["Effective Date:", date_formatted],
    ]
    
    table = Table(details, colWidths=[2*inch, 4*inch])
    table.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('ALIGN', (1, 0), (1, -1), 'LEFT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('BACKGROUND', (0, 0), (0, -1), colors.Color(0.95, 0.95, 0.95)),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.3*inch))
    
    # Terms
    story.append(Paragraph("<b>Terms and Conditions:</b>", bold_style))
    story.append(Paragraph("1. This overdraft facility is backed by the KoreNet Global Liquidity Pool Infrastructure.", body_style))
    story.append(Paragraph("2. The facility is subject to the bank's standard terms and conditions for overdraft facilities.", body_style))
    story.append(Paragraph("3. Interest will be charged on the utilized portion of the facility at the prevailing rate.", body_style))
    story.append(Paragraph("4. The facility is renewable annually subject to satisfactory account conduct.", body_style))
    story.append(Paragraph("5. The bank reserves the right to review and adjust the facility limit.", body_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Liquidity Backing
    story.append(Paragraph("<b>Liquidity Pool Backing:</b>", bold_style))
    story.append(Paragraph(f"This overdraft facility is backed by the {overdraft['pool']} liquidity pool, ensuring adequate liquidity coverage for all drawdowns. The liquidity pool is managed through the KoreNet Universal Liquidity Ledger (ULL) with real-time monitoring and OmniVision visibility.", body_style))
    story.append(Spacer(1, 0.3*inch))
    
    # Signatures
    story.append(Paragraph("<b>Authorized Signatures:</b>", bold_style))
    story.append(Spacer(1, 0.2*inch))
    
    sig_data = [
        ["_______________________", "_______________________", "_______________________"],
        ["BW Maiden", "Governor", "General Benjii"],
        ["Primary Authority", "Kore Society Sovereign DAO", "System Authority"],
    ]
    sig_table = Table(sig_data, colWidths=[2*inch, 2*inch, 2*inch])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 0.3*inch))
    
    # Footer
    story.append(Paragraph(f"<i>Document generated by KoreNet Financial Infrastructure on {date_formatted}</i>", styles['Normal']))
    story.append(Paragraph(f"<i>KoreID: KORE-OD-{timestamp}-{index+1:03d}</i>", styles['Normal']))
    
    doc.build(story)
    return pdf_path

def generate_lp_list_pdf():
    """Generate comprehensive liquidity pool list PDF"""
    pdf_path = os.path.join(OUTPUT_DIR, f"KoreNet_Liquidity_Pool_Registry_{timestamp}.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch, leftMargin=0.5*inch, rightMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, alignment=TA_CENTER, spaceAfter=20)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Heading2'], fontSize=14, alignment=TA_CENTER, spaceAfter=15)
    section_style = ParagraphStyle('Section', parent=styles['Heading2'], fontSize=12, spaceAfter=10, spaceBefore=15)
    
    story = []
    
    # Title Page
    story.append(Spacer(1, 1*inch))
    story.append(Paragraph("<b>KORENET GLOBAL LIQUIDITY POOL REGISTRY</b>", title_style))
    story.append(Paragraph("Comprehensive Liquidity Infrastructure Documentation", subtitle_style))
    story.append(Spacer(1, 0.5*inch))
    story.append(Paragraph(f"Generated: {date_formatted}", styles['Normal']))
    story.append(Paragraph(f"Total Pools: {len(LIQUIDITY_POOLS)}", styles['Normal']))
    story.append(Paragraph("Kore Collective (Pty) Ltd - Registration: 2020/118214/07", styles['Normal']))
    story.append(PageBreak())
    
    # Group pools by region
    regions = {}
    for pool in LIQUIDITY_POOLS:
        region = pool['region']
        if region not in regions:
            regions[region] = []
        regions[region].append(pool)
    
    # Generate tables for each region
    for region, pools in regions.items():
        story.append(Paragraph(f"<b>{region} Liquidity Pools ({len(pools)})</b>", section_style))
        
        table_data = [["Pool ID", "Bank", "Capacity", "Currency", "SWIFT"]]
        for pool in pools:
            table_data.append([
                pool['pool_id'][:25] + "..." if len(pool['pool_id']) > 25 else pool['pool_id'],
                pool['bank'][:20] + "..." if len(pool['bank']) > 20 else pool['bank'],
                pool['capacity'][:15] if len(pool['capacity']) > 15 else pool['capacity'],
                pool['currency'],
                pool['swift']
            ])
        
        table = Table(table_data, colWidths=[1.8*inch, 1.5*inch, 1.3*inch, 0.6*inch, 1*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.2, 0.3, 0.5)),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
        ]))
        story.append(table)
        story.append(Spacer(1, 0.2*inch))
    
    # Summary
    story.append(PageBreak())
    story.append(Paragraph("<b>LIQUIDITY POOL SUMMARY</b>", title_style))
    
    summary_data = [["Region", "Pool Count", "Primary Currency"]]
    for region, pools in regions.items():
        currencies = set(p['currency'] for p in pools)
        summary_data.append([region, str(len(pools)), ", ".join(currencies)])
    summary_data.append(["TOTAL", str(len(LIQUIDITY_POOLS)), "Multiple"])
    
    summary_table = Table(summary_data, colWidths=[2.5*inch, 1.5*inch, 2*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.Color(0.2, 0.3, 0.5)),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (0, -1), (-1, -1), colors.Color(0.9, 0.9, 0.9)),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ALIGN', (1, 0), (1, -1), 'CENTER'),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.3*inch))
    
    # Footer
    story.append(Paragraph("<b>API Access Instructions:</b>", styles['Heading3']))
    story.append(Paragraph("Base URL: https://api.korenet.cloud/api/v1", styles['Normal']))
    story.append(Paragraph("GET /credit/pools - List all liquidity pools", styles['Normal']))
    story.append(Paragraph("GET /credit/pools/{poolId}/snapshot - Get pool utilization", styles['Normal']))
    story.append(Paragraph("POST /credit/allocate - Allocate credit from pool", styles['Normal']))
    story.append(Spacer(1, 0.2*inch))
    story.append(Paragraph(f"<i>Document generated by KoreNet on {date_formatted}</i>", styles['Normal']))
    
    doc.build(story)
    return pdf_path

def main():
    print("Generating KoreNet Bank Overdraft Documents...")
    print("=" * 60)
    
    # Generate individual overdraft letters
    overdraft_pdfs = []
    for i, overdraft in enumerate(OVERDRAFTS):
        pdf_path = generate_overdraft_letter(overdraft, i)
        overdraft_pdfs.append(pdf_path)
        print(f"Generated: {pdf_path}")
    
    print()
    print("Generating Liquidity Pool Registry PDF...")
    lp_pdf = generate_lp_list_pdf()
    print(f"Generated: {lp_pdf}")
    
    print()
    print("=" * 60)
    print(f"Total Overdraft Letters: {len(overdraft_pdfs)}")
    print(f"Liquidity Pool Registry: {lp_pdf}")
    print("=" * 60)

if __name__ == "__main__":
    main()
