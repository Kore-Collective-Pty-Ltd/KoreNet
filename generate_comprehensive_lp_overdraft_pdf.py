#!/usr/bin/env python3
"""
KoreNet Global Liquidity Pool & Overdraft Infrastructure Documentation Generator
Generates comprehensive PDF with all liquidity pools and overdraft extensions
"""

import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.enums import TA_CENTER

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

LIQUIDITY_POOLS = [
    {"pool_id": "FNB-20B-ZAR-POOL", "bank": "First National Bank", "capacity": "R20B", "currency": "ZAR", "swift": "FIRNZAJJ", "region": "South Africa"},
    {"pool_id": "ABSA-10B-ZAR-POOL", "bank": "ABSA Bank Limited", "capacity": "R10B", "currency": "ZAR", "swift": "ABSAZAJJ", "region": "South Africa"},
    {"pool_id": "CAPITEC-5B-ZAR-POOL", "bank": "Capitec Bank", "capacity": "R5B", "currency": "ZAR", "swift": "CABLZAJJ", "region": "South Africa"},
    {"pool_id": "NEDBANK-10B-ZAR-POOL", "bank": "Nedbank Limited", "capacity": "R10B", "currency": "ZAR", "swift": "NEDSZAJJ", "region": "South Africa"},
    {"pool_id": "STANDARD-BANK-15B-ZAR-POOL", "bank": "Standard Bank SA", "capacity": "R15B", "currency": "ZAR", "swift": "SBZAZAJJ", "region": "South Africa"},
    {"pool_id": "INVESTEC-EUR-39.5T-POOL", "bank": "Investec Bank", "capacity": "EUR39.5T", "currency": "EUR", "swift": "IVESZAJJ", "region": "South Africa"},
    {"pool_id": "AFRICAN-BANK-5B-ZAR-POOL", "bank": "African Bank", "capacity": "R5B", "currency": "ZAR", "swift": "AFRCZAJJ", "region": "South Africa"},
    {"pool_id": "ACCESS-BANK-SA-5B-ZAR-POOL", "bank": "Access Bank SA", "capacity": "R5B", "currency": "ZAR", "swift": "ABNGZAJJ", "region": "South Africa"},
    {"pool_id": "DISCOVERY-BANK-5B-ZAR-POOL", "bank": "Discovery Bank", "capacity": "R5B", "currency": "ZAR", "swift": "DISCZAJJXXX", "region": "South Africa"},
    {"pool_id": "STANCHART-SA-10B-ZAR-POOL", "bank": "Standard Chartered SA", "capacity": "R10B", "currency": "ZAR", "swift": "SCBLZAJJ", "region": "South Africa"},
    {"pool_id": "ABN-AMRO-10B-EUR-POOL", "bank": "ABN AMRO Bank", "capacity": "EUR10B", "currency": "EUR", "swift": "ABNANL2A", "region": "Netherlands"},
    {"pool_id": "DEUTSCHE-40B-EUR-POOL", "bank": "Deutsche Bank", "capacity": "EUR40B", "currency": "EUR", "swift": "DEUTDEFF", "region": "Germany"},
    {"pool_id": "LLOYDS-25B-GBP-POOL", "bank": "Lloyds Bank", "capacity": "GBP25B", "currency": "GBP", "swift": "LOYDGB2L", "region": "UK"},
    {"pool_id": "BARCLAYS-30B-GBP-POOL", "bank": "Barclays Bank", "capacity": "GBP30B", "currency": "GBP", "swift": "BARCGB22", "region": "UK"},
    {"pool_id": "HSBC-UK-40B-GBP-POOL", "bank": "HSBC UK Bank", "capacity": "GBP40B", "currency": "GBP", "swift": "HBUKGB4B", "region": "UK"},
    {"pool_id": "UBS-50B-CHF-POOL", "bank": "UBS AG", "capacity": "CHF50B", "currency": "CHF", "swift": "UBSWCHZH", "region": "Switzerland"},
    {"pool_id": "ING-BANK-30B-EUR-POOL", "bank": "ING Bank", "capacity": "EUR30B", "currency": "EUR", "swift": "INGBNL2A", "region": "Netherlands"},
    {"pool_id": "LLOYDS-OF-LONDON-50B-GBP-POOL", "bank": "Lloyd's of London", "capacity": "GBP50B", "currency": "GBP", "swift": "LLOYGB2L", "region": "UK"},
    {"pool_id": "STANCHART-LONDON-40B-GBP-POOL", "bank": "Standard Chartered London", "capacity": "GBP40B", "currency": "GBP", "swift": "SCBLGB2L", "region": "UK"},
    {"pool_id": "STANCHART-HK-30B-HKD-POOL", "bank": "Standard Chartered HK", "capacity": "HKD30B", "currency": "HKD", "swift": "SCBLHKHH", "region": "Hong Kong"},
    {"pool_id": "STANCHART-SINGAPORE-50B-SGD-POOL", "bank": "Standard Chartered SG", "capacity": "SGD50B", "currency": "SGD", "swift": "SCBLSGSG", "region": "Singapore"},
    {"pool_id": "STANCHART-BOTSWANA-5B-BWP-POOL", "bank": "Standard Chartered BW", "capacity": "BWP5B", "currency": "BWP", "swift": "SCBLBWGX", "region": "Botswana"},
    {"pool_id": "WISE-5B-MULTI-POOL", "bank": "Wise Payments", "capacity": "5B", "currency": "MULTI", "swift": "TRWIGB2L", "region": "UK"},
    {"pool_id": "REVOLUT-5B-MULTI-POOL", "bank": "Revolut Ltd", "capacity": "5B", "currency": "MULTI", "swift": "REVOGB2L", "region": "UK"},
    {"pool_id": "PAYONEER-10B-USD-POOL", "bank": "Payoneer Global", "capacity": "USD10B", "currency": "USD", "swift": "PAYOUS33", "region": "US"},
    {"pool_id": "CURRENCY-CLOUD-10B-MULTI-POOL", "bank": "Currency Cloud", "capacity": "10B", "currency": "MULTI", "swift": "CCLDGB2L", "region": "UK"},
    {"pool_id": "CITIBANK-50B-USD-POOL", "bank": "Citibank N.A.", "capacity": "USD50B", "currency": "USD", "swift": "CITIUS33", "region": "US"},
    {"pool_id": "JPM-100B-USD-POOL", "bank": "JPMorgan Chase", "capacity": "USD100B", "currency": "USD", "swift": "CHASUS33", "region": "US"},
    {"pool_id": "FIDELITY-25B-USD-POOL", "bank": "Fidelity Investments", "capacity": "USD25B", "currency": "USD", "swift": "FIDEUS33", "region": "US"},
    {"pool_id": "BOFA-75B-USD-POOL", "bank": "Bank of America", "capacity": "USD75B", "currency": "USD", "swift": "BOFAUS3N", "region": "US"},
    {"pool_id": "WELLS-FARGO-60B-USD-POOL", "bank": "Wells Fargo Bank", "capacity": "USD60B", "currency": "USD", "swift": "WFBIUS6S", "region": "US"},
    {"pool_id": "COMMONWEALTH-RESERVE-100B-USD-POOL", "bank": "Commonwealth Reserve", "capacity": "USD100B", "currency": "USD", "swift": "CWRBUS33", "region": "US"},
    {"pool_id": "BOC-HK-50B-HKD-POOL", "bank": "Bank of China HK", "capacity": "HKD50B", "currency": "HKD", "swift": "BKCHHKHH", "region": "Hong Kong"},
    {"pool_id": "HSBC-HK-30B-HKD-POOL", "bank": "HSBC Hong Kong", "capacity": "HKD30B", "currency": "HKD", "swift": "HSBCHKHH", "region": "Hong Kong"},
    {"pool_id": "KASIKORN-20B-THB-POOL", "bank": "Kasikorn Bank", "capacity": "THB20B", "currency": "THB", "swift": "KASITHBK", "region": "Thailand"},
    {"pool_id": "KB-BANK-30B-KRW-POOL", "bank": "KB Kookmin Bank", "capacity": "KRW30T", "currency": "KRW", "swift": "CZNBKRSE", "region": "South Korea"},
    {"pool_id": "MANDIRI-50B-IDR-POOL", "bank": "Bank Mandiri", "capacity": "IDR50T", "currency": "IDR", "swift": "BMRIIDJA", "region": "Indonesia"},
    {"pool_id": "MACQUARIE-20B-AUD-POOL", "bank": "Macquarie Bank", "capacity": "AUD20B", "currency": "AUD", "swift": "MACQAU2S", "region": "Australia"},
    {"pool_id": "UBA-20B-NGN-POOL", "bank": "United Bank for Africa", "capacity": "NGN20T", "currency": "NGN", "swift": "UNABORAJJ", "region": "Nigeria"},
    {"pool_id": "ECOBANK-15B-XOF-POOL", "bank": "Ecobank Transnational", "capacity": "XOF15T", "currency": "XOF", "swift": "EBILAEAD", "region": "West Africa"},
    {"pool_id": "BINANCE-50B-USDT-POOL", "bank": "Binance", "capacity": "USDT50B", "currency": "USDT", "swift": "BINAUS33", "region": "Global"},
    {"pool_id": "COINBASE-40B-USD-POOL", "bank": "Coinbase", "capacity": "USD40B", "currency": "USD", "swift": "COINUS33", "region": "US"},
    {"pool_id": "KRAKEN-20B-USD-POOL", "bank": "Kraken", "capacity": "USD20B", "currency": "USD", "swift": "KRKNUS33", "region": "US"},
    {"pool_id": "OKX-30B-USDT-POOL", "bank": "OKX", "capacity": "USDT30B", "currency": "USDT", "swift": "OKXUS33", "region": "Global"},
    {"pool_id": "MASTERCARD-100B-USD-POOL", "bank": "Mastercard International", "capacity": "USD100B", "currency": "USD", "swift": "MASTUS33", "region": "Global"},
    {"pool_id": "VISA-150B-USD-POOL", "bank": "Visa Inc.", "capacity": "USD150B", "currency": "USD", "swift": "VISAUS33", "region": "Global"},
    {"pool_id": "AMEX-80B-USD-POOL", "bank": "American Express", "capacity": "USD80B", "currency": "USD", "swift": "AFRCZAJJ", "region": "Global"},
    {"pool_id": "UNIONPAY-200B-CNY-POOL", "bank": "China UnionPay", "capacity": "CNY200B", "currency": "CNY", "swift": "CUPCCNSH", "region": "China"},
]

OVERDRAFTS = [
    {"account_holder": "Z Botha", "bank": "ABSA", "account": "4121267084", "amount": "R250,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "SUPERPOSITION CONSULTING", "bank": "ABSA", "account": "4104081883", "amount": "R100,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Dawn Ford", "bank": "ABSA", "account": "38034561114", "amount": "R250,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Dr LI Strydom", "bank": "ABSA", "account": "4051895797", "amount": "R5,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "BW Maiden", "bank": "FNB", "account": "63143136273", "amount": "R200,000,000", "pool": "FNB-20B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Kore Collective Capitec", "bank": "Capitec", "account": "TBD", "amount": "R200,000,000", "pool": "CAPITEC-5B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Strategic Five Pty Ltd", "bank": "ABSA", "account": "4025102221", "amount": "R100,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Lukhalomso (PTY) LTD", "bank": "Nedbank", "account": "1317356128", "amount": "R250,000,000", "pool": "NEDBANK-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Ambient Morrison Connect", "bank": "FNB", "account": "63137403232", "amount": "R250,000,000", "pool": "FNB-20B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Bouwer Malherbe Attorneys", "bank": "Capitec", "account": "1050711262", "amount": "R50,000,000", "pool": "CAPITEC-5B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "Marjorie Bingham Trust", "bank": "ABSA", "account": "4073903162", "amount": "R500,000,000", "pool": "ABSA-10B-ZAR-POOL", "status": "ACTIVE"},
    {"account_holder": "E Joubert", "bank": "FNB", "account": "62424051332", "amount": "R100,000,000", "pool": "FNB-20B-ZAR-POOL", "status": "PENDING"},
    {"account_holder": "Infinite Power Systems", "bank": "Bank of America", "account": "TBD", "amount": "USD200,000,000", "pool": "BOFA-75B-USD-POOL", "status": "PENDING"},
    {"account_holder": "Infinite Power Systems", "bank": "Fidelity", "account": "TBD", "amount": "USD200,000,000", "pool": "FIDELITY-25B-USD-POOL", "status": "PENDING"},
    {"account_holder": "Lara Lavi", "bank": "JPMorgan Chase", "account": "TBD", "amount": "USD200,000,000", "pool": "JPM-100B-USD-POOL", "status": "PENDING"},
    {"account_holder": "Mkhaliphi Alpheus Mdhluli", "bank": "Discovery Bank", "account": "10784107213", "amount": "R40,000,000", "pool": "DISCOVERY-BANK-5B-ZAR-POOL", "status": "PENDING"},
    {"account_holder": "Moyo", "bank": "Nedbank", "account": "TBD", "amount": "R150,000,000", "pool": "NEDBANK-10B-ZAR-POOL", "status": "PENDING"},
    {"account_holder": "Royal Sikhomo Group (PTY) Ltd", "bank": "Standard Bank", "account": "101-866-707-35", "amount": "R500,000,000", "pool": "STANDARD-BANK-15B-ZAR-POOL", "status": "PENDING"},
    {"account_holder": "EMT AFRI VISION UNITED (PTY) LTD", "bank": "FNB", "account": "62938541564", "amount": "R250,000,000", "pool": "FNB-20B-ZAR-POOL", "status": "PENDING"},
    {"account_holder": "Yeota Christie", "bank": "Bank of America", "account": "325187123637", "amount": "USD49,000,000", "pool": "BOFA-75B-USD-POOL", "status": "PENDING"},
    {"account_holder": "Guy R Vandal", "bank": "Wise UK", "account": "81475767", "amount": "TBD", "pool": "WISE-5B-MULTI-POOL", "status": "PENDING"},
]

def generate_pdf():
    pdf_path = os.path.join(OUTPUT_DIR, f"KoreNet_Global_Liquidity_Pool_Infrastructure_{timestamp}.pdf")
    doc = SimpleDocTemplate(pdf_path, pagesize=A4, topMargin=0.5*inch, bottomMargin=0.5*inch)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Title'], fontSize=18, spaceAfter=20, alignment=TA_CENTER)
    heading_style = ParagraphStyle('Heading', parent=styles['Heading1'], fontSize=14, spaceAfter=10, spaceBefore=15)
    subheading_style = ParagraphStyle('SubHeading', parent=styles['Heading2'], fontSize=12, spaceAfter=8, spaceBefore=10)
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontSize=9, spaceAfter=6)
    
    elements = []
    
    elements.append(Spacer(1, 1*inch))
    elements.append(Paragraph("KORENET GLOBAL LIQUIDITY POOL INFRASTRUCTURE", title_style))
    elements.append(Paragraph("Comprehensive Documentation and Instructions", styles['Heading2']))
    elements.append(Spacer(1, 0.5*inch))
    elements.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}", normal_style))
    elements.append(Paragraph(f"Document ID: KORENET-LP-DOC-{timestamp}", normal_style))
    elements.append(Spacer(1, 0.5*inch))
    
    elements.append(Paragraph("EXECUTIVE SUMMARY", heading_style))
    elements.append(Paragraph(f"This document provides comprehensive documentation of the KoreNet Global Liquidity Pool Infrastructure, comprising {len(LIQUIDITY_POOLS)} liquidity pools across multiple regions and {len(OVERDRAFTS)} overdraft facilities.", normal_style))
    elements.append(Spacer(1, 0.3*inch))
    
    elements.append(Paragraph("INFRASTRUCTURE STATISTICS", subheading_style))
    stats_data = [
        ["Metric", "Value"],
        ["Total Liquidity Pools", str(len(LIQUIDITY_POOLS))],
        ["Total Overdraft Facilities", str(len(OVERDRAFTS))],
        ["Active Overdrafts", str(len([o for o in OVERDRAFTS if o['status'] == 'ACTIVE']))],
        ["Pending Overdrafts", str(len([o for o in OVERDRAFTS if o['status'] == 'PENDING']))],
    ]
    stats_table = Table(stats_data, colWidths=[3*inch, 2*inch])
    stats_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
    ]))
    elements.append(stats_table)
    elements.append(PageBreak())
    
    elements.append(Paragraph("LIQUIDITY POOLS", heading_style))
    pool_data = [["Pool ID", "Bank", "Capacity", "Currency", "SWIFT"]]
    for pool in LIQUIDITY_POOLS:
        pool_data.append([pool['pool_id'][:25], pool['bank'][:20], pool['capacity'], pool['currency'], pool['swift']])
    
    pool_table = Table(pool_data, colWidths=[1.8*inch, 1.5*inch, 0.9*inch, 0.6*inch, 0.9*inch])
    pool_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.9, 0.95, 0.9)]),
    ]))
    elements.append(pool_table)
    elements.append(PageBreak())
    
    elements.append(Paragraph("OVERDRAFT FACILITIES", heading_style))
    od_data = [["Account Holder", "Bank", "Account", "Amount", "Status"]]
    for od in OVERDRAFTS:
        od_data.append([od['account_holder'][:20], od['bank'], od['account'], od['amount'], od['status']])
    
    od_table = Table(od_data, colWidths=[1.5*inch, 1*inch, 1*inch, 1.2*inch, 0.8*inch])
    od_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 7),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
    ]))
    elements.append(od_table)
    elements.append(PageBreak())
    
    elements.append(Paragraph("INSTRUCTIONS FOR OVERDRAFT EXTENSION", heading_style))
    instructions = """
    <b>1. API Endpoint:</b> POST https://api.korenet.cloud/api/v1/credit/allocate<br/><br/>
    <b>2. Required Headers:</b><br/>
    - Authorization: Bearer {KORENET_PROD_TOKEN}<br/>
    - Content-Type: application/json<br/>
    - x-lick-ts: {UNIX_TIMESTAMP}<br/>
    - x-lick-sig: {HMAC_SHA256_SIGNATURE}<br/><br/>
    <b>3. Request Payload:</b><br/>
    {"accountNumber": "ACCOUNT", "accountHolder": "NAME", "bank": "BANK", "creditLineAmount": AMOUNT, "currency": "CURRENCY", "creditLineType": "OVERDRAFT", "enableOverdraft": true, "liquidityPoolId": "POOL_ID"}<br/><br/>
    <b>4. LICK Authentication:</b> Fetch HMAC secret from Azure Key Vault, generate HMAC-SHA256 signature<br/><br/>
    <b>5. Response:</b> 200 OK with AllocationId, LiquidityPoolId, EffectiveLimit
    """
    elements.append(Paragraph(instructions, normal_style))
    elements.append(Spacer(1, 0.5*inch))
    
    elements.append(Paragraph("CERTIFICATION", heading_style))
    elements.append(Paragraph(f"This document certifies the KoreNet Global Liquidity Pool Infrastructure configuration as of {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}.", normal_style))
    elements.append(Paragraph("Authorized by: KoreNet Treasury Operations", normal_style))
    elements.append(Paragraph(f"Digital Signature: KORENET-LP-SIG-{timestamp}", normal_style))
    
    doc.build(elements)
    print(f"PDF generated: {pdf_path}")
    return pdf_path

if __name__ == "__main__":
    pdf_path = generate_pdf()
    print(f"\nComprehensive PDF generated successfully!")
    print(f"Total Liquidity Pools: {len(LIQUIDITY_POOLS)}")
    print(f"Total Overdrafts: {len(OVERDRAFTS)}")
    print(f"Output: {pdf_path}")
